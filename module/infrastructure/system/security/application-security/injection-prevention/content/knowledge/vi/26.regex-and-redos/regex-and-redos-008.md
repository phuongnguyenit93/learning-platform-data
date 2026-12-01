# Regex timeout: giới hạn thời gian so khớp để giảm rủi ro ReDoS

## 1. Regex timeout là gì và giải quyết vấn đề nào?

**Regex timeout** là một giới hạn thời gian đặt lên thao tác biên dịch hoặc so khớp biểu thức chính quy, nhằm ngăn một phép xử lý regex kéo dài ngoài ngân sách tài nguyên được phép. Trong hệ thống nhận input không tin cậy, timeout có thể là một lớp phòng vệ trước **Regular Expression Denial of Service (ReDoS)**: một pattern hoặc chuỗi đầu vào khiến regex engine tiêu thụ CPU quá lâu.

Tuy nhiên, câu hỏi bảo mật quan trọng không chỉ là **“request trả về sau bao nhiêu giây?”**, mà là **“sau khi deadline hết, regex có thực sự ngừng chiếm CPU và tài nguyên không?”**.

Ví dụ:

~~~text
HTTP request
  -> Backend đọc pattern và text
  -> Regex engine bắt đầu match
  -> HTTP gateway trả timeout cho client
  -> Regex engine vẫn tiếp tục chạy trong process
~~~

Trong tình huống này, **HTTP timeout không bảo đảm chống ReDoS**: người dùng đã thấy lỗi, nhưng công việc tốn CPU có thể vẫn tiếp tục, chiếm worker hoặc event loop và ảnh hưởng những request khác.

Một thiết kế đúng cần phân biệt:

1. **Giới hạn chi phí thuật toán**: tránh pattern có catastrophic backtracking, cân nhắc engine có đảm bảo độ phức tạp phù hợp.
2. **Giới hạn dữ liệu và phạm vi**: pattern length, text length, records scanned, output size, concurrency.
3. **Deadline/cancellation thực sự**: khi quá hạn, có cơ chế làm **matcher dừng** hoặc **kết thúc tiến trình cô lập đang chạy matcher**.
4. **Giám sát và phân quyền**: chỉ xử lý dữ liệu nằm trong tenant/ACL scope và đo các chỉ số về thời gian, timeout, hàng đợi.

Bài **“Regex timeout”** thuộc chương **“Regex và ReDoS”** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải thành truy vấn, lệnh hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Với regex, dữ liệu có thể ảnh hưởng **cú pháp pattern** hoặc **độ phức tạp khi matching**; một giới hạn thời gian đáng tin cậy phải được triển khai đúng ở regex engine và môi trường thực thi.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích ReDoS và sự khác nhau giữa **timeout ở HTTP layer** với **timeout của matcher**.
- Phân biệt deadline, timeout, cancellation, termination và giới hạn CPU.
- Biết khi nào **Python `re`, JavaScript `RegExp` hoặc Java `Pattern`** không cung cấp timeout đáng tin cậy bằng API mặc định.
- Áp dụng timeout phù hợp với các runtime có hỗ trợ, ví dụ .NET Regex hoặc thư viện Python `regex`, với nhận thức về giới hạn của chúng.
- Thiết kế **isolated worker process** và cơ chế dừng khi engine không hỗ trợ cancellation.
- Hiểu vai trò của RE2, Rust regex và các engine tránh catastrophic backtracking.
- Kiểm soát toàn bộ operation, không chỉ một lần `match()`.
- Viết test timeout an toàn **không cố làm treo CI hoặc production**.

## 2. ReDoS xảy ra như thế nào?

Một số regex engines dùng thuật toán **backtracking** để thử những phương án khớp khả dĩ. Nếu pattern có nhiều lựa chọn chồng lấn, engine có thể thử rất nhiều cách chia cùng một đoạn input trước khi kết luận **không khớp**.

Ví dụ kinh điển:

~~~text
(a+)+$
~~~

Với các backtracking engines nhất định, pattern này có thể dẫn đến số lượng phương án rất lớn trên chuỗi gồm nhiều ký tự `a` và một ký tự cuối làm phép khớp thất bại.

Mẫu đầu vào **ngắn và vô hại** để quan sát bằng mắt:

~~~text
aaaa!
~~~

Không cần chạy với input dài để hiểu cơ chế. Điểm quan trọng là **số nhánh phải thử có thể tăng rất nhanh theo độ dài**, ngay cả khi pattern chỉ có vài ký tự.

### 2.1. Regex do ai kiểm soát?

Có ba tình huống khác nhau:

| Pattern | Text/haystack | Nguy cơ |
| --- | --- | --- |
| Do developer cố định | Do user gửi | Pattern xấu có thể bị text dài/gần khớp kích hoạt ReDoS |
| Do user viết | Do hệ thống giữ | Người dùng có thể chọn pattern có complexity cao |
| Do user viết | Do user chọn hoặc từ dữ liệu lớn | Rủi ro kết hợp pattern, input và số lần matching |

Vì vậy, **cấm user tự viết pattern không đủ để ngăn mọi ReDoS**. Một regex literal nằm trong source code vẫn cần được review về độ phức tạp.

### 2.2. Tác động thường là từ chối dịch vụ

- Một thread hoặc process sử dụng CPU trong thời gian dài.
- Node.js event loop bị block bởi một lời gọi synchronous regex.
- Thread pool hoặc worker pool bị bão hòa.
- Hàng đợi request/job tăng, vượt timeout từ nhiều lớp.
- CPU/memory bị tranh chấp giữa tenants.
- Một scheduled job với regex lưu trong DB có thể gây sự cố lặp lại.

ReDoS **không nhất thiết làm chạy code tùy ý**, nhưng có thể làm suy giảm tính sẵn sàng của hệ thống và gây tốn tài nguyên.

## 3. Bốn mức timeout không được đánh đồng

Một hệ thống có thể có nhiều đồng hồ khác nhau:

| Mức | Điều gì kết thúc? | Regex có chắc ngừng? |
| --- | --- | --- |
| HTTP client timeout | Client ngừng chờ | **Không** |
| API gateway/reverse proxy timeout | Gateway trả lỗi hoặc đóng kết nối | **Không** |
| Request handler deadline | Logic request ngừng chờ nếu tuân thủ signal | **Không mặc định** |
| Matcher timeout có hỗ trợ trong engine | Engine chủ động ngắt phép match theo cơ chế riêng | Thường có tác dụng, cần kiểm tra contract/phiên bản |
| Worker/process termination | Tiến trình cô lập đang chạy matcher bị dừng | Có cơ chế cưỡng chế mạnh hơn, nhưng cần xác minh cleanup |
| OS/container CPU/memory quota | Giới hạn tài nguyên tại môi trường chạy | Giảm blast radius; **không tự đồng nghĩa deadline** |

**“Hết thời gian chờ” không tương đương “công việc đã kết thúc”.** Đối với ReDoS, phải biết một timeout có thật sự **cắt đứt CPU work** hay chỉ làm caller ngừng chờ kết quả.

### 3.1. Timeout ở matcher

Một số thư viện cho phép:

~~~text
match(pattern, text, timeout = 100 ms)
~~~

Khi engine kiểm tra ngân sách thời gian trong quá trình matching, nó có thể dừng hoặc ném exception. Đây thường là lớp phù hợp hơn so với chỉ đặt HTTP request timeout, nhưng mức bảo đảm về **wall-clock precision**, cancellation và compilation **phụ thuộc engine**.

### 3.2. Deadline ở toàn tác vụ

Một request tìm kiếm trên 10.000 bản ghi có thể gọi regex matcher 10.000 lần. Nếu mỗi lời gọi được phép 100 ms, tổng ngân sách tệ nhất có thể rất lớn.

Do đó cần **deadline cho toàn bộ operation**, bao gồm queue wait, compile, enumerate records, match, thu thập captures và serialize output.

### 3.3. CPU quota không thay wall-clock deadline

Một worker bị giới hạn CPU có thể dùng **ít CPU hơn trên mỗi giây**, nhưng vẫn chạy mãi. Ngược lại, wall-clock timeout mà không giới hạn concurrency có thể cho nhiều workers cùng tiêu CPU trong khoảng thời gian cho phép.

Phòng vệ cần **đồng thời kiểm soát thời gian, CPU/memory và số tác vụ chạy song song**.

## 4. Mô hình thời gian của một regex operation

Một luồng xử lý có thể chia:

~~~text
request parse
  -> authenticate + authorize
  -> validate regex request schema
  -> queue wait
  -> compile pattern
  -> fetch eligible records
  -> match on each record
  -> collect bounded results
  -> serialize + send response
~~~

Tổng chi phí có thể hình dung:

\[
T_{\text{total}}
= T_{\text{parse}}
+ T_{\text{queue}}
+ T_{\text{compile}}
+ \sum_{i=1}^{N} T_{\text{match},i}
+ T_{\text{output}}.
\]

Ở đây `N` là số records được quét. Một timeout chỉ áp vào **một `T_match,i`** sẽ không bảo vệ toàn bộ chuỗi thao tác.

### 4.1. Tổng ngân sách ví dụ

Giả sử API nội bộ chọn:

- Tổng operation deadline: **2 giây**.
- Pattern tối đa: **512 bytes**.
- Input mỗi record: **4 KiB**.
- Tối đa records scanned: **1.000**.
- Tối đa kết quả: **50**.
- Tối đa một số lượng hữu hạn regex jobs chạy đồng thời mỗi tenant.

Đây là **giá trị minh họa**, không phải thông số chuẩn cho mọi ứng dụng. Mức phù hợp cần dựa vào SLO, độ lớn dataset, loại engine và benchmark trên môi trường có kiểm soát. Những giới hạn này **bổ sung nhau**, không thay cho review complexity.

### 4.2. Áp deadline xuyên các bước

Một operation còn 150 ms ngân sách không nên cấp **một timeout 500 ms mới** cho mỗi record tiếp theo. Cần tính **remaining budget** theo một mốc thời gian monotonic, hoặc truyền deadline token/context đến các bước có hỗ trợ.

Không dùng wall-clock timestamp dễ bị thay đổi bởi chỉnh giờ/NTP như cơ chế duy nhất để đo khoảng thời gian đã trôi qua; hãy dùng **monotonic clock** của runtime khi tính duration/deadline cục bộ.

## 5. Nguyên tắc đầu tiên: tránh regex khi không cần

Nếu người dùng chỉ muốn tìm một chuỗi literal, không cần biên dịch input thành regex:

~~~python
def title_contains(title: str, needle: str) -> bool:
    if type(title) is not str or len(title) > 2000:
        raise ValueError("Invalid title")
    if type(needle) is not str or not (1 <= len(needle) <= 80):
        raise ValueError("Invalid search term")

    return needle in title
~~~

Tương tự, dùng `==`, `startswith`, `endswith`, enum hoặc typed filter khi đúng nhu cầu. String operations cũng có chi phí và vẫn cần giới hạn data/scan, nhưng tránh được **regex grammar do user quyết định** và nhiều kiểu catastrophic backtracking.

### 5.1. Regex injection và ReDoS là hai ranh giới riêng

- **Regex injection:** user text bị diễn giải như các toán tử regex dù API chỉ cần literal.
- **ReDoS:** một pattern/input tạo complexity quá lớn.
- **Regex timeout:** một giới hạn tác vụ, **không sửa semantic injection** và không quyết định ai có quyền đọc dữ liệu.

Ví dụ, nếu user nhập `.*` vào API “tìm chính xác tên file”, timeout có thể chạy đúng thời hạn mà kết quả vẫn **khớp mọi tên file**. Cần sửa **input-to-pattern boundary**, không chỉ thêm timeout.

### 5.2. Escape khi phải đặt literal vào regex pattern

Python `re.escape`, Java `Pattern.quote` hoặc JavaScript `RegExp.escape` (trên runtime có hỗ trợ) phục vụ việc **escape text literal vào pattern source**. Nhưng escaping không chứng minh **fixed pattern xung quanh không có ReDoS**, và nó không thay output limits.

Nếu chỉ cần tìm literal, **không dùng regex** thường đơn giản và dễ kiểm toán nhất.

## 6. Vì sao pattern ngắn vẫn cần timeout hoặc complexity policy?

Một số cấu trúc đáng review:

~~~text
(a+)+$
(a|aa)+$
([a-z]+)*$
~~~

Những cấu trúc này là ví dụ **nested repetitions hoặc overlapping alternatives**, có thể gây chi phí cao trong những backtracking engines nhất định và những input classes thích hợp.

Tuy nhiên:

- Không phải mọi regex có `+` hoặc `*` đều nguy hiểm.
- Không phải engine nào cũng chạy bằng backtracking.
- Một số engines có optimization và fallback làm performance khác nhau.
- Không thể kết luận an toàn chỉ từ pattern length.
- Một denylist substring như “cấm `(a+)+`” không bao phủ mọi pattern mơ hồ.

**Phòng vệ bền vững:** dùng engine có đặc tính complexity phù hợp, giới hạn cú pháp/cost, và deadline có cancellation thật sự.

### 6.1. Anchors giúp semantics, không chữa mọi pattern

Thêm `^` và `$` có thể giảm số vị trí cần thử hoặc làm rõ phép full match. Nhưng nếu backtracking xảy ra **bên trong** pattern, anchors không nhất thiết ngăn exponential search.

### 6.2. Một pattern đơn giản hơn

Nếu yêu cầu là “chỉ gồm một hoặc nhiều ký tự a”, pattern:

~~~text
^a+$
~~~

đơn giản hơn nested repeat. Đối với validator thực tế, chọn **full-match API**, input length cap và Unicode semantics đúng business contract.

## 7. Các engine regex có đặc tính rất khác nhau

| Runtime/engine | Backtracking / complexity | Timeout và lưu ý |
| --- | --- | --- |
| Python stdlib `re` | Backtracking với nhiều cấu trúc | Không có tham số timeout phổ biến cho mỗi `search`/`fullmatch` |
| Python third-party `regex` | Nhiều tính năng mở rộng, có backtracking | Có API `timeout` cho các thao tác matching; kiểm tra version/semantics |
| JavaScript `RegExp` | Engine và pattern phụ thuộc runtime | Không có API timeout chuẩn đồng bộ cho `test`/`exec` |
| Java `Pattern` | Backtracking với nhiều pattern | Không có timeout matcher chuẩn; interrupt thread không bảo đảm |
| .NET `System.Text.RegularExpressions` | Backtracking theo mode thông thường | Có match timeout trong API; có `NonBacktracking` với subset syntax |
| PCRE2 | Backtracking cho nhiều constructs | Có match/depth/heap limits; không mặc định là wall-clock deadline |
| RE2 | Thiết kế tránh catastrophic backtracking trên cú pháp hỗ trợ | Vẫn cần memory/compile/input/output quotas |
| Go `regexp` | Engine theo RE2-style, tránh exponential backtracking | Không có timeout per-match built-in; operations vẫn tiêu CPU theo kích thước input |
| Rust `regex` crate | Thiết kế bounded complexity cho syntax hỗ trợ | Vẫn cần kiểm soát pattern size, memory, scan budget |
| Regex trong database/search service | Do sản phẩm/phiên bản quyết định | Có thể cần statement timeout, query budget và engine policy riêng |

Bảng mô tả hướng đánh giá kỹ thuật, không phải một cam kết cho mọi phiên bản. Khi triển khai cần kiểm tra **tài liệu API/version của engine đang chạy** và test đúng pattern features được sản phẩm hỗ trợ.

## 8. Python stdlib re: request timeout không dừng matcher

Ví dụ:

~~~python
import re

def match_user_pattern(pattern: str, text: str) -> bool:
    return re.search(pattern, text) is not None
~~~

Trong Python `re` chuẩn, lời gọi `re.search` thông thường không nhận một tùy chọn như `timeout=0.1` để ngắt phép matching. Nếu pattern kích hoạt backtracking kéo dài, caller có thể bị block.

### 8.1. Không giả định timeout từ web framework

Một web server có thể đặt request timeout ở 5 giây. Nhưng ứng dụng không tự chứng minh rằng **`re.search` đang chạy đã bị hủy** khi client disconnect hoặc gateway đóng kết nối. Tùy process/thread model, công việc có thể tiếp tục chiếm CPU.

Tương tự, không nên coi `asyncio.wait_for` quanh một công việc CPU-bound đồng bộ là cơ chế preemption. Nếu regex chạy trực tiếp trên event loop, timeout callback có thể **không được thực thi cho đến khi regex trả về**.

### 8.2. Thư viện `regex` bên ngoài có timeout

Python có thư viện bên thứ ba tên `regex` với API timeout dành cho các thao tác matching (tham số `timeout` tính bằng **giây**, theo API của thư viện).

~~~python
# Cần cài/kiểm tra version third-party package "regex".
import regex

def search_with_library_timeout(pattern: str, text: str) -> bool:
    if type(pattern) is not str or len(pattern) > 512:
        raise ValueError("Invalid pattern")
    if type(text) is not str or len(text) > 4096:
        raise ValueError("Invalid text")

    try:
        compiled = regex.compile(pattern)
        return compiled.search(text, timeout=0.05) is not None
    except regex.error as exc:
        raise ValueError("Unsupported regex syntax") from exc
    except TimeoutError as exc:
        raise RuntimeError("Regex evaluation deadline exceeded") from exc
~~~

**Giới hạn quan trọng:**

- Thời gian `0.05` (50 ms) chỉ là **minh họa**; có thể quá thấp khi runtime bận.
- API timeout ở `search` **không tự giới hạn toàn bộ compilation** ở `regex.compile`.
- Contract, ngoại lệ và mức độ kiểm tra deadline phụ thuộc **phiên bản thư viện**; cần test bản được pin.
- Deadline của mỗi search không thay **deadline cho toàn operation** nếu gọi nhiều lần.
- Một callback/replacement hoặc xử lý ngoài matcher vẫn cần budget riêng.
- Không dùng `regex` như cách bỏ qua limits, permission hoặc resource isolation cho dữ liệu không tin cậy.

### 8.3. Ưu tiên engine phù hợp nếu chấp nhận subset syntax

Nếu sản phẩm chỉ cần một subset regex và chi phí hoạt động dễ kiểm soát, cân nhắc engine tránh catastrophic backtracking với bindings phù hợp thay vì dựa hoàn toàn vào timeout của một backtracking engine.

## 9. Python: process isolation khi matcher không có cancellation đáng tin

Khi buộc phải chạy regex có thể tốn CPU, một **process boundary** cho phép supervisor **terminate hoặc kill tiến trình con**. Thiết kế này mạnh hơn việc chỉ ngừng chờ trên một thread đang chạy matcher.

Ví dụ minh họa với thư viện chuẩn Python, dùng `multiprocessing` và `Pipe`. Mỗi lần gọi trong ví dụ tạo một tiến trình mới để diễn giải cơ chế; production thường dùng **pool cô lập được giám sát** thay vì khởi tạo process cho mọi request.

~~~python
import multiprocessing as mp
import re
import time


def _regex_worker(pattern: str, text: str, sender) -> None:
    try:
        result = re.search(pattern, text) is not None
        sender.send(("ok", result))
    except re.error:
        sender.send(("invalid_pattern", False))
    finally:
        sender.close()


def isolated_regex_match(
    pattern: str,
    text: str,
    timeout_seconds: float = 1.0,
) -> bool:
    if type(pattern) is not str or not (1 <= len(pattern) <= 256):
        raise ValueError("Invalid pattern")
    if type(text) is not str or len(text) > 4096:
        raise ValueError("Invalid text")
    if not 0 < timeout_seconds <= 5.0:
        raise ValueError("Invalid timeout")

    ctx = mp.get_context("spawn")
    receiver, sender = ctx.Pipe(duplex=False)
    proc = ctx.Process(
        target=_regex_worker,
        args=(pattern, text, sender),
        daemon=True,
    )

    deadline = time.monotonic() + timeout_seconds

    try:
        proc.start()
        sender.close()  # Parent chỉ dùng receiving end.

        remaining = max(0.0, deadline - time.monotonic())
        if not receiver.poll(remaining):
            raise TimeoutError("Regex worker exceeded deadline")

        kind, matched = receiver.recv()
        if kind != "ok":
            raise ValueError("Invalid regex pattern")
        return bool(matched)
    finally:
        receiver.close()
        if proc.pid is not None:
            proc.join(timeout=0.1)
            if proc.is_alive():
                proc.terminate()
                proc.join(timeout=0.2)
            if proc.is_alive():
                proc.kill()
                proc.join()


if __name__ == "__main__":
    # Chỉ thử pattern ngắn, input nhỏ ở môi trường lab.
    print(isolated_regex_match(r"^[a-z]+$", "abc"))
~~~

### 9.1. Điều gì khiến cách này đáng tin hơn timeout ở caller?

- Regex chạy **ở process riêng**, không chiếm event loop/thread chính khi matcher backtracking.
- Parent có deadline độc lập và có thể **terminate/kill** process còn chạy.
- Pattern/text được giới hạn trước khi gửi sang worker.
- Process được tạo qua `spawn` để ví dụ có thể áp dụng trên các nền tảng hỗ trợ thích hợp; đoạn mã chạy dưới guard `__main__`.

### 9.2. Giới hạn của mẫu code

Đây là **mẫu kỹ thuật**, không phải implementation production hoàn chỉnh:

1. `proc.start()`/serialization/process startup có chi phí; deadline trong ví dụ tính trước startup nhưng thao tác khởi tạo không tự có cơ chế preemption riêng.
2. Nếu worker chết đột ngột, pipe có thể trả lỗi hoặc EOF; production cần chuyển thành lỗi worker rõ ràng.
3. Chưa đặt **CPU/memory quotas** tại OS/container level; một process có thể tốn tài nguyên trong khoảng deadline.
4. Chưa có giới hạn pool size, rate limit, queue wait hoặc request cancellation propagation.
5. Khi process tạo child processes khác, có thể cần dừng cả **process tree**, không chỉ một PID.
6. Nếu chạy trong web server có worker processes, cần thiết kế pool/process supervisor rõ ràng để tránh spawn storms.
7. Với Python `spawn`, worker function phải ở module top-level importable, và môi trường Windows cần guard thích hợp.
8. Chưa có logging/metrics/authorization, không được coi là dịch vụ regex hoàn chỉnh.

**Bảo đảm thực tế đến từ supervisor có quyền kết thúc công việc và kiểm soát tài nguyên**, không phải từ câu lệnh `poll(timeout)` đơn lẻ.

## 10. JavaScript: Promise.race không preempt RegExp.test

Một cách bọc timeout dễ gây hiểu nhầm:

~~~javascript
// ANTI-PATTERN: timeout Promise không làm dừng regex đồng bộ.
async function unsafeTimedRegex(pattern, input) {
  const operation = Promise.resolve().then(() =>
    new RegExp(pattern).test(input)
  );

  const timeout = new Promise((_, reject) => {
    setTimeout(() => reject(new Error("Timeout")), 100);
  });

  return Promise.race([operation, timeout]);
}
~~~

Với `RegExp.test` đồng bộ chạy lâu trên **main event loop**, timeout callback không thể chạy trong khi JavaScript thread đang bận. `Promise.race` chỉ chọn một kết quả từ các promises; nó **không phải một cơ chế hủy computation đang chạy**.

### 10.1. Vì sao đây là lỗi kiến trúc?

- Request có thể không được trả về đúng deadline.
- Event loop không xử lý các requests khác.
- Timer callback bị hoãn đến khi regex trả về.
- Dù caller bỏ kết quả, regex evaluation có thể đã chiếm CPU lâu.

**Không nên quảng bá một HTTP/Promise timeout như “regex đã được hủy” nếu engine không hỗ trợ preemption.**

### 10.2. AbortController không tự hủy regex

`AbortController` và `AbortSignal` chỉ có tác dụng với những API hoặc công việc **hợp tác theo signal**. `new RegExp(...).test(...)` không nhận signal để tự cắt ngang. Việc tạo `AbortController` quanh một lời gọi đồng bộ không thay đổi điều đó.

## 11. Node.js: đưa regex sang Worker rồi terminate

Một pattern không tin cậy có thể được chạy ngoài main event loop bằng **Worker Threads**. Parent đặt watchdog và dùng `worker.terminate()` khi vượt deadline. Điều này cô lập event loop chính với matching work, nhưng Worker Threads **vẫn chia sẻ process**; nếu cần hạn chế ở mức OS/process, process isolation thường mạnh hơn.

File minh họa `regex-worker.mjs`:

~~~javascript
import { parentPort, workerData } from "node:worker_threads";

try {
  const re = new RegExp(workerData.pattern, "u");
  const matched = re.test(workerData.text);

  parentPort.postMessage({ ok: true, matched });
} catch {
  parentPort.postMessage({ ok: false, code: "INVALID_REGEX" });
}
~~~

File điều phối `regex-service.mjs`:

~~~javascript
import { Worker } from "node:worker_threads";

function validateInput(pattern, text) {
  if (typeof pattern !== "string" || pattern.length < 1 ||
      pattern.length > 256 ||
      typeof text !== "string" || text.length > 4096) {
    throw new Error("Invalid regex request");
  }
}

export function regexWithWorkerDeadline(
  pattern,
  text,
  timeoutMs = 500
) {
  validateInput(pattern, text);

  if (!Number.isInteger(timeoutMs) ||
      timeoutMs < 10 || timeoutMs > 5000) {
    throw new Error("Invalid deadline");
  }

  return new Promise((resolve, reject) => {
    const worker = new Worker(
      new URL("./regex-worker.mjs", import.meta.url),
      { workerData: { pattern, text } }
    );

    let finished = false;

    function settle(error, matched) {
      if (finished) return;
      finished = true;
      clearTimeout(timer);

      if (error) reject(error);
      else resolve(matched);
    }

    const timer = setTimeout(() => {
      if (finished) return;
      // Khóa trạng thái terminal ngay lúc deadline hết.
      // Late worker messages không được ghi đè timeout.
      finished = true;
      clearTimeout(timer);
      // Quan trọng: dừng computation, không chỉ reject Promise.
      // terminate() trả Promise; xử lý failure trong ứng dụng thật.
      worker.terminate().then(
        () => reject(new Error("REGEX_TIMEOUT")),
        () => reject(new Error("REGEX_WORKER_TERMINATION_FAILED"))
      );
    }, timeoutMs);

    worker.once("message", (result) => {
      if (finished) return;
      if (result?.ok === true) {
        settle(null, result.matched === true);
      } else {
        settle(new Error("INVALID_REGEX"));
      }
    });

    worker.once("error", () => {
      settle(new Error("REGEX_WORKER_FAILED"));
    });

    worker.once("exit", (code) => {
      if (!finished && code !== 0) {
        settle(new Error("REGEX_WORKER_EXITED"));
      }
    });
  });
}
~~~

### 11.1. Những điều cần bổ sung trước khi triển khai thực tế

Mẫu minh họa **không phải worker-pool production-ready**. Cần xem các race conditions giữa timeout, message, exit, termination và client cancellation, nhất là trường hợp worker gửi kết quả ngay khi deadline hết. Production nên dùng **một state machine/supervisor đã test** và coi timeout là một terminal state không thể bị một message trễ ghi đè.

Các điểm còn thiếu:

- Worker pool có giới hạn số worker, không tạo vô hạn per request.
- Queue wait deadline và max queue length.
- Đường cleanup cả trên success/error; không để worker/message listeners tồn tại không kiểm soát.
- Khi timeout, **đảm bảo kết quả success đến muộn không được dùng**.
- Giới hạn CPU/memory; tùy trường hợp dùng **child process** hoặc container.
- Không nhận raw code/path từ request để làm worker script URL.
- Theo dõi worker restart, lỗi termination, saturation và shutdown.
- Thử trên đúng Node.js version và platform.

### 11.2. Vì sao một thread chưa phải ranh giới bảo mật mạnh nhất?

Worker threads có event loop riêng nhưng thuộc cùng process. Một số loại tài nguyên hoặc native modules có thể tác động ở mức process. `resourceLimits` của worker giúp giới hạn một số phần V8 heap/stack, **không phải hard limit cho mọi loại native/external memory**. Với nhiều nguồn không tin cậy hoặc yêu cầu fault isolation mạnh, nên chạy matcher trong **process/container cô lập có OS quotas**.

### 11.3. Không dùng workerData như đường chạy mã tùy ý

Worker file phải là asset literal do deployment quản lý. Dữ liệu `pattern` và `text` được truyền như **data**, không được chuyển thành `eval`/dynamic module source trong worker.

## 12. Java: Future timeout không nhất thiết ngắt Pattern

Java code như:

~~~java
// CHỈ MINH HỌA VẤN ĐỀ, chưa phải cancellation an toàn.
Future<Boolean> future = executor.submit(
    () -> Pattern.compile(pattern).matcher(text).find()
);

try {
    return future.get(100, TimeUnit.MILLISECONDS);
} catch (TimeoutException ex) {
    future.cancel(true);
    throw ex;
}
~~~

`future.get(timeout)` giới hạn thời gian **caller chờ**. `cancel(true)` cố gửi interruption, nhưng một regex evaluation đang chạy trong `java.util.regex.Pattern` không nhất thiết quan sát interruption đủ nhanh để dừng. Thread có thể tiếp tục chiếm CPU ngay cả khi caller đã nhận `TimeoutException`.

### 12.1. Vì sao đây là vấn đề?

Nếu mỗi request mới tạo một `Future` với regex tốn CPU rồi timeout, thread pool có thể tích tụ những tác vụ không thực sự kết thúc. Đến một thời điểm, **mọi thread bị chiếm** và service không còn xử lý được request mới.

### 12.2. Hướng phòng vệ

- Nếu hợp với tính năng, cân nhắc **RE2/J** hoặc engine khác có đặc tính tránh catastrophic backtracking.
- Dùng allowlist pattern features và giới hạn text size.
- Nếu phải chạy backtracking patterns từ nguồn ngoài, dùng **separate process/job** có thể kill, với watchdog và OS quotas.
- Đặt **fixed-size pools, bounded queues và rate limits**.
- Không dùng `Thread.stop` hoặc cơ chế dừng thread không an toàn để “chữa” ReDoS.
- Test shutdown khi caller timeout hoặc request bị hủy.

### 12.3. Regex compiled/cached không chữa complexity

Compile trước hoặc cache `Pattern` có thể giảm chi phí compile lặp lại, nhưng không sửa một pattern có complexity rất xấu. Với pattern user-controlled, cache không giới hạn còn có thể gây **memory pressure** và data retention; cần cache size, TTL và access policy.

## 13. .NET: Regex match timeout là API rõ ràng

Trong .NET, `System.Text.RegularExpressions.Regex` hỗ trợ truyền timeout cho phép matching. Ví dụ C#:

~~~csharp
using System;
using System.Text.RegularExpressions;

public static class SafeMatcher
{
    public static bool IsMatch(string pattern, string input)
    {
        if (pattern is null || pattern.Length is < 1 or > 256)
            throw new ArgumentException("Invalid regex pattern");

        if (input is null || input.Length > 4096)
            throw new ArgumentException("Invalid text");

        var timeout = TimeSpan.FromMilliseconds(100);
        var regex = new Regex(
            pattern,
            RegexOptions.CultureInvariant,
            timeout
        );

        try
        {
            return regex.IsMatch(input);
        }
        catch (RegexMatchTimeoutException)
        {
            throw new InvalidOperationException(
                "Regex evaluation timed out"
            );
        }
    }
}
~~~

**Điểm chính:** sử dụng API timeout **của matcher**, không chỉ đặt HTTP request timeout. Những kiểm tra deadline nội bộ giúp ngăn quá nhiều thời gian backtracking, nhưng **thời điểm phát hiện không phải hard real-time guarantee**; cần tính đến runtime scheduling, thời gian compilation, input size và toàn operation.

### 13.1. Không bỏ qua lỗi syntax

Pattern do user nhập có thể sai cú pháp và gây `ArgumentException` tại lúc compile/khởi tạo Regex. Xử lý thành mã lỗi validation, không gửi stack trace ra client.

### 13.2. RegexOptions.Compiled không làm regex an toàn trước ReDoS

`RegexOptions.Compiled` thay đổi cách engine thực thi/biên dịch, có thể cải thiện hiệu năng ở một số trường hợp nhưng **không tự xóa complexity** của một pattern backtracking mơ hồ.

### 13.3. RegexOptions.NonBacktracking

Trên .NET hiện đại, `RegexOptions.NonBacktracking` cung cấp một hướng thực thi đảm bảo độ phức tạp thuận lợi hơn cho tập tính năng được hỗ trợ. Tuy nhiên:

- Không hỗ trợ mọi constructs của backtracking regex (ví dụ một số backreferences/lookarounds).
- Semantics của một số groups/matches có thể khác.
- Vẫn cần caps cho input, pattern, số results và workload.
- Phải kiểm tra version và contract của application.

Với user-authored patterns, nếu chức năng có thể chấp nhận subset syntax, **chọn NonBacktracking hoặc engine tương tự** thường tốt hơn việc dựa hoàn toàn vào timeout để “cứu” mọi pattern.

## 14. PCRE2: match limits không tự bằng wall-clock timeout

PCRE2 cung cấp một số cơ chế giới hạn công việc, ví dụ **match limit**, **depth limit** và **heap limit** (tùy API, version và execution mode). Chúng có thể hạn chế quá trình backtracking hoặc tài nguyên, nhưng không nên gọi chúng là **timeout wall-clock tuyệt đối** nếu API không cam kết điều đó.

### 14.1. Khác nhau giữa các giới hạn

- **Match limit:** giới hạn những thao tác/đơn vị công việc mà engine đếm theo mô hình của nó.
- **Depth limit:** giới hạn một số độ sâu xử lý nội bộ.
- **Heap limit:** giới hạn vùng nhớ theo cách engine/API hỗ trợ.
- **Deadline:** giới hạn thời gian trôi qua do supervisor/matcher theo dõi.

Cách diễn giải chính xác phụ thuộc PCRE2 version và việc dùng interpreter/JIT. Không cố suy ra “match limit 10.000 = 10 ms” vì **không có tương quan thời gian cố định như vậy**.

### 14.2. Lớp bảo vệ phù hợp

- Dùng các limits được engine cung cấp theo threat model.
- Giới hạn pattern/text/output trước khi compile.
- Kiểm tra handler/JIT options và error code khi vượt limit.
- Nếu user có quyền viết regex tùy ý, cân nhắc **isolated process** có deadline và OS quotas.
- Test trên đúng PCRE2 build được deploy.

## 15. Go regexp và Rust regex: giảm nhu cầu ngắt backtracking

Go `regexp` và Rust `regex` crate là những ví dụ về engines được thiết kế để tránh **catastrophic exponential backtracking** cho regex syntax mà chúng hỗ trợ.

Một ví dụ Go:

~~~go
package example

import (
    "errors"
    "regexp"
)

func MatchApprovedPattern(pattern, text string) (bool, error) {
    if len(pattern) == 0 || len(pattern) > 256 {
        return false, errors.New("invalid pattern")
    }
    if len(text) > 4096 {
        return false, errors.New("text too long")
    }

    re, err := regexp.Compile(pattern)
    if err != nil {
        return false, errors.New("invalid regex syntax")
    }
    return re.MatchString(text), nil
}
~~~

`regexp` của Go dùng tập cú pháp RE2-style, không hỗ trợ mọi tính năng của PCRE/JavaScript/Java. Mô hình này giảm rủi ro exponential backtracking, nhưng không loại:

- Chi phí compile pattern lớn.
- Chi phí scan khối lượng dữ liệu lớn.
- Nhiều regex patterns chạy cùng lúc.
- Chi phí memory/capture/output.
- Rủi ro quyền khi user lọc trên data ngoài ACL.

### 15.1. Go context timeout có dừng MatchString không?

Chỉ tạo một `context.WithTimeout` quanh lời gọi `re.MatchString` đồng bộ **không tự cung cấp preemption** nếu matcher không nhận hoặc kiểm tra context. Các tác vụ nhiều bước có thể kiểm tra deadline giữa records, nhưng việc dừng **giữa một lần match đang chạy** phải dựa trên khả năng engine/runtime hoặc cô lập tác vụ.

### 15.2. Linear-time không có nghĩa zero-cost

Ngay cả khi chi phí matching tăng tuyến tính theo input đối với một pattern/engine, nếu input size và số records không giới hạn, người dùng vẫn có thể làm quá tải hệ thống. Vì vậy, **time/resource quotas vẫn có ý nghĩa**, kể cả khi đã chọn regex engine an toàn hơn.

## 16. Timeout cho regex trong database hoặc search service

Nhiều ứng dụng gửi pattern vào SQL/NoSQL/search API; lúc này **database/search engine** mới là nơi thực hiện matching.

Ví dụ ý tưởng:

~~~text
HTTP request
  -> SQL query có bound regex parameter
  -> Database regex matcher quét rất nhiều rows
  -> Database CPU hoặc query workers bão hòa
~~~

**SQL parameter binding có thể bảo vệ SQL syntax nhưng không tự bảo vệ regex engine/cost**. Một pattern được bind vẫn có thể được database hiểu là regex source theo operator đã chọn.

### 16.1. Statement/query timeout

Với PostgreSQL, `statement_timeout` có thể giới hạn thời gian một statement chạy trên server. Nhưng để thiết kế an toàn cần:

- Xác định timeout có tính cả compile/planning/execution như thế nào trong version đang dùng.
- Đảm bảo cancellation/rollback và connection pool cleanup.
- Không để một query regex quét dữ liệu cross-tenant.
- Hạn chế số rows, text length, output và concurrency.
- Không cho client sửa `statement_timeout` hoặc query plan tự do.
- Dùng engine/query features thực tế được DB hỗ trợ.

Đối với những database khác, tên và semantics của query timeout có thể khác. **Không copy cấu hình PostgreSQL rồi khẳng định mọi NoSQL/regex operator có cùng bảo đảm**.

### 16.2. Timeout tại API không chắc dừng query DB

Nếu gateway trả 504 nhưng database vẫn chạy statement, CPU database có thể tiếp tục bị sử dụng. Application layer nên **propagate query cancellation** bằng API driver phù hợp và xác minh server thực sự dừng statement.

### 16.3. Apply authorization trước regex

Một regex chỉ được match trên tập records actor **được phép truy cập**. Không load toàn bảng rồi lọc bằng regex và cuối cùng mới kiểm tenant, vì điều đó vừa tốn tài nguyên vừa có nguy cơ lộ dữ liệu.

## 17. Deadline propagation: một operation, một ngân sách

Một API được thiết kế tốt có thể có **deadline tổng** và các **ngân sách con**:

~~~mermaid
flowchart TD
    A["Request accepted"] --> B["Authenticate + ACL"]
    B --> C["Validate pattern, flags và limits"]
    C --> D["Enqueue bounded job"]
    D --> E["Compute remaining deadline"]
    E --> F["Compile trong worker"]
    F --> G["Match trên tập records đã authorize"]
    G --> H{"Còn deadline và quota?"}
    H -->|Có| I["Collect bounded results"]
    H -->|Không| J["Cancel/terminate execution"]
    I --> K["Return bounded response"]
    J --> L["Cleanup + timeout metric"]
    M["HTTP timeout ngoài"] -. "Không đủ để kill worker" .-> J
~~~

**Deadline nên tính theo thời gian monotonic** để đo elapsed time trong process. Khi truyền deadline giữa services, thường cần chuyển thành một **remaining-time budget** hoặc dùng chuẩn deadline có đánh giá clock skew; không dùng một timestamp của máy A làm mốc đáng tin tuyệt đối trên máy B mà không có cơ chế đồng bộ/giới hạn.

### 17.1. Khi client hủy request

Client disconnect là một tín hiệu hữu ích để dừng công việc không còn cần thiết. Nhưng **không mặc định backend worker hoặc database query sẽ tự dừng**. Hệ thống phải có đường truyền cancellation từ request handler đến job runner, driver hoặc process supervisor.

### 17.2. Không cấp ngân sách mới ở mỗi vòng lặp

Anti-pattern:

~~~python
for record in records:
    # Nếu mỗi item được cấp mới một timeout 100ms
    # thì 10.000 items có thể kéo rất dài.
    match_one(record, timeout=0.1)
~~~

Đúng hơn là xác định **deadline tổng**, kiểm remaining budget trước mỗi item và nếu matcher có API timeout thì truyền phần **nhỏ hơn giữa per-match cap và remaining budget**.

## 18. Worker pool: timeout phải đi cùng concurrency cap

Một worker process bị terminate đúng deadline vẫn có thể không đủ bảo vệ nếu attacker tạo **hàng nghìn jobs đồng thời**.

Một mô hình tối thiểu:

~~~text
API -> Admission control -> Bounded queue -> N regex workers
               |                  |                |
          rate/tenant quota     queue timeout    execution timeout
               |                                   |
               +-----------------------------------+
                               |
                         metrics/audit
~~~

Cần xác định:

- Số workers tối đa theo service/tenant.
- Queue length và queue wait deadline.
- Max jobs per user/tenant mỗi khoảng thời gian.
- Pattern compile budget, memory/CPU quotas.
- Max records và output per job.
- Chính sách fairness: tenant A không chiếm hết worker pool.
- Shutdown cleanup: killed workers được thay đúng lúc, không có zombie.
- Circuit breaker hoặc backpressure khi timeout rate tăng.

### 18.1. Timeout storm

Một service có deadline 500 ms nhưng nhận 1.000 requests cùng lúc có thể cho rất nhiều workers tiêu CPU trong 500 ms. Kết quả vẫn là bão hòa. **Admission control** giúp ngăn công việc vượt quá sức chứa trước khi bắt đầu.

### 18.2. Không tạo worker từ pattern text tùy ý

Worker executable/module path phải là **code đã được deployment phê duyệt**, không nhận từ URL hoặc field do client chọn. Chỉ pattern/text đi qua **data interface** theo schema đã validate.

## 19. Cancellation và cleanup là một phần của tính đúng đắn

Một operation có thể kết thúc với trạng thái:

| Trạng thái | Nguyên nhân | Xử lý |
| --- | --- | --- |
| `ok` | Match hoàn tất trong budget | Trả kết quả bị giới hạn |
| `invalid_pattern` | Pattern sai cú pháp/ngoài flavor | Lỗi validation có kiểm soát |
| `unsupported_feature` | Engine không hỗ trợ construct | Thông báo rõ contract |
| `deadline_exceeded` | Hết ngân sách thực thi | Cancel/terminate, không dùng result muộn |
| `quota_exceeded` | Vượt rate/scan/output budget | Reject/defer theo policy |
| `cancelled` | Caller/user hủy tác vụ | Dừng công việc và cleanup |
| `worker_failed` | Crash hoặc lỗi nội bộ | Ghi metric, không lộ stack trace |
| `permission_denied` | Không có quyền data/regex operation | Reject trước compile/scan |

### 19.1. Kết quả sau timeout phải bị bỏ

Giả sử watchdog đã đánh dấu `deadline_exceeded`, nhưng worker gửi message `matched=true` ngay sau đó. Controller không được trả success như thể operation vẫn hợp lệ. **State machine phải bảo đảm một kết quả terminal duy nhất**, kể cả trong race.

### 19.2. Đảm bảo không giữ tài nguyên

Sau timeout/cancellation, cần xác minh:

- Worker/thread/process có thực sự hết CPU work?
- Database statement còn chạy không?
- Queue slot được giải phóng?
- File descriptors, pipes, sockets và temporary files được cleanup?
- Có zombie/child processes còn tồn tại?
- Request IDs, metrics và audit state có nhất quán?
- Có retry tự động gây tái kích hoạt một pattern tốn CPU không?

**Một API trả `TimeoutError` đúng thời điểm vẫn không đủ nếu resource cleanup chưa hoàn tất.**

## 20. Chọn ngưỡng timeout như thế nào?

Không có “100 ms” hay “1 giây” mặc định đúng cho mọi regex workload. Lựa chọn phụ thuộc:

- CPU và memory budget của worker.
- Quy mô văn bản/records cần quét.
- Regex engine và syntax subset.
- Mức độ người dùng được phép author patterns.
- SLO latency của endpoint và toàn hệ thống.
- Mức chấp nhận false timeout đối với queries hợp lệ.
- Tần suất gọi và concurrency.
- Công việc có đồng bộ với request hay background jobs.
- Khả năng terminate/khôi phục workers.

### 20.1. Phương pháp thực tế

1. Định nghĩa **use case**: validation một field 200 ký tự hay search 1.000 log events?
2. Chọn **engine và pattern contract**.
3. Áp **limits cho dữ liệu, pattern và số operations**.
4. Benchmark với **pattern hợp lệ đại diện**, input phổ biến và trường hợp gần biên nhưng an toàn.
5. Đặt deadline theo latency/cost budget, có headroom cho scheduling.
6. Đo timeout rate, resource consumption và false positives.
7. Kiểm thử termination/cancellation độc lập với độ nhanh của regex.
8. Điều chỉnh budget qua cấu hình tin cậy; không cho client đặt tùy ý một timeout vô hạn.

### 20.2. Đừng làm timeout thành một tùy chọn client không giới hạn

~~~json
{"regex": "...", "timeout_ms": 999999999}
~~~

Nếu cần các mức thời gian, dùng enum như `interactive`/`batch` gắn với quyền và quotas cụ thể. Backend có thể chọn deadline **nhỏ hơn** trong policy; client không được tự nâng quyền tài nguyên.

## 21. Phân quyền regex trước khi cấp ngân sách CPU

Một người dùng có thể được phép tìm literal, nhưng không được phép chạy regex patterns do họ soạn.

~~~json
{
  "mode": "advanced_regex",
  "field": "message",
  "pattern": "ERROR[0-9]{2}",
  "limit": 50
}
~~~

Với API này:

1. Authenticate actor.
2. Check role/permission để dùng `advanced_regex`.
3. Scope dataset theo tenant/ACL **trước khi match**.
4. Allowlist field được phép search.
5. Validate pattern syntax/length/flags theo engine.
6. Áp operation/tenant quotas và deadline.
7. Chạy trong worker/engine phù hợp.
8. Giới hạn result size; output encode theo sink.

### 21.1. Timeout không phải authorization

Một regex chạy trong 1 ms vẫn có thể trả về tên file hoặc log event mà người dùng không có quyền xem. Ngăn ReDoS không sửa lỗi **broken object-level authorization**.

### 21.2. Scheduled regex rules nguy hiểm hơn một request đơn

Một saved rule trong DB có thể được job scheduler chạy hàng giờ, nhiều lần sau khi người tạo không còn quyền. Cần:

- Owner/tenant và quyền sử dụng còn hiệu lực.
- Versioning/review và khả năng disable.
- Scheduler frequency và concurrency quotas.
- Revalidation khi code/engine/permission thay đổi.
- Operation deadline và worker termination.
- Alerting cho timeout hoặc lỗi lặp lại.
- Phân biệt user-owned rule và hệ thống security policy do admin kiểm soát.

## 22. Quản lý pattern được lưu và cache

Compile regex có thể tốn chi phí; đôi khi ứng dụng cache patterns đã compile. Cần xem:

- Cache key bao gồm pattern, flags, engine flavor/version khi cần.
- Max cache size và eviction policy.
- Tenant separation: không lộ metadata hoặc kết quả giữa users.
- Pattern không được thêm vào cache nếu chưa qua schema/syntax policy.
- Thời gian compile có giới hạn/được giám sát.
- Không giữ toàn bộ pattern và matched text chứa secrets trong log/metrics.
- Recompile/revalidate sau upgrade engine nếu semantics thay đổi.

### 22.1. Compiled regex không tránh catastrophic backtracking

Cache có thể giảm `T_compile`, nhưng không giảm bản chất exponential search của một pattern mơ hồ trong `T_match`. Không dùng cache như lời giải ReDoS.

### 22.2. Cache key do user điều khiển có thể gây cardinality cao

Nếu attacker gửi hàng trăm nghìn patterns khác nhau, cache không giới hạn có thể tăng memory nhanh. Áp rate limits, bounded cache và không cache untrusted patterns không cần thiết.

## 23. Observability: đo điều gì để phát hiện ReDoS?

Các chỉ số nên có, với cardinality được kiểm soát:

| Metric | Ý nghĩa |
| --- | --- |
| `regex_jobs_started` | Tốc độ đưa jobs vào hệ thống |
| `regex_jobs_rejected` | Validation/permission/quota failures |
| `regex_jobs_timed_out` | Tỷ lệ vượt deadline |
| `regex_worker_terminations` | Số workers bị terminate |
| `regex_queue_depth` | Hàng đợi và backpressure |
| `regex_job_duration_ms` | Phân phối latency theo operation |
| `regex_compile_duration_ms` | Chi phí compile |
| `regex_records_scanned` | Phạm vi matching |
| `regex_matches_returned` | Kích thước kết quả |
| `regex_cpu_seconds` | CPU usage thực tế theo worker/job nếu có |
| `regex_worker_restart_failures` | Health của supervisor |

### 23.1. Không log pattern và text raw vô tội vạ

Regex source, log message hoặc input text có thể chứa PII, secrets hoặc control characters. Prefer log:

~~~json
{
  "event": "regex_job_timeout",
  "operation": "log_search",
  "engine": "restricted_regex",
  "pattern_bytes": 84,
  "input_records_scanned": 312,
  "deadline_ms": 500,
  "outcome": "deadline_exceeded"
}
~~~

Đây là event minh họa, không phải một quan sát thật. Không đưa raw user pattern vào structured log trừ khi có nhu cầu, quyền và redaction thích hợp; nếu phải ghi, vẫn cần **log field encoding** để tránh log injection.

### 23.2. Correlation và nhãn tenant

Mã request ID nên đến từ nguồn được xác minh và có schema; không cho client thay `event`, `outcome`, `service` bằng values tự do. Tránh metric labels có pattern text/người dùng tùy ý vì gây high cardinality.

## 24. Kiểm thử timeout mà không tự làm treo CI

Một test timeout tốt chứng minh **control flow và cleanup**, không cần tạo input ReDoS khiến engine tiêu CPU hàng phút.

### 24.1. Phân loại test

1. **Unit tests về schema:** pattern/input size, allowed flags, operator, roles.
2. **Engine compatibility tests:** supported/unsupported syntax, capture/Unicode semantics.
3. **Deadline logic tests:** dùng fake clock/fake matcher hoặc worker giả.
4. **Cancellation tests:** worker được terminate, result muộn không được dùng.
5. **Queue/admission tests:** vượt concurrency/quota thì reject.
6. **Integration tests:** một worker thật xử lý pattern lành tính, cleanup đúng.
7. **Isolated performance tests:** pattern classes đại diện, OS caps và watchdog bên ngoài.

### 24.2. Tránh benchmark trực tiếp pattern có exponential behavior

Không viết test CI kiểu:

~~~text
# KHÔNG NÊN chạy ở CI chung:
# match pattern catastrophic trên input tăng không giới hạn
# rồi mong HTTP timeout sẽ cứu cả process.
~~~

Một test như vậy có thể treo runner, làm chậm cả build hoặc khiến shutdown khó khăn. Chỉ kiểm tra pattern nguy hiểm bằng **policy rejection** hoặc **môi trường cô lập** có supervisor dừng process chắc chắn.

### 24.3. Cần assert gì?

- Deadline hết thì API báo `deadline_exceeded`.
- Worker CPU work đã dừng, không chỉ Promise bị reject.
- Timer/listener/pipe/process được cleanup.
- Số active jobs và queue slots trở về bình thường.
- Không dùng match result đến sau deadline.
- Invalid syntax được phân loại riêng với timeout.
- Tenant không có quyền bị reject **trước** khi chiếm matcher pool.
- Một phép scan nhiều records không tự cấp deadline mới vô hạn.

## 25. Test deadline logic bằng fake executor

Một lớp dễ test là **operation supervisor** có interface giống:

~~~text
start(pattern, text) -> jobHandle
jobHandle.result() -> result future / signal
jobHandle.terminate() -> termination acknowledgment
clock.now() -> monotonic time
~~~

Thay worker thật bằng một fake job:

~~~python
class FakeJob:
    def __init__(self):
        self.terminated = False

    def result_with_timeout(self, seconds):
        # Giả lập công việc không trả trong thời hạn,
        # không chạy regex CPU-intensive.
        raise TimeoutError("fake deadline")

    def terminate(self):
        self.terminated = True


def evaluate_with_supervisor(job, timeout_seconds):
    try:
        return job.result_with_timeout(timeout_seconds)
    except TimeoutError:
        job.terminate()
        raise


def test_timeout_terminates_worker():
    job = FakeJob()

    try:
        evaluate_with_supervisor(job, 0.05)
        assert False, "expected timeout"
    except TimeoutError:
        pass

    assert job.terminated is True
~~~

Ví dụ cố ý đơn giản để kiểm tra **“timeout → terminate”**. Trong hệ thống thật, `terminate()` có thể bất đồng bộ và cần chờ xác nhận hoặc kill fallback, bao gồm tests cho error/race. Không coi một flag Boolean trong fake là bằng chứng OS process đã chết; integration test phải kiểm tra điều đó.

### 25.1. Test mà không phụ thuộc wall-clock chính xác

Khi test control flow, dùng fake clock/job để tránh flakiness từ scheduling. Đối với integration deadline thật, chọn margin phù hợp và assert **cancellation/resource cleanup**, không khẳng định chính xác từng millisecond trên máy CI tải biến động.

### 25.2. Test return code khác nhau

- Invalid pattern → lỗi syntax/validation.
- Unsupported pattern feature → lỗi unsupported.
- Timeout → deadline exceeded.
- Quota → too many requests/jobs.
- Worker crash → internal/worker error.

HTTP status cần theo contract API; ví dụ **không tự dùng 408 Request Timeout** cho mọi regex timeout, vì 408 trong HTTP thường mang nghĩa server không nhận request hoàn chỉnh đúng hạn. Tránh biến tất cả lỗi thành status 500 không phân biệt.

## 26. Ma trận regression tests theo runtime và phạm vi

| Tình huống | Kỳ vọng |
| --- | --- |
| Pattern ngắn hợp lệ | Trả kết quả đúng trong budget |
| Invalid syntax | Reject có kiểm soát trước match |
| Pattern length vượt cap | Reject trước compile |
| Input length vượt cap | Reject trước matcher |
| Nested ambiguous pattern | Không chạy trong unrestricted matching path |
| Literal mode với `.*` | Chỉ là text, không trở thành wildcard |
| Python stdlib `re` | Không giả định native timeout |
| Python `regex` | Timeout API hoạt động theo version được pin |
| Node `RegExp.test` sync | Không tin `Promise.race` trên cùng event loop |
| Node worker deadline | Terminate và cleanup khi deadline vượt |
| Java Future timeout | Không coi `cancel(true)` đủ bảo đảm dừng matcher |
| .NET Regex timeout | Bắt đúng exception và duy trì quotas |
| RE2/linear engine | Unsupported syntax reject, scan/output bounded |
| Compile stage chậm | Có budget hoặc isolate riêng |
| Batch nhiều records | Một operation deadline tổng |
| Queue bị đầy | Admission control hoạt động |
| Tenant A chiếm nhiều jobs | Fairness/quota bảo vệ tenant B |
| Client disconnect | Propagate cancel/cleanup |
| Late worker result | Không override terminal timeout state |
| Worker crash | Khôi phục slot, không lộ stack trace |
| Process termination | Không để zombie/child process |
| DB query timeout | DB statement thực sự bị cancel |
| Cross-tenant filter | Không scan/trả records ngoài ACL |
| Saved rule hết quyền | Không được tiếp tục chạy |
| Log/dashboard output | Không tạo log injection/XSS khi hiện lỗi |
| Engine/runtime upgrade | Revalidate syntax và performance |
| Resource exhaustion | Không vượt OS/container cap đã đặt |

## 27. Case study: log search nâng cao ở hệ thống nhiều tenant

Một nền tảng học tập/giám sát cho phép analyst tìm kiếm logs bằng pattern.

### 27.1. Thiết kế ban đầu

API:

~~~json
{
  "pattern": "(a+)+$",
  "scope": "all",
  "limit": 100000
}
~~~

Backend:

~~~python
# ANTI-PATTERN:
pattern = re.compile(request_data["pattern"])

for event in all_logs:
    if pattern.search(event["message"]):
        matches.append(event)
~~~

Một gateway có HTTP timeout 3 giây.

Các lỗi:

1. Pattern được compile từ client không có policy.
2. Không giới hạn số bytes/text per record.
3. Quét toàn bộ logs trước kiểm tenant/ACL.
4. Một matcher backtracking có thể tiếp tục chạy **sau HTTP timeout**.
5. Không có max results hoặc output byte cap thực tế.
6. Nhiều requests cùng lúc có thể bão hòa CPU.
7. Nếu pattern được lưu thành scheduled rule, sự cố có thể lặp lại.
8. Kết quả được xuất sang HTML/CSV mà không encode đúng sink có thể tạo injection khác.

### 27.2. Thiết kế mới

Client gửi contract:

~~~json
{
  "mode": "advanced_regex",
  "field": "message",
  "pattern": "ERROR[0-9]{2}",
  "case_insensitive": false,
  "limit": 50
}
~~~

Server thực hiện:

1. Authenticate actor, xác định tenant/roles.
2. Check permission `LOG_REGEX_SEARCH`.
3. Scope logs theo tenant/ACL trước khi matching.
4. Validate field/flags/limit từ allowlist.
5. Validate pattern length/syntax theo **restricted engine**.
6. Limit text length/records scanned và query budget.
7. Admission control với bounded queue, per-tenant concurrency.
8. Dùng engine tránh catastrophic backtracking nếu flavor hỗ trợ.
9. Nếu dùng backtracking engine, match trong isolated process với deadline + kill fallback.
10. Bound matches, captures, response bytes.
11. Ghi metrics, reject invalid/timeout với lỗi rõ.
12. Render logs ở UI bằng text binding; CSV export cần quoting + formula policy riêng.

### 27.3. Thời gian và quyền nằm ở các lớp khác nhau

~~~text
0 ms: Authenticate + ACL + query planning
  |
  +-- Bounded queue wait (deadline vẫn đang chạy)
  |
  +-- Worker compiles approved pattern
  |
  +-- Worker matches only tenant-authorized records
  |
  +-- Results bounded (max 50)
  |
2 s: Overall operation deadline
      -> terminate worker if still running
      -> release job slot + record timeout
~~~

Các mốc là minh họa; mỗi hệ thống cần đo SLO thực tế và chọn giới hạn phù hợp.

### 27.4. Tiêu chí chấp nhận

- User không có quyền không thể gửi advanced regex tới matcher.
- Pattern không hợp lệ bị từ chối trước worker allocation nếu có thể.
- Tenant A không quét được nội dung tenant B.
- Một pattern có thể gây catastrophic backtracking không làm main API process treo.
- Hết deadline, worker thực sự kết thúc.
- Không có hàng đợi không giới hạn hoặc jobs tích tụ sau timeout.
- Result đến muộn không được hiển thị.
- Saved rules có owner, budgets và revalidation.
- Không ghi pattern raw có secret vào log hoặc metrics.
- HTML/CSV sinks vẫn encode đúng context.

## 28. Những ngộ nhận thường gặp

**“HTTP 504 đã trả rồi thì regex chắc chắn dừng.”** Không. Backend hoặc database có thể còn chạy matcher.

**“Promise.race với setTimeout là regex timeout.”** Không. Một lời gọi `RegExp.test` đồng bộ có thể block event loop, khiến timer chưa chạy được.

**“Java Future.get(timeout) sẽ tự hủy regex.”** Không. Nó giới hạn thời gian caller chờ; `cancel(true)` không bảo đảm matcher đang chạy bị interrupt.

**“Có AbortController thì mọi CPU work bị hủy.”** Không. API/matcher phải chủ động hỗ trợ signal hoặc có supervisor terminate.

**“Pattern ngắn thì không thể ReDoS.”** Sai. Một pattern vài ký tự cũng có thể tạo exponential backtracking.

**“User không được viết regex thì hết ReDoS.”** Không. Pattern cố định của developer vẫn có thể bị attacker-controlled input kích hoạt.

**“Một timeout 100 ms cho mỗi record đủ bảo vệ query.”** Không nếu có hàng chục nghìn records; cần overall deadline và scan limit.

**“Thư viện regex có timeout thì không cần quotas.”** Không. Compilation, input size, output và concurrency có thể vẫn gây quá tải.

**“Có CPU quota thì job tự dừng sau 1 giây.”** Không. CPU throttling và wall-clock termination khác nhau.

**“RE2 không backtracking nên có thể quét dữ liệu không giới hạn.”** Không. Linear-time matching trên dữ liệu cực lớn vẫn tốn tài nguyên; compile và output cũng cần limits.

**“.NET RegexOptions.Compiled chữa ReDoS.”** Không. Compile mode không bảo đảm loại bỏ ambiguous backtracking.

**“PCRE2 match limit chính là milliseconds.”** Không. Đây là giới hạn công việc của engine, không tự tương đương thời gian tuyệt đối.

**“Dừng thread bằng Thread.stop là cách nhanh.”** Không. Dừng thread cưỡng bức kiểu đó có thể gây trạng thái không nhất quán và không phù hợp làm biện pháp an toàn.

**“Terminate worker Promise trả lỗi nghĩa là matcher chắc chắn đã chết.”** Không. Cần supervisor kiểm tra exit/cleanup và fallback nếu termination thất bại.

**“Timeout càng nhỏ càng bảo mật.”** Không. Deadline quá thấp có thể gây false timeout cho các truy vấn hợp lệ, tạo retry storms; cần chọn theo workload/SLO.

**“SQL parameter binding bảo vệ regex query.”** Nó bảo vệ SQL syntax, không tự ngăn complexity của regex engine trong DB.

**“Một regex được lưu bằng prepared SQL đã trusted.”** Không. Stored/scheduled patterns cần revalidate khi đưa vào matcher.

**“Chỉ test bad pattern trên input cực dài là cách chứng minh bảo vệ.”** Không cần thiết và nguy hiểm cho CI chung; test supervisor bằng mocks và benchmark cô lập.

**“Timeout thay quyền truy cập dữ liệu.”** Không. Một regex rất nhanh vẫn có thể trả dữ liệu ngoài tenant nếu ACL sai.

## 29. Checklist code review cho Regex timeout

1. Regex pattern do developer cố định hay user/DB/webhook/AI tạo?
2. Sản phẩm có thể dùng literal string methods/typed DSL thay regex không?
3. Nếu cần user regex, có permission, flavor/syntax subset và allowlist flags không?
4. Engine nào thực sự compile/match ở production?
5. Engine có catastrophic backtracking trên syntax đang hỗ trợ không?
6. Đã review pattern fixed và những cấu trúc nested ambiguous quantifiers chưa?
7. Có giới hạn **pattern bytes, input bytes, groups, matches và output size**?
8. Có giới hạn **records scanned** và tenant/ACL scope trước matching?
9. Có deadline tổng cho **queue + compile + match + serialize**?
10. Per-match timeout có được giới hạn bởi remaining operation deadline không?
11. Timeout là **native matcher timeout** hay chỉ request/Promise/Future timeout?
12. API matcher có thật sự hỗ trợ cooperative cancellation/interrupt không?
13. Nếu không, có worker/process isolation với watchdog và kill fallback?
14. Timeout handler có chờ/kiểm chứng work đã dừng và cleanup xong không?
15. Có bounded worker pool, queue, rate/concurrency quotas và fairness theo tenant?
16. Có OS/container CPU/memory limits trong worker cho untrusted regex không?
17. Client disconnect có propagate cancellation không?
18. Kết quả đến muộn có bị loại; state machine tránh race không?
19. Worker crash/kill có giải phóng pipes/sockets/temp files/job slots không?
20. Có phân loại invalid syntax/unsupported feature/timeout/quota/worker error khác nhau?
21. Có đo duration, CPU, queue depth, timeout rate và termination failures?
22. Logging có giới hạn data, tránh pattern raw/secrets và log injection không?
23. Nếu regex chạy trong DB, statement timeout/query cancellation có được kiểm chứng không?
24. Saved rules có owner, approval, lịch chạy/budget và revalidation khi quyền thay đổi?
25. Có test với fake clock/fake worker không phải stress pattern nguy hiểm trên CI?
26. Có integration test xác nhận process/worker thực sự chấm dứt không?
27. Có test trên đúng runtime, version engine, flags và Unicode semantics không?
28. Sau nâng version, có performance/regression tests và chính sách rollback không?
29. Output sau regex có được bảo vệ ở HTML/CSV/log/template/AI sinks tiếp theo không?

## 30. Bài tập thực hành

### Bài 1 — Timeout nào thật sự dừng regex?

Một backend Node.js chạy `RegExp.test` đồng bộ trên main thread, còn API gateway cấu hình timeout 2 giây.

**Yêu cầu:** phân biệt timeout của gateway với cancellation của matcher, nêu khả năng event loop vẫn bị block và đề xuất worker/process architecture.

### Bài 2 — Python re và process supervisor

Một Flask service gọi `re.search(user_pattern, long_text)`, sau đó thử bọc `asyncio.wait_for` để “chống ReDoS”.

**Yêu cầu:** giải thích vì sao wrapper không nhất thiết ngắt công việc CPU-bound; vẽ flow dùng isolated subprocess, watchdog, terminate/kill và quotas.

### Bài 3 — Per-match so với overall deadline

Một truy vấn có 5.000 log records và được cấp 100 ms mỗi match.

**Yêu cầu:** giải thích vì sao giới hạn per-match vẫn có thể tốn tổng thời gian lớn. Thiết kế overall deadline và remaining-time propagation.

### Bài 4 — Java Future.cancel

Một ứng dụng Java gọi `Future.get(100, MILLISECONDS)` rồi `cancel(true)` khi timeout.

**Yêu cầu:** phân tích vì sao matcher có thể tiếp tục CPU work; đề xuất engine tránh catastrophic backtracking hoặc process boundary có resource limits.

### Bài 5 — .NET Regex timeout

Một ứng dụng .NET cho analyst nhập regex nâng cao.

**Yêu cầu:** sử dụng overload timeout của `Regex`, bắt `RegexMatchTimeoutException` và phân biệt với invalid syntax. Nêu những vấn đề còn lại: compile cost, quotas, permissions, data scope và output.

### Bài 6 — Worker termination regression

Xây fake worker luôn trả timeout, đồng thời có khả năng gửi result trễ.

**Yêu cầu:** test rằng supervisor gọi terminate, không nhận success sau deadline và giải phóng slot. Không dùng real catastrophic payload.

### Bài 7 — Saved regex job nhiều tenant

Một scheduler đọc regex đã lưu trong database để quét logs mỗi phút.

**Yêu cầu:** thiết kế quyền owner/tenant, revalidation, worker pool, queue quota, deadline, resource metrics và cơ chế disable rule gây timeout lặp.

### Bài 8 — RE2 và nhu cầu timeout

Team chuyển từ một backtracking engine sang RE2-like engine rồi định bỏ hết resource limits.

**Yêu cầu:** giải thích những chi phí vẫn tồn tại, đặc biệt compile, input size, số records, memory, output và concurrency. Đề xuất một policy đa lớp.

## 31. Tổng kết

**Regex timeout** có giá trị chống ReDoS **chỉ khi cơ chế đó thật sự dừng hoặc giới hạn công việc đang tiêu tài nguyên**. Timeout ở client, gateway, request handler, `Promise.race` hoặc `Future.get` có thể chỉ kết thúc **việc chờ**, chứ không cắt ngang một matcher đồng bộ đang backtracking. Vì thế, phải xác định khả năng cancellation của **engine đang sử dụng**, không suy luận chỉ từ tên của một API timeout.

Phòng vệ vững chắc bắt đầu từ **không dùng regex nếu chỉ cần tìm literal**, review pattern và chọn engine tránh catastrophic backtracking khi chức năng cho phép. Khi phải hỗ trợ regex có thể tốn CPU, cần **pattern/text limits, overall deadlines, per-match budgets, bounded queue và concurrency, OS quotas**, cùng **worker/process isolation có terminate/kill thực sự** nếu matcher không hỗ trợ hủy đáng tin cậy. Cần kiểm chứng cleanup, late results, database cancellation và timeout rate.

Một regex được kết thúc đúng hạn vẫn phải đáp ứng **authorization theo tenant/role**, và output vẫn phải được xử lý đúng ngữ cảnh nếu tiếp tục đi tới SQL, HTML, CSV, log, template, shell hay công cụ AI. Đây là nguyên tắc của module phòng chống injection: **tách dữ liệu khỏi cú pháp, phân quyền ở đúng ranh giới và khống chế chi phí của mọi interpreter xử lý dữ liệu không tin cậy**.
