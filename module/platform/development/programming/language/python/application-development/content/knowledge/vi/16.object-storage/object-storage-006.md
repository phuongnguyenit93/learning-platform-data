# Kiểm thử upload, download, hết quyền, timeout và phục hồi bằng môi trường lưu trữ thử nghiệm được cấp quyền

> **Trọng tâm bài học:** Kiểm chứng upload, download và phục hồi bằng cả byte cuối cùng, bằng chứng toàn vẹn và trạng thái nghiệp vụ, không chỉ bằng việc lời gọi có báo lỗi hay không. **Nguyên tắc cốt lõi:** Timeout không chứng minh thao tác đã thất bại; chỉ công bố thành công sau khi xác minh, đồng thời dừng đúng giới hạn quyền và ngân sách thử.

## Mục tiêu học tập

- Thiết kế ma trận kiểm thử bao phủ upload, download, hết quyền và timeout trước hoặc sau khi ghi.
- Xây dựng fake có lịch lỗi xác định, dùng fixture vô hại và không phụ thuộc mạng.
- Kiểm chứng tính toàn vẹn, tính lặp an toàn và việc giữ nguyên kết quả cũ khi download bị ngắt.
- Phân loại lỗi quyền, lỗi tạm thời, xung đột và kết quả upload chưa xác định để chọn cách phục hồi phù hợp.
- Xác lập điều kiện chạy tích hợp được cấp quyền, giới hạn retry và quy tắc cleanup có thể kiểm tra trong CI.

Một lệnh upload không báo lỗi chưa chứng minh ứng dụng đã lưu đúng dữ liệu. Một lệnh upload bị timeout cũng chưa chứng minh dữ liệu chưa được lưu. Với ứng dụng Python, kiểm thử lưu trữ đối tượng cần xác minh cả **nội dung**, **quyền truy cập**, **trạng thái mà ứng dụng công bố** và **cách phục hồi khi không biết kết quả của lần gọi trước**.

Bài này xây dựng bộ kiểm thử phòng vệ cho lớp tích hợp lưu trữ của ứng dụng dòng lệnh, API web hoặc tác vụ nền. Toàn bộ ví dụ dùng byte giả, kho nhớ trong tiến trình và lỗi mô phỏng. Không gọi dịch vụ thật, không dùng thông tin đăng nhập, không thử vượt quyền và không tái hiện lỗ hổng. Khi bổ sung kiểm thử tích hợp, chỉ dùng môi trường thử nghiệm đã được chủ sở hữu cấp quyền, đúng bucket/container và đúng phạm vi thao tác được cho phép.

## 1. Xác định hợp đồng trước khi viết ca kiểm thử

Nên đặt một lớp adapter giữa nghiệp vụ và SDK lưu trữ:

```mermaid
flowchart TD
    A["CLI, API hoặc worker nền"] --> B["Dịch vụ tài liệu: kiểm tra và công bố kết quả"]
    B --> C["Storage adapter: hợp đồng thao tác và phân loại lỗi"]
    C --> D["Fake lưu trong bộ nhớ"]
    C --> E["SDK với cấu hình thử nghiệm riêng"]
    D --> F["Kiểm thử đơn vị: dữ liệu và lỗi mô phỏng"]
    E --> G["Kiểm thử tích hợp trong phạm vi được cấp quyền"]
```

Hợp đồng phải làm rõ những điểm sau:

- **Upload:** đối tượng nào được tạo, với byte nào, kích thước và checksum nào; có cho ghi đè không; khi nào được báo thành công.
- **Download:** lấy đúng đối tượng hoặc đúng phiên bản, kiểm tra toàn vẹn rồi mới cung cấp kết quả hoàn chỉnh cho bên gọi.
- **Quyền:** thao tác nào được phép, lỗi xác thực hoặc hết hạn được ánh xạ thành lỗi nào; không mặc định retry lỗi quyền.
- **Timeout:** ngân sách tổng, số lần thử, timeout kết nối/đọc và trường hợp kết quả upload chưa xác định.
- **Phục hồi:** cách xác nhận lần ghi trước, tránh tạo bản sao hoặc ghi đè, cách loại bỏ dữ liệu tải xuống dở dang.
- **Dọn dẹp:** chỉ xóa những tài nguyên do lần kiểm thử đó tạo ra và được phép xóa.

Một khóa đối tượng riêng cho từng ca giúp tách biệt dữ liệu, ví dụ `tests/run-a/case-upload/sample.bin`. Tên này chỉ là fixture; không phải địa chỉ của một hệ thống thật. Ngoài môi trường mô phỏng, định danh lần chạy cần tránh trùng giữa các tiến trình kiểm thử.

### Các bất biến cần bảo vệ

| Tình huống | Bất biến cần khẳng định |
|---|---|
| Upload thành công | Byte đọc lại trùng fixture; kích thước và checksum đúng |
| Gửi lại cùng một yêu cầu | Không tạo hiệu ứng nghiệp vụ thứ hai hoặc ghi đè dữ liệu khác |
| Upload bị từ chối trước khi ghi | Không công bố thành công; trong ca mô phỏng này không có đối tượng mới |
| Upload timeout sau khi kho đã nhận dữ liệu | Đối soát được đối tượng cũ, không ghi đè mù quáng |
| Download bị ngắt | Không xuất bản tệp hoặc phản hồi hoàn chỉnh từ dữ liệu dở dang |
| Quyền hết hiệu lực | Dừng đúng lớp lỗi, không lặp yêu cầu vô hạn |
| Hết ngân sách thử | Trả kết quả thất bại hoặc chưa xác định một cách trung thực |

Đặc biệt, **timeout không đồng nghĩa rollback**. Nếu máy khách mất phản hồi sau khi máy chủ đã ghi, đối tượng vẫn có thể tồn tại. Ngược lại, việc nhìn thấy tên đối tượng chưa đủ chứng minh nó thuộc đúng lần upload hoặc có đúng nội dung.

## 2. Chia kiểm thử thành các tầng

### 2.1. Kiểm thử đơn vị: nhanh, xác định và không có mạng

Dùng fake hoặc mock cho những trường hợp sau:

- Upload và download dữ liệu nhỏ, rỗng, nhị phân thông thường.
- Từ chối quyền, hết hạn quyền, không tìm thấy đối tượng.
- Timeout trước khi ghi và timeout sau khi đã ghi.
- Ngắt luồng download sau một phần dữ liệu.
- Checksum hoặc độ dài sai; hết ngân sách retry.

Fake lưu dữ liệu vào bộ nhớ phù hợp khi cần kiểm tra trạng thái sau thao tác. Mock phù hợp khi chỉ cần xác nhận adapter gọi đúng tham số hoặc chuyển một ngoại lệ SDK thành ngoại lệ nghiệp vụ. Không chỉ kiểm tra số lần gọi: phải kiểm tra dữ liệu cuối cùng và những việc **không được xảy ra**, như ghi đè hay xuất bản nội dung thiếu.

### 2.2. Kiểm thử hợp đồng của adapter

Bộ kiểm thử này xác nhận adapter thực sự thực hiện hợp đồng đã dùng ở tầng đơn vị:

- Lệnh tạo có điều kiện được chuyển thành tùy chọn đúng của SDK.
- Metadata và checksum được mã hóa, đọc lại đúng cách.
- Lỗi quyền không bị chuyển thành lỗi “không tìm thấy”.
- Retry ở ứng dụng không vô tình nhân với retry bên trong SDK.
- Luồng và kết nối được đóng kể cả khi đọc lỗi.

Không giả định mọi nhà cung cấp có cùng ý nghĩa cho mã trạng thái, ETag, điều kiện tạo, phiên bản hoặc checksum. ETag không mặc nhiên là SHA-256 của toàn bộ nội dung, đặc biệt với upload nhiều phần. Hợp đồng adapter phải quy định bằng chứng toàn vẹn nào có thể tin cậy.

### 2.3. Kiểm thử tích hợp được cấp quyền

Dùng bucket/container thử nghiệm tách khỏi dữ liệu sử dụng thật. Fixture phải vô hại, nhỏ, có ngân sách dung lượng và thời gian chạy rõ ràng. Kiểm thử tích hợp xác minh những gì fake không chứng minh được: cấu hình endpoint, mapping SDK, quyền thực tế của danh tính thử nghiệm, hành vi checksum và dọn dẹp tài nguyên.

Ca hết quyền hoặc lỗi dịch vụ nên được mô phỏng ở transport/adapter nếu môi trường không cấp rõ quyền dựng tình huống đó. Không thu hồi quyền dùng chung, không thay chính sách của tài nguyên khác và không gây lỗi lên dịch vụ để làm một bài test thất bại.

## 3. Lập ma trận upload, download, lỗi quyền và phục hồi

| Ca | Dàn dựng an toàn | Khẳng định chính |
|---|---|---|
| Upload bình thường | Byte cố định, khóa riêng | Tạo đúng một đối tượng và đọc lại đúng byte |
| Upload rỗng | Fixture `b""` | Kích thước bằng 0, không nhầm với đối tượng không tồn tại |
| Gửi lại cùng thao tác | Cùng khóa, dữ liệu và mã thao tác giả | Xác nhận kết quả cũ, không thay dữ liệu |
| Khóa đã có dữ liệu khác | Fake chứa fixture khác | Báo xung đột, giữ nguyên dữ liệu cũ |
| Hết quyền trước upload | Ngoại lệ quyền được lập trình sẵn | Không retry; không báo upload thành công |
| Timeout trước khi ghi | Fake ném lỗi trước khi lưu | Thử lại trong giới hạn, cuối cùng chỉ có một đối tượng |
| Timeout sau khi ghi | Fake lưu rồi ném lỗi | Đối soát thấy kết quả đúng, không ghi lại không cần thiết |
| Không đối soát được | Upload timeout rồi tra metadata bị từ chối | Trạng thái chưa xác định, không suy ra đối tượng đã bị xóa |
| Download bình thường | Metadata mong đợi từ fixture | Nội dung, độ dài và checksum khớp |
| Đối tượng không tồn tại | Khóa chưa được tạo | Lỗi rõ ràng, không tạo “tệp tải thành công” rỗng |
| Hết quyền giữa download | Fake phát một đoạn rồi từ chối | Không xuất bản đoạn đã nhận, không retry lỗi quyền |
| Timeout giữa download | Fake phát một đoạn rồi timeout | Bỏ staging cũ, lần thử mới bắt đầu đúng cách |
| Sai nội dung | Fake trả thêm byte vô hại | Báo lỗi toàn vẹn trước khi xuất bản |
| Lỗi lặp lại | Lập lịch lỗi hữu hạn | Không vượt số lần thử, không treo bộ kiểm thử |

“Hết quyền” có thể là quyền bị hết hạn, phiên đăng nhập không còn hiệu lực hoặc danh tính không được cấp thao tác. Với URL ký sẵn hoặc thông tin truy cập tạm thời, không đưa URL hay giá trị bí mật vào log và assertion. Test không cần biết giá trị bí mật để kiểm tra ứng dụng có dừng retry và trả thông báo đúng hay không.

## 4. Sản phẩm mẫu: bộ kiểm thử Python độc lập

**Kịch bản đầu-cuối:** Một ứng dụng nhận tài liệu giả, lưu vào kho rồi tải lại trước khi công bố dữ liệu đã xác minh. Đầu vào chính là khóa `tests/run-a/case-upload/sample.bin`, byte `b"ordinary inert fixture\x00\n"` và mã thao tác `op-upload-1`; ca biên dùng thêm `b""`. Kho bắt đầu rỗng ở mỗi test. Lịch lỗi chỉ do fake trong tiến trình tạo ra, không can thiệp hệ thống ngoài.

**Sản phẩm đầu ra:** Ghép nguyên các khối mã Python trong mục 4, 5 và 6 theo thứ tự vào `test_storage_contract.py` trong dự án học tập. Tệp hoàn chỉnh chứa mô hình metadata, fake, hai hàm nghiệp vụ và 12 phương thức kiểm thử bằng `unittest`; không cần SDK hay gói cài thêm. Sau bước upload có xác nhận, download phải trả chính xác fixture; với lỗi quyền hoặc toàn vẹn, giá trị đã công bố trước đó phải được giữ nguyên. Cách chạy và kết quả mong đợi nằm ngay sau bộ test ở mục 6.

Ba điểm thiết kế cần đối chiếu với mã:

1. **Fake có trạng thái và lịch lỗi:** Quan sát được cả byte trong kho lẫn số lần gọi, nên phân biệt được timeout trước ghi với mất phản hồi sau ghi mà không chờ thời gian thật.
2. **Tạo có điều kiện và mã thao tác ổn định:** Gửi lại cùng yêu cầu có thể xác nhận kết quả cũ; dữ liệu hay mã thao tác khác phải báo xung đột thay vì ghi đè.
3. **Staging riêng cho từng lần download:** Chỉ trả kết quả sau kiểm tra độ dài và checksum; phần nhận dở không trở thành dữ liệu đã công bố.

**Nhánh ngoại lệ tiêu biểu:** Nếu `put` lưu xong rồi timeout và `head` bị từ chối, fake vẫn giữ đối tượng nhưng ứng dụng nhận `UploadUncertain`. Bộ test phải kiểm tra đồng thời hai sự thật này, không báo thành công hoặc tự xóa dữ liệu khi thiếu bằng chứng.

Ví dụ dưới đây là **hợp đồng minh họa**, không phải adapter cho một nhà cung cấp cụ thể. Nó chỉ dùng thư viện chuẩn, không có mạng hay thông tin đăng nhập. Mọi ca thành công hoặc lỗi trong sản phẩm mẫu đều được dàn dựng bằng fixture vô hại.

`put_if_absent` chỉ tạo khi khóa chưa tồn tại. Khi thử lại, ứng dụng chỉ chấp nhận đối tượng đã có nếu metadata khớp cả mã thao tác, kích thước và checksum. Trong fake, checksum được tính trực tiếp từ byte đã lưu. Ở adapter thật, metadata do ứng dụng tự khai báo không tự chứng minh byte lưu trữ là đúng; cần cơ chế checksum được dịch vụ xác nhận hoặc đọc lại và tính checksum khi phù hợp.

```python
from collections import Counter, deque
from dataclasses import dataclass
from hashlib import sha256
import unittest


class PermissionExpired(Exception):
    """Mô phỏng từ chối quyền; không mang thông tin đăng nhập."""


class TransientFailure(Exception):
    """Mô phỏng timeout hoặc lỗi tạm thời đã được adapter phân loại."""


class AlreadyExists(Exception):
    pass


class MissingObject(Exception):
    pass


class ObjectConflict(Exception):
    pass


class IntegrityFailure(Exception):
    pass


class UploadUncertain(Exception):
    """Chưa đủ bằng chứng để công bố kết quả upload."""


@dataclass(frozen=True)
class Metadata:
    size: int
    digest: str
    operation_id: str


def metadata_for(data, operation_id):
    return Metadata(len(data), sha256(data).hexdigest(), operation_id)


class FakeStorage:
    def __init__(self):
        self.objects = {}
        self.events = {name: deque() for name in ("put", "head", "get")}
        self.calls = Counter()

    def plan(self, method, *events):
        self.events[method].extend(events)

    def _event(self, method):
        self.calls[method] += 1
        queue = self.events[method]
        return queue.popleft() if queue else "ok"

    def put_if_absent(self, key, data, operation_id):
        event = self._event("put")
        if event == "expired":
            raise PermissionExpired("simulated permission denial")
        if event == "timeout_before":
            raise TransientFailure("simulated timeout before commit")
        if key in self.objects:
            raise AlreadyExists(key)
        meta = metadata_for(data, operation_id)
        self.objects[key] = (bytes(data), meta)
        if event == "timeout_after":
            raise TransientFailure("simulated lost acknowledgement")
        return meta

    def head(self, key):
        event = self._event("head")
        if event == "expired":
            raise PermissionExpired("simulated metadata denial")
        if event == "timeout":
            raise TransientFailure("simulated metadata timeout")
        entry = self.objects.get(key)
        return None if entry is None else entry[1]

    def stream(self, key):
        event = self._event("get")
        if event == "expired":
            raise PermissionExpired("simulated download denial")
        if key not in self.objects:
            raise MissingObject(key)
        data = self.objects[key][0]
        if event == "corrupt":
            data = data + b"!"  # Byte giả để mô phỏng sai toàn vẹn.
        middle = max(1, len(data) // 2)
        yield data[:middle]
        if event == "timeout_mid":
            raise TransientFailure("simulated interrupted stream")
        if event == "expired_mid":
            raise PermissionExpired("simulated permission expiry")
        yield data[middle:]
```

Mỗi sự kiện mô phỏng một phản hồi tại một điểm xác định, không mô phỏng cơ chế cấp hoặc gia hạn quyền. Các nhãn `timeout_after`, `expired_mid` không điều khiển một hệ thống bên ngoài nào. Với luồng rỗng, fake vẫn kết thúc với nội dung rỗng; bên gọi phải phân biệt điều đó với `MissingObject`.

## 5. Upload có đối soát và download không xuất bản dữ liệu dở dang

### 5.1. Upload: tạo có điều kiện, xác nhận trước khi báo thành công

```python
def reconcile_upload(store, key, expected):
    try:
        actual = store.head(key)
    except (PermissionExpired, TransientFailure) as error:
        raise UploadUncertain("cannot confirm previous upload") from error
    if actual is None:
        return None
    if actual != expected:
        raise ObjectConflict("existing object belongs to another payload or operation")
    return actual


def upload_confirmed(store, key, data, operation_id, attempts=3, pause=None):
    if attempts < 1:
        raise ValueError("attempts must be positive")
    if not operation_id:
        raise ValueError("operation_id is required")
    if pause is None:
        pause = lambda attempt: None
    expected = metadata_for(data, operation_id)

    for attempt in range(1, attempts + 1):
        try:
            actual = store.put_if_absent(key, data, operation_id)
        except AlreadyExists:
            actual = reconcile_upload(store, key, expected)
            if actual is not None:
                return actual
            raise UploadUncertain("object disappeared during confirmation")
        except TransientFailure as error:
            actual = reconcile_upload(store, key, expected)
            if actual is not None:
                return actual
            if attempt == attempts:
                raise UploadUncertain("upload retry budget exhausted") from error
            pause(attempt)
            continue
        # PermissionExpired không bị bắt để retry.
        if actual != expected:
            raise IntegrityFailure("upload acknowledgement does not match")
        return actual
```

Mã thao tác là định danh tương quan không bí mật, ví dụ `op-upload-1`, được giữ nguyên giữa các lần thử của **cùng một thao tác**. Không tạo mã mới mỗi lần retry. Với tác vụ nền có thể chạy lại sau khi tiến trình khởi động lại, cần lưu định danh và khóa đối tượng trong trạng thái công việc trước khi gửi yêu cầu.

Các quyết định quan trọng trong ví dụ:

1. Lỗi quyền của lệnh upload đi thẳng ra ngoài, không tự gia hạn hay tìm cách khác để truy cập.
2. Khi timeout, ứng dụng tra kết quả trước. Nếu khớp thì xác nhận thành công; nếu khác thì báo xung đột.
3. Nếu chưa thấy đối tượng, lần thử tiếp theo vẫn là **tạo có điều kiện**, không phải ghi đè. Việc chưa thấy đối tượng không được dùng làm lý do xóa dữ liệu.
4. Nếu tra cứu cũng timeout hoặc bị từ chối, trả `UploadUncertain`. Không biến thiếu bằng chứng thành kết luận “chưa ghi gì”.
5. `attempts` chỉ giới hạn số lệnh tạo trong ví dụ; mỗi timeout còn có một lệnh tra metadata. Khi thiết kế ngân sách thực, phải tính cả hai và cả retry của SDK.

Fake có phép tạo có điều kiện nguyên tử và tra cứu tức thời. Adapter thật phải cung cấp ngữ nghĩa tương đương hoặc thiết kế phục hồi khác. Nếu dịch vụ không hỗ trợ điều kiện tạo hoặc việc tra cứu không đủ tin cậy, không sao chép thuật toán rồi giả định tính an toàn vẫn giữ nguyên.

### 5.2. Download: mỗi lần thử dùng staging mới

```python
def download_verified(store, key, expected, attempts=3, pause=None):
    if attempts < 1:
        raise ValueError("attempts must be positive")
    if pause is None:
        pause = lambda attempt: None

    for attempt in range(1, attempts + 1):
        staging = bytearray()
        try:
            for chunk in store.stream(key):
                staging.extend(chunk)
                if len(staging) > expected.size:
                    raise IntegrityFailure("download exceeds expected size")
        except TransientFailure:
            if attempt == attempts:
                raise
            pause(attempt)
            continue
        # PermissionExpired, MissingObject và IntegrityFailure không được retry ở đây.
        result = bytes(staging)
        if len(result) != expected.size:
            raise IntegrityFailure("download size mismatch")
        if sha256(result).hexdigest() != expected.digest:
            raise IntegrityFailure("download checksum mismatch")
        return result
```

Hàm chỉ trả byte sau khi xác minh xong. Timeout giữa luồng làm bỏ staging của lần thử đó; lần sau không nối nội dung tải lại vào phần cũ. Điều này tránh lỗi nhân đôi byte khi SDK bắt đầu đọc lại từ đầu.

Với tệp lớn, không giữ toàn bộ trong RAM như ví dụ. Ghi vào tệp tạm có giới hạn dung lượng, tính checksum tăng dần, đóng luồng trong `finally` hoặc context manager; sau khi kiểm tra mới đổi tên/thay thế nguyên tử trong cùng hệ thống tệp nếu nền tảng hỗ trợ. Khi lỗi, xóa tệp tạm của chính ca đó và giữ nguyên tệp đích cũ.

Nếu cần tải tiếp bằng range, phải kiểm thử riêng offset, độ dài, phiên bản đối tượng và cách ghép đoạn. Không ghép các đoạn của hai phiên bản khác nhau. Ví dụ này cố ý tải lại toàn bộ, không thực hiện resume theo range.

Với API web truyền thẳng nội dung cho khách, byte đã gửi đi không thể thu hồi khi phát hiện checksum sai ở cuối luồng. Nếu hợp đồng đòi “đã xác minh toàn bộ trước khi giao”, phải staging trước khi trả phản hồi hoặc dùng luồng xử lý khác phù hợp, không gắn nhãn đã xác minh cho dữ liệu đang truyền.

## 6. Bộ kiểm thử minh họa bằng `unittest`

Các ca dưới đây quan sát trạng thái và đầu ra thay vì chờ thời gian thật. `pause` được tiêm vào để ghi nhận quyết định retry, không ngủ và không gọi mạng.

```python
class StorageTests(unittest.TestCase):
    key = "tests/run-a/case-upload/sample.bin"
    payload = b"ordinary inert fixture\x00\n"
    operation = "op-upload-1"

    def setUp(self):
        self.store = FakeStorage()

    def seed(self):
        return self.store.put_if_absent(self.key, self.payload, self.operation)

    def test_upload_download_and_empty_payload(self):
        for index, data in enumerate((self.payload, b"")):
            with self.subTest(size=len(data)):
                key = f"tests/run-a/roundtrip-{index}.bin"
                meta = upload_confirmed(self.store, key, data, f"op-{index}")
                self.assertEqual(meta.size, len(data))
                self.assertEqual(meta.digest, sha256(data).hexdigest())
                self.assertEqual(download_verified(self.store, key, meta), data)

    def test_upload_timeout_before_write_retries(self):
        pauses = []
        self.store.plan("put", "timeout_before", "ok")
        meta = upload_confirmed(
            self.store, self.key, self.payload, self.operation, pause=pauses.append
        )
        self.assertEqual(meta, metadata_for(self.payload, self.operation))
        self.assertEqual(self.store.calls["put"], 2)
        self.assertEqual(pauses, [1])
        self.assertEqual(len(self.store.objects), 1)

    def test_upload_timeout_after_write_is_reconciled(self):
        self.store.plan("put", "timeout_after")
        meta = upload_confirmed(self.store, self.key, self.payload, self.operation)
        self.assertEqual(meta, metadata_for(self.payload, self.operation))
        self.assertEqual(self.store.calls["put"], 1)
        self.assertEqual(self.store.calls["head"], 1)
        self.assertEqual(self.store.objects[self.key][0], self.payload)

    def test_repeat_is_confirmed_but_different_payload_is_not_overwritten(self):
        expected = self.seed()
        actual = upload_confirmed(self.store, self.key, self.payload, self.operation)
        self.assertEqual(actual, expected)
        with self.assertRaises(ObjectConflict):
            upload_confirmed(self.store, self.key, b"other inert fixture", "op-other")
        self.assertEqual(self.store.objects[self.key][0], self.payload)
        self.assertEqual(len(self.store.objects), 1)

    def test_expired_upload_stops_without_retry(self):
        self.store.plan("put", "expired")
        with self.assertRaises(PermissionExpired):
            upload_confirmed(self.store, self.key, self.payload, self.operation)
        self.assertEqual(self.store.calls["put"], 1)
        self.assertEqual(self.store.calls["head"], 0)
        self.assertNotIn(self.key, self.store.objects)

    def test_lost_ack_and_denied_confirmation_remain_uncertain(self):
        self.store.plan("put", "timeout_after")
        self.store.plan("head", "expired")
        with self.assertRaises(UploadUncertain) as captured:
            upload_confirmed(self.store, self.key, self.payload, self.operation)
        self.assertIsInstance(captured.exception.__cause__, PermissionExpired)
        self.assertEqual(self.store.calls["put"], 1)
        # Chỉ test quan sát được fake; ứng dụng chưa đủ bằng chứng để xác nhận.
        self.assertEqual(self.store.objects[self.key][0], self.payload)

    def test_upload_budget_is_bounded(self):
        pauses = []
        self.store.plan("put", "timeout_before", "timeout_before", "timeout_before")
        with self.assertRaises(UploadUncertain):
            upload_confirmed(
                self.store, self.key, self.payload, self.operation,
                attempts=3, pause=pauses.append
            )
        self.assertEqual(self.store.calls["put"], 3)
        self.assertEqual(self.store.calls["head"], 3)
        self.assertEqual(pauses, [1, 2])
        self.assertNotIn(self.key, self.store.objects)

    def test_interrupted_download_restarts_without_duplicate_bytes(self):
        meta = self.seed()
        pauses = []
        self.store.plan("get", "timeout_mid", "ok")
        result = download_verified(self.store, self.key, meta, pause=pauses.append)
        self.assertEqual(result, self.payload)
        self.assertEqual(self.store.calls["get"], 2)
        self.assertEqual(pauses, [1])

    def test_download_budget_exhaustion_keeps_old_result(self):
        meta = self.seed()
        self.store.plan("get", "timeout_mid", "timeout_mid")
        published = b"previous valid result"
        with self.assertRaises(TransientFailure):
            published = download_verified(self.store, self.key, meta, attempts=2)
        self.assertEqual(published, b"previous valid result")
        self.assertEqual(self.store.calls["get"], 2)

    def test_expired_download_never_publishes_partial_data(self):
        for event in ("expired", "expired_mid"):
            with self.subTest(event=event):
                store = FakeStorage()
                meta = store.put_if_absent(self.key, self.payload, self.operation)
                store.plan("get", event)
                published = b"previous valid result"
                with self.assertRaises(PermissionExpired):
                    published = download_verified(store, self.key, meta)
                self.assertEqual(published, b"previous valid result")
                self.assertEqual(store.calls["get"], 1)

    def test_corruption_is_not_published_or_retried(self):
        meta = self.seed()
        self.store.plan("get", "corrupt")
        published = b"previous valid result"
        with self.assertRaises(IntegrityFailure):
            published = download_verified(self.store, self.key, meta)
        self.assertEqual(published, b"previous valid result")
        self.assertEqual(self.store.calls["get"], 1)

    def test_missing_is_not_empty_success(self):
        expected = metadata_for(b"", "op-empty")
        with self.assertRaises(MissingObject):
            download_verified(self.store, "tests/run-a/missing.bin", expected)
        self.assertEqual(self.store.calls["get"], 1)


if __name__ == "__main__":
    unittest.main()
```

Sau khi ghép các khối mã vào `test_storage_contract.py`, người học chạy từ thư mục chứa tệp:

```bash
python -m unittest -v test_storage_contract.py
```

Kết quả mong đợi là 12 phương thức kiểm thử được chạy và phần tổng kết kết thúc bằng `OK`; các vòng `subTest` không làm tăng số phương thức được báo cáo. Đây là tiêu chí để người học kiểm chứng khi chạy, không phải nhật ký thực thi hay bằng chứng đã kiểm thử một SDK hoặc một dịch vụ thật.

Những ca bổ sung đáng viết: timeout của lệnh tra metadata; checksum sai nhưng độ dài không đổi; luồng bị cắt ngắn nhưng không ném ngoại lệ; tham số số lần thử không hợp lệ; hủy tác vụ; lỗi đóng luồng; lỗi xóa tệp tạm. Mỗi ca chỉ thay một yếu tố để khi thất bại có thể nhận diện đúng nguyên nhân.

## 7. Kiểm thử hết quyền mà không làm ảnh hưởng môi trường khác

### Mô phỏng theo hợp đồng

Ở tầng đơn vị, cấp cho adapter một phản hồi từ chối hoặc ngoại lệ hết hạn đã định sẵn. Khẳng định:

- Không tiếp tục upload, download hoặc tra cứu vô hạn.
- Không chuyển lỗi quyền thành thành công, dữ liệu rỗng hoặc lỗi “không tìm thấy”.
- Không ghi giá trị thông tin truy cập, URL ký sẵn hay header xác thực vào log.
- API/CLI trả trạng thái nghiệp vụ phù hợp và chỉ hướng dẫn người có thẩm quyền cấp lại quyền, không tự mở rộng quyền.

Lỗi truy cập có thể xuất hiện lúc mở yêu cầu, khi đọc tiếp luồng, hoặc trong bước đối soát sau timeout. Ba vị trí này có hậu quả khác nhau. Ví dụ upload bị từ chối trước khi ghi không giống upload đã có thể ghi nhưng bước xác nhận bị từ chối.

### Tích hợp với danh tính thử nghiệm đã được cấp

Chỉ nếu kế hoạch môi trường cho phép, dùng các danh tính thử nghiệm được quản trị viên chuẩn bị sẵn cho ca đọc/ghi được phép và ca bị từ chối. Không thay quyền của người dùng khác để dựng ca kiểm thử. Không dùng thông tin truy cập đã lộ, không thử danh sách bí mật và không dò tài nguyên ngoài phạm vi.

Nếu cần kiểm tra mốc hết hạn, dùng đồng hồ giả hoặc phản hồi SDK giả ở tầng đơn vị. Chỉ kiểm thử hết hạn thật khi môi trường cung cấp sẵn cơ chế thử nghiệm phù hợp; không để bộ kiểm thử mặc định chờ lâu hoặc phụ thuộc chênh lệch đồng hồ. Sau khi có phiên được cấp quyền mới, việc phục hồi là **xác nhận lại thao tác cũ**, không mặc định khởi tạo một upload mới với mã thao tác khác.

## 8. Kiểm thử timeout, retry và phục hồi trong ứng dụng thực

### Ngân sách thay vì “thử đến khi được”

Số lần thử chỉ là một phần của giới hạn. Một adapter triển khai thật còn cần deadline tổng, thời gian kết nối, thời gian đọc, thời gian chờ giữa các lần thử và khả năng hủy. Dùng đồng hồ đơn điệu để đo thời lượng; tiêm đồng hồ và hàm chờ vào test để không phụ thuộc giờ hệ thống.

Ví dụ một ca được cấp deadline tổng 5 giây phải dừng khi hết deadline, kể cả khi chưa dùng hết ba lần thử. Nếu SDK tự thử ba lần và ứng dụng cũng thử ba lần, số yêu cầu có thể tăng đến chín lệnh tạo, chưa tính lệnh đối soát. Kiểm thử cần quan sát ngân sách ở cả hai lớp, không chỉ đếm vòng lặp ngoài.

Không phải mọi lỗi đều nên retry. Chỉ ánh xạ các lỗi tạm thời đã xác định theo hợp đồng dịch vụ vào nhóm được thử lại. Lỗi quyền, dữ liệu không hợp lệ, xung đột đối tượng và sai toàn vẹn cần được xử lý riêng. Không viết `except Exception: retry()`.

Trong triển khai nhiều worker, backoff có giới hạn và jitter giúp tránh tất cả cùng thử lại. Kiểm thử có thể tiêm nguồn ngẫu nhiên xác định rồi khẳng định thời gian chờ nằm trong miền cho phép. Không dùng `sleep` dài để “hy vọng” một timeout sẽ xuất hiện.

### Phục hồi upload chưa xác định

Một máy trạng thái nghiệp vụ tối thiểu có thể là:

```mermaid
flowchart TD
    P["PENDING"] -->|"Ghi và xác minh thành công"| C["CONFIRMED"]
    P -->|"Từ chối trước khi ghi"| R["REJECTED"]
    P -->|"Mất phản hồi hoặc chưa xác nhận được"| U["UNKNOWN"]
    U -->|"Có quyền đối soát"| V["So sánh mã thao tác, kích thước và checksum"]
    V -->|"Khớp"| C
    V -->|"Khác"| X["CONFLICT"]
    V -->|"Không đủ bằng chứng"| U
```

Khi ở `UNKNOWN`, lưu khóa đối tượng, mã thao tác, kích thước và checksum mong đợi trong bản ghi công việc. Đây là thông tin để đối soát, không phải bằng chứng thành công. Giới hạn quyền xem các bản ghi nếu tên đối tượng có thông tin nhạy cảm; các ví dụ trong bài chỉ dùng tên giả.

Với API có cơ sở dữ liệu, test thêm việc chỉ đánh dấu tài liệu “sẵn sàng” sau xác minh. Không giả định giao dịch cơ sở dữ liệu có thể rollback một upload ở kho đối tượng. Với tác vụ nền được giao lại, cùng một công việc phải giữ được định danh thao tác và không phát thông báo thành công hai lần. Nếu tiến trình bị dừng ngay sau upload nhưng trước cập nhật cơ sở dữ liệu, lần chạy sau cần đối soát trước khi tiếp tục.

### Phục hồi download và dọn dẹp

Với tệp tạm, kiểm thử cả trường hợp tệp đích đã tồn tại: sau lỗi phải còn nguyên byte cũ. Với object lớn hoặc multipart, kiểm thử bằng adapter giả để khẳng định chỉ hủy phiên upload do ca kiểm thử tạo ra. Chỉ chạy kiểm tra multipart thật nếu được cấp quyền và có hạn mức; các phần chưa hoàn tất có thể phát sinh chi phí.

Dọn dẹp cần chạy cả khi assertion thất bại nhưng không được che mất lỗi chính. Ghi nhận riêng lỗi cleanup để điều tra tài nguyên còn sót. Nếu thao tác ghi có thể đã thành công nhưng việc kiểm tra/xóa bị từ chối, báo rõ trạng thái chưa xác định; không ghi “đã dọn sạch”.

## 9. Đưa kiểm thử vào CI và môi trường thử nghiệm

Nên chạy bộ đơn vị không mạng trong mọi lần kiểm tra mã. Bộ tích hợp tách thành tác vụ có điều kiện, chỉ chạy khi đã chọn rõ môi trường và có quyền phù hợp. Việc không có cấu hình tích hợp nên hiện là **bỏ qua có lý do** hoặc lỗi cấu hình theo quy ước nhóm, không được tính thành một lượt tích hợp thành công.

Trước một lượt tích hợp, xác nhận:

1. Môi trường, tài khoản/dự án và bucket/container đúng nơi đã được cho phép; không có fallback tự động sang cấu hình sử dụng thật.
2. Khóa đối tượng thuộc namespace của lần chạy, không trùng tài nguyên có sẵn. Không xóa hàng loạt theo prefix không chứng minh được quyền sở hữu.
3. Fixture có kích thước giới hạn, không chứa dữ liệu cá nhân hoặc bí mật.
4. Có quyền tối thiểu cần thiết cho ca đó, kể cả tra metadata và cleanup nếu kế hoạch yêu cầu.
5. Có timeout, hạn mức số đối tượng, dung lượng và lịch dọn tài nguyên còn sót đã được phê duyệt.
6. Đầu ra CI che thông tin truy cập; báo cáo chỉ chứa mã ca, loại thao tác, phân loại lỗi, số lần thử và kết quả kiểm tra toàn vẹn.

Sau lượt chạy, ghi riêng: upload đã xác nhận hay chưa xác định; download đã kiểm tra toàn vẹn hay chưa; cleanup đã xác nhận hay còn tồn đọng. Một ca “đúng là bị từ chối quyền” vẫn có thể là ca kiểm thử đạt nếu đó là kết quả mong đợi, nhưng không được dùng nó để kết luận đường upload thành công cũng đã được xác minh.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Coi upload timeout là chưa ghi rồi ghi đè hoặc xóa khóa | Phản hồi có thể mất sau khi lưu; hành động tiếp theo làm hỏng dữ liệu đã có | Đối soát đúng mã thao tác, kích thước và checksum; chỉ tạo có điều kiện, trả `UploadUncertain` nếu không xác nhận được |
| Retry mọi ngoại lệ, kể cả `PermissionExpired` | Nhầm từ chối quyền với lỗi tạm thời; lặp vô ích và che nguyên nhân gốc | Tách lỗi quyền khỏi `TransientFailure`; khẳng định chỉ một lần gọi và không tự tìm đường truy cập khác |
| Sinh mã thao tác mới mỗi lần retry hoặc worker chạy lại | Không còn bằng chứng đây là cùng một yêu cầu; đối soát có thể báo xung đột hoặc tạo hiệu ứng nghiệp vụ trùng | Lưu khóa và mã thao tác trong bản ghi công việc trước lần gửi đầu, dùng lại nguyên giá trị khi phục hồi |
| Nối download mới vào staging cũ sau timeout | SDK có thể đọc lại từ đầu; nội dung bị lặp hoặc dữ liệu dở bị công bố | Tạo staging mới trong từng vòng thử, chỉ gán vào đích sau khi độ dài và checksum đều khớp |
| Dùng ETag hoặc metadata tự khai báo như SHA-256 đã xác minh | Ý nghĩa ETag tùy dịch vụ và cách upload; nhãn đúng không chứng minh byte đúng | Tra hợp đồng checksum của dịch vụ hoặc đọc lại để băm; thêm ca sai một byte nhưng giữ nguyên độ dài |
| Chỉ assert số lần gọi mock rồi kết luận dữ liệu đúng | Tham số gọi đúng vẫn có thể đi kèm dữ liệu thiếu, ghi đè hoặc trạng thái công bố sai | Kiểm tra byte cuối, metadata, dữ liệu cũ còn nguyên và các hiệu ứng bị cấm, bên cạnh số lần gọi |
| Tự fallback sang cấu hình dùng thật hoặc cleanup theo prefix chung | Thiếu cô lập môi trường và chứng minh sở hữu; có thể đụng tài nguyên ngoài phạm vi | Chặn tích hợp khi thiếu cấu hình đã duyệt; chỉ dọn các khóa/phiên thuộc chính lần chạy và ghi riêng lỗi cleanup |

## Bài thực hành

Các bài độc lập, chỉ dùng fake và byte giả; tạo `FakeStorage()` mới cho từng bài, không nối với dịch vụ ngoài. Mức độ tăng từ lặp an toàn đến thiết kế ngân sách thời gian.

1. **Gửi lại cùng thao tác:** Dùng khóa `tests/ex1/sample.bin`, dữ liệu `b"abc\x00"`, mã `op-ex1`. Gọi `upload_confirmed` hai lần liên tiếp trên cùng fake. Viết test khẳng định metadata hai lần bằng nhau, chỉ một đối tượng với byte gốc, tổng `put=2` và `head=1`. Không tạo mã thao tác mới ở lần gọi thứ hai.
2. **Sai byte nhưng không sai độ dài:** Dùng fixture `b"abcd"`, khóa `tests/ex2/sample.bin`, mã `op-ex2`; lấy metadata từ upload bình thường. Thêm sự kiện `corrupt_same_size` vào fake để khi download thay byte đầu thành `b"!"`, không sửa dữ liệu lưu hay metadata. Viết test mong đợi `IntegrityFailure`, `get=1` và biến `published` ban đầu là `b"old"` vẫn giữ nguyên.
3. **Mất phản hồi và không đối soát được:** Với khóa `tests/ex3/sample.bin`, byte `b"sample"`, mã `op-ex3`, lập lịch `put="timeout_after"`, `head="timeout"`. Viết test khẳng định `UploadUncertain` có nguyên nhân `TransientFailure`, `put=1`, `head=1`, không gọi hàm chờ và đối tượng trong fake vẫn chứa byte đã gửi.
4. **Giữ kết quả cũ khi download lỗi:** Tạo mới fake và seed byte `b"abcd"` cho mỗi sự kiện `timeout_mid`, `expired_mid`, `corrupt`. Consumer giả giữ `published=b"old"` và chỉ gán sau khi `download_verified` trả về. Với `attempts=1`, đầu ra cần là ba ca test độc lập hoặc ba `subTest`, đúng loại ngoại lệ cho từng ca, đích giữ byte cũ và mỗi ca chỉ gọi `get` một lần.
5. **Deadline tổng bằng đồng hồ giả:** Thiết kế phần mở rộng cho upload có đồng hồ đơn điệu và hàm chờ được tiêm vào. Đầu vào: thời điểm đầu `0.0`, deadline `5.0` giây, tối đa 3 lần tạo, lần `put` đầu timeout trước ghi sau 2.0 giây, `head` trả `None` sau 1.5 giây, backoff dự kiến 2.0 giây. Quy ước: nếu chờ đủ backoff sẽ chạm hoặc vượt deadline thì dừng ngay, không chờ và không thử tiếp. Đầu ra cần là thuật toán/pseudocode cùng test bằng đồng hồ giả chứng minh `put=1`, `head=1`, danh sách chờ rỗng, thời điểm dừng `3.5` và lỗi `UploadUncertain`; không ngủ thời gian thật.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Tạo fake một lần trong ca, giữ cùng bộ ba khóa/byte/mã rồi gọi upload hai lần. So sánh hai kết quả với `metadata_for(b"abc\x00", "op-ex1")`, `len(store.objects)==1` và byte trong kho bằng fixture. Lần đầu tạo thành công; lần hai phát sinh `AlreadyExists` rồi đối soát nên tổng `put=2`, `head=1`, không có đối tượng thứ hai. Đây cũng là mô hình worker khởi động lại với định danh đã được lưu.
2. Trong `stream`, sau khi lấy `data` từ kho, nhánh `corrupt_same_size` thực hiện `data = b"!" + data[1:]` với fixture không rỗng đã cho. Bao phép gán `published = download_verified(store, key, meta)` trong `assertRaises(IntegrityFailure)` rồi assert đích còn `b"old"` và `get=1`. Hai chuỗi `b"abcd"` và `b"!bcd"` cùng dài 4, nên ca này đi qua kiểm tra kích thước và thất bại ở checksum; không retry lỗi toàn vẹn.
3. Tiêm `pause=pauses.append` với `pauses=[]` rồi bắt `UploadUncertain` bằng `assertRaises` có giữ ngoại lệ. Kiểm tra `exception.__cause__` là `TransientFailure`, hai bộ đếm đều bằng 1 và `pauses==[]`; so sánh byte trong `store.objects` với `b"sample"`. `put` đã lưu trước timeout nhưng `head` không trả bằng chứng, nên ứng dụng phải giữ kết quả chưa xác định chứ không upload lại mù quáng.
4. Với từng sự kiện, dùng fake mới để lịch lỗi và số lần gọi không rò sang ca khác. `timeout_mid` phải gây `TransientFailure`, `expired_mid` gây `PermissionExpired`, `corrupt` gây `IntegrityFailure`. Đặt phép gán bên trong khối bắt ngoại lệ, không trong vòng đọc chunk; sau lỗi assert `published==b"old"` và `get=1`. Khi hàm không trả kết quả, phép gán không xảy ra nên dữ liệu dở không thể thay kết quả đã công bố.
5. Tính `remaining = deadline - clock()` trước mỗi I/O và dùng nó để giới hạn timeout I/O của adapter; kiểm tra lại đồng hồ sau thao tác. Sau timeout, đối soát trong ngân sách còn lại. Nếu vẫn chưa xác nhận được và `clock() + backoff >= deadline`, ném `UploadUncertain` trước khi gọi hàm chờ hoặc bắt đầu lần tạo kế tiếp. Đồng hồ giả tiến từ 0.0 lên 2.0 sau `put`, rồi 3.5 sau `head`; vì `3.5 + 2.0 > 5.0`, ca dừng với đúng các số đếm đã yêu cầu. Ca này tính cả thời gian đối soát và backoff chứ không chỉ đếm vòng retry; thuật toán còn phải giữ điều kiện tạo và mã thao tác cũ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lời gọi upload không báo lỗi vẫn chưa đủ làm tiêu chí nghiệm thu dữ liệu?
2. Fake trong bộ đơn vị khác gì kiểm thử hợp đồng của adapter, và vì sao fake đạt chưa chứng minh cấu hình SDK đúng?
3. Timeout trước khi ghi và timeout sau khi ghi khác nhau ở đâu? Bên gọi có thể tự phân biệt chỉ từ ngoại lệ timeout không?
4. Từ chối quyền ngay ở `put` khác gì từ chối quyền ở bước `head` sau timeout? Hai trường hợp nên công bố trạng thái nào?
5. Vì sao độ dài đúng, ETag có giá trị hoặc checksum nằm trong metadata tự khai báo chưa đủ kết luận toàn vẹn?
6. Vì sao rollback cơ sở dữ liệu không giải quyết được upload đã ghi xong, và worker chạy lại cần giữ thông tin gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cần kiểm chứng đúng byte, kích thước, checksum và đối tượng/phiên bản mong đợi; phản hồi không lỗi chỉ nói lời gọi đã được xử lý theo hợp đồng API. Bộ test phải nối từ upload đến download đã xác minh trước khi kết luận luồng dữ liệu đúng.
2. Fake mô hình hóa hợp đồng do nhóm chọn trong bộ nhớ, còn test hợp đồng kiểm tra adapter thực sự dịch tham số, kết quả và ngoại lệ của SDK đúng như mô hình. Fake không gọi SDK, endpoint hay danh tính nên không xác nhận được cấu hình hoặc quyền của môi trường tích hợp.
3. Timeout trước ghi có thể chưa để lại đối tượng; timeout sau ghi có thể đã lưu nhưng mất xác nhận. Ngoại lệ đơn lẻ không cho biết máy chủ đã commit hay chưa, nên bên gọi phải đối soát được cấp quyền hoặc giữ trạng thái chưa xác định.
4. Theo hợp đồng fake, quyền bị từ chối trước `put` là thao tác bị từ chối và không retry. Khi `put` đã timeout rồi `head` bị từ chối, upload có thể đã xảy ra nên trả `UploadUncertain`; không đổi thành kết luận chắc chắn đã thất bại hay đã thành công.
5. Byte có thể đổi mà độ dài không đổi; ETag không phải luôn là hàm băm toàn bộ nội dung; metadata tự khai báo chỉ là nhãn. Cần bằng chứng checksum được dịch vụ xác minh hoặc băm byte thực sự đọc về theo hợp đồng adapter, rồi so với giá trị mong đợi đáng tin cậy.
6. Kho đối tượng không tự tham gia giao dịch cơ sở dữ liệu của ứng dụng nên rollback bản ghi không thu hồi upload. Worker phải giữ khóa đối tượng, mã thao tác, kích thước và checksum mong đợi để đối soát khi chạy lại, tránh ghi đè hoặc phát hiệu ứng thành công hai lần.

</details>

## Checklist nghiệm thu

- [ ] Từng ca dùng fake mới hoặc namespace riêng; fixture chỉ chứa byte vô hại, không có thông tin đăng nhập hay dữ liệu cá nhân.
- [ ] Roundtrip kiểm tra đúng byte, độ dài và checksum cho cả fixture nhị phân lẫn đối tượng rỗng; khóa không tồn tại vẫn gây lỗi riêng.
- [ ] Có ca timeout trước ghi, sau ghi và không đối soát được; assertion phân biệt thành công đã xác nhận với `UploadUncertain`.
- [ ] Lỗi quyền ở upload, đầu download và giữa download đều không retry hoặc xuất bản phần nhận dở.
- [ ] Gửi lại cùng mã thao tác xác nhận đối tượng cũ; dữ liệu hoặc mã khác báo xung đột và giữ nguyên byte có sẵn.
- [ ] Download dùng staging mới mỗi lần thử; lỗi độ dài, checksum và hết ngân sách đều giữ nguyên kết quả đã công bố trước đó.
- [ ] Số lần thử, số lệnh đối soát và thời gian chờ có assertion; thiết kế deadline tính cả retry bên trong SDK, không chỉ vòng lặp ứng dụng.
- [ ] Bộ đơn vị không gọi mạng, không ngủ thật; đồng hồ và hàm chờ được tiêm khi kiểm tra ngân sách thời gian.
- [ ] Tích hợp bị chặn hoặc bỏ qua có lý do khi thiếu cấu hình được duyệt; không fallback sang môi trường sử dụng thật và log không chứa bí mật.
- [ ] Cleanup chỉ đụng tài nguyên thuộc chính ca và được phép xóa; lỗi cleanup được ghi riêng, không che lỗi chính hoặc báo dọn sạch khi chưa xác nhận.

## Tổng kết

Một bộ kiểm thử đáng tin không chỉ chứng minh đường thành công. Nó chứng minh rằng khi quyền hết hiệu lực, mạng gián đoạn hoặc tiến trình phải phục hồi, ứng dụng vẫn giữ đúng dữ liệu, không công bố thành công sai và không hành động ngoài quyền đã được cấp.

## Tài liệu tham khảo

- [Python: unittest](https://docs.python.org/3/library/unittest.html): Tra `TestCase`, `setUp`, `subTest`, các assertion và cách chạy bộ kiểm thử từ dòng lệnh.
- [Botocore: Config reference](https://docs.aws.amazon.com/botocore/latest/reference/config.html): Tra `connect_timeout`, `read_timeout` và cấu hình retry khi xác định ngân sách cho adapter SDK.
- [Amazon S3: Checking object integrity](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity.html): Tra cơ chế checksum cho upload/download để phân biệt metadata mô tả với bằng chứng toàn vẹn do dịch vụ xử lý.
- [Amazon S3: Conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html): Tra điều kiện ghi và hành vi khi khóa đã tồn tại trước khi ánh xạ sang hợp đồng `put_if_absent` của adapter.
