# Xử lý cache miss, cache stampede và dữ liệu quá hạn

> **Trọng tâm bài học:** Thiết kế đường cache miss với gộp công việc theo khóa, giới hạn tải/chờ và cửa sổ dữ liệu cũ rõ ràng. **Nguyên tắc cốt lõi:** Mỗi công việc phải có chủ sở hữu và ngân sách hữu hạn; lỗi hoặc quá tải không được tự kéo dài quyền phục vụ bản cũ.

## Mục tiêu học tập

- Phân biệt cache miss, hit có giá trị falsy, kết quả âm có thẩm quyền và lỗi truy cập nguồn.
- Tính hành vi fresh, stale và hard-expired tại đúng ranh giới thời gian bằng đồng hồ giả.
- Thiết kế việc đăng ký flight nguyên tử, giới hạn chủ tải/người chờ và thu hồi chỗ trên mọi nhánh kết thúc.
- Kiểm chứng chính sách lỗi, hủy, kết quả muộn và vô hiệu hóa mà không phát sinh lưu lượng thật.

Bộ nhớ đệm giúp ứng dụng Python tránh lặp lại những phép đọc hoặc phép tính đắt đỏ. Nhưng đường đi khó nhất không phải là `cache hit`, mà là lúc khóa chưa có, vừa hết hạn hoặc không còn truy cập được. Một triển khai chỉ có “không thấy thì đọc cơ sở dữ liệu” dễ biến một lần hết hạn thành nhiều lần đọc giống nhau, hoặc tiếp tục phục vụ dữ liệu cũ mà không có giới hạn rõ ràng.

Bài học này xây dựng chính sách cho ứng dụng dòng lệnh, dịch vụ WSGI/ASGI và tác vụ nền: xử lý miss có phân loại, gộp yêu cầu làm mới có giới hạn, kiểm soát áp lực lên nguồn dữ liệu và phục vụ dữ liệu quá hạn trong một ngân sách độ cũ xác định. Ví dụ chỉ dùng fixture nhỏ trong bộ nhớ và đồng hồ giả; không kết nối dịch vụ hay phát sinh lưu lượng.

## 1. Hợp đồng đúng trước, tối ưu sau

Trước khi chọn thư viện cache, cần trả lời bốn câu hỏi:

1. **Nguồn sự thật ở đâu?** Thông thường là cơ sở dữ liệu hoặc API sở hữu dữ liệu, không phải cache.
2. **Một kết quả được cũ tối đa bao lâu?** Giới hạn này phải xuất phát từ nghiệp vụ.
3. **Khi nguồn chậm hoặc lỗi, ứng dụng trả gì?** Dữ liệu cũ được phép, kết quả giảm chức năng, hay lỗi có kiểm soát?
4. **Bao nhiêu công việc được phép cùng tồn tại?** Gồm tác vụ tải, người chờ và tác vụ làm mới nền.

Ví dụ mô tả sản phẩm có thể cho phép cũ thêm vài giây. Quyền truy cập vừa bị thu hồi, số dư để quyết định giao dịch hoặc xác nhận còn chỗ không nên suy ra từ một bản cache cũ. Với những đường đi cần tính nhất quán mạnh, hãy đọc và kiểm tra tại nguồn có thẩm quyền. Không có kỹ thuật chống stampede nào biến cache thành nguồn quyết định giao dịch đúng đắn.

Một chính sách cache cần được xem như một phần hợp đồng của API, không chỉ là chi tiết tăng tốc.

## 2. Phân biệt miss, kết quả rỗng và lỗi

### 2.1. Các tình huống có biểu hiện “không đọc được giá trị”

| Tình huống | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Khóa chưa từng được lưu | Cold miss | Tải nguồn nếu còn ngân sách |
| Khóa đã bị loại do giới hạn dung lượng | Eviction miss | Như miss, đồng thời quan sát mức loại bỏ |
| Đã quá hạn sử dụng cuối cùng | Hard-expired miss | Không trả bản cũ; tải hoặc từ chối có kiểm soát |
| Nguồn xác nhận không tồn tại | Kết quả âm, không phải lỗi | Có thể cache ngắn nếu nghiệp vụ cho phép |
| Giá trị hợp lệ là `None`, `0`, `False` hoặc chuỗi rỗng | Hit hợp lệ | Trả đúng giá trị, không tự tải lại |
| Timeout, lỗi kết nối hoặc lỗi giải mã cache | Cache error | Ghi nhận riêng; áp dụng đường dự phòng có giới hạn |
| Timeout hoặc lỗi khi tải nguồn | Source error | Không ghi thành “không tồn tại”; áp dụng chính sách lỗi |

Đừng viết `if not value:` để phát hiện miss. Điều kiện này gộp tất cả giá trị falsy vào cùng một nhánh. Hãy dùng dấu hiệu vắng mặt riêng hoặc kiểu kết quả có trường `found`.

Cũng không được xem mọi lỗi đọc cache là miss bình thường. Khi cache không sẵn sàng, cho mọi yêu cầu đi thẳng xuống cơ sở dữ liệu có thể làm mất luôn lớp dữ liệu chính. Đường dự phòng vẫn cần giới hạn số tác vụ đang tải và thời gian chờ.

### 2.2. Negative caching phải dựa trên sự vắng mặt được xác nhận

Negative caching lưu kết quả “nguồn đã trả lời rằng tài nguyên không tồn tại”. Nó hữu ích khi nhiều lần đọc lặp lại cùng một mã chưa có dữ liệu.

Các điều kiện quan trọng:

- Chỉ lưu âm khi kết quả có thẩm quyền xác nhận không tồn tại, không phải vì timeout hoặc mất kết nối.
- TTL âm thường ngắn hơn TTL dương để một bản ghi mới không bị che khuất quá lâu.
- Sau khi tạo thành công một tài nguyên, phải vô hiệu hóa cả cache âm liên quan.
- Phạm vi khóa phải phản ánh tenant, người dùng hoặc điều kiện truy cập khi những yếu tố đó làm thay đổi câu trả lời. “Không nhìn thấy” không mặc nhiên đồng nghĩa với “không tồn tại”.
- Không dùng cache để bỏ qua bước xác thực hay kiểm tra quyền ở đường đi cần kiểm tra hiện thời.

Một đối tượng kết quả như `Value(found=True, payload=None)` vẫn biểu diễn dữ liệu có thật. `Value(found=False, payload=None)` mới là kết quả âm.

## 3. Ba khoảng thời gian, ba hành vi

Thay vì chỉ có một thời điểm hết hạn, ta có thể lưu hai mốc:

- `fresh_until`: trước mốc này, dữ liệu được xem là mới theo chính sách cache.
- `hard_until`: từ mốc trước đến mốc này, dữ liệu cũ có thể được dùng nếu nghiệp vụ cho phép; tại hoặc sau mốc này thì không.

Với đồng hồ hiện tại `now`:

```text
now < fresh_until                 -> fresh
fresh_until <= now < hard_until   -> stale nhưng còn được phép dùng
hard_until <= now                 -> không được trả bản cũ
```

Ví dụ học tập dùng thời gian tương đối, tính bằng giây:

```text
Bắt đầu đọc nguồn:        0
Ngân sách tải nguồn:      1
TTL dương:               6
Khoảng cho phép stale:   4

0 ---------------- 6 ---------------- 10
        fresh              stale          không dùng bản cũ
```

Các số này chỉ để nhìn rõ ranh giới trên fixture, không phải cấu hình khuyến nghị cho hệ thống thật.

### 3.1. Stale-while-revalidate

Trong cửa sổ stale, trả ngay bản cũ và cho **một chủ sở hữu** làm mới ở nền. Những yêu cầu khác tiếp tục dùng bản cũ, không tạo thêm tác vụ tải cùng khóa. Đây là cách giảm thời gian chờ khi dữ liệu cũ vẫn hữu ích.

Làm mới nền không được chạy vô hạn. Nó vẫn cần deadline, giới hạn tổng tác vụ và quyền sở hữu rõ ràng. Với WSGI đồng bộ, không giả định một coroutine hoặc thread tạo trong request sẽ sống an toàn sau khi response kết thúc. Với ASGI, tác vụ nền cũng phải thuộc vòng đời ứng dụng, được theo dõi và dừng có kiểm soát. Nếu không có bộ thực thi nền đáng tin cậy, hãy giữ bản stale trong giới hạn và để một yêu cầu sau thử làm mới; không tạo tác vụ không được quản lý.

### 3.2. Stale-if-error

Khi làm mới thất bại, có thể giữ bản cũ **đến đúng giới hạn đã cho phép**. Lỗi không được kéo dài `hard_until`. Nếu cứ gia hạn khi lỗi, một bản cache có thể trở thành “bất tử”.

Stale-while-revalidate và stale-if-error là hai quyền khác nhau. Một nghiệp vụ có thể cho phép trả cũ trong lúc làm mới nhưng không cho phép tiếp tục khi nguồn xác nhận dữ liệu đã bị xóa. Nếu nguồn trả kết quả âm có thẩm quyền, cần công bố kết quả âm hoặc vô hiệu hóa bản cũ theo hợp đồng, thay vì giả vờ đây là lỗi tạm thời.

### 3.3. Tuổi trong cache không phải tuổi của dữ liệu nghiệp vụ

TTL 6 giây không chứng minh bản ghi chỉ cũ tối đa 6 giây so với sự thật. Nguồn được đọc có thể là replica trễ hoặc API đã có cache riêng. Nếu cần giới hạn độ cũ nghiệp vụ, phải xét thêm thời điểm dữ liệu được quan sát, phiên bản, độ trễ nguồn và thời gian truyền.

Trong một tiến trình, đồng hồ đơn điệu phù hợp để đo TTL và deadline vì không bị ảnh hưởng bởi chỉnh giờ hệ thống. Không lưu giá trị của đồng hồ đơn điệu từ máy này để máy khác diễn giải. Cache dùng chung cần quy ước thời gian tương thích, chẳng hạn TTL phía kho lưu trữ và metadata có ý nghĩa giữa các máy. Nếu kho tự xóa mục tại `fresh_until`, ứng dụng sẽ không còn bản cũ để dùng trong cửa sổ stale; thời hạn lưu vật lý phải bao phủ cửa sổ đó.

## 4. Cache stampede và phạm vi bảo vệ

Cache stampede xảy ra khi nhiều yêu cầu cùng thấy một khóa thiếu hoặc hết hạn rồi cùng làm lại một công việc. Một khóa nóng vừa hết hạn có thể tạo nhiều bản tải nguồn giống nhau dù tỷ lệ hit trung bình trước đó rất cao.

Cần phân biệt ba vấn đề:

| Vấn đề | Biện pháp chính | Điều không giải quyết được |
|---|---|---|
| Cùng một khóa có nhiều người tải | Single-flight, gộp công việc theo khóa | Không giới hạn tổng công việc của nhiều khóa khác nhau |
| Nhiều khóa hết hạn gần nhau | Phân tán hạn bằng jitter có giới hạn | Không bảo đảm chỉ có một chủ sở hữu cho một khóa |
| Nguồn không còn đủ sức đáp ứng | Giới hạn đồng thời, thời gian chờ, từ chối sớm | Không tự làm dữ liệu cũ trở nên đúng |

### 4.1. Single-flight: một chủ tải, những người còn lại dùng chung kết quả

Với một khóa, bộ điều phối giữ một bản ghi công việc đang chạy:

```mermaid
flowchart TD
    A["Yêu cầu đọc cùng khóa"] --> B["Kiểm tra trạng thái và đặt chỗ nguyên tử"]
    B --> C{"Có flight?"}
    C -->|Có| M{"Flight còn quyền và chưa hết hạn?"}
    M -->|Không| N["Trả không sẵn sàng, không mở loader mới"]
    M -->|Có| D{"Còn chỗ chờ?"}
    D -->|Có| E["Chờ kết quả chung đến deadline riêng"]
    D -->|Không| F["Trả bận, không mở loader khác"]
    C -->|Không| G{"Còn ngân sách chủ tải?"}
    G -->|Không| F
    G -->|Có| H["Đăng ký một flight và token"]
    H --> I["Đọc nguồn ngoài vùng bảo vệ"]
    I --> J["Kiểm tra quyền công bố và hoàn tất kết quả chung"]
    J --> E
    J --> K["Dọn flight và trả slot chủ tải"]
    E --> L["Trả kết quả hoặc lỗi và trả chỗ chờ"]
```

Sơ đồ mô tả nhánh miss chưa có bản được phép dùng và cooldown đã kết thúc; flight đã hết deadline hoặc mất quyền công bố dẫn đến `unavailable`, không đi vào nhánh nhận thêm người chờ. Nhánh fresh/stale được xét trước theo chính sách ở mục 6.

Thao tác “kiểm tra rồi đăng ký flight” phải nguyên tử trong phạm vi bộ điều phối. Nếu kiểm tra ở ngoài vùng bảo vệ rồi mới tạo task, hai request vẫn có thể cùng trở thành chủ tải.

Không giữ khóa đồng bộ toàn cục trong suốt lúc chờ cơ sở dữ liệu. Vùng bảo vệ chỉ nên dành cho việc đọc/sửa trạng thái ngắn: kiểm tra entry, đăng ký flight, đặt chỗ chờ và công bố kết quả. Chờ I/O ở ngoài vùng này.

### 4.2. Cache mới và trạng thái điều phối là hai thứ khác nhau

Trạng thái tối thiểu thường gồm:

- Các entry có giới hạn dung lượng và mốc hết hạn.
- Bảng flight có giới hạn số khóa đang tải.
- Số chỗ chờ có giới hạn cho mỗi flight và, khi cần, cho toàn ứng dụng.
- Metadata thử lại có kích thước hữu hạn.

Không lưu lock, Future hoặc metadata thử lại cho mọi khóa từng xuất hiện rồi quên dọn. Bản thân cơ chế chống stampede cũng có thể giữ quá nhiều trạng thái nếu không có vòng đời và giới hạn.

### 4.3. Một tiến trình không đại diện cho toàn cụm

Một `dict` và lock trong Python chỉ bảo vệ phạm vi bộ nhớ của nó. Nhiều worker WSGI, nhiều tiến trình ASGI hoặc nhiều máy có thể cùng đọc nguồn cho một khóa, mỗi nơi một lần.

Có hai lựa chọn hợp lệ:

- Chấp nhận tối đa một lần tải cho mỗi tiến trình, rồi đặt giới hạn nguồn theo tổng số tiến trình.
- Dùng điều phối dùng chung nếu chi phí trùng lặp đáng kể và độ phức tạp được chấp nhận.

Với điều phối dùng chung, cần lease có hạn, token chủ sở hữu duy nhất và thao tác nhả lease có kiểm tra token nguyên tử. Không để chủ cũ xóa lease của chủ mới. Hết lease cũng không làm chủ cũ ngừng chạy ngay. Khi công bố có thể ghi đè dữ liệu mới hơn, cần kiểm tra phiên bản hoặc cơ chế fencing phù hợp, không chỉ kiểm tra “đã từng giữ lock”. Phần fixture trong bài không triển khai khóa phân tán.

## 5. Backpressure: không biến người chờ thành hàng đợi vô hạn

Single-flight giảm số lần đọc nguồn cho một khóa, nhưng vẫn có thể để rất nhiều request giữ kết nối, bộ nhớ và deadline trong lúc chờ. Vì thế cần giới hạn cả hai phía:

1. **Số chủ tải đang hoạt động.** Giới hạn tổng các khóa được đọc nguồn cùng lúc.
2. **Số người chờ cho một khóa.** Hết chỗ thì trả kết quả giảm chức năng hoặc lỗi có kiểm soát.
3. **Thời gian chờ.** Deadline người chờ không vượt ngân sách request của chính họ và deadline công việc chung.
4. **Công việc nền.** Làm mới stale dùng cùng ngân sách hữu hạn hoặc một ngân sách nhỏ riêng; không được tạo hàng đợi nền không giới hạn.
5. **Thử lại sau lỗi.** Có khoảng nghỉ hữu hạn, tránh để mọi request mới lập tức trở thành lần thử tiếp theo.

Nếu mỗi tiến trình cho tối đa `L` chủ tải và `W` chỗ chờ mỗi flight, số chỗ chờ theo cấu trúc này không vượt `L × W`. Khi có `P` tiến trình độc lập, ngân sách nguồn có thể lên tới `P × L`, chưa kể các đường đọc nguồn ngoài cache. Giới hạn connection pool không thay thế giới hạn công việc: một hàng đợi chờ connection cũng có thể tăng nếu không được chặn ở trước.

Tránh cho mọi người chờ tự retry khi flight thất bại. Cùng một lỗi tải nên được chuyển thành một kết quả lỗi chung; các lần thử mới đi qua cooldown và ngân sách mới. Nếu trả hướng dẫn thử lại cho client, thời gian đó cũng phải có giới hạn và phù hợp với hợp đồng API. Không coi retry là mặc định bắt buộc.

## 6. Sản phẩm mẫu: fixture Python tách chính sách khỏi thực thi

Đoạn mã sau là **mô hình quyết định thuần cục bộ**, không phải cache server hoặc bộ chạy tác vụ. Nó nhận trạng thái hiện có và trả hành động cần làm. Không có mạng, cơ sở dữ liệu, thread, vòng lặp tải hay thao tác ngủ. Việc tách này giúp kiểm tra ranh giới thời gian bằng đồng hồ giả trước khi tích hợp với framework.

Fixture chỉ có hai khóa hợp lệ. Dữ liệu là chuỗi bất biến để tránh chuyện người gọi sửa trực tiếp đối tượng đã cache. Trong ứng dụng thật, nếu cache chứa cấu trúc mutable, cần quy định rõ sao chép, tuần tự hóa hoặc quyền sở hữu dữ liệu.

```python
from dataclasses import dataclass
from typing import Literal


ALLOWED_KEYS = frozenset({"catalog:basic", "catalog:missing"})
FIXTURE: dict[str, str | None] = {"catalog:basic": "Gói Cơ bản"}

POSITIVE_TTL = 6.0
STALE_WINDOW = 4.0
NEGATIVE_TTL = 2.0
LOAD_BUDGET = 1.0
ERROR_COOLDOWN = 2.0


@dataclass
class FakeClock:
    now: float = 0.0

    def advance(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError("Đồng hồ không được đi lùi")
        self.now += seconds


@dataclass(frozen=True)
class Value:
    found: bool
    payload: str | None


@dataclass(frozen=True)
class Entry:
    value: Value
    fresh_until: float
    hard_until: float


@dataclass(frozen=True)
class Flight:
    deadline: float
    joiners: int
    obsolete: bool = False


@dataclass(frozen=True)
class Budget:
    running: int
    max_running: int = 1
    max_joiners: int = 2


Kind = Literal[
    "hit", "stale", "refresh", "load", "join", "busy", "unavailable"
]


@dataclass(frozen=True)
class Decision:
    kind: Kind
    value: Value | None = None
    deadline: float | None = None


def fixture_read(key: str) -> Value:
    if key not in ALLOWED_KEYS:
        raise ValueError("Khóa ngoài fixture")
    return Value(found=key in FIXTURE, payload=FIXTURE.get(key))


def make_entry(value: Value, started_at: float, clock: FakeClock) -> Entry:
    # Không công bố một kết quả tải đã quá deadline.
    if clock.now < started_at or clock.now >= started_at + LOAD_BUDGET:
        raise TimeoutError("Kết quả nằm ngoài ngân sách tải")
    ttl = POSITIVE_TTL if value.found else NEGATIVE_TTL
    grace = STALE_WINDOW if value.found else 0.0
    # Bắt đầu tính tuổi từ lúc bắt đầu tải, không phải lúc tải xong.
    return Entry(value, started_at + ttl, started_at + ttl + grace)


def decide(
    clock: FakeClock,
    entry: Entry | None,
    flight: Flight | None,
    budget: Budget,
    retry_after: float = 0.0,
) -> Decision:
    now = clock.now

    if entry is not None and now < entry.fresh_until:
        return Decision("hit", value=entry.value)

    usable_stale = entry is not None and now < entry.hard_until
    if usable_stale:
        # Flight quá deadline vẫn chiếm chỗ đến khi được kết thúc/dọn dẹp.
        # Không mở thêm một chủ tải chỉ vì công việc cũ đã chậm.
        if (
            flight is not None
            or now < retry_after
            or budget.running >= budget.max_running
        ):
            return Decision("stale", value=entry.value)
        return Decision(
            "refresh", value=entry.value, deadline=now + LOAD_BUDGET
        )

    # Từ đây trở xuống tuyệt đối không mang entry quá hard_until ra trả.
    if flight is not None:
        if flight.obsolete or now >= flight.deadline:
            return Decision("unavailable")
        if flight.joiners >= budget.max_joiners:
            return Decision("busy")
        return Decision("join", deadline=flight.deadline)

    if now < retry_after:
        return Decision("unavailable")
    if budget.running >= budget.max_running:
        return Decision("busy")
    return Decision("load", deadline=now + LOAD_BUDGET)
```

### 6.1. Cách đọc kết quả

| `kind` | Ý nghĩa cho bộ tích hợp |
|---|---|
| `hit` | Trả `value` ngay |
| `stale` | Trả bản cũ còn trong giới hạn, không tạo công việc mới |
| `refresh` | Trả bản cũ; đăng ký đúng một công việc làm mới nếu nhận được quyền |
| `load` | Đăng ký chủ tải; request này chờ kết quả trong ngân sách |
| `join` | Đặt một chỗ chờ trên công việc hiện có nếu còn chỗ tại thời điểm đăng ký |
| `busy` | Không còn dung lượng cho hành động này; dùng đường giảm chức năng hoặc từ chối sớm |
| `unavailable` | Không có bản được phép dùng và hiện không được tải/chờ thêm |

`decide()` không tự thay đổi `running`, `joiners` hay tạo task. Hai request cùng dùng một snapshot có thể cùng nhận `load`. Bộ tích hợp **phải** gọi quyết định và đặt chỗ nguyên tử, hoặc kiểm tra lại dưới lock trước khi thực thi. Chỉ gọi hàm rồi tùy ý `create_task()` ở ngoài mà không đăng ký lại sẽ không có single-flight.

Bộ tích hợp cũng phải kiểm tra các bất biến đầu vào: số đếm không âm, không vượt cấu hình, `fresh_until <= hard_until`, entry và flight thuộc đúng khóa/phạm vi dữ liệu. Mô hình không nhận đầu vào HTTP trực tiếp.

### 6.2. Tại sao TTL tính từ lúc bắt đầu tải?

Nếu tính TTL từ lúc tải xong, một lần tải chậm tự động kéo dài tuổi khả dụng so với thời điểm bắt đầu quan sát nguồn. Mô hình chọn cách bảo thủ hơn: tải càng lâu thì thời gian fresh còn lại càng ít. `LOAD_BUDGET` nhỏ hơn cả TTL dương và âm trong fixture.

Đây vẫn chỉ là tuổi tính từ một lần đọc của ứng dụng, không phải bảo đảm độ mới của nguồn. Khi cần phiên bản nghiệp vụ, phải lưu và kiểm tra phiên bản đó riêng.

### 6.3. Lưu lỗi không đồng nghĩa với cache âm

Nếu `fixture_read()` được thay bằng bộ đọc nguồn thật và bộ đọc đó lỗi:

- Không gọi `make_entry(Value(False, None), ...)`.
- Không đổi các mốc thời gian của entry cũ.
- Ghi một kết quả lỗi chung cho flight và đặt `retry_after = now + ERROR_COOLDOWN` theo chính sách.
- Chỉ dùng entry cũ khi nó vẫn chưa qua `hard_until`.

Metadata cooldown cần được dọn theo vòng đời khóa hoặc lưu trong cấu trúc hữu hạn. Với fixture chỉ hai khóa, số lượng này có giới hạn tự nhiên; ứng dụng với khóa tùy ý cần cơ chế giới hạn rõ ràng.

### 6.4. Kịch bản đầu-cuối: đọc mô tả gói và gặp lỗi làm mới

Đầu vào là khóa `catalog:basic`, cache ban đầu rỗng, một slot tải và hai chỗ chờ mỗi flight. Bản đầu được đọc từ fixture lúc `t = 0`, công bố tại `t = 0.5`; lần refresh bắt đầu tại `t = 6` kết thúc bằng lỗi giả lập tại `t = 6.5`. Đến `t = 10`, slot tải đang do khóa còn lại sử dụng. Các mốc được điều khiển tuần tự, không tạo task hoặc gọi mạng.

Ghép các định nghĩa ở trên với hàm dưới đây để có sản phẩm hoàn chỉnh cho **lớp quyết định**: đầu vào fixture đi qua cold miss, công bố, hit, refresh lỗi, stale và từ chối bản quá hạn. Hàm chỉ được định nghĩa, không có lệnh tự gọi; nó không thay thế adapter tương tranh ở mục 7.

```python
def catalog_policy_case() -> tuple[tuple[str, str, str | None], ...]:
    clock = FakeClock()
    free = Budget(running=0)
    trace: list[tuple[str, str, str | None]] = []

    def record(label: str, decision: Decision) -> None:
        payload = decision.value.payload if decision.value is not None else None
        trace.append((label, decision.kind, payload))

    cold = decide(clock, None, None, free)
    record("t=0", cold)
    # Mô phỏng chủ tải đã được cấp slot, đọc đúng một fixture cục bộ.
    loaded = fixture_read("catalog:basic")
    clock.advance(0.5)
    entry = make_entry(loaded, started_at=0.0, clock=clock)
    record("t=0.5", decide(clock, entry, None, free))

    clock.advance(5.5)
    record("t=6", decide(clock, entry, None, free))
    clock.advance(0.5)
    # Nhánh lỗi giả lập: refresh đã kết thúc và trả slot; giữ nguyên entry.
    retry_after = clock.now + ERROR_COOLDOWN
    clock.advance(0.5)
    record("t=7", decide(clock, entry, None, free, retry_after))

    clock.advance(3.0)
    record("t=10", decide(clock, entry, None, Budget(running=1)))
    return tuple(trace)
```

Đầu ra dự kiến khi đánh giá hàm trong môi trường học tập cục bộ:

```text
(("t=0", "load", None),
 ("t=0.5", "hit", "Gói Cơ bản"),
 ("t=6", "refresh", "Gói Cơ bản"),
 ("t=7", "stale", "Gói Cơ bản"),
 ("t=10", "busy", None))
```

Ba lựa chọn thiết kế quyết định kết quả:

1. **Tách quyết định khỏi I/O:** trace có thể đối chiếu bằng thời gian giả; việc cấp slot và công bố thực tế vẫn thuộc adapter, không bị che trong một lời gọi “get-or-load”.
2. **Tính tuổi từ lúc bắt đầu đọc:** dù công bố tại `0.5`, entry vẫn có `fresh_until = 6`, `hard_until = 10`, không phải `6.5` và `10.5`.
3. **Tách cooldown khỏi tuổi dữ liệu:** lỗi refresh chỉ đặt `retry_after = 8.5`; nó không tạo kết quả âm và không sửa hai mốc của entry cũ.

Nhánh biên quan trọng là `t = 10`: dù vẫn còn chuỗi trong bộ nhớ, kết quả `busy` không mang `value`. Hết ngân sách tại hard deadline phải dẫn đến từ chối có kiểm soát, không được dùng lỗi refresh trước đó để hợp thức hóa dữ liệu cũ.

## 7. Hợp đồng cho bộ thực thi WSGI, ASGI và tác vụ nền

Sau đây là trình tự triển khai, không phải mã có thể chạy thay cho bộ điều phối:

```text
A. Trong vùng cập nhật trạng thái nguyên tử:
   - Đọc entry, flight và các ngân sách của đúng khóa.
   - Tính quyết định tại thời điểm hiện tại.
   - Nếu load/refresh: đặt chỗ chủ tải và cấp token flight duy nhất.
   - Nếu join: đặt chỗ người chờ, gắn với kết quả chung và deadline.

B. Ngoài vùng bảo vệ:
   - Hit/stale: trả dữ liệu được phép dùng.
   - Chủ tải: đọc nguồn với ngân sách thời gian còn lại.
   - Người chờ: chỉ chờ kết quả chung đến deadline của mình.

C. Khi chủ tải kết thúc, trong vùng cập nhật trạng thái nguyên tử:
   - Kiểm tra token và phiên bản vẫn còn quyền công bố.
   - Chỉ ghi entry mới nếu kết quả còn hợp lệ và chưa quá deadline.
   - Hoàn tất kết quả chung bằng thành công hoặc lỗi có kiểm soát.
   - Gỡ đúng flight và trả đúng chỗ chủ tải.

D. Trên mọi nhánh thoát của người chờ:
   - Trả lại đúng một chỗ chờ, kể cả timeout hoặc hủy request.
```

### 7.1. Hủy một người chờ không được hủy công việc của tất cả

Trong ứng dụng async, cần phân biệt vòng đời request với vòng đời công việc chung. Một request bị hủy hoặc hết thời gian không nên vô tình hủy Future/Task dùng chung mà các request khác vẫn cần. Tách phần chờ của từng request khỏi task chung; nếu dùng cơ chế che hủy như `asyncio.shield`, vẫn phải đặt deadline riêng cho task chung. Che hủy không phải là giấy phép để công việc chạy mãi.

Không để ngoại lệ của refresh nền bị bỏ quên. Cần thu nhận kết quả lỗi, dọn flight và cập nhật số liệu ngay cả khi không còn người chờ nào.

### 7.2. Timeout không chứng minh tài nguyên đã được thu hồi

Một thao tác I/O có thể không hợp tác với hủy, hoặc tác vụ chạy trong thread vẫn tiếp tục sau khi người gọi ngừng chờ. Không trả slot thực thi rồi mở tác vụ mới trong khi tác vụ cũ thực tế còn chiếm tài nguyên, nếu điều đó làm vượt giới hạn đã công bố.

Cần timeout ở thư viện truy cập nguồn, pool có giới hạn và quy tắc thu hồi phù hợp. Nếu không thể chấm dứt ngay, giữ việc hạch toán tác vụ cũ cho đến khi nó kết thúc, từ chối công việc mới khi hết chỗ và ngăn kết quả muộn công bố. Trạng thái “quá deadline” và trạng thái “đã kết thúc” không giống nhau.

### 7.3. Không treo một Future mãi khi ghi cache thất bại

Nguồn có thể đọc thành công nhưng thao tác ghi cache lỗi. Với dữ liệu đọc thông thường và chính sách cho phép, vẫn có thể trả kết quả nguồn cho các người chờ của flight đó; không cần buộc họ đọc nguồn lại. Ghi nhận cache-write error riêng và giải phóng flight trong nhánh hoàn tất. Nếu yêu cầu nhất quán nghiệp vụ đòi hỏi cách khác, quyết định đó phải được nêu rõ, không để ngoại lệ ngẫu nhiên quyết định.

## 8. Jitter, làm mới sớm và thử lại có giới hạn

### 8.1. Jitter giảm đồng bộ hết hạn, không thay single-flight

Jitter là một độ lệch nhỏ cho TTL của các khóa khác nhau. Nếu tuổi tối đa đã được chốt là `M`, không được cộng độ lệch dương khiến tuổi thực tế vượt `M`.

Một lựa chọn bảo thủ là lấy TTL trong khoảng từ `T - J` đến `T`, với `0 <= J < T`, sau đó vẫn giữ `hard_until` trong giới hạn nghiệp vụ. Khoảng stale có thể giữ nguyên nếu tổng tuổi tối đa vẫn đúng. Không dùng số ngẫu nhiên trong mỗi lần đọc để “quyết định lại” thời điểm hết hạn; chọn và lưu mốc khi công bố entry.

Trong kiểm thử, dùng một nguồn jitter cố định hoặc truyền trực tiếp TTL đã chọn. Không phụ thuộc ngẫu nhiên thật để kiểm tra ranh giới.

### 8.2. Làm mới sớm vẫn tiêu ngân sách nguồn

Có thể bắt đầu refresh trước `fresh_until` để giảm khả năng request gặp miss. Việc này phù hợp với một tập khóa thực sự thường dùng và nguồn có sức chứa. Nó không nên biến thành vòng quét tất cả khóa hoặc tạo công việc cho dữ liệu không còn ai đọc. Refresh sớm cũng phải đi qua single-flight, giới hạn tổng đồng thời và chính sách ưu tiên.

### 8.3. Cooldown khác với cửa sổ stale

Cooldown chỉ nói “chưa thử lại nguồn lúc này”. Nó không nói “được phép dùng bản cũ lâu hơn”. Nếu `hard_until` đến trước khi cooldown kết thúc, ứng dụng phải ngừng trả bản cũ và dùng kết quả không sẵn sàng hoặc đường nghiệp vụ khác đã phê duyệt.

## 9. Chống ghi ngược dữ liệu cũ sau một lần cập nhật

Một lỗi phổ biến nằm ở sự xen kẽ giữa đọc và ghi:

```text
R bắt đầu đọc phiên bản v1
W cập nhật nguồn thành v2 và vô hiệu hóa cache
R kết thúc muộn, cố ghi v1 vào cache
```

Chỉ xóa cache sau cập nhật chưa ngăn được nhánh cuối. Với điều phối cục bộ, có thể gắn thế hệ hoặc token vào flight. Khi vô hiệu hóa, đánh dấu flight đang chạy là không còn quyền công bố. Không xóa dấu vết công việc thực thi rồi coi như tài nguyên của nó đã được giải phóng. Người chờ phải nhận kết quả theo chính sách vô hiệu hóa đã chọn, không mặc nhiên nhận v1 như dữ liệu mới.

Với nhiều tiến trình, cần một cơ chế có hiệu lực trong cùng phạm vi, chẳng hạn phiên bản bản ghi và kiểm tra công bố có điều kiện ở nơi chia sẻ. Token của một lock cục bộ không giải quyết được việc ghi ngược giữa hai máy.

Vô hiệu hóa nên gắn với cập nhật nguồn đã commit. Nếu dữ liệu được commit nhưng sự kiện vô hiệu hóa có thể mất, cần cơ chế giao sự kiện đáng tin cậy hoặc TTL làm giới hạn lỗi còn lại phù hợp với nghiệp vụ. TTL không thay thế kiểm tra quyền hiện thời hay kiểm tra giao dịch tại nguồn.

## 10. Tự kiểm tra bằng đồng hồ giả, không dùng thời gian thật

Các hàm dưới đây là ví dụ kiểm tra xác định trên một fixture nhỏ. Chúng chỉ được định nghĩa, không tự khởi chạy; không cần đợi nhiều giây hoặc tạo nhiều request để chứng minh ranh giới.

```python
def boundary_examples() -> None:
    clock = FakeClock()
    free = Budget(running=0)
    full = Budget(running=1)
    positive = make_entry(fixture_read("catalog:basic"), 0.0, clock)
    negative = make_entry(fixture_read("catalog:missing"), 0.0, clock)

    assert decide(clock, positive, None, free).kind == "hit"
    assert decide(clock, negative, None, free).value == Value(False, None)
    assert Value(True, None) != Value(False, None)

    clock.advance(2.0)
    # Cache âm không có cửa sổ stale trong chính sách fixture.
    assert decide(clock, negative, None, free).kind == "load"

    clock.advance(4.0)  # now == 6, đúng fresh_until của positive
    assert decide(clock, positive, None, free).kind == "refresh"
    assert decide(clock, positive, None, full).kind == "stale"
    active = Flight(deadline=7.0, joiners=0)
    assert decide(clock, positive, active, full).kind == "stale"

    clock.advance(4.0)  # now == 10, đúng hard_until
    assert decide(clock, positive, None, free).kind == "load"
    blocked = decide(clock, positive, None, full)
    assert blocked.kind == "busy" and blocked.value is None

    # Snapshot giả định: một refresh khác đã bắt đầu ở 9.5 và còn chạy.
    finishing = Flight(deadline=10.5, joiners=1)
    assert decide(clock, positive, finishing, full).kind == "join"
    no_seat = Flight(deadline=10.5, joiners=2)
    assert decide(clock, positive, no_seat, full).kind == "busy"
    assert decide(clock, positive, None, free, retry_after=12.0).kind == "unavailable"

    clock.advance(0.5)  # bằng deadline cũng không được tiếp tục chờ
    assert decide(clock, None, finishing, full).kind == "unavailable"
```

Đây là kiểm tra chính sách, chưa chứng minh bộ tích hợp xử lý đúng tương tranh. Với adapter thật, cần kiểm tra bằng lịch điều phối nhỏ có chủ đích, dùng các điểm đồng bộ giả thay vì sinh tải:

| Ca kiểm tra nhỏ | Điều cần chứng minh |
|---|---|
| Hai người đọc cùng khóa trước khi loader được phép trả | Chỉ một lần gọi loader, cùng kết quả cho hai bên |
| Một người chờ bị hủy | Chỗ chờ được trả; người còn lại vẫn nhận được kết quả |
| Một flight có đủ hai chỗ chờ trong fixture | Lần xin chỗ tiếp theo bị từ chối, không tạo loader mới |
| Một chủ tải đang dùng slot duy nhất | Khóa khác không tạo thêm chủ tải |
| Refresh lỗi trước `hard_until` | Bản cũ vẫn dùng được, mốc hard không đổi |
| Đã đến `hard_until` và nguồn lỗi | Không có dữ liệu cũ lọt ra response |
| Nguồn trả kết quả âm có thẩm quyền | Không xem đây là lỗi để giữ mãi bản dương cũ |
| Loader trả sau deadline | Không ghi entry muộn, không để Future chờ vô hạn |
| Vô hiệu hóa trong lúc loader đang chạy | Kết quả mang token/thế hệ cũ không được công bố |
| Đọc nguồn thành công nhưng ghi cache lỗi | Các người chờ được hoàn tất theo chính sách; không rò slot |

Các phép kiểm tra tương tranh cần bộ thực thi thử nghiệm kiểm soát được việc “bắt đầu”, “cho phép kết thúc” và “hủy”. Một vài tác vụ được lên lịch có chủ đích là đủ để xét các nhánh trên; không cần hệ thống trực tuyến hay một đợt phát lưu lượng.

## 11. Quan sát theo đường đi, không chỉ nhìn tỷ lệ hit

Một cache có tỷ lệ hit cao vẫn có thể gây sự cố vào thời điểm hết hạn. Nên phân biệt:

- Số fresh hit, stale serve, miss và negative hit.
- Số lần đọc nguồn thực sự so với số người xin tải/chờ.
- Số chủ tải và người chờ hiện tại, số lần bị từ chối do ngân sách.
- Thời gian tải nguồn, thời gian chờ flight, số timeout và hủy.
- Số refresh thành công/thất bại, kết quả muộn bị bỏ và công bố bị chặn bởi phiên bản.
- Cache-read error và cache-write error, tách khỏi source error.
- Tuổi của bản stale đang phục vụ và số lần không có bản nào còn hợp lệ.

Tên nhóm khóa, loại dữ liệu hoặc kết quả xử lý là nhãn hữu ích. Không dùng toàn bộ khóa người dùng, token, nội dung riêng tư hoặc mã tài nguyên tùy ý làm nhãn metric. Nhãn có số lượng giá trị không giới hạn làm hệ thống quan sát tự trở nên tốn kém và khó sử dụng.

Khi phân tích một vấn đề, hãy hỏi: nhiều miss có được gộp thành ít lần đọc nguồn không; người chờ có được giới hạn không; có trả dữ liệu sau hard deadline không; và tổng ngân sách trên tất cả worker có còn nằm trong sức chứa nguồn không?

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng `if not value` để tải lại | Hit có `None`, `0` hoặc `False` bị nhầm là miss, tạo đọc nguồn thừa | Kiểm tra dấu hiệu vắng mặt riêng hoặc `Value.found`; giữ nguyên payload falsy hợp lệ |
| Gia hạn `hard_until` mỗi lần refresh lỗi | Bản cũ có thể được phục vụ không giới hạn | Giữ nguyên mốc entry; chỉ đặt cooldown và trả `unavailable`/`busy` khi đã hard-expired |
| Gọi `decide()` rồi tạo task từ snapshot mà không đặt chỗ | Hai request cùng nhận `load`, làm mất single-flight | Quyết định và đăng ký flight/token/slot nguyên tử; chỉ I/O nằm ngoài vùng bảo vệ |
| Giới hạn loader nhưng không giới hạn người chờ | Công việc nguồn ít nhưng request vẫn chiếm tài nguyên không có trần | Chặn cả `max_running`, `max_joiners` và deadline riêng; hết chỗ trả `busy`, không xếp hàng vô hạn |
| Ghi timeout thành `Value(False, None)` | Che giấu lỗi thành kết quả âm, có thể báo nhầm tài nguyên không tồn tại | Phân loại source error riêng, hoàn tất lỗi chung và cooldown; chỉ cache âm từ xác nhận có thẩm quyền |
| Trả slot ngay khi người gọi timeout dù loader chưa kết thúc | Tác vụ cũ vẫn chiếm tài nguyên, tổng công việc thực vượt giới hạn | Chặn công bố muộn nhưng giữ hạch toán đến khi loader thực sự kết thúc; thu hồi đúng một lần |

## Bài thực hành

Chỉ lập bảng, viết giả mã hoặc định nghĩa hàm với fixture nhỏ và đồng hồ giả; không chạy bài hay tạo tải. Mỗi bài dùng trạng thái riêng, không kế thừa kết quả bài trước.

1. **Phân loại kết quả cơ bản.** Tại `t = 1`, xét ba snapshot độc lập: entry A chứa `Value(True, None)` với mốc `6/10`; entry B chứa `Value(False, None)` với mốc `2/2`; C không có entry. Không có flight/cooldown và `Budget(running=0)`. Lập bảng `kind`, `found` và payload được phép trả cho A, B, C. Không thay đổi danh sách khóa của fixture.
2. **Biên công bố kết quả.** Một lần đọc `catalog:basic` bắt đầu ở `t = 4`. Xét độc lập kết quả đến tại `4.75` và tại `5.0`, với `LOAD_BUDGET = 1`. Viết đầu ra dự kiến của `make_entry()` ở mỗi ca, gồm hai mốc thời gian hoặc tên ngoại lệ; nêu có được công bố thay entry cũ hay không.
3. **Tính ngân sách và deadline.** Có hai tiến trình độc lập, mỗi tiến trình tối đa một chủ tải và hai chỗ chờ mỗi flight. Tính trần chủ tải/chỗ chờ toàn cấu hình. Trong một tiến trình tại `t = 11`, slot tải đã dùng, flight cùng khóa còn hạn đến `11.5` và có một người chờ. Một request cùng khóa có deadline riêng `11.25`; một request khác khóa chưa có entry. Ghi hành động và hạn chờ của từng request, không tạo thêm request.
4. **Tổng hợp nhánh ghi cache lỗi.** Một flight cho `catalog:basic` bắt đầu tại `t = 3`, giữ một slot tải và có hai người chờ. Nguồn fixture trả thành công tại `3.5`, token vẫn hợp lệ nhưng ghi cache thất bại; trước đó không có entry. Chọn chính sách đọc thông thường ở mục 7.3. Viết bảng nghiệm thu cho kết quả của chủ tải/người chờ, số lần đọc nguồn, trạng thái flight/slot sau hoàn tất và metric lỗi cần ghi. Không triển khai bộ chạy tương tranh.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. A: `hit`, `found=True`, payload `None`; B: `hit`, `found=False`, payload `None`; C: `load`, không có `Value` trả ngay. Cả A và B còn fresh tại `t = 1`, nên payload giống nhau không có nghĩa trạng thái tồn tại giống nhau.
2. Tại `4.75`, nhận `Entry(Value(True, "Gói Cơ bản"), 10.0, 14.0)` và có thể công bố nếu còn quyền. Tại `5.0`, nhận `TimeoutError`, không được thay entry cũ bằng kết quả này. Mốc tải là `4`, không phải lúc hoàn tất; điều kiện chặn dùng `>=` nên đúng deadline cũng bị từ chối.
3. Toàn cấu hình có tối đa hai chủ tải và bốn chỗ chờ, giả sử không có đường nguồn ngoài mô hình. Cùng khóa nhận `join` vì còn một chỗ, nhưng adapter chờ tối đa đến `min(11.25, 11.5) = 11.25`. Khác khóa nhận `busy` vì slot tiến trình đã dùng; không trả dữ liệu cũ khi chưa có entry. Ngân sách của tiến trình kia không tự trở thành slot dùng chung.
4. Chủ tải và cả hai người chờ nhận cùng `Value(True, "Gói Cơ bản")`; số lần đọc nguồn là một. Ghi nhận một cache-write error, không ghi thành source error hay kết quả âm. Sau hoàn tất, gỡ đúng flight, trả một slot tải và hai chỗ chờ, mỗi chỗ đúng một lần; không khẳng định cache đã có entry vì ghi thất bại. Hoàn tất kết quả chung vẫn cần chạy khi ghi cache lỗi để không treo người chờ hoặc ép họ tải lại ngay.

</details>

## Câu hỏi tự kiểm tra

Giữ nguyên các con số của fixture: TTL dương 6 giây, stale thêm 4 giây, tải nguồn tối đa 1 giây, cooldown lỗi 2 giây, tối đa một chủ tải và hai chỗ chờ cho mỗi flight. Một entry dương được tải bắt đầu ở `t = 0` và công bố thành công trước `t = 1`.

Xét riêng từng tình huống, không cộng dồn trạng thái giữa các câu:

1. Ở `t = 6`, không có flight, còn slot tải. Request nên làm gì?
2. Ở `t = 7`, bản cũ còn trong cache; lần refresh vừa thất bại và cooldown kéo dài đến `t = 9`. Request mới có được dùng bản cũ hoặc thử tải ngay không?
3. Ở `t = 10`, không có flight nhưng slot tải đang được khóa khác dùng. Có được trả bản cũ để tránh lỗi không?
4. Ở `t = 10`, có một flight cùng khóa, deadline `t = 10.5` và đã có hai người chờ. Request thứ ba phải làm gì?
5. Loader gặp timeout. Có nên ghi kết quả âm với TTL 2 giây không?
6. Một người chờ hết deadline riêng trong khi người khác còn ngân sách. Thành phần nào cần được hủy hoặc giải phóng?
7. Một lần cập nhật đã commit và vô hiệu hóa khóa trong khi loader cũ chưa xong. Vì sao xóa entry là chưa đủ?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Bản cũ vừa chuyển sang stale, chưa hard-expired. Trả bản cũ và đăng ký một refresh có giới hạn; không mở nhiều refresh cho cùng khóa.
2. Được dùng bản cũ vì `7 < 10`. Không khởi tạo lần thử mới trước `t = 9`; không dời `hard_until` vì lỗi.
3. Không. `t = 10` bằng hard deadline nên bản cũ không còn hợp lệ. Hết slot thì dùng đường không sẵn sàng hoặc giảm chức năng đã định, không trả bản cũ trá hình.
4. Không nhận thêm người chờ, không tạo loader thay thế. Trả kết quả bận theo hợp đồng ứng dụng.
5. Không. Timeout là không biết kết quả, không phải nguồn xác nhận vắng mặt. Giữ lỗi riêng, dùng cooldown và chỉ dùng stale trong giới hạn còn lại.
6. Dừng phần chờ của request đó và trả đúng chỗ chờ; không mặc nhiên hủy task chung. Task chung vẫn có deadline riêng và phải được quản lý đến khi kết thúc.
7. Loader có thể ghi lại phiên bản cũ sau lần xóa. Cần token/thế hệ hoặc kiểm tra phiên bản để chặn công bố cũ, đồng thời vẫn theo dõi tài nguyên của loader còn chạy.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt được hit falsy, miss, cache error, source error và kết quả âm bằng các ca đầu vào riêng.
- [ ] Đối chiếu đúng `now == fresh_until` và `now == hard_until`; không trả `value` quá hard deadline.
- [ ] Đăng ký flight/token/slot nguyên tử; không giữ khóa trạng thái trong lúc chờ I/O.
- [ ] Chặn số chủ tải, chỗ chờ và thời gian chờ, đồng thời tính tổng giới hạn theo số tiến trình.
- [ ] Hủy một người chờ chỉ trả chỗ của người đó; công việc chung vẫn có deadline và chủ quản lý.
- [ ] Mọi nhánh thành công/lỗi đều hoàn tất kết quả chung, ngăn công bố muộn và chỉ trả slot khi tài nguyên đã kết thúc.
- [ ] Refresh lỗi không đổi `hard_until`; vô hiệu hóa chặn được token/phiên bản cũ công bố lại dữ liệu.
- [ ] Rà ranh giới bằng fixture hữu hạn/đồng hồ giả và metric nhãn hữu hạn, không dùng lưu lượng thật hoặc khóa riêng tư.

## Kết luận

Một đường cache miss tốt là một đường đọc nguồn có ngân sách: biết ai được tải, ai được chờ, chờ bao lâu và khi nào phải từ chối. Single-flight xử lý trùng công việc theo khóa; backpressure giữ tổng công việc hữu hạn; hai mốc fresh/hard ngăn dữ liệu cũ tồn tại vô hạn. Chỉ khi ba phần này cùng có hợp đồng rõ ràng, cache mới giúp ứng dụng Python hoạt động ổn định mà không đánh đổi tính đúng đắn một cách âm thầm.

## Tài liệu tham khảo

- [Python: functools](https://docs.python.org/3/library/functools.html): Tra cứu `lru_cache`, tính an toàn luồng của cấu trúc cache và lưu ý hàm bọc vẫn có thể được gọi lặp khi các lần gọi đồng thời chưa hoàn tất; đây không phải bảo đảm single-flight.
- [Python: Coroutines and Tasks](https://docs.python.org/3/library/asyncio-task.html): Tra cứu vòng đời task, hủy, timeout và `asyncio.shield` khi tách người chờ khỏi công việc dùng chung.
- [RFC 5861: HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861.html): Tra cứu ý nghĩa `stale-while-revalidate` và `stale-if-error` trong HTTP; chính sách cache nội bộ của bài học phải được định nghĩa riêng, không tự có hiệu lực nhờ tên gọi tương tự.
