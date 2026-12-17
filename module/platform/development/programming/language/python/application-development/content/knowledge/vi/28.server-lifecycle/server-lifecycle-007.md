# Health check, readiness và liveness theo tình trạng thực tế

> **Trọng tâm bài học:** phân biệt startup, readiness và liveness để mỗi tín hiệu dẫn tới đúng hành động trong vòng đời máy chủ. **Nguyên tắc cốt lõi:** chỉ nhận việc khi bằng chứng cần thiết còn giá trị; không lấy lỗi phụ thuộc bên ngoài làm lý do khởi động lại tiến trình còn hoạt động.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tín hiệu khởi động, khả năng nhận việc và khả năng tiếp tục hoạt động.
- Chọn phụ thuộc thực sự quyết định readiness của một vai trò ứng dụng.
- Thiết kế dữ liệu sức khỏe có độ mới, trạng thái chưa biết và giới hạn chi phí.
- Dự đoán hành động của bộ điều phối từ loại probe, timeout và số kết quả liên tiếp.
- Đối chiếu chính sách bằng tình huống ngoại tuyến, kể cả lúc khởi động, suy giảm và dừng máy chủ.

Cần biết trước cách xử lý HTTP trong Python, khái niệm worker, khởi tạo/đóng tài nguyên và timeout. Mã minh họa dùng cú pháp Python 3.11. Phần cấu hình đối chiếu ngữ nghĩa probe trong tài liệu chính thức Kubernetes nhánh `release-1.33`; đây không phải khuyến nghị triển khai một phiên bản cụ thể. Phần ASGI dùng Lifespan sub-specification 2.0, phân biệt với số phiên bản giao diện ASGI.

**Phạm vi thực hành:** tất cả dữ kiện là giả định cho dịch vụ do nhóm phát triển sở hữu. Mã chỉ mô hình hóa quyết định trong bộ nhớ; cấu hình chỉ là đoạn trích để đọc. Không cần mở cổng, chạy máy chủ, triển khai container, gọi URL, kết nối cơ sở dữ liệu hoặc tạo sự cố trên hệ thống đang hoạt động.

## 1. Ba câu hỏi khác nhau, ba loại hành động khác nhau

Một tiến trình Python còn tồn tại không có nghĩa là nó có thể nhận công việc. Một API trả lời được đường dẫn `/health/live` cũng chưa chứng minh rằng nó ghi được đơn hàng. Ngược lại, cơ sở dữ liệu tạm thời không dùng được không nhất thiết là lý do để khởi động lại mọi bản sao của API.

Trong vòng đời máy chủ, health check phải đưa ra **tín hiệu đúng cho hành động tiếp theo**: chờ khởi động, ngừng phân phối yêu cầu mới, hay thay thế tiến trình bị hỏng. Bài này xây dựng cách suy luận đó cho ứng dụng Python có API, phụ thuộc dữ liệu và tác vụ nền. Mục tiêu là giữ khả năng phục vụ và khả năng phục hồi, không chỉ làm cho bảng trạng thái có màu xanh.

“Health check” là tên gọi chung. Trước khi tạo endpoint, hãy ghi rõ ai dùng tín hiệu và người đó sẽ làm gì khi nhận kết quả xấu.

| Tín hiệu | Câu hỏi của người điều khiển | Ý nghĩa trong bài này |
| --- | --- | --- |
| Startup | Khởi tạo ban đầu đã xong chưa? | Cho phép kết thúc giai đoạn bảo vệ khởi động |
| Readiness | Bản sao này hiện có đủ điều kiện nhận công việc mới không? | Cho phép hoặc ngừng đưa yêu cầu mới tới bản sao |
| Liveness | Tiến trình còn ở trạng thái hoạt động mà không cần thay thế không? | Nhận diện lỗi nội tại mà restart có thể sửa |

Với Kubernetes, startup probe thành công mới cho phép chạy readiness và liveness probe. Readiness thất bại không tự khởi động lại container; liveness/startup thất bại đủ ngưỡng dẫn tới kết thúc container và áp dụng chính sách restart. Phân biệt này được mô tả trong [tài liệu cấu hình probe Kubernetes 1.33](https://raw.githubusercontent.com/kubernetes/website/release-1.33/content/en/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes.md).

Thiết kế sai thường bắt đầu từ một hàm duy nhất tên `healthy()`:

```text
healthy = database_ok and cache_ok and email_ok and process_ok
```

Nếu dùng kết quả ấy cho cả readiness lẫn liveness, một dịch vụ email chậm có thể làm API rời khỏi nhóm phục vụ và bị restart liên tục. Restart không sửa được email, còn việc nạp lại ứng dụng làm mất thêm năng lực xử lý.

Thiết kế tốt hơn bắt đầu bằng câu hỏi: **nếu phép kiểm tra này thất bại, hành động nào thực sự cải thiện tình hình?**

- Chưa nạp xong cấu hình: tiếp tục chờ trong ngân sách startup.
- Kho dữ liệu bắt buộc tạm thời lỗi: giữ tiến trình sống, tạm ngừng nhận việc cần kho dữ liệu.
- Bộ xử lý nội bộ rơi vào lỗi không thể phục hồi: cân nhắc thay thế tiến trình.
- Một tính năng bổ sung lỗi: báo trạng thái suy giảm, không nhất thiết loại toàn bộ API.

Không cần ép mọi trạng thái thành cùng một nhãn “healthy”. Một bản sao có thể đồng thời `started=true`, `live=true`, `ready=false` và `degraded=true`.

## 2. Mô hình sức khỏe bám theo vòng đời

Xét dịch vụ hư cấu **Sổ đơn nội bộ**, có hai vai trò triển khai riêng:

1. API nhận và đọc đơn, cần kho dữ liệu để đảm bảo hợp đồng chính của API.
2. Worker gửi thông báo, đọc công việc đã lưu bền vững và gửi email.

API không chờ email hoàn tất trước khi trả kết quả nhận đơn. Vì vậy, email không phải điều kiện readiness của API. Worker gửi email lại có chính sách nhận việc riêng. Không lấy sức khỏe của hai vai trò độc lập rồi gộp thành một cờ dùng cho mọi tiến trình.

### 2.1. Trạng thái nên có ý nghĩa cụ thể

| Tình trạng giả định | Startup | Readiness của API | Liveness của API |
| --- | --- | --- | --- |
| Đang khởi tạo tài nguyên bắt buộc | Chưa đạt | Chưa đạt | Chưa dùng để kết luận lỗi khởi động |
| Khởi tạo xong, bằng chứng phụ thuộc còn mới và tốt | Đạt | Đạt | Đạt |
| Kho dữ liệu báo lỗi, tiến trình vẫn xử lý điều khiển bình thường | Đã đạt | Không đạt | Đạt |
| Lần kiểm tra kho dữ liệu cuối đã quá cũ | Đã đạt | Không đạt | Đạt nếu chưa có bằng chứng lỗi nội tại |
| Email lỗi, chức năng chính của API vẫn đáp ứng hợp đồng | Đã đạt | Đạt, có cảnh báo suy giảm riêng | Đạt |
| Bắt đầu rút khỏi phục vụ có kiểm soát | Đã đạt | Không đạt | Đạt trong khi tiến trình còn tiến hành dừng bình thường |
| Lỗi nội tại đã được xác định là không thể phục hồi | Không thể hoàn tất nếu đang startup | Không đạt | Không đạt nếu endpoint còn trả lời được |
| Event loop bị kẹt và endpoint không được phục vụ | Không suy ra từ cờ cũ | Không có phản hồi kịp hạn | Timeout là bằng chứng bên ngoài, không có JSON để đọc |

Bảng là **chính sách thiết kế của ví dụ**, không phải mọi ứng dụng đều phải coi kho dữ liệu là điều kiện toàn cục. Một API tra cứu có bản sao dữ liệu cục bộ hợp lệ có thể tiếp tục phục vụ khi nguồn cập nhật lỗi. Khi đó cần định nghĩa rõ tuổi dữ liệu cho phép và phần chức năng vẫn cam kết.

### 2.2. Chuyển trạng thái quan trọng hơn một ảnh chụp xanh

```mermaid
flowchart TD
    init["Khởi tạo tài nguyên bắt buộc"] -->|"Khởi tạo xong"| wait["Chờ bằng chứng phụ thuộc"]
    wait -->|"Tốt và còn mới"| ready["Nhận việc mới"]
    ready -->|"Lỗi hoặc hết hạn"| wait
    wait -->|"Bắt đầu drain"| drain["Không nhận việc mới"]
    ready -->|"Bắt đầu drain"| drain
    init -->|"Lỗi nội tại không phục hồi"| fatal["Thay thế theo chính sách"]
    wait -->|"Lỗi nội tại không phục hồi"| fatal
    ready -->|"Lỗi nội tại không phục hồi"| fatal
    drain --> finish["Hoàn tất công việc trong hạn"]
    finish --> close["Đóng tài nguyên rồi thoát"]
```

Từ lúc bắt đầu drain, không được bật readiness trở lại chỉ vì một lần kiểm tra kho dữ liệu thành công. Cờ dừng phải có ưu tiên cao hơn kết quả phụ thuộc. Tương tự, một lỗi nội tại nghiêm trọng không được “chữa” bằng việc một phép kiểm tra mạng ngẫu nhiên thành công.

Startup là dấu mốc khởi tạo, không phải readiness được đổi tên. Sau khi khởi tạo hoàn tất, lỗi kho dữ liệu phát sinh về sau không làm ứng dụng “chưa từng khởi động”.

## 3. Chọn bằng chứng và giới hạn của từng phép kiểm tra

### 3.1. Readiness phải kiểm tra hợp đồng phục vụ

“Có đối tượng connection pool” chỉ chứng minh đối tượng đã được tạo. “Mở được kết nối” vẫn chưa chứng minh phiên bản lược đồ phù hợp hoặc tài khoản có quyền cần thiết. Tuy nhiên, thực hiện toàn bộ nghiệp vụ tạo đơn trong health check cũng không phù hợp: vừa tốn tài nguyên, vừa gây tác dụng phụ.

Với Sổ đơn nội bộ, nhóm đặt chính sách minh họa:

| Thành phần | Điều kiện liên quan | Tín hiệu dùng để quyết định |
| --- | --- | --- |
| Khởi tạo cục bộ | Cấu hình hợp lệ, tài nguyên bắt buộc đã tạo | Cờ hoàn tất khởi tạo, chỉ đặt sau khi thành công |
| Kho dữ liệu của API | Khả năng truy cập tối thiểu cần cho hợp đồng API | Kết quả kiểm tra chỉ đọc, có hạn chót, cùng cấu hình tài nguyên mà API sử dụng |
| Tương thích lược đồ | Phiên bản ứng dụng làm việc được với lược đồ hiện tại | Bằng chứng tương thích riêng, không thực hiện migration trong endpoint |
| Email | Không chặn việc nhận đơn đã lưu bền vững | Cảnh báo chức năng bổ sung, không chặn readiness API |
| Drain | Đã quyết định rút bản sao khỏi phục vụ | Chặn readiness ngay, không cần hỏi phụ thuộc |

Bài không cài đặt phép kiểm tra kho dữ liệu. Các mẫu bên dưới nhận **kết quả giả định đã có**. Trong thiết kế thực, phép kiểm tra phải được chủ hệ thống xác định theo driver, cách dùng pool và yêu cầu nhất quán của chính ứng dụng. Không tự suy diễn rằng một truy vấn đơn giản đủ chứng minh toàn bộ nghiệp vụ sẽ thành công.

Readiness là dự đoán có giới hạn về việc nhận công việc mới, không phải bảo đảm mọi yêu cầu kế tiếp đều thành công. Trạng thái có thể thay đổi ngay sau khi kiểm tra; timeout, xử lý lỗi và tính an toàn khi thử lại của nghiệp vụ vẫn cần thiết.

### 3.2. Liveness không nên là bản đồ mọi phụ thuộc

Trong ví dụ này, endpoint liveness chỉ dựa vào khả năng xử lý đường dẫn điều khiển của tiến trình và cờ lỗi nội tại đã được xác nhận. Nó không truy cập kho dữ liệu, email hoặc dịch vụ khác.

Một endpoint trả lời nhẹ có giới hạn: nó chứng minh đường xử lý ấy đang chạy, không chứng minh mọi background task đều còn hoạt động. Nếu một tác vụ bắt buộc có thể dừng âm thầm, cần giám sát tiến độ của chính tác vụ đó. Chỉ coi mất tiến độ là lỗi liveness khi đã xác định được:

- Tác vụ có nghĩa vụ tiến hành hoạt động trong khoảng đó, không phải đang chờ việc hợp lệ.
- Dấu hiệu được cập nhật từ phần thực sự làm việc, không phải một timer độc lập luôn chạy.
- Khoảng chờ bình thường, tải cao và thời gian chờ có giới hạn đã được tính đến.
- Restart là hành động phục hồi hợp lý đối với lỗi này.

Không dùng “không có đơn mới trong năm phút” để suy ra worker chết. Worker có thể đang rảnh. Cũng không dùng HTTP handler tự cập nhật heartbeat mỗi lần được hỏi rồi coi heartbeat ấy là bằng chứng worker nghiệp vụ đang tiến bộ.

### 3.3. Kết quả cũ phải tự hết giá trị

Một snapshot sức khỏe nên có ít nhất:

- Kết quả quan sát gần nhất: tốt, lỗi hoặc chưa biết.
- Thời điểm hoàn tất quan sát.
- Quy tắc hết hạn.
- Phạm vi tài nguyên/worker mà quan sát đại diện.

Lần kiểm tra mới thất bại phải thay thế kết quả tốt cũ; không chỉ lưu `last_success` rồi che giấu các lỗi mới. Nếu bộ thu thập bị dừng, snapshot tốt cũ phải hết hạn. “Chưa kiểm tra” cũng không được mặc định thành “đã đạt”. Đây là cách **không nhận việc khi thiếu bằng chứng cần thiết**, chứ không phải lý do restart mọi tiến trình thiếu dữ liệu.

Với tuổi mẫu trong cùng một phiên chạy, dùng khoảng chênh đồng hồ đơn điệu thay vì giờ lịch. `time.monotonic()` không bị điều chỉnh bởi cập nhật đồng hồ hệ thống; chỉ chênh lệch giữa các lần đọc có ý nghĩa. Không lưu mốc này như timestamp lịch sử để dùng sau khi máy/phiên chạy thay đổi. [Tài liệu `time.monotonic()` của Python 3.11](https://docs.python.org/3.11/library/time.html#time.monotonic).

### 3.4. Endpoint không được biến thành tải bổ sung đáng kể

Thiết kế đọc snapshot tách hai trách nhiệm:

```text
Nguồn bằng chứng có giới hạn -> snapshot mới nhất -> hàm quyết định thuần
                                                        |
                                                        v
                                                mã trạng thái HTTP
```

Endpoint đọc dữ liệu đã có, không tạo một lượt kiểm tra phụ thuộc mới theo mỗi yêu cầu. Bộ thu thập riêng cần giới hạn số tác vụ đồng thời, hạn chót cho mỗi lần kiểm tra và khả năng dừng. Không để lần kiểm tra mới chồng vô hạn lên lần cũ chưa kết thúc.

Ví dụ chính sách giả định: mỗi hai giây có tối đa một lần thu thập, ngân sách mỗi lần 0,4 giây, kết quả tốt hết hạn sau năm giây. Các số này chỉ phục vụ bài đọc, không phải giá trị mặc định cho mọi hệ thống. Nếu thao tác thực tế không hủy được khi timeout, cần giới hạn ở chính driver và tài nguyên thực thi; chỉ bỏ chờ ở tầng gọi chưa chứng minh công việc nền đã dừng.

Nếu có nhiều bản sao, lịch kiểm tra nên tránh đồng bộ tuyệt đối. Nếu cần kết quả tổng hợp, chỉ có số phụ thuộc cố định đã được phê duyệt; không cho tham số yêu cầu chỉ định đích kiểm tra, URL, host hay câu lệnh tùy ý.

## 4. Sản phẩm mẫu: mô hình Python thuần để quyết định sức khỏe

**Kịch bản đầu-cuối:** nhóm Sổ đơn nội bộ cần duyệt chính sách sức khỏe của một worker API trước khi tích hợp vào máy chủ. Đầu vào chuẩn là worker đã khởi tạo, không drain, không lỗi nội tại; mẫu database tốt hoàn tất tại giây giả lập 99, đánh giá tại giây 100. Sau đó nhóm đối chiếu thêm các ca độc lập về hết hạn, thiếu mẫu và dừng có kiểm soát. Email không thuộc hợp đồng readiness API.

**Sản phẩm bàn giao** gồm hai khối Python liên tiếp trong mục này, dùng chung một mô-đun: mô hình quyết định, bộ 10 fixture hữu hạn và hàm tạo báo cáo mã HTTP. Luồng dữ liệu là trạng thái giả lập → ba quyết định → bộ chuyển HTTP → bảng kỳ vọng bên dưới. Đây là hiện vật ngoại tuyến để đọc và tự đối chiếu, không phải ứng dụng web hay yêu cầu thực thi mã.

Đoạn mã sau không khởi động web server, không đọc biến môi trường và không thực hiện I/O. Nó mô hình hóa một worker API có đúng một phụ thuộc bắt buộc. `fatal_local` không có nghĩa “đã từng có exception”; nó biểu thị lỗi nội tại không thể tiếp tục theo chính sách đã xác định.

```python
from dataclasses import dataclass
from enum import Enum
from math import isfinite


class Observation(Enum):
    OK = "ok"
    FAILED = "failed"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class DependencySample:
    outcome: Observation
    completed_at: float


@dataclass(frozen=True)
class RuntimeState:
    initialized: bool = False
    draining: bool = False
    fatal_local: bool = False
    database: DependencySample | None = None


@dataclass(frozen=True)
class Decision:
    accepted: bool
    reason: str


MAX_SAMPLE_AGE = 5.0  # giây; chính sách minh họa, không phải mặc định nền tảng


def startup(state: RuntimeState) -> Decision:
    if state.fatal_local:
        return Decision(False, "local_fatal")
    if not state.initialized:
        return Decision(False, "initializing")
    return Decision(True, "started")


def liveness(state: RuntimeState) -> Decision:
    # Endpoint chỉ có thể trả kết quả nếu đường xử lý còn được thực thi.
    # Không đưa sức khỏe database vào quyết định thay thế tiến trình.
    if state.fatal_local:
        return Decision(False, "local_fatal")
    return Decision(True, "live")


def readiness(state: RuntimeState, now: float) -> Decision:
    if state.fatal_local:
        return Decision(False, "local_fatal")
    if state.draining:
        return Decision(False, "draining")
    if not state.initialized:
        return Decision(False, "initializing")

    sample = state.database
    if sample is None or sample.outcome is Observation.UNKNOWN:
        return Decision(False, "dependency_unknown")
    if not isfinite(now) or not isfinite(sample.completed_at):
        return Decision(False, "invalid_sample_time")

    age = now - sample.completed_at
    if age < 0.0 or age > MAX_SAMPLE_AGE:
        return Decision(False, "dependency_stale")
    if sample.outcome is not Observation.OK:
        return Decision(False, "dependency_failed")
    return Decision(True, "ready")


def as_http(decision: Decision) -> tuple[int, dict[str, str], bytes]:
    status = 200 if decision.accepted else 503
    body = b'{"status":"ok"}' if decision.accepted else b'{"status":"unavailable"}'
    headers = {
        "Content-Type": "application/json",
        "Cache-Control": "no-store",
    }
    return status, headers, body
```

**Phân tích thiết kế và các ranh giới cần kiểm chứng:**

1. Readiness không đạt trước khi khởi tạo xong, ngay cả khi vô tình đã có mẫu database tốt.
2. `draining` ưu tiên trước mọi kết quả database. Mẫu mới không thể tự hủy quyết định drain.
3. Tuổi bằng đúng năm giây vẫn được chấp nhận trong chính sách này; lớn hơn năm giây thì không. Ranh giới phải được viết rõ để kiểm tra không mơ hồ.
4. Mẫu mang thời gian tương lai, `NaN` hoặc vô cực không trở thành bằng chứng sẵn sàng.
5. Liveness không phụ thuộc `initialized`: khi còn startup, kết quả này chưa dùng để thay thế bảo vệ startup. Sau startup, nó vẫn chỉ phản ánh điều kiện nội tại đã nêu.
6. Hàm `as_http()` thực sự đổi **mã trạng thái**, không chỉ đổi nội dung JSON. Endpoint trả `200` kèm `{"status":"unavailable"}` không đáp ứng hợp đồng của bài.
7. `reason` là mã cố định dùng cho ghi nhận nội bộ; response tối thiểu không chứa chi tiết phụ thuộc.

Các lớp trên giả định dữ liệu được tạo bởi mã nội bộ đã kiểm soát kiểu, không phải mô hình nhận JSON tùy ý từ người dùng. Trường thời gian được kiểm tra vì dễ tạo lỗi quyết định, nhưng đây không phải thư viện kiểm tra mọi đầu vào không tin cậy.

### 4.1. Fixture hữu hạn, không cần hệ thống bên ngoài

Ở dưới, mọi thời điểm là giây giả lập trong cùng một trục thời gian; không phải timestamp thật. Mỗi hàng là một tình huống độc lập, không cộng dồn trạng thái giữa các hàng. Tuple kỳ vọng có thứ tự **startup, liveness, readiness**, với `True` tương ứng `200` qua `as_http()`.

```python
from dataclasses import replace


BASE = RuntimeState(
    initialized=True,
    database=DependencySample(Observation.OK, completed_at=99.0),
)

# (tên, trạng thái, thời điểm đánh giá, kỳ vọng ba quyết định)
FIXTURES = (
    ("initializing", RuntimeState(), 100.0, (False, True, False)),
    ("steady", BASE, 100.0, (True, True, True)),
    ("exact_age_limit", BASE, 104.0, (True, True, True)),
    ("expired", BASE, 104.1, (True, True, False)),
    (
        "database_failed",
        replace(BASE, database=DependencySample(Observation.FAILED, 99.5)),
        100.0,
        (True, True, False),
    ),
    (
        "database_unknown",
        replace(BASE, database=DependencySample(Observation.UNKNOWN, 99.5)),
        100.0,
        (True, True, False),
    ),
    ("draining", replace(BASE, draining=True), 100.0, (True, True, False)),
    ("fatal", replace(BASE, fatal_local=True), 100.0, (False, False, False)),
    (
        "future_time",
        replace(BASE, database=DependencySample(Observation.OK, 101.0)),
        100.0,
        (True, True, False),
    ),
    (
        "no_observation",
        replace(BASE, database=None),
        100.0,
        (True, True, False),
    ),
)


def inspect_fixture(
    fixture: tuple[str, RuntimeState, float, tuple[bool, bool, bool]],
) -> tuple[str, tuple[bool, bool, bool], tuple[bool, bool, bool]]:
    name, state, now, expected = fixture
    actual = (
        startup(state).accepted,
        liveness(state).accepted,
        readiness(state, now).accepted,
    )
    return name, actual, expected


def fixture_http_report() -> list[tuple[str, int, int, int]]:
    # Chỉ duyệt đúng 10 fixture trong bộ nhớ, không có I/O hay đích bên ngoài.
    return [
        (
            name,
            as_http(startup(state))[0],
            as_http(liveness(state))[0],
            as_http(readiness(state, now))[0],
        )
        for name, state, now, _expected in FIXTURES
    ]
```

**Đầu ra kỳ vọng của báo cáo**, suy ra tĩnh từ mã, không phải kết quả chạy dịch vụ:

| Fixture độc lập | Startup HTTP | Liveness HTTP | Readiness HTTP |
| --- | --- | --- | --- |
| `initializing` | 503 | 200 | 503 |
| `steady` | 200 | 200 | 200 |
| `exact_age_limit` | 200 | 200 | 200 |
| `expired` | 200 | 200 | 503 |
| `database_failed` | 200 | 200 | 503 |
| `database_unknown` | 200 | 200 | 503 |
| `draining` | 200 | 200 | 503 |
| `fatal` | 503 | 503 | 503 |
| `future_time` | 200 | 200 | 503 |
| `no_observation` | 200 | 200 | 503 |

Mỗi mã `200` đi cùng body `{"status":"ok"}`, mỗi mã `503` đi cùng body `{"status":"unavailable"}`; cả hai có `Cache-Control: no-store`. Ca biên `expired` không làm liveness xấu: loại bản sao khỏi nhận việc mới là hành động phù hợp hơn restart khi chỉ thiếu bằng chứng database còn mới.

Đây là dữ liệu và hàm đối chiếu ngoại tuyến, không có lệnh chạy hay vòng lặp gửi yêu cầu. Có thể đọc từng hàng và suy ra kết quả bằng điều kiện trong hàm.

Chẳng hạn, `exact_age_limit` có tuổi mẫu `104 - 99 = 5` nên readiness đạt. Hàng `expired` có tuổi `104,1 - 99 = 5,1` nên readiness không đạt nhưng liveness vẫn đạt. Hàng `future_time` bị loại vì tuổi âm, không phải vì database báo lỗi. Với `fatal`, startup trả không đạt theo mô hình hiện tại; startup probe đã thành công trước đó không tự chạy lại vì giá trị endpoint về sau thay đổi.

Mô hình không nhận cờ `email_ok`: đó là chủ ý để chính sách API không vô tình bị ràng buộc vào email. Với worker gửi thông báo, cần một mô hình vai trò riêng thay vì thêm mọi phụ thuộc vào `RuntimeState` của API.

## 5. Gắn chính sách với máy chủ WSGI hoặc ASGI

Các hàm thuần chưa phải ứng dụng web hoàn chỉnh. Lớp tích hợp của framework chỉ nên:

1. Đọc một snapshot nhất quán của worker hiện tại.
2. Lấy thời điểm đơn điệu hiện tại cho readiness.
3. Gọi đúng hàm cho đường dẫn cố định.
4. Chuyển `Decision` thành response với mã trạng thái tương ứng.

Hợp đồng đường dẫn do ví dụ chọn:

| Đường dẫn nội bộ | Hàm quyết định | Không được làm trong handler |
| --- | --- | --- |
| `/health/startup` | `startup(state)` | Khởi tạo tài nguyên lại sau mỗi yêu cầu |
| `/health/live` | `liveness(state)` | Chờ database, email hoặc kiểm tra toàn bộ hệ thống |
| `/health/ready` | `readiness(state, now)` | Sửa dữ liệu nghiệp vụ, migration, gọi chuỗi dịch vụ |

Đây là quy ước của ứng dụng, không phải tên endpoint có ý nghĩa đặc biệt với Python hoặc Kubernetes. Framework có thể có middleware xác thực, đổi dấu gạch chéo hoặc chuyển hướng HTTPS; cần thiết kế để đường dẫn sức khỏe nội bộ trả trực tiếp đúng mã, không bị trang đăng nhập hay trang tĩnh thay thế.

### 5.1. Khởi tạo là một phần của chính sách, không phải việc của probe

Trong ASGI Lifespan 2.0, máy chủ chờ `lifespan.startup.complete` trước khi xử lý kết nối. Lifespan diễn ra theo event loop, bao gồm từng tiến trình khi chạy nhiều process. Nếu tự triển khai protocol, thông báo `lifespan.startup.failed` có ý nghĩa báo khởi tạo thất bại; không coi mọi exception tùy tiện là tương đương thông báo này. [Đặc tả ASGI Lifespan 2.0](https://asgi.readthedocs.io/en/stable/specs/lifespan.html).

Hệ quả thiết kế:

- Trong lúc ứng dụng còn ở pha lifespan startup, health endpoint có thể chưa phục vụ được. Startup probe cần cho phép giai đoạn này bằng ngân sách phù hợp, không giả định endpoint sẽ trả JSON “đang khởi tạo”.
- Đặt `initialized=True` sau khi tài nguyên bắt buộc đã sẵn sàng, không đặt ở đầu hàm khởi tạo.
- Nếu có bước làm nóng không bắt buộc hoàn thành trong lifespan, để readiness phản ánh rõ điều kiện còn thiếu sau khi máy chủ bắt đầu nhận kết nối.
- Khởi tạo không nên đợi vô hạn một phụ thuộc đang lỗi. Cần phân biệt lỗi cấu hình chắc chắn không thể phục hồi với lỗi tạm thời có thể chờ trong ngân sách hữu hạn.

Với WSGI, dùng cơ chế khởi tạo worker và dừng worker được máy chủ/framework đã chọn hỗ trợ. Không sao chép tên hook hoặc giả định thứ tự sự kiện của ASGI sang WSGI. Bài không dựa vào tham số dòng lệnh hay hook riêng của một phiên bản máy chủ cụ thể.

### 5.2. Nhiều worker không chia sẻ một biến toàn cục Python

Nếu một container có bốn worker, một yêu cầu health có thể chỉ tới một worker. Kết quả của worker tốt không chứng minh ba worker còn lại tốt. Một đối tượng toàn cục ở bộ nhớ Python cũng không tự trở thành kho trạng thái dùng chung cho các process.

Có hai hướng thiết kế để cân nhắc:

- Dùng đơn vị triển khai có phạm vi sức khỏe rõ, chẳng hạn một worker ứng dụng cho mỗi container khi kiến trúc cho phép.
- Hoặc định nghĩa cơ chế giám sát/tổng hợp biết được từng worker, tuổi bằng chứng và xử lý worker mất dấu.

Không mặc định một worker khỏe đủ đại diện cả container. Cũng không dùng một file “ready” còn sót lại từ lần chạy trước mà không gắn nó với vòng đời hiện tại.

Khi bộ thu thập và handler ở các thread khác nhau, cần cơ chế công bố snapshot nhất quán phù hợp với mô hình đồng thời. Không đọc từng cờ rời rạc rồi ghép các giá trị thuộc hai thời điểm khác nhau. `frozen=True` trong ví dụ ngăn sửa từng trường của đối tượng; nó không tự cung cấp khóa, giao thức công bố hay đồng bộ liên tiến trình.

### 5.3. Drain phải xảy ra đủ sớm

Trình tự mong muốn ở cấp ứng dụng:

```text
quyết định dừng có kiểm soát
  -> đánh dấu draining
  -> ngừng nhận công việc mới theo cơ chế điều phối
  -> hoàn tất hoặc kết thúc có kiểm soát công việc đang làm trong hạn
  -> đóng pool, client và tài nguyên
  -> thoát tiến trình
```

Không chờ đến lúc đã đóng pool rồi mới đổi readiness. Nhưng cũng không giả định đổi readiness lập tức dừng mọi yêu cầu: cập nhật phía phân phối có độ trễ, còn kết nối đang tồn tại có thể vẫn có công việc. Cần phối hợp chính sách nhận việc, deadline của yêu cầu và ngân sách dừng.

Đặc biệt, trong ASGI, `lifespan.shutdown` được gửi sau giai đoạn ngừng nhận và đóng các kết nối đang hoạt động theo đặc tả. Vì vậy, đặt cờ drain chỉ trong cleanup của lifespan không phải cách tổng quát để báo sớm trước khi rút khỏi phục vụ. Điểm kích hoạt drain phải phù hợp với cơ chế dừng thực tế của máy chủ và bộ điều phối; không mở một endpoint công khai cho phép người ngoài đổi trạng thái này.

Một worker nền còn cần ngừng lấy công việc mới, xử lý quyền sở hữu công việc và khả năng thử lại. Readiness HTTP của API không thay thế được quy trình dừng consumer hàng đợi.

## 6. Đọc một cấu hình probe theo hậu quả thực tế

Đoạn dưới chỉ biểu diễn các trường liên quan trong Pod template của dịch vụ giả định do nhóm sở hữu. Nó **không phải manifest đầy đủ**, không có image hay lệnh triển khai và không dùng để chạy bài thực hành.

```yaml
# Trích phần spec.template của một workload giả định.
# Chỉ để đối chiếu chính sách, không áp dụng lên cluster.
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: owned-orders-api
      ports:
        - name: http
          containerPort: 8080
      startupProbe:
        httpGet:
          path: /health/startup
          port: http
        periodSeconds: 2
        timeoutSeconds: 1
        failureThreshold: 30
        successThreshold: 1
      readinessProbe:
        httpGet:
          path: /health/ready
          port: http
        periodSeconds: 3
        timeoutSeconds: 1
        failureThreshold: 2
        successThreshold: 2
      livenessProbe:
        httpGet:
          path: /health/live
          port: http
        periodSeconds: 10
        timeoutSeconds: 1
        failureThreshold: 3
        successThreshold: 1
```

Ở đây, `periodSeconds` là khoảng kiểm tra, `timeoutSeconds` là hạn chờ của một probe, còn hai threshold đếm kết quả liên tiếp. `successThreshold` phải bằng một với startup và liveness. Các trường được đối chiếu ở [mục Configure Probes của Kubernetes 1.33](https://raw.githubusercontent.com/kubernetes/website/release-1.33/content/en/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes.md#configure-probes).

Các con số là lựa chọn minh họa với ba dụng ý khác nhau:

- **Startup:** ngân sách danh nghĩa khoảng `30 × 2 = 60` giây cho khởi tạo. Nếu giả định khởi tạo cần 38 giây, cấu hình có phần đệm danh nghĩa 22 giây. Đây là phép tính hoạch định, không bảo đảm chính xác thời điểm container bị dừng.
- **Readiness:** phản ứng nhanh hơn liveness, đồng thời yêu cầu hai lần tốt liên tiếp để quay lại nhận việc. Đây là một lớp chống dao động, không thay cho TTL của snapshot.
- **Liveness:** khoan dung hơn với gián đoạn ngắn của đường điều khiển. Mốc `3 × 10` giây là thang thời gian ước lượng, không phải lời hứa “luôn restart đúng sau 30 giây”.

Thời gian thực tế còn phụ thuộc vị trí sự cố trong chu kỳ, thời gian một lần kiểm tra, lập lịch và quá trình dừng. `terminationGracePeriodSeconds: 45` là ngân sách dừng ở Pod trong ví dụ, không phải thời gian phát hiện lỗi. Thời gian drain, hoàn tất yêu cầu và cleanup phải nằm trong ngân sách đã phân bổ, không được cộng thêm tùy ý ngoài hạn.

Kubernetes xem phản hồi HTTP từ `200` đến dưới `400` là thành công. Vì thế, hợp đồng của bài chủ động chỉ dùng `200` và `503`, tránh redirect hoặc trang đăng nhập làm sai nghĩa. Cơ chế HTTP probe và quy tắc mã trạng thái được mô tả trong [tài liệu probe chính thức](https://kubernetes.io/docs/concepts/workloads/pods/probes/#check-mechanisms).

Readiness điều khiển việc chọn backend cho luồng qua Service phù hợp; nó không phải tường lửa và không hủy mọi kết nối đang có. Không dùng readiness để kiểm soát quyền truy cập. [Phạm vi tác động của readiness trong Kubernetes](https://kubernetes.io/docs/concepts/workloads/pods/probes/#when-should-you-use-a-readiness-probe).

### 6.1. Có nhiều lớp trễ, không chỉ `periodSeconds`

Giả sử snapshot tốt hoàn tất tại `t=100`, bộ thu thập sau đó không công bố thêm kết quả. TTL năm giây khiến hàm readiness không đạt khi `t > 105`, dù trạng thái cũ vẫn là `OK`.

Một lịch quan sát **giả lập cố định**:

| Thời điểm | Tuổi snapshot | Kết quả endpoint readiness | Số lần xấu liên tiếp | Trạng thái điều phối giả định |
| --- | --- | --- | --- | --- |
| 103 | 3 giây | `200` | 0 | Đang cho nhận việc |
| 106 | 6 giây | `503` | 1 | Chưa chạm ngưỡng hai lần xấu |
| 109 | 9 giây | `503` | 2 | Bắt đầu quyết định loại khỏi nhóm nhận việc |

Endpoint bắt đầu báo không sẵn sàng trước khi bộ điều phối hoàn tất thay đổi luồng. Đến `t=109`, đã qua chín giây kể từ bằng chứng tốt cuối, chưa tính độ trễ cập nhật phía phân phối. Đây là lý do phải xét cả tuổi snapshot lẫn lịch probe. Nếu kiểm tra mới công bố lỗi ngay tại `t=102`, không cần đợi TTL hết để hàm readiness trả xấu.

Bảng dùng thời điểm đã cho, không khẳng định kubelet luôn kiểm tra chính xác vào các mốc ấy. Khi container chưa Ready, readiness probe còn có thể chạy khác nhịp `periodSeconds`; không dựa vào lịch danh nghĩa như một đồng hồ thời gian thực cứng. [Quy tắc thời gian probe trong Kubernetes](https://kubernetes.io/docs/concepts/workloads/pods/probes/#configuration-fields).

### 6.2. Tránh dao động mà không che giấu lỗi

Hai tầng chống dao động cần được phân biệt:

- Chính sách ứng dụng quyết định snapshot nào còn đủ giá trị và phụ thuộc nào cần thiết.
- Bộ điều phối đếm số kết quả liên tiếp trước khi thay đổi trạng thái nhận việc.

Nếu thêm nhiều lớp “chờ thêm ba lần” ở cả bộ thu thập, evaluator và probe, thời gian phát hiện có thể dài ngoài dự kiến. Hãy ghi lại tổng ngân sách thay vì chỉnh từng tham số độc lập.

Readiness theo tải cũng cần cẩn trọng. Loại một bản sao khi nó hơi bận có thể đẩy tải sang các bản sao còn lại và khiến chúng cùng rời khỏi phục vụ. Dùng giới hạn đồng thời, hàng đợi hữu hạn và từ chối quá tải có chủ đích cho bài toán điều tiết tải; không biến một ngưỡng CPU tùy ý thành lệnh restart.

## 7. Khả năng quan sát

Health endpoint dành cho quyết định điều khiển nên ngắn, ổn định và rẻ. Thông tin chẩn đoán chi tiết thuộc hệ thống quan sát có kiểm soát truy cập.

Nên ghi nhận riêng:

- Số lần đổi trạng thái readiness và mã lý do có tập giá trị hữu hạn.
- Tuổi snapshot, thời lượng thu thập và số lần kiểm tra hết hạn.
- Lỗi khởi tạo, lý do thoát và số lần restart.
- Thời gian từ bắt đầu drain tới hoàn tất công việc và đóng tài nguyên.
- Tỷ lệ thành công, độ trễ của yêu cầu nghiệp vụ và độ tuổi công việc chờ.

Không ghi mật khẩu, URL chứa thông tin xác thực, chuỗi kết nối, dữ liệu khách hàng hoặc toàn bộ exception vào response health. Không lấy request ID, nội dung lỗi tự do hay tên khách hàng làm nhãn metric. Việc probe thường xuyên không phải lý do để ghi một dòng log chi tiết cho mọi lần thành công; ưu tiên chuyển trạng thái và tổng hợp.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Liveness xanh nhưng người dùng gặp lỗi, rồi kết luận “probe vô dụng” | Liveness chỉ xét đường điều khiển và lỗi nội tại; nhầm nó với chất lượng nghiệp vụ khiến lỗi phục vụ bị bỏ sót | Giữ liveness hẹp; đối chiếu readiness theo hợp đồng và tỷ lệ lỗi, độ trễ nghiệp vụ riêng |
| Database lỗi làm API liên tục restart, rồi giảm ngưỡng liveness | Đưa phụ thuộc bên ngoài vào liveness tạo vòng restart không sửa được database, còn làm giảm năng lực phục vụ | Bỏ điều kiện database khỏi liveness; dùng mẫu database có hạn dùng để quyết định readiness |
| Readiness vẫn xanh sau khi bộ thu thập dừng | Chỉ giữ `last_success` hoặc `OK` mà không kiểm tra tuổi khiến bằng chứng cũ có hiệu lực vô hạn | Công bố cả lần lỗi mới nhất; trả không sẵn sàng cho mẫu thiếu, chưa biết hoặc tuổi lớn hơn 5 giây theo chính sách ví dụ |
| Chỉ một worker trả health thành công nhưng coi cả container khỏe | Biến toàn cục không chia sẻ giữa process; worker hỏng có thể bị che bởi worker tốt | Chọn phạm vi một worker cho một đơn vị sức khỏe, hoặc tổng hợp bằng chứng mới của từng worker và xử lý worker mất dấu |
| Readiness luân phiên xanh/đỏ khi tải tăng, chỉ giảm chu kỳ probe | Loại bản sao theo ngưỡng tải tùy ý đẩy việc sang bản sao khác; handler tốn kém còn khuếch đại tải | Giới hạn đồng thời và hàng đợi hữu hạn; giữ handler đọc snapshot, phối hợp threshold liên tiếp với tổng ngân sách phát hiện |
| Startup thất bại lặp lại, chỉ tăng ngưỡng đến khi xanh | Có thể đang che cấu hình/lược đồ sai hoặc bước treo, không phải khởi tạo chậm hợp lệ | Phân loại lỗi và đối chiếu tiến độ, thời gian khởi tạo hợp lệ; chỉ tăng ngân sách hữu hạn khi có bằng chứng |
| Đã đóng pool mới đổi readiness, hoặc mong drain hủy ngay mọi yêu cầu | Báo rút khỏi phục vụ quá muộn; điều phối có độ trễ và kết nối cũ vẫn còn, nên yêu cầu đang làm có thể lỗi | Đánh dấu drain trước khi đóng tài nguyên; ngừng nhận việc mới và hoàn tất việc đang làm trong ngân sách dừng |
| Endpoint trả `200` nhưng body báo lỗi, hoặc chuyển tới trang đăng nhập | Consumer có thể chỉ đọc mã HTTP; phản hồi thành công hay redirect che mất tình trạng không sẵn sàng | Dùng `as_http()` để ánh xạ đạt → `200`, không đạt → `503`; giữ đường nội bộ trả trực tiếp, body tối thiểu và `no-store` |

Các bước đọc ở đây dùng dữ liệu giả lập hoặc hồ sơ vận hành đã được cấp cho người xem. Bài không yêu cầu tự dò hệ thống, gọi đích thật hay cố tạo lỗi để tái hiện triệu chứng.

Một lỗi liveness thật cũng không miễn trừ việc tìm nguyên nhân. Restart là cơ chế phục hồi ngắn hạn; nếu lỗi lặp lại, cần bằng chứng về tiến trình, tài nguyên và đường xử lý. Không tăng timeout hoặc tắt probe chỉ để làm biến mất cảnh báo mà chưa hiểu hành động đang bị thay đổi.

## Bài thực hành

Dùng chính sách của Sổ đơn nội bộ và các tham số đã nêu. Mỗi bài độc lập; nếu không nêu khác, API đã khởi tạo xong, không drain và không có lỗi nội tại. Chỉ suy luận trên dữ liệu cho sẵn, không chạy mã, gọi đích thật hay chỉnh môi trường.

**1. Đọc tín hiệu theo vai trò**

API đã khởi tạo xong, không drain, không có lỗi nội tại. Mẫu database tốt có tuổi hai giây. Worker gửi email đang báo lỗi gửi, nhưng đơn mới vẫn được lưu bền vững và chấp nhận theo hợp đồng API. Xác định liveness/readiness API. Nêu tín hiệu cần theo dõi thêm để không bỏ qua sự cố email.

**2. Mẫu tốt không được giữ vô hạn**

Mẫu tốt hoàn tất tại giây 40. Bộ thu thập chưa có kết quả mới. Đánh giá readiness tại giây 45 và 45,01. Vì sao không nên chỉ kiểm tra `outcome == OK`?

**3. Ưu tiên drain**

Tại giây 70, trạng thái `draining=True`. Tại giây 71, mẫu database mới tốt được công bố. Không có lỗi nội tại. Liệu readiness có được bật lại không? Liveness có cần xấu chỉ để tránh nhận công việc mới không?

**4. Ngưỡng liên tiếp**

Startup đã đạt, liveness luôn đạt. Readiness đang ở trạng thái cho nhận việc, `failureThreshold=2`, `successThreshold=2`. Đọc chuỗi kết quả endpoint sau theo thứ tự: `503, 503, 200, 503, 200, 200`. Sau kết quả nào bản sao bị loại khỏi nhóm nhận việc? Sau kết quả nào nó đủ điều kiện quay lại? Bỏ qua độ trễ cập nhật phân phối trong câu này.

**5. Lập ngân sách khởi động**

Một giả định khác cho cùng bài đọc: bước khởi tạo bắt buộc có thể cần 75 giây trong điều kiện chậm hợp lệ. Cấu hình startup danh nghĩa 60 giây phía trên có phù hợp không? Cần những bằng chứng gì trước khi đổi cấu hình?

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>


**1.** Liveness đạt, readiness API đạt. Lỗi email phải xuất hiện ở tín hiệu của worker, tuổi công việc chờ và tỷ lệ gửi thất bại; không được che giấu vì readiness API xanh. Nếu hợp đồng API yêu cầu gửi email đồng bộ mới coi là thành công, kết luận phải được thiết kế lại theo hợp đồng đó, không dùng nguyên giả định bài.

**2.** Tại 45 giây, tuổi bằng năm nên đạt; tại 45,01 giây, tuổi lớn hơn năm nên không đạt. Chỉ nhìn `OK` sẽ khiến kết quả từ trước khi bộ thu thập dừng tiếp tục có hiệu lực vô hạn.

**3.** Readiness vẫn không đạt. Không có mẫu tốt nào tự hủy drain. Liveness vẫn đạt khi tiến trình đang hoàn tất dừng bình thường; dùng liveness xấu để đuổi yêu cầu có thể khiến cleanup bị cắt ngắn.

**4.** Sau kết quả thứ hai, có hai lần xấu liên tiếp nên không cho nhận việc. Kết quả thứ ba mới là một lần tốt. Kết quả thứ tư xóa chuỗi tốt ấy. Kết quả thứ năm và thứ sáu tạo thành hai lần tốt liên tiếp, nên chỉ sau kết quả thứ sáu mới đủ điều kiện quay lại. Một lần tốt xen giữa không bù được hai lần xấu ở thời điểm khác.

**5.** Ngân sách danh nghĩa 60 giây không bao phủ 75 giây. Cần hiểu phân bố thời gian khởi tạo đã đo hoặc được cung cấp, giới hạn trên hợp lệ, phần đệm và thời gian phát hiện lỗi mong muốn. Đồng thời phân biệt bước chậm có tiến độ với bước treo/lỗi cấu hình. Tăng ngân sách có thể hợp lý khi có căn cứ; tăng vô hạn không phải cách sửa khởi tạo.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mẫu database lỗi sau khi khởi tạo xong có thể làm readiness xấu nhưng không làm startup probe chạy lại?
2. Worker không có đơn mới trong năm phút có đủ bằng chứng để kết luận mất liveness không? Cần phân biệt điều gì?
3. Trong container có bốn worker, một phản hồi health thành công đại diện được cho phạm vi nào? Vì sao biến toàn cục Python không giải quyết việc tổng hợp?
4. Vì sao chỉ đặt cờ drain trong cleanup của ASGI lifespan có thể quá muộn để báo ngừng nhận việc mới?
5. Một health handler cứ kiểm tra database trực tiếp mỗi lần được gọi sẽ tạo rủi ro gì? Đọc snapshot có tự chứng minh mọi yêu cầu nghiệp vụ sẽ thành công không?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

**1.** Startup xác nhận dấu mốc khởi tạo ban đầu và startup probe ngừng sau khi thành công. Lỗi database về sau là điều kiện nhận việc hiện tại nên thuộc readiness; nó không đảo ngược việc đã khởi tạo.

**2.** Không đủ: worker có thể đang chờ việc hợp lệ. Cần bằng chứng tiến độ từ phần thực sự xử lý công việc, kèm nghĩa vụ phải tiến hành, hạn chờ hợp lệ và căn cứ restart có thể phục hồi lỗi; timer độc lập hoặc handler tự cập nhật heartbeat không chứng minh điều đó.

**3.** Trước hết nó chỉ chứng minh worker đã phục vụ phản hồi ấy theo chính sách của worker đó. Mỗi process có bộ nhớ riêng, nên biến toàn cục không tự thu thập trạng thái ba worker còn lại; phạm vi tổng hợp phải được thiết kế rõ với tuổi bằng chứng và ca mất dấu.

**4.** Theo ASGI Lifespan, shutdown được gửi sau giai đoạn ngừng nhận và đóng kết nối đang hoạt động. Do đó cần điểm kích hoạt drain sớm phù hợp cơ chế máy chủ/bộ điều phối; cleanup chỉ nên hoàn tất đóng tài nguyên trong hạn, không được coi là tín hiệu rút khỏi phục vụ sớm cho mọi triển khai.

**5.** Mỗi lần hỏi có thể sinh thêm I/O tới phụ thuộc đang chậm, gây chồng kiểm tra và tốn pool. Đọc snapshot tách chi phí đó khỏi handler, nhưng bộ thu thập vẫn phải có hạn chót, giới hạn đồng thời và TTL. Readiness chỉ là dự đoán từ bằng chứng còn giá trị, không thay timeout và xử lý lỗi nghiệp vụ vì tình trạng có thể đổi ngay sau quan sát.

</details>

## Checklist trước khi xuất bản

- [ ] Ba tín hiệu có quyết định và hành động riêng; response dùng đúng `200`/`503`, body tối thiểu và `Cache-Control: no-store`, không bị redirect thay thế.
- [ ] Cờ khởi tạo chỉ bật sau khi tài nguyên bắt buộc sẵn sàng; ngân sách startup hữu hạn bao phủ thời gian khởi tạo hợp lệ và phần đệm có căn cứ.
- [ ] Bảng đối chiếu phân biệt mẫu tốt tuổi đúng 5 giây với lớn hơn 5 giây; mẫu thiếu, chưa biết, lỗi, tương lai hoặc thời gian không hữu hạn không bật readiness.
- [ ] Drain không bị mẫu tốt mới hủy bỏ; trình tự ngừng nhận, hoàn tất việc và đóng tài nguyên có tổng ngân sách phù hợp 45 giây trong cấu hình minh họa.
- [ ] Liveness không gọi database/email; không xem worker rảnh hoặc một exception có thể phục hồi là bằng chứng lỗi nội tại buộc restart.
- [ ] Thiết kế thu thập giới hạn tối đa một lần đang chạy, ngân sách 0,4 giây, lịch danh nghĩa 2 giây và TTL 5 giây; có giới hạn tại tài nguyên nếu thao tác không hủy được.
- [ ] Cấu hình giữ `successThreshold=1` cho startup/liveness; chuỗi xấu/tốt liên tiếp của readiness được phân biệt với TTL và không bị diễn giải thành thời điểm cập nhật luồng chính xác.
- [ ] Phạm vi snapshot theo worker và cách công bố nhất quán được ghi rõ; báo cáo 10 fixture chỉ dùng dữ liệu giả lập, không chứa đích thật, thông tin xác thực hay dữ liệu khách hàng.

## Kết luận

Một thiết kế sức khỏe hữu ích nói đúng ba điều: **đã khởi tạo xong chưa, có nên nhận việc mới không, có cần thay thế tiến trình không**. Nó dùng bằng chứng có phạm vi và hạn dùng, không lấy sự cố của mọi phụ thuộc làm lý do restart, và không để một phản hồi HTTP xanh thay thế chất lượng phục vụ thật.

Khi đọc hoặc thiết kế một health check, hãy luôn đi hết chuỗi: **điều kiện thực tế → bằng chứng còn giá trị → quyết định → hành động của bộ điều khiển → hậu quả đối với công việc đang xử lý**. Nếu một mắt xích chưa rõ, endpoint có trả `200` cũng chưa làm chính sách vận hành trở nên đúng.

## Tài liệu tham khảo

- [Kubernetes 1.33 — Configure Liveness, Readiness and Startup Probes](https://raw.githubusercontent.com/kubernetes/website/release-1.33/content/en/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes.md)
  Tra cứu ngữ nghĩa ba probe, threshold liên tiếp, chu kỳ, timeout và hậu quả khi thất bại theo nhánh phiên bản dùng trong bài.
- [ASGI — Lifespan Protocol 2.0](https://asgi.readthedocs.io/en/stable/specs/lifespan.html)
  Tra cứu thứ tự startup/shutdown, thông báo hoàn tất hoặc thất bại và phạm vi vòng đời theo event loop.
- [Python 3.11 — `time.monotonic()`](https://docs.python.org/3.11/library/time.html#time.monotonic)
  Tra cứu đặc tính đồng hồ đơn điệu và cách dùng chênh lệch thời gian để tính tuổi snapshot trong cùng một phiên chạy.
