# Đặt timeout HTTP và deadline gRPC theo ngân sách thời gian của luồng xử lý qua Python và Spring

> **Trọng tâm bài học:** Tính một ngân sách đầu cuối rồi thu hẹp nó qua từng chặng Python, HTTP, Spring và gRPC. **Nguyên tắc cốt lõi:** Mọi lần gọi, hàng đợi và retry đều tiêu cùng ngân sách; hết thời gian phải ngừng tạo việc mới và kiểm chứng việc hủy công việc đang chạy.

## Mục tiêu học tập

- Phân biệt timeout từng pha, timeout toàn thao tác và deadline của yêu cầu.
- Tính ngân sách còn lại trước mỗi lần gọi, kể cả retry hoặc gọi song song.
- Dùng HTTPX và `asyncio` ở Python, nhận deadline tại Spring và đặt deadline cho gRPC.
- Phân biệt “khách hàng hết chờ” với “máy chủ đã dừng công việc”.
- Thiết kế kiểm thử và số đo để xác nhận hệ thống thực sự tuân thủ ngân sách.

## Bối cảnh và phạm vi

Một ứng dụng Python có thể nhận yêu cầu HTTP, gọi một dịch vụ Spring rồi đợi Spring gọi tiếp một dịch vụ gRPC. Nếu mỗi chặng đều được cấu hình “timeout 2 giây”, người dùng không nhận được một luồng xử lý tối đa 2 giây. Hàng đợi, nhiều lần gọi nối tiếp, retry và thời gian tạo phản hồi có thể khiến tổng thời gian vượt xa con số đó.

Trong phạm vi xây dựng và phát hành ứng dụng Python, timeout không chỉ là tham số của thư viện gọi API. Nó là một phần của hợp đồng giữa API, cơ sở dữ liệu, tác vụ nền và máy chủ ASGI/WSGI. Bài này tập trung vào luồng tương tác Python–Spring: xác định ngân sách đầu cuối, chuyển ngân sách còn lại qua HTTP và gRPC, rồi ngừng công việc khi kết quả không còn kịp sử dụng.

Các đoạn mã dùng Python 3.11 trở lên, HTTPX, `grpc.aio`, Spring MVC và grpc-java. Những lớp `QuoteRequest`, `QuoteReply`, `QuoteGrpc` là mã sinh từ hợp đồng Protobuf minh họa. Ví dụ không phải một dự án đã cài sẵn phụ thuộc; cần khóa phiên bản tương thích và sinh stub trước khi ghép vào ứng dụng. Các địa chỉ loopback chỉ dành cho fixture chạy trên máy cá nhân.

## 1. Ba khái niệm không thể thay thế cho nhau

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Timeout một pha | Được đợi một hoạt động mạng bao lâu? | Đợi lấy kết nối từ pool tối đa 50 ms |
| Timeout toàn thao tác | Một lần gọi, gồm các pha liên quan, được kéo dài bao lâu? | Lấy và đọc xong phản hồi HTTP trong 1.500 ms |
| Deadline đầu cuối | Sau thời điểm nào kết quả không còn hữu ích? | Toàn bộ yêu cầu phải kết thúc trong 2.000 ms từ lúc vào biên hệ thống |

Với HTTPX, `connect`, `read`, `write`, `pool` là các timeout khác nhau. `read` giới hạn thời gian đợi một khối dữ liệu, không phải tổng thời gian tải toàn bộ nội dung. Một phản hồi gửi đều các khối nhỏ có thể không vi phạm read timeout nhưng vẫn vượt ngân sách đầu cuối. Vì vậy phải có lớp giới hạn tổng ở bên ngoài. [Tài liệu timeout của HTTPX](https://www.python-httpx.org/advanced/timeouts/).

Các giới hạn khác cũng không tự trở thành deadline nghiệp vụ:

- Timeout giữ kết nối nhàn rỗi không giới hạn thời gian thực thi một yêu cầu đang hoạt động.
- Giới hạn thời gian đọc request của máy chủ không nhất thiết giới hạn controller.
- Proxy đóng kết nối không chứng minh truy vấn cơ sở dữ liệu đã bị hủy.
- Timeout của một `Future` không tự dừng luồng đang chạy hàm đồng bộ bên trong.

Đối với gRPC, client đặt thời gian tối đa chờ RPC. Khi hết hạn, cuộc gọi có thể kết thúc bằng `DEADLINE_EXCEEDED`. Không nên trông chờ một deadline hữu hạn mặc định; hãy đặt nó theo yêu cầu của ứng dụng. [Hướng dẫn deadline của gRPC](https://grpc.io/docs/guides/deadlines/).

## 2. Lập ngân sách từ ngoài vào trong

### 2.1. Công thức tại một tiến trình

Giả sử yêu cầu bắt đầu lúc `t0`, ngân sách đầu cuối là `B`:

```text
D = t0 + B                       # thời điểm hết hạn cục bộ
R(t) = max(0, D - now())           # ngân sách còn lại
T_child = min(C_child, R(t) - S)   # giới hạn cho thao tác kế tiếp
```

Trong đó:

- `C_child`: trần riêng của thao tác hoặc dịch vụ được gọi.
- `S`: phần thời gian giữ lại để xử lý lỗi, tổng hợp và trả phản hồi.
- Nếu `R(t) - S <= 0`, không bắt đầu thao tác mới.

Có thể còn ngân sách đầu cuối nhưng không đủ thời gian thực hiện một thao tác có ích. Ví dụ chỉ còn 30 ms, trong khi cần giữ 80 ms để trả lỗi, thì phải dừng ngay thay vì gọi tiếp rồi chắc chắn hết hạn.

Dùng đồng hồ đơn điệu trong một tiến trình: `asyncio.get_running_loop().time()` hoặc `time.monotonic()` ở Python; `System.nanoTime()` hoặc đối tượng `io.grpc.Deadline` ở Java. Không truyền trực tiếp các giá trị đồng hồ đơn điệu giữa hai máy vì chúng không có cùng gốc thời gian.

### 2.2. Một kế hoạch 2.000 ms

Luồng giả lập:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Python ASGI
    participant S as Spring MVC
    participant Q as Python Quote gRPC
    participant D as Kho dữ liệu giả lập
    C->>P: Yêu cầu có ngân sách đầu cuối
    P->>P: Tính hạn HTTP con và giữ phần trả lời
    P->>S: HTTP kèm hạn epoch
    S->>S: Kiểm tra hạn, trừ guard và reserve
    alt Còn thời gian hữu ích
        S->>Q: RPC có deadline thu hẹp
        Q->>D: Tra cứu với ngân sách còn lại
        D-->>Q: Giá giả lập
        Q-->>S: QuoteReply
        S-->>P: JSON
        P-->>C: Kết quả trước hạn cha
    else Đã hết ngân sách
        S-->>P: Lỗi ngân sách, không tạo RPC mới
        P-->>C: Lỗi ổn định của API
    end
```

Một phương án phân bổ ban đầu, không phải giá trị tối ưu cho mọi hệ thống:

| Phần thời gian ở đường tới hạn | Ngân sách kế hoạch |
|---|---:|
| Python nhận và chuẩn bị yêu cầu | 100 ms |
| Phần việc riêng tại Spring | 150 ms |
| Toàn bộ RPC Quote, đã gồm xử lý và truy cập dữ liệu bên trong | 1.000 ms |
| Mạng và các lớp trung gian ngoài RPC Quote | 150 ms |
| Tổng hợp, tạo và gửi phản hồi ngoài RPC Quote | 150 ms |
| Dự phòng biến động | 450 ms |
| **Tổng** | **2.000 ms** |

Không cộng thêm thời gian truy vấn dữ liệu vào tổng trên: nó đã nằm trong 1.000 ms của RPC Quote. Ngân sách không phải cam kết rằng mọi thành phần được dùng hết phần của mình. Trước mỗi chặng vẫn phải lấy số còn lại thực tế.

Với mã minh họa dưới đây, HTTP từ Python tới Spring có trần 1.500 ms, RPC từ Spring tới Quote có trần 1.000 ms. Đây là **giới hạn lồng nhau**, không phải hai khoản được cộng thành 2.500 ms.

### 2.3. Nối tiếp, song song và hàng đợi

- **Nối tiếp:** sau khi thao tác A kết thúc, thao tác B nhận ngân sách đã trừ thời gian của A. Không cấp lại ngân sách ban đầu cho B.
- **Song song:** mỗi nhánh bị chặn bởi cùng deadline cha; thời gian đường tới hạn gần với nhánh chậm nhất, cộng chi phí ghép kết quả. Tổng tải tài nguyên vẫn tăng theo số nhánh.
- **Hàng đợi:** thời gian đợi pool, semaphore, executor hoặc worker cũng tiêu ngân sách. Đừng chỉ bắt đầu tính giờ sau khi lấy được kết nối.
- **Nhánh tùy chọn:** có thể bỏ một nhánh để kịp trả kết quả cốt lõi, nhưng phải thể hiện dữ liệu thiếu theo hợp đồng API, không âm thầm biến timeout thành dữ liệu hợp lệ.

## 3. Chuyển ngân sách qua biên HTTP và gRPC

### 3.1. HTTP cần một quy ước được hai phía thống nhất

Trong bài, HTTP nội bộ dùng header tự quy ước:

```http
X-Request-Deadline-Unix-Ms: 1893456000123
```

Giá trị là thời điểm hết hạn theo Unix epoch, đơn vị mili giây, chỉ minh họa định dạng. Đây không phải header HTTP chuẩn có sẵn khả năng hủy tác vụ. Spring phải chủ động đọc và áp dụng nó.

Chọn thời điểm tuyệt đối giúp bên nhận nhận biết cả thời gian đã trôi qua trên mạng hoặc trong hàng đợi trước controller. Đổi lại, các máy phải đồng bộ đồng hồ và có biên an toàn cho sai lệch. Quy trình của mỗi bên nhận:

1. Chỉ lấy header từ đường nội bộ được tin cậy. Gateway phải xóa hoặc thay giá trị do client công khai tự gửi.
2. Kiểm tra định dạng, độ dài, đơn vị và miền giá trị.
3. Tính `received_remaining = deadline_epoch_ms - current_epoch_ms`.
4. Trừ biên sai lệch đồng hồ đã được đo; chặn bởi ngân sách tối đa cục bộ.
5. Chuyển thành deadline đơn điệu cục bộ và dùng deadline đó cho phần thực thi.
6. Nếu đã hết hạn thì từ chối trước khi tạo công việc phụ thuộc.

Biên an toàn 25 ms trong ví dụ chỉ là giả định cho fixture. Nếu hạ tầng không bảo đảm được sai lệch đồng hồ trong biên đã chọn, không được tuyên bố deadline từ header là giới hạn chính xác xuyên máy. Cần theo dõi sai lệch đồng hồ và vẫn thực thi giới hạn cục bộ tại bên gọi.

Một lựa chọn khác là header chứa **số mili giây còn lại**. Cách đó không đòi hỏi cùng đồng hồ nhưng khoảng truyền và chờ trước lúc tiếp nhận dễ làm hạn ở bên nhận trễ hơn hạn ở bên gửi. Phải có quy ước trừ chi phí truyền/hàng đợi và lớp hủy tại bên gọi; không được coi số còn lại là ngân sách mới nguyên vẹn ở mỗi hop.

### 3.2. gRPC dùng API deadline của thư viện

Không tự tạo header HTTP tùy ý rồi kỳ vọng gRPC sẽ hiểu. Python dùng `timeout=...` cho từng RPC; grpc-java dùng `withDeadlineAfter(...)` hoặc `withDeadline(...)`. Runtime thực hiện mã hóa thời hạn cho giao thức gRPC. Các tham số Python thường dùng giây, còn Java yêu cầu chỉ rõ `TimeUnit`, nên nên ghi đơn vị ngay trong tên biến. [API gRPC AsyncIO](https://grpc.github.io/grpc/python/grpc_asyncio.html).

Deadline có thể được truyền tiếp trong một số runtime, trong đó có grpc-java khi giữ đúng context. Điều đó không giải quyết tự động bước chuyển **HTTP vào → gRPC ra**: handler HTTP vẫn phải tạo deadline từ ngân sách nhận được. Không dựa vào việc Spring tự suy ra deadline nghiệp vụ từ kết nối HTTP. [Truyền deadline trong gRPC](https://grpc.io/docs/guides/deadlines/).

## 4. Python: tách timeout mạng khỏi giới hạn toàn thao tác

### 4.1. Đối tượng ngân sách cục bộ

Đối tượng sau dùng cùng đồng hồ với `asyncio.timeout_at()`. Một hạn epoch được chốt khi tạo ngân sách để truyền qua HTTP; việc đo thời gian còn lại trong tiến trình không phụ thuộc các lần chỉnh đồng hồ hệ thống sau đó.

```python
import asyncio
import math
import time
from dataclasses import dataclass


class BudgetExhausted(Exception):
    pass


@dataclass(frozen=True)
class Budget:
    end_mono_s: float
    end_epoch_ms: int

    @classmethod
    def start(cls, total_s: float) -> "Budget":
        if not math.isfinite(total_s) or total_s <= 0:
            raise ValueError("total_s must be finite and positive")
        loop = asyncio.get_running_loop()
        wall_s = time.time()
        mono_s = loop.time()
        return cls(
            end_mono_s=mono_s + total_s,
            end_epoch_ms=int((wall_s + total_s) * 1000),
        )

    def remaining_s(self) -> float:
        now_s = asyncio.get_running_loop().time()
        return max(0.0, self.end_mono_s - now_s)

    def child(self, cap_s: float, reserve_s: float) -> "Budget":
        loop = asyncio.get_running_loop()
        now_s = loop.time()
        available_s = self.end_mono_s - now_s - reserve_s
        allowed_s = min(cap_s, available_s)
        if allowed_s <= 0:
            raise BudgetExhausted("no useful time left")
        child_end_s = now_s + allowed_s
        # Chuyển hạn con theo khoảng cách tới hạn cha đã chốt.
        child_epoch_ms = self.end_epoch_ms - math.ceil(
            (self.end_mono_s - child_end_s) * 1000
        )
        return Budget(child_end_s, child_epoch_ms)
```

Trong mã ứng dụng thực, cũng kiểm tra `cap_s > 0`, `reserve_s >= 0` và các số hữu hạn ở lớp cấu hình. Không đưa một số âm xuống thư viện mạng với kỳ vọng nó sẽ được hiểu là “dừng ngay”.

### 4.2. Gọi Spring bằng HTTPX

Ví dụ này được gọi từ handler ASGI, với một `httpx.AsyncClient` dùng chung theo vòng đời ứng dụng. Khởi tạo ngân sách ngay ở điểm vào được chọn cho SLO, trước các thao tác chuẩn bị đáng kể, không phải chỉ ngay trước dòng `client.get()`.

```python
import asyncio
import httpx


async def fetch_quote(client: httpx.AsyncClient, root: Budget) -> dict:
    hop = root.child(cap_s=1.500, reserve_s=0.100)
    remaining_s = hop.remaining_s()
    if remaining_s <= 0:
        raise BudgetExhausted("HTTP budget expired")

    network_timeout = httpx.Timeout(
        connect=min(0.200, remaining_s),
        read=min(1.400, remaining_s),
        write=min(0.200, remaining_s),
        pool=min(0.050, remaining_s),
    )

    async with asyncio.timeout_at(hop.end_mono_s):
        response = await client.get(
            "http://127.0.0.1:8080/internal/quote",
            params={"sku": "LOCAL-DEMO-01"},
            headers={
                "X-Request-Deadline-Unix-Ms": str(hop.end_epoch_ms),
            },
            timeout=network_timeout,
            follow_redirects=False,
        )
        response.raise_for_status()
        return response.json()


async def handle_quote(client: httpx.AsyncClient) -> dict:
    root = Budget.start(total_s=2.000)
    async with asyncio.timeout_at(root.end_mono_s):
        result = await fetch_quote(client, root)
        # Chỉ tổng hợp nhỏ, không chèn I/O đồng bộ hoặc CPU nặng ở đây.
        return {"quote": result}
```

Các điểm cần đọc đúng:

- `network_timeout` giúp phân loại pha bị chậm; nó không thay thế lớp `timeout_at`.
- `.get()` thông thường đọc nội dung trước khi trả về, nên việc tải body nằm trong giới hạn bao ngoài. Nếu dùng streaming, phải giữ cả vòng đọc và đóng stream trong phạm vi ngân sách.
- Giới hạn tổng hoạt động bằng cơ chế hủy task có hợp tác, không phải ngắt cứng CPU. JSON rất lớn hoặc hàm đồng bộ làm nghẽn event loop có thể trì hoãn việc hủy. Cần giới hạn kích thước phản hồi và không chặn event loop.
- `TimeoutError` từ context manager được bắt ở bên ngoài khối `async with`. Không nuốt `asyncio.CancelledError` rồi tiếp tục công việc. [Timeout và hủy task của Python](https://docs.python.org/3/library/asyncio-task.html#timeouts).

Tại lớp biên API, có thể ánh xạ `BudgetExhausted`, `TimeoutError` và timeout phụ thuộc sang lỗi ổn định như `UPSTREAM_TIMEOUT`. Đừng bắt mọi exception rồi đổi thành timeout, vì lỗi xác thực, lỗi dữ liệu và lỗi lập trình cần được phân biệt.

Ngân sách trong handler không tự bao trùm hàng đợi trước ASGI hay toàn bộ thao tác gửi phản hồi sau khi handler trả về. Khi SLO tính từ gateway, gateway cần tạo hạn ban đầu; middleware tại Python phải nhận hạn đó, kiểm tra rồi chặn bởi trần cục bộ thay vì luôn gọi `Budget.start(2.000)` như điểm vào độc lập của ví dụ.

### 4.3. Nếu Python gọi gRPC trực tiếp

Khi đường đi không có bước HTTP, vẫn dùng cùng công thức trước mỗi RPC. `stub` bên dưới là stub AsyncIO đã được tạo từ một channel sống theo vòng đời ứng dụng:

```python
async def fetch_quote_grpc(stub, request, root: Budget):
    hop = root.child(cap_s=1.000, reserve_s=0.100)
    timeout_s = hop.remaining_s()
    if timeout_s <= 0:
        raise BudgetExhausted("RPC budget expired")
    async with asyncio.timeout_at(hop.end_mono_s):
        return await stub.GetQuote(request, timeout=timeout_s)
```

Hạn RPC giải thích cho phía gRPC rằng kết quả chỉ còn hữu ích trong khoảng đó. Lớp ngân sách cha còn bao các bước khác của Python. Nếu Python đang xử lý một RPC vào, lấy `context.time_remaining()` và chặn ngân sách mới bởi số đó; không tự cho lần gọi ra đủ 1 giây khi RPC vào chỉ còn 100 ms.

## 5. Spring MVC: chuyển deadline HTTP thành deadline gRPC

Đây là controller minh họa cho bước giữa. `QuoteGrpc.QuoteBlockingStub` được cung cấp dưới dạng bean từ một channel đã cấu hình và quản lý vòng đời. Controller dùng blocking stub vì đây là Spring MVC; không đem cách gọi chặn này vào luồng event loop của WebFlux.

```java
import io.grpc.Deadline;
import io.grpc.Status;
import io.grpc.StatusRuntimeException;
import java.util.concurrent.TimeUnit;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class QuoteController {
    private static final long MAX_HTTP_BUDGET_MS = 1500;
    private static final long CLOCK_GUARD_MS = 25;
    private static final long RETURN_RESERVE_MS = 80;
    private static final long MAX_RPC_MS = 1000;

    private final QuoteGrpc.QuoteBlockingStub quoteStub;

    public QuoteController(QuoteGrpc.QuoteBlockingStub quoteStub) {
        this.quoteStub = quoteStub;
    }

    @GetMapping("/internal/quote")
    public QuoteView quote(
        @RequestHeader("X-Request-Deadline-Unix-Ms") String rawDeadline,
        @RequestParam("sku") String sku
    ) {
        Deadline requestBudget = parseBudget(rawDeadline);
        QuoteRequest request = QuoteRequest.newBuilder().setSku(sku).build();

        long allowedMs = Math.min(
            MAX_RPC_MS,
            requestBudget.timeRemaining(TimeUnit.MILLISECONDS)
                - RETURN_RESERVE_MS
        );
        if (allowedMs <= 0) {
            throw gatewayTimeout();
        }

        try {
            QuoteReply reply = quoteStub
                .withDeadlineAfter(allowedMs, TimeUnit.MILLISECONDS)
                .getQuote(request);
            if (requestBudget.isExpired()) {
                throw gatewayTimeout();
            }
            return new QuoteView(reply.getSku(), reply.getAmountMinor());
        } catch (StatusRuntimeException ex) {
            if (ex.getStatus().getCode() == Status.Code.DEADLINE_EXCEEDED) {
                throw gatewayTimeout();
            }
            // Ví dụ chọn 502 cho lỗi RPC khác; production cần phân loại cụ thể.
            throw new ResponseStatusException(
                HttpStatus.BAD_GATEWAY, "Quote dependency failed", ex
            );
        }
    }

    private static Deadline parseBudget(String raw) {
        // Giới hạn này dành cho epoch mili giây của môi trường minh họa.
        if (!raw.matches("[0-9]{13}")) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid deadline header"
            );
        }
        long remoteDeadlineMs = Long.parseLong(raw);
        long remainingMs = remoteDeadlineMs
            - System.currentTimeMillis() - CLOCK_GUARD_MS;
        long boundedMs = Math.min(MAX_HTTP_BUDGET_MS, remainingMs);
        if (boundedMs <= 0) {
            throw gatewayTimeout();
        }
        return Deadline.after(boundedMs, TimeUnit.MILLISECONDS);
    }

    private static ResponseStatusException gatewayTimeout() {
        return new ResponseStatusException(
            HttpStatus.GATEWAY_TIMEOUT, "Quote budget exhausted"
        );
    }

    public record QuoteView(String sku, long amountMinor) {}
}
```

Mã giả định Java hỗ trợ `record`; các import lớp sinh Protobuf phụ thuộc package của dự án. Hợp đồng minh họa gồm trường `sku` dạng chuỗi và `amount_minor` dạng số nguyên, không có giao dịch thanh toán.

Lưu ý quan trọng:

- Header không phải cơ chế xác thực. Endpoint nội bộ cần lớp giới hạn truy cập phù hợp; đoạn mã chỉ xử lý ngân sách.
- Thời gian chờ trước controller đã bị trừ nhờ hạn epoch, nhưng controller không thể giải phóng sớm phần tài nguyên đã bị chiếm khi còn nằm trong hàng đợi. Kiểm tra hạn sớm tại filter/gateway giúp tránh tiếp nhận việc đã hết hạn.
- `requestBudget` là thước đo để tính hạn cho RPC, **không tự hủy controller HTTP**. RPC bị chặn bởi deadline của stub; những I/O khác phải nhận timeout riêng. Bước tạo JSON và gửi HTTP vẫn cần được dự trù và giám sát.
- Không lưu stub có deadline của một request vào biến dùng chung cho các request sau. Tạo stub dẫn xuất cho lần gọi hiện tại từ stub gốc.
- Nếu gRPC handler Java gọi tiếp gRPC, giữ context và lấy deadline còn lại. Khi chuyển sang executor khác, phải truyền context đúng cách; context gắn với thread không tự đi theo mọi tác vụ. [API `io.grpc.Context`](https://grpc.github.io/grpc-java/javadoc/io/grpc/Context.html).

Việc Python đóng kết nối HTTP không mặc nhiên hủy blocking RPC ở Spring ngay tức khắc. Deadline đã chuyển tiếp giúp RPC tự kết thúc hữu hạn; muốn hủy sớm theo disconnect cần tích hợp vòng đời request và client call phù hợp, rồi kiểm thử với stack máy chủ thực tế.

## 6. Python gRPC server: deadline phải đi tới công việc bên trong

Giả sử dịch vụ Quote phía cuối dùng `grpc.aio`. Mã dưới đây là thân phương thức để ghép vào servicer đã sinh. Nó dùng một hàm dữ liệu giả có chờ bất đồng bộ; không truy cập hệ thống thật.

```python
import asyncio
import grpc


async def lookup_local_fixture(sku: str) -> int:
    await asyncio.sleep(0.020)
    return 125_000


async def get_quote_impl(request, context):
    inherited_s = context.time_remaining()
    # Trần cục bộ cũng bảo vệ trường hợp client không gửi deadline.
    local_s = 0.850 if inherited_s is None else min(0.850, inherited_s)
    work_s = local_s - 0.050  # giữ thời gian tạo phản hồi
    if work_s <= 0:
        await context.abort(
            grpc.StatusCode.DEADLINE_EXCEEDED, "No quote budget left"
        )

    try:
        async with asyncio.timeout(work_s):
            amount = await lookup_local_fixture(request.sku)
    except TimeoutError:
        await context.abort(
            grpc.StatusCode.DEADLINE_EXCEEDED, "Quote work expired"
        )

    return QuoteReply(sku=request.sku, amount_minor=amount)
```

Khi thay fixture bằng cơ sở dữ liệu:

- Trừ cả thời gian lấy connection từ pool.
- Đặt statement/query timeout phù hợp với số còn lại và API của driver.
- Dọn cursor, transaction và connection trong `finally` hoặc context manager.
- Xác minh driver có hủy truy vấn ở máy chủ hay chỉ ngừng chờ ở client.
- Không dùng I/O đồng bộ trực tiếp trong coroutine. Việc chuyển sang thread giúp event loop không bị chặn nhưng hủy task đang đợi không bảo đảm dừng được thread đó. [Lưu ý mã chặn của gRPC AsyncIO](https://grpc.github.io/grpc/python/grpc_asyncio.html#blocking-code-in-asyncio).

Cancellation là tín hiệu phải được ứng dụng hợp tác xử lý, đặc biệt với công việc dài, vòng lặp CPU hoặc thư viện bên ngoài. Hết deadline không hoàn tác tác dụng phụ đã xảy ra. [Hướng dẫn cancellation của gRPC](https://grpc.io/docs/guides/cancellation/).

## 7. Nếu Spring gọi HTTP bằng WebClient

Khi chiều tích hợp đảo lại, Spring cũng cần hai lớp: cấu hình pha ở transport và giới hạn toàn chuỗi reactive ở cấp thao tác.

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.netty.http.client.HttpClient;

HttpClient transport = HttpClient.create()
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 200)
    .responseTimeout(Duration.ofMillis(700));

WebClient localClient = WebClient.builder()
    .baseUrl("http://127.0.0.1:8081")
    .clientConnector(new ReactorClientHttpConnector(transport))
    .build();

// requestBudget được tạo tại ingress, không tạo lại khi subscribe.
Mono<String> call = Mono.defer(() -> {
    long allowedMs = Math.min(
        1000,
        requestBudget.timeRemaining(TimeUnit.MILLISECONDS) - 80
    );
    if (allowedMs <= 0) {
        return Mono.error(new IllegalStateException("Budget exhausted"));
    }
    return localClient.get()
        .uri("/local-fixture")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofMillis(allowedMs));
});
```

Đây là đoạn trong phương thức đã có `requestBudget` thuộc kiểu `io.grpc.Deadline`. Không đặt `.block()` trên event loop. Cấu hình connect/response timeout được thực hiện ở HTTP client nền của WebClient; các pha TLS và lấy connection từ pool còn có giới hạn riêng cần xét theo transport đang dùng. [Cấu hình WebClient chính thức](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html).

`Mono.defer` tính lại ngân sách khi thực sự subscribe, tránh dùng số đã cũ từ thời điểm dựng pipeline. Đặt timeout sau `bodyToMono` bao cả quá trình chờ kết quả body của Mono đó. Với `Flux` streaming, timeout giữa các phần tử không mặc nhiên là giới hạn tổng tuổi thọ stream. [API timeout của Reactor Mono](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html).

Khi gọi HTTP sang hop khác, ví dụ trên cần bổ sung header deadline theo cùng quy ước đã thống nhất. Không gửi `Deadline` đơn điệu của Java qua mạng. Nếu đổi vị trí `.retryWhen(...)`, kiểm tra kỹ rằng mỗi lần subscribe lại vẫn tính từ deadline gốc và có giới hạn tổng cho cả chuỗi retry.

## 8. Retry không được tạo thêm thời gian

Giả sử còn 900 ms, giữ 100 ms để trả phản hồi, giới hạn mỗi lần thử là 500 ms:

```text
Lần 1: min(500, 900 - 100) = 500 ms
Lần 1 thực dùng 450 ms -> còn 450 ms
Backoff 80 ms         -> còn 370 ms
Lần 2: min(500, 370 - 100) = 270 ms
```

Lần 2 không được nhận lại 500 ms. Nếu hệ thống yêu cầu tối thiểu 300 ms cho một lần thử có ý nghĩa, không thực hiện lần 2 trong tình huống này.

Chỉ retry khi đồng thời thỏa các điều kiện:

1. Loại lỗi có thể hồi phục và chính sách cho phép.
2. Thao tác idempotent, hoặc có khóa idempotency và cách đối chiếu kết quả.
3. Còn ngân sách cho backoff, lần thử mới và phần trả phản hồi.
4. Số lần thử và tổng tải bổ sung đều bị giới hạn.

`DEADLINE_EXCEEDED` không chứng minh thao tác chưa thực hiện. Ví dụ phía dịch vụ có thể đã ghi dữ liệu nhưng phản hồi về muộn. Không tự động retry một thao tác ghi chỉ dựa vào mã lỗi này.

Tránh retry đồng thời ở Python, proxy, Spring và gRPC mà không biết chính sách tổng. Hai lần thử tại mỗi một trong ba tầng có thể tạo tới tám lần thử ở tầng cuối. Khi hết ngân sách, ngừng cả backoff và công việc đang đợi; không `sleep` xong mới kiểm tra lại.

## 9. Ánh xạ lỗi và quan sát ngân sách

### 9.1. Phân loại lỗi theo ý nghĩa

| Tình huống | Cách xử lý ở biên ứng dụng |
|---|---|
| Deadline HTTP nội bộ sai định dạng | Lỗi hợp đồng đầu vào, chẳng hạn HTTP 400 |
| Không còn thời gian trước khi gọi phụ thuộc | Dừng ngay, không phát sinh cuộc gọi mới |
| Hết thời gian chờ phụ thuộc | Có thể trả HTTP 504 nếu API đang đóng vai trò gateway |
| gRPC hết hạn | Phân biệt `DEADLINE_EXCEEDED` với lỗi dữ liệu hoặc không khả dụng |
| Người gọi chủ động hủy | Hủy công việc con khi có thể; không ghi nhận mọi trường hợp thành timeout |
| Không lấy được connection từ pool | Đánh dấu timeout pool riêng để phát hiện nghẽn tài nguyên |

Đây là quy ước thiết kế cần thống nhất, không phải phép đổi mã tự động cho mọi dịch vụ. Không dùng HTTP 408 để diễn đạt mọi timeout phụ thuộc; mã đó liên quan tới thời gian nhận request từ client, không đồng nghĩa với gateway đợi upstream quá lâu.

### 9.2. Những trường cần có trong log hoặc trace

Ví dụ dữ liệu cho một span của lần gọi, không chứa body hay thông tin bí mật:

```json
{
  "operation": "spring.quote.grpc",
  "initial_budget_ms": 1500,
  "remaining_before_call_ms": 1320,
  "attempt_limit_ms": 1000,
  "reserve_ms": 80,
  "elapsed_ms": 1002,
  "attempt": 1,
  "outcome": "DEADLINE_EXCEEDED"
}
```

Theo dõi ít nhất phân phối độ trễ, tỷ lệ timeout theo pha, thời gian đợi pool, số retry, số yêu cầu bị từ chối vì hết ngân sách và thời gian công việc vẫn chạy sau khi client đã bỏ chờ. Dùng trace để tìm chặng làm tiêu ngân sách trước khi lần gọi thất bại bắt đầu.

Không gắn request ID hoặc deadline tuyệt đối làm nhãn metric có độ phân biệt cao. Đưa chúng vào log/trace để đối chiếu. Chọn timeout dựa trên số đo dưới tải đại diện và mục tiêu độ trễ, không chỉ dựa trên một lần gọi trên máy cá nhân.

## 10. Kiểm thử bằng fixture có kiểm soát

Không tạo độ trễ trên dịch vụ sản xuất để thử deadline. Dùng mock hoặc dịch vụ cục bộ có hành vi xác định.

### 10.1. Kiểm tra giới hạn tổng ở Python

Ví dụ pytest bất đồng bộ sau giả định `Budget` và `fetch_quote` là các hàm ở phần trước:

```python
import asyncio
import httpx
import pytest


@pytest.mark.asyncio
async def test_total_budget_cancels_slow_http_fixture():
    entered = asyncio.Event()
    stopped = asyncio.Event()

    async def slow_handler(request):
        entered.set()
        try:
            await asyncio.sleep(10)
            return httpx.Response(200, json={"amount_minor": 125_000})
        finally:
            stopped.set()

    transport = httpx.MockTransport(slow_handler)
    async with httpx.AsyncClient(transport=transport) as client:
        # fetch_quote giữ lại 100 ms, nên hop chỉ có khoảng 100 ms.
        root = Budget.start(total_s=0.200)
        with pytest.raises(TimeoutError):
            await fetch_quote(client, root)

    assert entered.is_set()
    assert stopped.is_set()
```

`MockTransport` không mô phỏng chính xác các timeout socket của HTTPX. Kiểm thử này xác nhận lớp giới hạn tổng và việc hủy coroutine của fixture, không chứng minh connect/read/pool timeout ngoài mạng hoạt động đúng. Để kiểm tra từng pha, dùng server loopback, pool nhỏ và các fixture giữ kết nối hoặc phát body chậm.

### 10.2. Ma trận kiểm thử xuyên Python–Spring

| Ca kiểm thử cục bộ | Điều cần xác nhận |
|---|---|
| Spring nhận deadline đã hết hạn | Không gọi stub gRPC; trả lỗi ngân sách |
| Header thiếu hoặc sai đơn vị | Bị từ chối theo hợp đồng; không đổi thành hạn vô hạn |
| Header hợp lệ nhưng rất xa tương lai | Ngân sách vẫn bị chặn bởi trần Spring |
| HTTP gửi body nhỏ giọt đều | Timeout tổng vẫn kết thúc thao tác dù read timeout chưa xảy ra |
| gRPC Quote chậm hơn deadline | Client nhận hết hạn; fixture quan sát được việc dừng hoặc hủy |
| Connection pool bị chiếm hết | Pool wait bị chặn; không xếp hàng vô hạn |
| Lần thử đầu tiêu gần hết ngân sách | Không có retry vượt deadline gốc |
| Đồng hồ hai phía lệch trong/ngoài biên giả định | Kết quả phản ánh chính sách guard và cảnh báo sai lệch |
| Client hủy giữa chừng | Đo riêng thời gian trả kết nối, dừng RPC và dừng công việc bên trong |

Không assert thời gian chính xác từng mili giây trong CI. Dùng fake clock cho phép tính ngân sách; dùng khoảng dung sai cho integration test và đồng thời assert số cuộc gọi, trạng thái hủy, kết nối được hoàn trả. “Client nhận timeout” và “server đã ngừng làm việc” là hai khẳng định cần hai bằng chứng.

## Sản phẩm mẫu: fixture ngân sách đầu-cuối

Kịch bản là API tra giá `LOCAL-DEMO-01`: Python có 2.000 ms, HTTP tới Spring có trần 1.500 ms và giữ 100 ms ở Python; Spring trừ guard 25 ms, giữ 80 ms và cấp tối đa 1.000 ms cho RPC. Quote giữ 50 ms trong trần cục bộ 850 ms để tạo phản hồi. Đầu ra thành công là `{"quote": {"sku": "LOCAL-DEMO-01", "amount_minor": 125000}}`; thất bại ngân sách không được biến thành giá bằng không.

Để tự quan sát luồng mà không dựng Spring, Protobuf hay dịch vụ thật, lưu toàn bộ mã dưới đây thành `budget_case.py` và chạy bằng Python 3.11 trở lên: `python budget_case.py`. Đây là sản phẩm fixture **chạy hoàn toàn trong một tiến trình**, chỉ dùng thư viện chuẩn. `spring_fixture` mô phỏng adapter HTTP của phần 5; `quote_fixture` mô phỏng xử lý deadline gRPC của phần 6, không phải triển khai giao thức HTTP/gRPC.

```python
import asyncio
import json
import math
import re
import time
from dataclasses import dataclass


class BudgetExhausted(Exception):
    pass


@dataclass(frozen=True)
class Budget:
    end_s: float
    epoch_ms: int

    @classmethod
    def start(cls, total_s: float) -> "Budget":
        if not math.isfinite(total_s) or total_s <= 0:
            raise ValueError("invalid total_s")
        wall_s = time.time()
        mono_s = asyncio.get_running_loop().time()
        return cls(mono_s + total_s, int((wall_s + total_s) * 1000))

    def child(self, cap_s: float, reserve_s: float) -> "Budget":
        if not math.isfinite(cap_s) or cap_s <= 0:
            raise ValueError("invalid cap_s")
        if not math.isfinite(reserve_s) or reserve_s < 0:
            raise ValueError("invalid reserve_s")
        now_s = asyncio.get_running_loop().time()
        allowed_s = min(cap_s, self.end_s - now_s - reserve_s)
        if allowed_s <= 0:
            raise BudgetExhausted("no useful time left")
        end_s = now_s + allowed_s
        epoch_ms = self.epoch_ms - math.ceil((self.end_s - end_s) * 1000)
        return Budget(end_s, epoch_ms)


async def quote_fixture(delay_s: float, rpc_s: float, events: list) -> dict:
    events.append("grpc_started")
    work_s = min(0.850, rpc_s) - 0.050
    if work_s <= 0:
        raise BudgetExhausted("no quote work budget")
    async with asyncio.timeout(work_s):
        try:
            await asyncio.sleep(delay_s)
            return {"sku": "LOCAL-DEMO-01", "amount_minor": 125_000}
        finally:
            events.append("quote_cleanup")


async def spring_fixture(raw: str, delay_s: float, events: list) -> dict:
    if re.fullmatch(r"[0-9]{13}", raw) is None:
        raise ValueError("invalid deadline header")
    remaining_s = min(1.500, (int(raw) - time.time() * 1000 - 25) / 1000)
    if remaining_s <= 0:
        raise BudgetExhausted("expired on Spring entry")
    loop = asyncio.get_running_loop()
    end_s = loop.time() + remaining_s
    rpc_s = min(1.000, end_s - loop.time() - 0.080)
    if rpc_s <= 0:
        raise BudgetExhausted("no RPC budget")
    async with asyncio.timeout_at(end_s - 0.080):
        # Lớp này mô phỏng giới hạn của client gRPC cho chính RPC.
        async with asyncio.timeout(rpc_s):
            return await quote_fixture(delay_s, rpc_s, events)


async def python_entry(total_s: float, delay_s: float, events: list) -> dict:
    root = Budget.start(total_s)
    async with asyncio.timeout_at(root.end_s):
        hop = root.child(cap_s=1.500, reserve_s=0.100)
        async with asyncio.timeout_at(hop.end_s):
            quote = await spring_fixture(str(hop.epoch_ms), delay_s, events)
        return {"quote": quote}


async def main():
    cases = [
        ("normal", 2.000, 0.020, "ok", 1),
        ("slow_quote", 2.000, 1.200, "timeout", 1),
        ("too_little_at_ingress", 0.050, 0.020, "timeout", 0),
    ]
    for name, total_s, delay_s, expected, expected_calls in cases:
        events = []
        result = None
        try:
            result = await python_entry(total_s, delay_s, events)
            outcome = "ok"
        except (BudgetExhausted, TimeoutError):
            outcome = "timeout"
        assert outcome == expected
        assert events.count("grpc_started") == expected_calls
        assert events.count("quote_cleanup") == expected_calls
        print(json.dumps({
            "case": name, "outcome": outcome,
            "grpc_calls": events.count("grpc_started"),
            "cleanup": events.count("quote_cleanup"), "result": result,
        }))


if __name__ == "__main__":
    asyncio.run(main())
```

Kết quả kỳ vọng trong điều kiện máy chạy bình thường, không assert độ trễ chính xác:

| Ca | `outcome` | `grpc_calls` | `cleanup` | `result` |
|---|---|---:|---:|---|
| `normal` | `ok` | 1 | 1 | Đối tượng `quote` nêu trên |
| `slow_quote` | `timeout` | 1 | 1 | `null` |
| `too_little_at_ingress` | `timeout` | 0 | 0 | `null` |

Ba quyết định thiết kế cần đối chiếu khi thay fixture bằng adapter thật:

1. **Giữ hạn cha bất biến, tạo hạn con ngắn hơn:** HTTP và RPC không được cộng ngân sách. Epoch của hạn con được suy từ hạn cha đã chốt, còn việc thực thi cục bộ dùng đồng hồ đơn điệu.
2. **Guard và reserve là hai khoản khác nhau:** 25 ms bảo vệ giả định sai lệch đồng hồ, còn 80/100 ms dành cho phần việc sau cuộc gọi. Không dùng reserve như một thời gian chờ được cấp lại cho retry.
3. **Đo cả việc bắt đầu lẫn dọn công việc:** ca chậm phải chạy `finally`; ca chỉ có 50 ms phải bị chặn trước khi tạo RPC. Chỉ nhận `TimeoutError` không đủ chứng minh hai điều này.

Nhánh ngoại lệ `slow_quote` hủy coroutine đang ngủ và vẫn chạy phần dọn dẹp; nhánh biên `too_little_at_ingress` không gọi Spring/RPC. Mã không bắt lỗi định dạng thành timeout, nên hợp đồng header hỏng vẫn hiện ra như lỗi đầu vào. Fixture chưa chứng minh socket HTTP, truyền context grpc-java hay hủy truy vấn thật hoạt động đúng; dùng ma trận phần 10.2 để kiểm thử các adapter đó riêng. Các phép kiểm thời gian thực ở đây chỉ là smoke test, không thay cho fake clock khi kiểm tra sát ngưỡng trong CI.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ đặt HTTPX `read=1.4` rồi cho rằng toàn HTTP phải xong trong 1,4 giây | Read timeout áp dụng cho khoảng chờ khối dữ liệu; body nhỏ giọt vẫn kéo dài | Giữ timeout từng pha và bọc toàn bộ thao tác bằng `asyncio.timeout_at(hop.end_mono_s)`; với stream phải bao cả vòng đọc/đóng |
| Mỗi lần retry nhận lại đủ 900 ms | Tạo deadline mới thay vì trừ lần thử trước và backoff, làm vượt hạn cha | Giữ nguyên hạn gốc, tính `min(cap, remaining - reserve)` sát lúc thử; không đủ thời gian hữu ích thì bỏ retry |
| Gửi giá trị `loop.time()` sang Spring hoặc nhầm giây thành mili giây | Đồng hồ đơn điệu khác gốc giữa máy; đơn vị sai có thể làm hết hạn ngay hoặc đợi quá lâu | HTTP dùng hợp đồng epoch mili giây có kiểm tra; chuyển sang deadline cục bộ một lần; đặt tên biến có hậu tố `_s`/`Ms` |
| Tin mọi header từ client và không chặn hạn quá xa | Người gọi có thể kéo dài công việc ngoài trần tài nguyên của dịch vụ | Gateway xóa/thay header công khai; Spring kiểm tra định dạng, trừ guard và dùng `min(MAX_HTTP_BUDGET_MS, remainingMs)` |
| Bắt mọi exception thành timeout hoặc nuốt cancellation rồi tiếp tục | Che lỗi dữ liệu/lập trình và để công việc sống quá thời gian hữu ích | Chỉ phân loại lỗi ngân sách/timeout đúng loại ở biên; để `CancelledError` truyền tiếp sau dọn dẹp, không biến lỗi xác thực thành HTTP 504 |
| Thấy Python đã timeout nên kết luận blocking RPC hoặc truy vấn ở Spring đã dừng | Ngừng chờ không đồng nghĩa dừng công việc bên kia kết nối | Truyền deadline hữu hạn cho RPC, đặt timeout truy vấn, đo tín hiệu dừng/hoàn trả connection ở server bằng fixture riêng |
| Lưu stub có deadline vào field singleton rồi dùng cho mọi request | Deadline gắn với lần gọi cũ, khiến request sau nhận hạn sai hoặc đã hết | Giữ stub gốc không mang hạn request; tạo stub dẫn xuất bằng `withDeadlineAfter` ngay trước mỗi lần gọi |

## Bài thực hành

### Bài 1 — Tính ngân sách qua hai biên

Một yêu cầu có ngân sách 1.800 ms. Python đã dùng 220 ms; cần giữ 100 ms cho phần phản hồi của Python. Cuộc gọi HTTP tới Spring bị chặn ở 1.200 ms. Từ lúc Python phát cuộc gọi đến lúc Spring bắt đầu tính ngân sách đã mất 70 ms. Giả sử đồng hồ khớp nhau, Spring còn trừ 20 ms guard và giữ 80 ms cho phản hồi của mình. Trần của RPC tiếp theo là 900 ms.

Đầu ra: bảng tính năm quyết định sau, ghi rõ đơn vị và điều kiện retry.

1. Python nên cấp bao nhiêu mili giây cho HTTP?
2. Spring còn bao nhiêu thời gian theo hạn nhận được, sau khi trừ guard?
3. Deadline tương đối tối đa cho RPC là bao nhiêu?
4. RPC lần đầu lỗi sau 700 ms, sau đó backoff 60 ms. Giả sử không có chi phí khác, trần mỗi lần thử vẫn là 900 ms. Có đủ 200 ms cho lần thử thứ hai, ngoài 80 ms giữ lại của Spring, không?
5. Nếu RPC ghi dữ liệu, chỉ nhận lỗi deadline có đủ để quyết định retry không?

### Bài 2 — Body nhỏ giọt và timeout tổng

Fixture HTTP loopback phát 8 khối, mỗi khối cách khối trước 80 ms, tính cả 80 ms chờ khối đầu tiên; bỏ qua các chi phí khác khi tính lý thuyết. Client có `read=100 ms`, ngân sách toàn thao tác 350 ms, không retry. Đầu ra: dự đoán timeout nào xảy ra, phác thảo phạm vi `asyncio.timeout_at` khi dùng streaming và hai assertion xác minh giới hạn tổng lẫn việc đóng stream. Không assert số khối chính xác trong kiểm thử thời gian thực.

### Bài 3 — Bảng quyết định ở biên Spring

Cho đồng hồ nhận cố định `1893456000000` ms, guard 25 ms, trần HTTP 1.500 ms, reserve Spring 80 ms, trần RPC 1.000 ms; bỏ qua chi phí chạy mã. Bốn header độc lập là `abc`, `1893455999990`, `1893456000500`, `1893456009000`. Đầu ra: bảng bốn dòng gồm quyết định nhận/từ chối, ngân sách Spring sau guard và cap, giới hạn RPC nếu có, số lần gọi stub tối đa. Không dùng đồng hồ thật cho bài này.

### Bài 4 — Deadline không hoàn tác thao tác ghi

Một fixture cục bộ có deadline 300 ms. Nó ghi một bản ghi giả vào kho trong bộ nhớ ở mốc 120 ms, sau đó chờ đến 600 ms mới định trả lời; client bị timeout. Ba tầng retry đều có thể thử tối đa 2 lần. Đầu ra: chính sách retry an toàn, phép tính số lần gọi tầng cuối tối đa nếu retry lồng nhau, và thiết kế hai kiểm thử độc lập chứng minh không ghi trùng và công việc chờ phản hồi đã được dọn. Chỉ dùng kho giả; không thực hiện giao dịch thật.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

1. `min(1200, 1800 - 220 - 100) = 1200 ms`: HTTP bị chặn bởi trần riêng sau khi đã giữ phần phản hồi của Python.
2. `1200 - 70 - 20 = 1110 ms`: thời gian truyền/chờ và guard đều làm giảm hạn Spring nhận được.
3. `min(900, 1110 - 80) = 900 ms`: RPC phải vừa nằm dưới trần riêng, vừa để lại reserve của Spring.
4. Sau lần thử và backoff, Spring còn `1110 - 700 - 60 = 350 ms`. Trừ phần giữ lại còn `270 ms`, nên **đủ** cho lần thử 200 ms nếu chính sách lỗi, số lần thử và tính idempotent đều cho phép. Phải tính lại sát lúc gọi vì thời gian xử lý thực tế cũng tiêu ngân sách.
5. Không. Cần biết tính idempotent hoặc có khóa idempotency và cơ chế đối chiếu kết quả; timeout không cho biết chắc thao tác đã ghi hay chưa.

### Bài 2

Tám khối cần khoảng `8 × 80 = 640 ms`; mỗi khoảng 80 ms nhỏ hơn read timeout 100 ms nên read timeout không phải cơ chế kết thúc trong giả định này. Giới hạn tổng 350 ms phải hủy thao tác trước khi nhận đủ body. Đặt `async with asyncio.timeout_at(end_s)` ở ngoài `async with client.stream(...)` và toàn bộ vòng `async for` đọc body, để cả đọc lẫn thoát context stream nằm trong phạm vi quản lý.

Hai assertion: (1) nhận `TimeoutError`, không hoàn thành đủ body, thời gian kết thúc nằm trong dung sai CI đã định; (2) stream đã đóng và kết nối được hoàn trả/dọn, xác minh bằng hook fixture hoặc lấy lại slot pool kích thước một. Không chỉ assert lỗi từ client rồi suy ra server dừng. Với socket thật, đóng kết nối và phản ứng của server cần quan sát riêng.

### Bài 3

| Header | Quyết định | Ngân sách Spring | RPC tối đa | Số lần gọi stub |
|---|---|---:|---:|---:|
| `abc` | Sai định dạng, 400 theo hợp đồng mẫu | Không tính | Không gọi | 0 |
| `1893455999990` | Hết hạn, 504 theo hợp đồng mẫu | `-10 - 25 = -35 ms`, từ chối | Không gọi | 0 |
| `1893456000500` | Nhận | `min(1500, 500 - 25) = 475 ms` | `min(1000, 475 - 80) = 395 ms` | 1 |
| `1893456009000` | Nhận nhưng chặn trần | `min(1500, 9000 - 25) = 1500 ms` | `min(1000, 1500 - 80) = 1000 ms` | 1 |

Giá trị âm ở dòng hai chỉ để giải thích quyết định; không truyền timeout âm cho stub. Dòng cuối chứng minh header hợp lệ không có quyền mở rộng giới hạn cục bộ.

### Bài 4

Tối đa `2 × 2 × 2 = 8` lần gọi tầng cuối nếu các tầng retry độc lập đều đi hết số lần được phép. Tập trung quyền retry ở một tầng có quan sát ngân sách tổng, giới hạn số lần thử và chỉ thử lại khi còn thời gian. Không cấp thêm deadline sau mốc 300 ms cho chính yêu cầu đã hết hạn.

Không retry thao tác ghi một cách mù quáng: bản ghi có thể đã được commit ở 120 ms. Nếu có yêu cầu mới để đối chiếu/thử lại, dùng cùng khóa idempotency và kho kết quả bảo đảm ghi/ghi nhận khóa một cách nguyên tử; hoặc tra kết quả theo mã thao tác trước khi quyết định. Không có cơ chế này thì trả trạng thái kết quả chưa xác định để đối chiếu, không khẳng định “chưa ghi”.

Kiểm thử thứ nhất cố ý để ghi thành công nhưng làm mất phản hồi; truy vấn lại hoặc gọi lặp với cùng khóa và xác nhận bộ đếm ghi vẫn là một, kết quả khớp bản ghi cũ. Kiểm thử thứ hai dùng event đánh dấu sau commit, chủ động hủy trong pha chờ phản hồi và đợi event `finally` với một hạn kiểm thử hữu hạn; xác nhận không còn task chờ. Hủy sau commit không xóa bản ghi, nên cần hai bằng chứng này riêng biệt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đặt `connect`, `read`, `write`, `pool` cùng bằng 1 giây không bảo đảm toàn bộ HTTP xong trong 1 giây?
2. Vì sao đồng hồ đơn điệu phù hợp trong một tiến trình nhưng không nên gửi trực tiếp sang máy khác?
3. Một biến `io.grpc.Deadline` trong controller có tự hủy toàn bộ xử lý HTTP của Spring không?
4. Khả năng truyền deadline gRPC tự động có thay thế bước chuyển HTTP deadline sang gRPC deadline không?
5. Vì sao `Mono.defer` phải tính từ hạn gốc thay vì tạo hạn mới mỗi lần subscribe hoặc retry?
6. Kiểm thử client nhận `DEADLINE_EXCEEDED` đã đủ chứng minh công việc server dừng và tác dụng phụ được hoàn tác chưa?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đây là giới hạn theo pha, không phải một đồng hồ tổng; đặc biệt read timeout có thể được đáp ứng liên tục bằng các khối nhỏ. Cần giới hạn ngoài bao toàn thao tác theo ngân sách còn lại.
2. Đồng hồ đơn điệu không bị điều chỉnh như đồng hồ lịch nên đo khoảng thời gian cục bộ tốt, nhưng gốc của nó khác giữa máy. Qua HTTP dùng quy ước epoch/đơn vị và guard đã thống nhất, rồi chuyển về hạn cục bộ.
3. Không. Đối tượng chỉ cho biết còn bao nhiêu thời gian; controller phải áp dụng số đó cho từng I/O, cơ chế hủy phù hợp và phần trả lời. Deadline của stub chỉ giới hạn RPC được gọi bằng stub đó.
4. Không. HTTP không tự có context gRPC; adapter ở Spring phải kiểm tra header, chặn trần, trừ reserve rồi tạo hạn cho RPC. Truyền context chỉ hỗ trợ các chặng gRPC kế tiếp khi context còn được giữ đúng.
5. `defer` trì hoãn phép tính tới lúc thực thi, giúp tránh số còn lại bị cũ. Nếu tạo hạn mới khi subscribe lại, mỗi retry có thể được cấp lại toàn bộ thời gian và phá giới hạn đầu cuối.
6. Chưa. Client có thể đã bỏ chờ trong khi server hoặc driver vẫn làm việc, và commit đã xảy ra không tự rollback vì deadline. Phải quan sát cancellation/dọn tài nguyên ở server và đối chiếu tác dụng phụ bằng kiểm thử riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Điểm bắt đầu/kết thúc SLO được nêu rõ; hàng đợi trước handler và thời gian gửi phản hồi có cơ chế đo/giới hạn phù hợp.
- [ ] Mỗi lần gọi tính `min(cap, remaining - reserve)` từ hạn cha, từ chối khi không còn thời gian hữu ích.
- [ ] HTTPX có timeout theo pha và giới hạn tổng bao cả đọc body/đóng stream, không chỉ lúc nhận header.
- [ ] Header nội bộ có quy ước epoch mili giây; gateway thay header công khai, bên nhận kiểm tra định dạng và trần cục bộ.
- [ ] Guard đồng hồ có giả định và số đo hỗ trợ; có ca thử hạn quá khứ, quá xa tương lai và lệch đồng hồ.
- [ ] RPC Python và Java đều nhận deadline hữu hạn theo số còn lại; stub dùng chung không lưu hạn của request cũ.
- [ ] I/O bên trong RPC, gồm pool và truy vấn, nhận timeout phù hợp và có bằng chứng dọn tài nguyên khi hủy.
- [ ] Retry có chủ sở hữu rõ ràng, trừ backoff, giới hạn tổng tải và không lặp thao tác ghi khi chưa bảo đảm idempotency.
- [ ] Kiểm thử body nhỏ giọt và ca hết hạn trước gọi xác nhận giới hạn tổng lẫn số lần gọi phụ thuộc.
- [ ] Log/trace phân biệt timeout theo pha, ngân sách còn lại và cancellation; metric không dùng deadline/request ID làm nhãn.

## Điểm cần ghi nhớ

Ngân sách đầu cuối là một hạn chung được thu hẹp dần, không phải tập hợp các timeout bằng nhau ở từng dịch vụ. Dùng timeout theo pha để kiểm soát và chẩn đoán mạng, dùng deadline cho toàn thao tác, chuyển số còn lại qua biên Python–Spring một cách có quy ước, và kiểm chứng rằng công việc bên trong thực sự dừng. Nếu chỉ trả lỗi nhanh cho client nhưng để lại truy vấn, RPC hoặc thread chạy vô hạn, hệ thống vẫn chưa quản lý được ngân sách thời gian.

## Tài liệu tham khảo

- [HTTPX — Timeouts](https://www.python-httpx.org/advanced/timeouts/): Tra bốn loại connect/read/write/pool timeout và ý nghĩa timeout theo pha.
- [Python — Coroutines and Tasks: Timeouts](https://docs.python.org/3/library/asyncio-task.html#timeouts): Tra `asyncio.timeout`, `timeout_at`, cách chuyển cancellation thành `TimeoutError` và giới hạn hủy có hợp tác.
- [gRPC — Deadlines](https://grpc.io/docs/guides/deadlines/): Tra thiết lập deadline, truyền deadline và trách nhiệm xử lý khi thời gian hết hạn.
- [gRPC — Cancellation](https://grpc.io/docs/guides/cancellation/): Tra cách client/server nhận và xử lý tín hiệu hủy công việc RPC.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html): Tra cấu hình HTTP client nền, connection pool và các giới hạn transport khi Spring gọi HTTP.
