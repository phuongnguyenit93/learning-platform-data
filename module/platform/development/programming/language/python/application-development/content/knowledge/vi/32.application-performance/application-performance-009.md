# Phát hiện rò rỉ tài nguyên và theo dõi biến động hiệu năng qua các bản phát hành

> **Trọng tâm bài học:** Phát hiện dấu hiệu giữ tài nguyên sai vòng đời trong ứng dụng do mình sở hữu và phân biệt chúng với thay đổi hiệu năng giữa các bản phát hành. **Nguyên tắc cốt lõi:** Đối chiếu hợp đồng cleanup tại các mốc hoàn tất tương đương, rồi mới diễn giải số liệu; dùng dữ liệu tổng hợp, assertion với đối tượng giả lập và hồ sơ tĩnh thay vì gây cạn tài nguyên hoặc tạo tải.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt cấp phát tạm thời, bộ nhớ bị giữ lại, bộ đệm có chủ đích và rò rỉ tài nguyên.
- Đọc chuỗi số liệu và báo cáo phân bổ bộ nhớ mà không coi một đường biểu diễn tăng là bằng chứng đủ.
- Diễn đạt hợp đồng thu hồi tài nguyên và kiểm tra hợp đồng bằng đối tượng giả lập nhỏ.
- So sánh các bản phát hành bằng số liệu tĩnh, ngưỡng tuyệt đối lẫn tương đối và điều kiện hợp lệ của phép so sánh.
- Đề xuất quyết định giữ bản phát hành, điều tra thêm hoặc chấp nhận một đánh đổi đã được giải thích.

Một ứng dụng Python có thể xử lý đúng kết quả nhưng giữ lại tài nguyên sau khi công việc đã kết thúc. Một bản phát hành cũng có thể chậm hơn dù không có rò rỉ nào. Hai vấn đề này cần được theo dõi cùng nhau nhưng không được kết luận thay cho nhau.

Trong chương **Hiệu năng ứng dụng**, bài này nối việc quản lý vòng đời tài nguyên với quyết định phát hành ứng dụng Python: từ CLI xử lý tệp, tác vụ nền, đến API dùng cơ sở dữ liệu và dịch vụ web chạy trên WSGI hoặc ASGI. Trọng tâm là đọc bằng chứng, xác định trách nhiệm thu hồi và so sánh đúng điều kiện, không phải tìm cách làm hệ thống cạn tài nguyên.

**Phạm vi an toàn và phiên bản:** Toàn bộ bảng số liệu, tên bản phát hành và đối tượng giả lập dưới đây đều là dữ liệu tổng hợp. Các đoạn mã chỉ minh họa phân tích tại chỗ hoặc hợp đồng cleanup, không mở tệp, socket, kết nối cơ sở dữ liệu, luồng hay tiến trình. Bài không yêu cầu tạo tải, gây lỗi hệ thống, mở tài nguyên đến giới hạn, gửi yêu cầu thăm dò hay thực thi bài học. Tên API thư viện chuẩn được đối chiếu theo tài liệu Python 3.13; phần SQLAlchemy nói rõ phạm vi tài liệu 2.0. Khi áp dụng vào dự án, phải đối chiếu phiên bản đã khóa trong môi trường phát hành.

## 1. Bắt đầu bằng vòng đời và quyền sở hữu

### 1.1. Rò rỉ là vi phạm hợp đồng sống còn của tài nguyên

Một tài nguyên có vòng đời dự kiến: được tạo hoặc mượn, được sử dụng, rồi được giải phóng hoặc trả lại. Rò rỉ xảy ra khi vòng đời thực kéo dài ngoài phạm vi cần thiết mà không có lý do thiết kế hợp lệ.

Có hai nhóm cần phân biệt:

- **Giữ lại bộ nhớ không cần thiết:** đối tượng vẫn có thể truy cập qua một tham chiếu, chẳng hạn danh sách lịch sử không giới hạn hoặc callback giữ đối tượng yêu cầu đã xong. Trình thu gom rác không biết rằng nghiệp vụ đã hết cần đối tượng ấy.
- **Không trả tài nguyên bên ngoài:** phạm vi xử lý đã xong nhưng lease kết nối, tệp, response stream hoặc tác vụ con vẫn chưa được kết thúc đúng hợp đồng. Việc đối tượng Python nhỏ không có nghĩa tài nguyên mà nó đại diện cũng nhỏ.

Trong CPython, cơ chế đếm tham chiếu và bộ thu gom chu trình không thay thế thiết kế vòng đời. Cũng không nên coi `gc.collect()` là cách sửa việc ứng dụng vẫn giữ tham chiếu sống. Tài liệu `gc` còn lưu ý rằng `DEBUG_LEAK` bao gồm chế độ giữ lại đối tượng để kiểm tra, nên công cụ chẩn đoán có thể làm thay đổi trạng thái quan sát. Bài này không bật các chế độ đó. [Tài liệu Python 3.13 về `gc`](https://docs.python.org/3.13/library/gc.html).

### 1.2. Viết hợp đồng trước khi nhìn biểu đồ

Với mỗi loại tài nguyên, trả lời bốn câu hỏi:

1. Ai tạo hoặc mượn nó?
2. Ai sở hữu trách nhiệm kết thúc vòng đời?
3. Thời điểm nào công việc thực sự hoàn tất?
4. Tại thời điểm đó, trạng thái nào được phép còn lại?

Sơ đồ sau mô tả hợp đồng của một hàm được giao quyền đóng lease giả lập. Ba nhánh là các đường thoát cần đối chiếu trong mã, không phải hướng dẫn gọi dịch vụ hay tạo tải:

```mermaid
flowchart TD
    A["Nhận lease và quyền sở hữu cleanup"] --> B["Xử lý bản ghi giả lập"]
    B --> C["Trả về kết quả bình thường"]
    B --> D["Trả về sớm khi không có bản ghi"]
    B --> E["Ngoại lệ kiểm tra đầu vào"]
    C --> F["Thoát phạm vi và gọi cleanup"]
    D --> F
    E --> F
    F --> G["Đối chiếu assertion về trạng thái đã trả"]
    G --> H["Ghi kết luận và giới hạn bằng chứng"]
```

| Tài nguyên | Phạm vi sở hữu điển hình | Điều kiện cần xác nhận ở cuối phạm vi |
|---|---|---|
| Tệp đầu vào của CLI | Một lượt xử lý tệp | Tệp đã đóng sau khi đọc xong hoặc thoát sớm |
| Lease kết nối DB | Một đơn vị công việc | Lease đã trả; trạng thái giao dịch được xử lý đúng |
| HTTP client dùng chung | Vòng đời một worker ứng dụng | Yêu cầu không giữ response stream; client được đóng khi worker kết thúc |
| Tác vụ nền con | Phạm vi nghiệp vụ hoặc bộ quản lý tác vụ | Đã hoàn tất hoặc đã được hủy và chờ thu dọn theo hợp đồng |
| Bộ đệm kết quả | Thành phần sở hữu cache | Có giới hạn dung lượng, chính sách hết hạn và lý do giữ dữ liệu |
| Đối tượng yêu cầu | Vòng đời yêu cầu và phần xử lý kéo dài hợp lệ | Không còn bị giữ bởi registry hoặc callback sau thời điểm đó |

Không buộc mọi chỉ số về 0. Một pool giữ các kết nối rảnh để tái sử dụng có thể hoàn toàn đúng. Ngược lại, nếu một yêu cầu chỉ mượn client dùng chung, đóng toàn bộ client khi yêu cầu kết thúc sẽ phá vòng đời của chủ sở hữu.

Với response dạng luồng, thời điểm hàm handler trả về chưa chắc là thời điểm luồng đã được tiêu thụ hoặc đóng. Khi đọc mã WSGI/ASGI, cần lần theo quyền sở hữu tới phần kết thúc stream và shutdown của worker, thay vì chỉ nhìn cuối hàm.

## 2. Chọn tín hiệu đúng và tránh kết luận từ một con số

### 2.1. Ba kiểu tăng khác nhau

- **Tăng rồi ổn định:** có thể do khởi tạo lười, làm nóng cache hoặc pool. Cần biết giới hạn và trạng thái ổn định dự kiến.
- **Tăng khi đang có việc rồi giảm:** có thể là dữ liệu đang xử lý, hàng đợi hoặc bộ nhớ tạm. Cần đối chiếu với số công việc đang hoạt động.
- **Phần còn lại tăng qua nhiều điểm hoàn tất tương đương:** là dấu hiệu đáng điều tra, nhất là khi số lease chưa trả hoặc tác vụ chưa kết thúc cũng tăng.

Một mẫu cao đơn lẻ có thể là đỉnh tạm thời. Một đường phẳng ngắn cũng chưa chứng minh không có rò rỉ chậm. Hãy ghi rõ kết luận chỉ áp dụng cho khoảng dữ liệu, loại công việc và phạm vi tiến trình đang được xem xét.

### 2.2. Đọc các nhóm tín hiệu cạnh nhau

| Tín hiệu trong báo cáo sẵn có | Giúp trả lời | Không tự chứng minh được |
|---|---|---|
| Bộ nhớ Python đang được theo dõi | Phần cấp phát được công cụ nhìn thấy có còn tăng sau công việc không? | Toàn bộ bộ nhớ tiến trình có rò rỉ hay không |
| RSS hiện tại của từng worker | Bộ nhớ cư trú của tiến trình thay đổi ra sao? | Đối tượng hay thư viện nào chịu trách nhiệm |
| Số descriptor/handle đang mở | Số tài nguyên hệ điều hành còn mở có lệch trạng thái dự kiến không? | Mỗi tài nguyên đang mở đều bị rò rỉ |
| Số lease DB đang mượn | Công việc xong có trả lease không? | Tổng số kết nối còn mở trong pool phải bằng 0 |
| Tác vụ ứng dụng còn hoạt động | Công việc con có kết thúc theo phạm vi không? | Mọi task của runtime đều do ứng dụng tạo |
| Độ sâu hàng đợi và công việc đang xử lý | Tài nguyên còn lại có thể thuộc công việc chưa xong không? | Mọi tăng trưởng là do rò rỉ |
| Độ trễ, CPU, tỷ lệ lỗi | Bản phát hành có thay đổi hành vi phục vụ không? | Nguyên nhân chắc chắn là thiếu tài nguyên |

Không thay RSS hiện tại bằng `resource.getrusage(...).ru_maxrss`: trường này là **RSS lớn nhất**, không phải giá trị hiện tại. Module `resource` có phạm vi nền tảng Unix và các thông tin chi tiết phụ thuộc hệ điều hành. Báo cáo phải giữ tên trường gốc, đơn vị và cách chuẩn hóa; không mặc định mọi nguồn đều dùng cùng đơn vị. [Tài liệu Python 3.13 về `resource`](https://docs.python.org/3.13/library/resource.html).

Python có bộ quản lý heap và các chính sách cấp phát riêng; extension cũng có thể cấp phát vùng nhớ ngoài bộ quản lý Python. Vì vậy RSS và kích thước các đối tượng Python không có quan hệ một-một. Từ kiến trúc này, không thể suy ra một rò rỉ chỉ vì RSS chưa giảm ngay khi đối tượng được giải phóng. Đây là suy luận chẩn đoán, không phải bảo đảm rằng RSS luôn ổn định. [Tài liệu quản lý bộ nhớ CPython 3.13](https://docs.python.org/3.13/c-api/memory.html).

### 2.3. Giữ ngữ cảnh của số liệu

Một hàng số liệu thiếu nhãn có thể dẫn tới một kết luận sai dù phép tính đúng. Tối thiểu cần biết:

- Mã bản dựng, revision, bản băm tệp khóa phụ thuộc và cấu hình tính năng.
- Phiên bản Python, loại bản dựng, hệ điều hành, kiến trúc và nhóm máy.
- Số worker, kiểu WSGI/ASGI, số tiến trình và tuổi của worker được quan sát.
- Nhóm đầu vào, kích thước đầu vào, loại thao tác và chính sách cache.
- Điểm đánh dấu khởi động, hoàn tất công việc, restart và thay đổi số worker.
- Đơn vị đo, phạm vi mỗi worker hay toàn dịch vụ, công cụ và cấu hình quan sát.

Tổng RSS tăng khi số worker tăng không tương đương RSS mỗi worker tăng. Sau restart, bộ đếm tích lũy có thể trở về đầu; không nối hai đoạn dữ liệu như một tiến trình liên tục. Số liệu thiếu phải được đánh dấu thiếu, không thay bằng 0.

## 3. Đọc một hồ sơ nghi ngờ rò rỉ từ dữ liệu tổng hợp

Giả sử ứng dụng sở hữu một bộ xử lý báo cáo. Bảng sau mô tả **một worker giả định**, đã qua khởi tạo. Tại mỗi điểm, công việc trong phạm vi đang xét đã hoàn tất, không có yêu cầu hoặc tác vụ con đang xử lý. `Số việc đã xong` là nhãn của dữ liệu tổng hợp, không phải hướng dẫn tạo tải.

| Số việc đã xong | Python còn lại A (MiB) | Python còn lại B (MiB) | Lease chưa trả A | Lease chưa trả B |
|---:|---:|---:|---:|---:|
| 0 | 64,0 | 64,0 | 0 | 0 |
| 20 | 64,4 | 65,0 | 0 | 1 |
| 40 | 64,3 | 66,0 | 0 | 2 |
| 60 | 64,5 | 67,0 | 0 | 3 |

Trong ví dụ này, 1 MiB = 1.048.576 byte. Các điểm của A gợi ý trạng thái còn lại gần ổn định trong cửa sổ quan sát. B có hai tín hiệu đồng hướng: phần nhớ còn lại tăng và lease chưa trả tăng dù phạm vi công việc đã xong.

Một cách tóm tắt thô là:

```text
độ tăng còn lại trên một việc
    = (giá trị cuối - giá trị đầu) / (số việc cuối - số việc đầu)

B: (67,0 - 64,0) / 60 = 0,05 MiB/việc = 51,2 KiB/việc
A: (64,5 - 64,0) / 60 ≈ 0,0083 MiB/việc
```

Đây là độ dốc hai đầu, không phải mô hình thống kê hay bằng chứng rằng tăng trưởng sẽ tiếp tục mãi. Không dùng nó để dự báo chính xác thời điểm cạn bộ nhớ. B đáng được điều tra quyền sở hữu lease trước; chưa đủ dữ kiện để nói ba lease giải thích toàn bộ 3 MiB tăng thêm.

### 3.1. Tách nơi cấp phát và nơi giữ lại

`tracemalloc` ghi dấu cấp phát bộ nhớ Python. `take_snapshot()` tạo ảnh chụp; `snapshot_sau.compare_to(snapshot_truoc, 'lineno')` so chênh lệch theo dòng. `get_traced_memory()` trả về bộ nhớ hiện tại và đỉnh được theo dõi. Cấp phát trước lúc bắt đầu theo dõi không có đầy đủ trong hồ sơ; lưu thêm frame tăng chi phí công cụ. [Tài liệu Python 3.13 về `tracemalloc`](https://docs.python.org/3.13/library/tracemalloc.html).

Ví dụ báo cáo tổng hợp tại hai mốc cùng vòng đời:

| Nhãn vị trí cấp phát minh họa | Chênh lệch kích thước (KiB) | Chênh lệch số block |
|---|---:|---:|
| `reports/builder.py:48` | +896 | +56 |
| `reports/registry.py:21` | +128 | +16 |
| `reports/formatting.py:73` | -64 | -8 |

Dòng tạo đối tượng là đầu mối, chưa chắc là nơi giữ đối tượng sống. Cần đọc đường đi quyền sở hữu trong mã đã được phép xem: ai đưa kết quả vào registry, callback nào giữ tham chiếu, ai phải bỏ chúng sau hoàn tất? Không kết luận chỉ vì vị trí ấy đứng đầu bảng.

Khi so hai bản phát hành, số dòng có thể đổi do chỉnh sửa mã. Cần ánh xạ về cùng chức năng và cùng giai đoạn nghiệp vụ; không tự xem `builder.py:48` ở hai revision là cùng một vị trí logic. Với hai snapshot trong cùng bản dựng, cũng cần cùng bộ lọc và cùng cấu hình quan sát.

Nếu Python còn lại phẳng mà RSS tăng, phải để ngỏ nhánh bộ nhớ native, vùng đệm của thư viện hoặc khác biệt cách đo. Nếu lease tăng mà bộ nhớ gần phẳng, vẫn có vi phạm hợp đồng tài nguyên. Không có một công cụ bộ nhớ nào thay thế toàn bộ các hợp đồng này.

### 3.2. Phát biểu giả thuyết có thể bác bỏ

Một giả thuyết hữu ích có cấu trúc:

> Sau khi báo cáo kết thúc, registry của thành phần xuất báo cáo có thể vẫn giữ lease. Cần kiểm tra nhánh hoàn tất và trạng thái registry; nếu registry đã rỗng và lease đã trả đúng, giả thuyết này chưa giải thích được số liệu.

Nó tốt hơn câu “Python không giải phóng RAM” vì chỉ rõ thành phần, thời điểm, trách nhiệm và điều kiện phản chứng. Bước tiếp theo là xem bằng chứng tĩnh và hợp đồng thu hồi, không cố tạo tình huống cạn tài nguyên để chứng minh.

## 4. Sản phẩm mẫu: bảo vệ cleanup bằng phạm vi rõ ràng

**Kịch bản đầu-cuối:** Nhóm phát triển sở hữu thành phần xem trước số bản ghi của báo cáo. Hàm `preview_count` được giao quyền đóng một lease sau khi đọc một bản ghi trong bộ nhớ. Đầu vào gồm ba ca độc lập: `{"count": "2"}`, không có bản ghi (`None`) và `{"count": "not-an-integer"}`. Mỗi ca nhận một `FakeLease` mới, không dùng chung trạng thái giữa các ca.

Sản phẩm mẫu là toàn bộ định nghĩa lớp, hàm xử lý và ba hàm assertion bên dưới, kèm bảng đầu ra để đọc đối chiếu. Không cần kết nối adapter thật hoặc thực thi các hàm để hoàn thành bài học. Hợp đồng yêu cầu kết quả hợp lệ được giữ nguyên, nhánh không có dữ liệu trả `None`, lỗi chuyển đổi vẫn lộ ra, và lease không còn active ở cả ba đường thoát.

### 4.1. Mẫu kiểm tra với tài nguyên giả lập

Đoạn mã sau dùng một lease thuần Python. Nó chỉ có cờ trạng thái và bộ đếm, không đại diện cho kết nối thật. Việc chuyển đổi dữ liệu không hợp lệ chỉ minh họa ngoại lệ kiểm tra đầu vào trong bộ nhớ, không gây lỗi cho hệ thống bên ngoài.

`contextlib.closing()` gọi `close()` khi ra khỏi khối, kể cả khi có ngoại lệ. Ví dụ này chỉ áp dụng cho đối tượng mà hàm thực sự sở hữu quyền đóng. [Tài liệu Python 3.13 về `contextlib.closing`](https://docs.python.org/3.13/library/contextlib.html#contextlib.closing).

```python
from contextlib import closing
from dataclasses import dataclass


@dataclass
class FakeLease:
    active: bool = True
    close_calls: int = 0

    def close(self):
        if self.active:
            self.active = False
            self.close_calls += 1


def preview_count(lease, record):
    with closing(lease):
        if record is None:
            return None
        return int(record["count"])


def assert_released(lease):
    assert lease.active is False
    assert lease.close_calls == 1


def test_normal_return():
    lease = FakeLease()
    assert preview_count(lease, {"count": "2"}) == 2
    assert_released(lease)


def test_early_return():
    lease = FakeLease()
    assert preview_count(lease, None) is None
    assert_released(lease)


def test_validation_error():
    lease = FakeLease()
    try:
        preview_count(lease, {"count": "not-an-integer"})
    except ValueError:
        pass
    else:
        raise AssertionError("ValueError must remain visible")
    assert_released(lease)
```

Các hàm kiểm tra được trình bày để đọc và đối chiếu; không có lệnh gọi chạy chúng trong bài. Hợp đồng được biểu diễn là: ba đường thoát đều gọi đóng và ngoại lệ kiểm tra đầu vào không bị nuốt. Đối tượng giả lập làm được điều đó một cách xác định mà không cần hệ điều hành cấp bất kỳ handle nào.

| Ca độc lập | Kết quả hoặc ngoại lệ mong đợi | Trạng thái cuối mong đợi |
|---|---|---|
| Bản ghi có `count` là chuỗi `"2"` | Trả số nguyên `2` | `active=False`, `close_calls=1` |
| Không có bản ghi | Trả `None`, không báo lỗi | `active=False`, `close_calls=1` |
| Chuỗi không chuyển thành số nguyên | Truyền tiếp `ValueError` | `active=False`, `close_calls=1` |

**Phân tích thiết kế:**

1. **Quyền sở hữu được chốt trước:** `preview_count` chỉ đóng lease vì hợp đồng đã giao trách nhiệm ấy cho hàm. Mẫu này không áp dụng nguyên xi cho client dùng chung mà hàm chỉ mượn.
2. **Một phạm vi cleanup cho ba đường thoát:** `closing` bao quanh cả kiểm tra `None` và chuyển đổi số, nên nhánh trả sớm hay ngoại lệ không bỏ qua điểm thu hồi. Không cần sao chép lời gọi đóng vào từng nhánh rồi dễ bỏ sót một nhánh mới.
3. **Kiểm tra kết quả cùng trạng thái tài nguyên:** Chỉ nhận đúng số `2` chưa đủ; assertion cuối còn yêu cầu trạng thái đã trả. Nhánh lỗi xác nhận ngoại lệ vẫn truyền ra thay vì bị cleanup che bằng kết quả thành công giả.
4. **Bằng chứng có giới hạn rõ ràng:** Lease thuần Python giúp tách hợp đồng vòng đời khỏi adapter ngoài hệ thống. Trong lớp mẫu, `close_calls` đếm lần chuyển từ active sang inactive, không đếm mọi lần gọi `close()` sau khi đã inactive; assertion này không chứng minh không có lời gọi đóng thừa. Nếu hợp đồng cần phát hiện điều đó, bộ đếm lời gọi phải được thiết kế riêng khi rà soát test double.

Giới hạn của bằng chứng này cũng quan trọng: nó chưa chứng minh adapter thật gọi đúng API, một kết nối thật đã trả về pool, hay `close()` thật không thất bại. Nếu thao tác thu hồi thật có thể lỗi, thiết kế cần làm lỗi đó quan sát được và không báo thành công giả. Không đánh dấu tài nguyên đã trả chỉ vì đã bắt đầu lời gọi cleanup.

### 4.2. Đặt trách nhiệm đúng chỗ trong ứng dụng

| Phạm vi | Cần làm rõ khi đọc mã | Sai lầm cần tránh |
|---|---|---|
| CLI | Thoát sớm ở phân tích đầu vào có đi qua khối thu hồi không? | Chờ tiến trình kết thúc để thay thế mọi cleanup |
| Yêu cầu API | Ai kết thúc giao dịch, lease và response stream? | Đóng tài nguyên dùng chung của worker ở cuối mỗi yêu cầu |
| Tác vụ nền | Ai sở hữu tài nguyên xuyên suốt công việc và kết thúc chúng? | Giữ tài nguyên của yêu cầu để dùng sau khi yêu cầu kết thúc |
| Worker WSGI/ASGI | Tài nguyên dùng chung được khởi tạo và kết thúc ở vòng đời nào? | Dùng biến toàn cục mà không có chủ sở hữu shutdown |
| Cache/registry | Giới hạn và quy tắc loại bỏ được quy định ở đâu? | Chỉ tăng dung lượng để che tăng trưởng không có giới hạn |

Với SQLAlchemy 2.0, đóng proxy kết nối của pool thường là **trả kết nối về pool**, không đồng nghĩa đóng kết nối DBAPI vật lý ngay. Vì vậy cần phân biệt số lease đang mượn với số kết nối rảnh được giữ theo cấu hình. [Tài liệu SQLAlchemy 2.0 về connection pooling](https://docs.sqlalchemy.org/en/20/core/pooling.html).

Với HTTPX, `Client` dùng connection pooling; tài liệu khuyến nghị context manager hoặc đóng client rõ ràng. Client sống theo worker có thể là chủ đích, nhưng phải có điểm kết thúc vòng đời. Không thể lấy việc client còn sống làm bằng chứng rằng response riêng lẻ đã được thu hồi. [Tài liệu HTTPX về client](https://www.python-httpx.org/advanced/clients/).

Với ASGI và `asyncio`, lệnh hủy task không phải bằng chứng task đã thu dọn xong. Tài liệu khuyến nghị `try/finally` và thường truyền tiếp `CancelledError` sau cleanup. `TaskGroup` có từ Python 3.11 và chờ các task trong nhóm khi thoát phạm vi. Nó hỗ trợ cấu trúc sở hữu, không tự đóng mọi tài nguyên nghiệp vụ mà task dùng. [Tài liệu Python 3.13 về hủy tác vụ và TaskGroup](https://docs.python.org/3.13/library/asyncio-task.html#task-cancellation).

## 5. So sánh bản phát hành: xác minh tính tương đương trước phép tính

### 5.1. Đơn vị so sánh phải được định nghĩa

Một so sánh hữu ích có ít nhất ba thành phần:

- **Baseline:** bản dựng cụ thể đã chấp nhận, không phải nhãn mơ hồ “bản trước”.
- **Candidate:** bản dựng đang xem xét với đầy đủ phụ thuộc và cấu hình.
- **Hợp đồng so sánh:** điều gì được giữ giống nhau, chỉ số nào được xét và thay đổi bao nhiêu thì cần dừng.

Mã ứng dụng, Python, thư viện native, phụ thuộc, cấu hình pool và số worker đều có thể ảnh hưởng kết quả. Nếu chúng cùng thay đổi, có thể đánh giá cả gói phát hành nhưng chưa thể quy nguyên nhân cho một commit. Chuyển định dạng đóng gói hoặc image nền cũng phải được ghi nhận.

| Thuộc tính | Điều kiện để đặt cạnh nhau | Nếu không đạt |
|---|---|---|
| Chức năng và kết quả | Cùng hợp đồng đầu ra, không mất dữ liệu | Không công nhận “nhanh hơn” nhờ làm thiếu việc |
| Đầu vào | Cùng nhóm và kích thước dữ liệu | Tách nhóm hoặc ghi không so sánh được |
| Máy, runtime, worker | Cùng điều kiện hoặc đã giải thích thay đổi | Không gán chênh lệch cho riêng mã ứng dụng |
| Cache và tuổi worker | Cùng giai đoạn khởi động hoặc ổn định | Báo cáo hai giai đoạn riêng |
| Cấu hình đo | Cùng cách tổng hợp và trạng thái công cụ | Không trộn số có và không có chi phí quan sát |
| Tỷ lệ lỗi và công việc hoàn tất | Kết quả vẫn đủ, lỗi nằm trong điều kiện chấp nhận | Không dùng độ trễ thấp để che lỗi tăng |

Tất cả các điều kiện trên được xem xét từ hồ sơ đã có trong bài. Không cần và không nên gửi thêm yêu cầu vào một dịch vụ để hoàn thành ví dụ.

### 5.2. Dùng ngưỡng tuyệt đối cùng ngưỡng tương đối

Với chỉ số mà thấp hơn là tốt hơn:

```text
delta_abs = candidate - baseline
delta_pct = 100 × delta_abs / baseline       (chỉ khi baseline > 0)
budget = max(ngưỡng_tuyệt_đối, baseline × ngưỡng_tỷ_lệ)

Cờ vượt ngân sách khi delta_abs > budget.
```

Quy tắc này tránh làm quá một thay đổi phần trăm lớn trên baseline rất nhỏ. Nếu baseline bằng 0, không tính phần trăm; dùng ngưỡng tuyệt đối thích hợp. Với “lease chưa trả sau khi xong”, hợp đồng có thể yêu cầu đúng 0, nên không dung sai theo tỷ lệ. Với chỉ số cao hơn là tốt hơn, phải đổi chiều phép so sánh, không tái sử dụng máy móc công thức trên.

Ngưỡng là chính sách của dự án dựa trên biến thiên đã hiểu và yêu cầu sản phẩm, không phải hằng số Python hay một bảo đảm thống kê.

### 5.3. Ví dụ tĩnh: chậm hơn nhưng chưa có bằng chứng rò rỉ

Giả định ba báo cáo tổng hợp của mỗi bản có cùng môi trường, đầu vào, số mẫu trong từng báo cáo và giai đoạn ổn định. Cả hai bản đều giữ nguyên kết quả nghiệp vụ và không có lỗi. Các số không phải kết quả thực thi của bài học.

| Chỉ số ở ba báo cáo | Baseline A | Candidate C |
|---|---|---|
| p95 độ trễ mỗi báo cáo (ms) | 100; 102; 98 | 109; 110; 108 |
| RSS cuối cửa sổ (MiB) | 80; 81; 79 | 86; 87; 85 |
| Tăng bộ nhớ còn lại trong cửa sổ (MiB) | 0,1; 0,0; 0,2 | 0,1; 0,2; 0,1 |
| Lease chưa trả sau khi xong | 0; 0; 0 | 0; 0; 0 |

Quy định minh họa:

- Độ trễ: ngân sách lớn hơn giữa 5 ms và 8% baseline.
- RSS cuối cửa sổ: ngân sách lớn hơn giữa 4 MiB và 10% baseline.
- Lease chưa trả sau khi xong: bằng 0 trong cả ba báo cáo.
- Tăng bộ nhớ còn lại: xem xét cùng chuỗi theo thời gian; không tự suy từ RSS cuối cửa sổ.

Mã dưới đây chỉ phân tích hai bộ ba số tổng hợp, không đo hoặc gọi ứng dụng:

```python
from statistics import median


def compare_lower_is_better(baseline, candidate, abs_limit, rel_limit):
    if not baseline or not candidate:
        raise ValueError("Need both groups of summary values")
    if min(baseline) < 0 or min(candidate) < 0:
        raise ValueError("This example expects non-negative metrics")
    if abs_limit < 0 or rel_limit < 0:
        raise ValueError("Limits must be non-negative")

    old = median(baseline)
    new = median(candidate)
    delta = new - old
    budget = max(abs_limit, old * rel_limit)
    return {
        "baseline": old,
        "candidate": new,
        "delta": delta,
        "delta_pct": None if old == 0 else 100 * delta / old,
        "budget": budget,
        "over_budget": delta > budget,
    }


latency = compare_lower_is_better(
    [100, 102, 98], [109, 110, 108], abs_limit=5, rel_limit=0.08
)
rss = compare_lower_is_better(
    [80, 81, 79], [86, 87, 85], abs_limit=4, rel_limit=0.10
)
```

Tính tay từ bảng:

- Độ trễ: trung vị 100 → 109 ms, tăng 9 ms, tức 9%; ngân sách là 8 ms. C vượt ngân sách độ trễ.
- RSS cuối cửa sổ: trung vị 80 → 86 MiB, tăng 6 MiB, tức 7,5%; ngân sách là 8 MiB. C chưa vượt ngân sách RSS minh họa.
- Tăng bộ nhớ còn lại: trung vị đều là 0,1 MiB; lease sau khi xong đều bằng 0. Hồ sơ nhỏ này chưa chỉ ra tăng trưởng tích lũy mới ở C.

**Kết luận đúng:** giữ C để điều tra thay đổi độ trễ theo chính sách minh họa. Không gọi đây là “bản sửa rò rỉ” hay “rò rỉ đã được chứng minh”. RSS nền cao hơn và độ dốc tăng trưởng là hai chiều đánh giá khác nhau.

Trung vị của ba p95 ở đây chỉ là **trung vị của các p95 từng báo cáo**, không phải p95 gộp. Không thể gộp percentile bằng trung bình hoặc trung vị của percentile. Muốn báo cáo percentile toàn nhóm cần dữ liệu hoặc cấu trúc phân phối có thể hợp nhất phù hợp. Ba báo cáo cũng không đủ để tự tuyên bố mức tin cậy thống kê; mã chỉ thực hiện quy tắc ngân sách đã nêu.

Nếu metadata không tương đương, kết quả phải là “chưa so sánh được”, ngay cả khi hàm tính ra một phần trăm đẹp. Hàm ví dụ không xác minh metadata thay cho người đọc, không xử lý mọi dữ liệu lỗi và không phải cổng phát hành hoàn chỉnh.

## 6. Biến bằng chứng thành quy trình phát hành có thể kiểm tra lại

### 6.1. Hồ sơ cần đi cùng artifact

Một hồ sơ tối thiểu cho quyết định phát hành gồm:

1. Mã bản dựng của A và C, revision, tệp khóa phụ thuộc và cấu hình liên quan.
2. Nhóm dữ liệu tổng hợp hoặc dữ liệu đã được phép sử dụng, đơn vị công việc và điểm hoàn tất.
3. Điều kiện tương đương và những khác biệt chưa loại trừ được.
4. Bảng số liệu gốc, đơn vị, cách tổng hợp và điểm đánh dấu restart.
5. Hợp đồng tài nguyên, bản đọc mã về chủ sở hữu và các assertion cleanup liên quan.
6. Ngưỡng đã chọn trước khi ra quyết định và phép tính chênh lệch.
7. Kết luận, giới hạn của bằng chứng, người chịu trách nhiệm và điều kiện xem xét lại.

Không tự nâng baseline lên bản mới chỉ để cờ cảnh báo biến mất. Nếu chấp nhận tăng RSS để đổi lấy tính năng hoặc giảm độ trễ, phải lưu rõ đánh đổi, phạm vi và giới hạn mới được chấp nhận. Lịch sử baseline cần cho phép xem lại quyết định đó.

### 6.2. Theo dõi sau phát hành bằng tín hiệu đã được cho phép

Khi tổ chức đã có hệ thống quan sát hợp lệ, gắn số liệu với mã bản dựng và nhóm worker tương đương giúp nhận ra thay đổi sau phát hành. Chỉ sử dụng các báo cáo đã được cấp quyền; bài không hướng dẫn bật công cụ vào dịch vụ thật hoặc thêm endpoint thăm dò.

Một bảng theo dõi hữu ích đặt cạnh nhau:

- Độ trễ và tỷ lệ lỗi theo nhóm thao tác, không chỉ một trung bình toàn dịch vụ.
- RSS từng worker theo tuổi tiến trình, cùng sự kiện restart.
- Trạng thái lease và tác vụ còn lại tại mốc hoàn tất nghiệp vụ.
- Mức cache đang giữ và giới hạn thiết kế của nó.
- Thay đổi dependency, feature flag và số worker.

Quy tắc cảnh báo cần xét cửa sổ và tính liên tục đã được nhóm vận hành thống nhất. Một điểm nhảy lúc khởi động không nên tự động bị diễn giải như phần dư tăng qua các mốc tương đương. Ngược lại, restart lặp lại có thể che xu hướng của từng worker, nên không được lấy một biểu đồ tổng trông ổn làm bằng chứng sạch.

Dừng phát hành hay quay về artifact đã chấp nhận là quyết định vận hành theo quy trình được ủy quyền. Trong phân tích, cần nêu điều kiện dẫn tới đề xuất đó và giữ nguyên bằng chứng; không sửa ngưỡng, xóa cảnh báo hoặc thay giới hạn hệ thống để làm số liệu đẹp hơn.

### 6.3. Dữ liệu chẩn đoán cũng có vòng đời

Báo cáo traceback có thể lộ đường dẫn nội bộ và tên thành phần. Log hoặc dữ liệu quan sát khác có thể chứa nội dung nhạy cảm nếu cấu hình không phù hợp. Khi lưu hồ sơ:

- Chỉ giữ trường cần cho giả thuyết và quyết định phát hành.
- Dùng nhãn mẫu thay cho định danh người dùng hoặc nội dung yêu cầu.
- Giới hạn người đọc và thời hạn lưu theo chính sách của dự án.
- Không đưa token, chuỗi kết nối hay nội dung khách hàng vào ví dụ và báo cáo chia sẻ.

Không cần một bản chụp toàn bộ trạng thái tiến trình để chứng minh một assertion về lease giả lập.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| “RSS tăng nên chắc chắn rò rỉ Python” | RSS không chỉ phản ánh đối tượng Python; có thể gán sai nguyên nhân cho mã ứng dụng | Đối chiếu vòng đời, trạng thái còn lại và lease tại các mốc hoàn tất tương đương, thay vì kết luận từ RSS đơn lẻ |
| “Gọi GC sau mỗi yêu cầu là đã sửa” | Không sửa quyền sở hữu tham chiếu hoặc lease; tài nguyên vẫn có thể bị giữ | Xác định chủ sở hữu và đường kết thúc; rà nơi bỏ tham chiếu hoặc trả lease đúng phạm vi thay vì thêm GC như cách chữa chung |
| “Kết nối còn mở tức là chưa cleanup” | Pool có thể giữ kết nối rảnh hợp lệ; đóng cả pool sẽ sai phạm vi | Tách lease đang mượn và kết nối do pool sở hữu; đối chiếu lease sau hoàn tất với hợp đồng thay vì yêu cầu tổng kết nối bằng 0 |
| “Trả về khỏi handler là mọi tài nguyên đã hết dùng” | Stream và công việc con có thể còn sống; lấy sai mốc sẽ tạo kết luận sai | Xác định mốc hoàn tất thực sự của stream và tác vụ con, rồi rà chủ sở hữu cleanup tới mốc đó |
| “Đã gọi hủy task tức là task đã dọn xong” | Yêu cầu hủy và hoàn tất thu hồi là hai trạng thái; lease có thể chưa được trả | Xác nhận trạng thái kết thúc theo hợp đồng, đường `finally` và trách nhiệm chờ thu dọn trước khi đánh dấu lease đã trả |
| “Tăng giới hạn tài nguyên là sửa tận gốc” | Không sửa tài nguyên bị giữ sai phạm vi; chỉ che dấu tăng trưởng | Sửa vòng đời bằng chủ sở hữu và assertion rõ ràng; chỉ thay ngân sách khi có lý do được chấp nhận và lưu đánh đổi |
| “p95 mới giảm nên bản phát hành tốt hơn” | Có thể mất công việc, tăng lỗi hoặc đổi nhóm đầu vào; so sánh tốc độ khi ấy không hợp lệ | Kiểm tra tính tương đương và tính đúng trước: đối chiếu kết quả, công việc hoàn tất, tỷ lệ lỗi và metadata rồi mới tính ngân sách |
| “Một lượt đạt ngưỡng chứng minh không rò rỉ” | Bằng chứng chỉ bao phủ cửa sổ và nhánh được xem xét; nhánh thoát khác vẫn chưa được kiểm tra | Giữ giới hạn kết luận, đối chiếu nhiều loại bằng chứng và ghi rõ phạm vi ba nhánh cleanup đã được đọc, không tuyên bố sạch toàn ứng dụng |

## Bài thực hành

Các bài độc lập dưới đây chỉ dùng dữ kiện tĩnh để tính tay, đọc mã và viết kết luận. Không thực thi mã, tạo tải hoặc thăm dò dịch vụ.

**Bài 1: Đọc tín hiệu còn lại.** Sau ba mốc hoàn tất tương đương, báo cáo tổng hợp ghi RSS 120; 120; 121 MiB, Python còn lại 40; 40; 40 MiB và lease chưa trả 0; 1; 2. Không có công việc đang xử lý. Cache và pool có cấu hình không đổi.

- Có đủ dữ liệu để bỏ qua rủi ro vì RSS gần phẳng không?
- Cần kiểm tra hợp đồng nào trước và còn thiếu bằng chứng gì?
- Đầu ra: một kết luận ngắn phân biệt dấu hiệu vi phạm hợp đồng với nguyên nhân chưa được xác nhận.

**Bài 2: Tính ngân sách và xử lý metadata thiếu.** Baseline có trung vị độ trễ 50 ms; candidate có 54 ms. Ngân sách là lớn hơn giữa 3 ms và 5% baseline. Giả định các điều kiện so sánh khác đều hợp lệ.

- Tính chênh lệch tuyệt đối, tương đối, ngân sách và cờ vượt ngân sách.
- Nếu candidate còn thay Python và số worker nhưng không ghi metadata, kết luận phải thay đổi thế nào?

**Bài 3: Rà nhánh hủy và ngoại lệ.** Một bản đọc mã cho thấy tác vụ con đã nhận yêu cầu hủy. Tác giả kết luận mọi lease trong tác vụ đều đã được trả. Hãy viết lại kết luận sao cho không vượt quá bằng chứng và nêu điều cần xác nhận trong vòng đời.

**Bài 4: Tổng hợp phiếu quyết định phát hành.** Hai hồ sơ tổng hợp R1 và R2 đã được xác nhận cùng đầu vào, runtime, số worker, trạng thái cache và kết quả nghiệp vụ; không có lỗi. Trung vị độ trễ R1 là 100 ms, R2 là 107 ms; RSS cuối cửa sổ lần lượt là 80 và 90 MiB. Cả hai có lease sau hoàn tất bằng 0 và chuỗi Python còn lại 64,0; 64,1; 64,0 MiB tại ba mốc tương đương. Ngân sách độ trễ là lớn hơn giữa 5 ms và 8% baseline; ngân sách RSS là lớn hơn giữa 4 MiB và 10% baseline. Chính sách yêu cầu giữ candidate nếu bất kỳ chỉ số nào vượt ngân sách.

- Đầu ra: phiếu gồm chênh lệch, ngân sách và cờ của từng chỉ số; quyết định phát hành; kết luận riêng về dấu hiệu rò rỉ cùng giới hạn bằng chứng.
- Thêm một nhánh biên trong phiếu: nếu phát hiện thiếu bản băm tệp khóa phụ thuộc khiến tính tương đương chưa được xác nhận, trạng thái phép so sánh phải là gì?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Không được bỏ qua rủi ro chỉ vì RSS gần phẳng. Lease sau hoàn tất tăng trái hợp đồng dự kiến bằng 0. Ưu tiên xem ai sở hữu và trả lease, xác minh mốc hoàn tất, phạm vi bộ đếm và các đường thoát. Chưa biết nguyên nhân cụ thể, cũng chưa chứng minh lease là nguyên nhân của mọi thay đổi bộ nhớ.
2. Chênh lệch là 4 ms, tương đương 8%. Ngân sách `max(3; 50 × 0,05)` bằng 3 ms, nên vượt ngân sách. Nếu điều kiện runtime và worker không được ghi nhận đầy đủ, chưa đủ cơ sở gán chênh lệch cho riêng candidate; cần đánh dấu phép so sánh chưa hợp lệ thay vì chỉ tin cờ số học.
3. Có thể viết: “Đã yêu cầu hủy tác vụ, chưa xác nhận cleanup hoàn tất.” Cần xác minh chủ sở hữu đã chờ trạng thái kết thúc phù hợp, lease đã được trả và lỗi cleanup được ghi nhận theo hợp đồng. Không suy diễn từ lời gọi hủy sang trạng thái tài nguyên.
4. Độ trễ tăng 7 ms (7%), ngân sách `max(5; 100 × 0,08) = 8 ms`, nên chưa vượt. RSS tăng 10 MiB (12,5%), ngân sách `max(4; 80 × 0,10) = 8 MiB`, nên vượt. Phiếu phải đề xuất giữ R2 theo chính sách RSS, không gọi đó là rò rỉ đã được chứng minh: lease bằng 0 và phần dư Python trở lại 64,0 MiB chưa chỉ ra tăng trưởng tích lũy trong cửa sổ này, nhưng cũng không chứng minh sạch mọi tài nguyên hay mọi nhánh. Nếu bản băm phụ thuộc còn thiếu và điều kiện tương đương chưa được xác nhận, đánh dấu “chưa so sánh được”; các phép tính chỉ còn là số học tham khảo, không phải kết quả cổng phát hành hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao RSS chưa giảm ngay sau khi bỏ tham chiếu không đủ chứng minh một rò rỉ Python?
2. `tracemalloc` chỉ ra dòng cấp phát lớn nhất có đồng nghĩa đó là dòng giữ đối tượng sống không? Vì sao?
3. Kết nối rảnh trong pool khác lease đang mượn ở điểm nào khi đánh giá cleanup?
4. Dấu hiệu nào giúp phân biệt khởi tạo cache có giới hạn với phần dư tăng sau công việc đã hoàn tất? Cần điều kiện gì để đặt các điểm cạnh nhau?
5. Trung vị của ba p95 từng báo cáo có phải p95 của toàn bộ mẫu gộp không? Điều gì còn thiếu để tính percentile gộp?
6. Nếu baseline bằng 0, vì sao không báo phần trăm tăng và cần dùng quy tắc nào thay thế? Hợp đồng lease bằng 0 có được tự động đổi thành dung sai theo tỷ lệ không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. RSS gồm nhiều vùng bộ nhớ, không chỉ các đối tượng Python đang sống; bộ cấp phát có thể giữ vùng đã cấp để tái sử dụng. Vì vậy cần đối chiếu phần dư tại mốc tương đương, quyền sở hữu và tín hiệu tài nguyên khác, không kết luận từ RSS đơn lẻ.
2. Không. Công cụ ghi dấu nơi cấp phát, còn đối tượng có thể bị registry hoặc callback ở nơi khác giữ tham chiếu. Cần lần theo đường sở hữu và nơi đáng lẽ bỏ tham chiếu để xác định giả thuyết giữ lại.
3. Kết nối rảnh thuộc vòng đời pool và có thể được giữ để tái sử dụng, còn lease thuộc phạm vi mượn của một đơn vị công việc. Cleanup của đơn vị đó phải trả lease đúng hợp đồng, không nhất thiết đóng toàn bộ kết nối vật lý của pool.
4. Cache có giới hạn có thể tăng rồi ổn định theo thiết kế; phần dư tăng qua các mốc hoàn tất tương đương đáng điều tra hơn, nhất là khi lease cũng tăng. Phải có cùng giai đoạn khởi tạo, cấu hình cache, phạm vi worker và trạng thái công việc; nếu không, hình dạng đường biểu diễn có thể gây hiểu nhầm.
5. Không. Percentile không được gộp bằng trung vị hay trung bình của các percentile thành phần. Cần dữ liệu mẫu hoặc cấu trúc phân phối có thể hợp nhất phù hợp; ba giá trị p95 riêng không chứa đủ thông tin về phân phối toàn nhóm.
6. Công thức phần trăm phải chia cho baseline nên không xác định ở 0. Dùng ngưỡng tuyệt đối phù hợp đã chọn trước, nhưng không nới một hợp đồng riêng: nếu lease sau hoàn tất phải bằng 0 thì bất kỳ lease chưa trả nào cũng cần được xử lý theo hợp đồng, không dung sai tỷ lệ tùy tiện.

</details>

## Checklist trước khi xuất bản

- [ ] Hồ sơ chỉ dùng dữ liệu tổng hợp hoặc báo cáo được cấp quyền; không chứa token, chuỗi kết nối hay nội dung khách hàng.
- [ ] Mỗi tài nguyên có chủ sở hữu, phạm vi sử dụng và trạng thái kết thúc được ghi cụ thể; tài nguyên dùng chung không bị đóng nhầm ở phạm vi con.
- [ ] Mốc hoàn tất bao gồm trách nhiệm với stream và tác vụ con; “handler đã trả về” hoặc “đã yêu cầu hủy” không bị dùng thay cho bằng chứng cleanup xong.
- [ ] Bản đọc assertion với `FakeLease` bao phủ đủ trả bình thường, trả sớm và lỗi chuyển đổi; kết quả đầu ra và trạng thái cuối đều khớp bảng mẫu.
- [ ] Giới hạn của test double được ghi rõ: không xác nhận adapter thật, không che lỗi cleanup và không coi bộ đếm chuyển trạng thái là bộ đếm mọi lời gọi.
- [ ] Chỉ số có đơn vị và phạm vi từng worker hay toàn dịch vụ; RSS hiện tại không bị thay bằng `ru_maxrss`, điểm restart và dữ liệu thiếu được đánh dấu.
- [ ] Baseline và candidate có mã bản dựng, revision, phiên bản Python, tệp khóa và metadata môi trường; khác biệt chưa giải thích dẫn tới “chưa so sánh được”.
- [ ] Kết quả nghiệp vụ, công việc hoàn tất và tỷ lệ lỗi được đối chiếu trước khi công nhận cải thiện tốc độ.
- [ ] Ngân sách tuyệt đối và tương đối được ghi trước quyết định; phép tính dùng đúng chiều chỉ số, xử lý baseline 0 và áp dụng đúng điều kiện `delta > budget`.
- [ ] Báo cáo không gọi trung vị các p95 là p95 gộp; quyết định tách riêng vượt ngân sách hiệu năng với bằng chứng rò rỉ, kèm giới hạn cửa sổ và điều kiện xem xét lại.

## Kết luận

Phát hiện rò rỉ bắt đầu từ câu hỏi “tài nguyên này đáng lẽ còn sống đến khi nào?”. Theo dõi hiệu năng giữa các bản phát hành bắt đầu từ câu hỏi “hai hồ sơ này có thực sự so sánh được không?”. Hợp đồng vòng đời, số liệu có ngữ cảnh và ngưỡng đã thống nhất giúp nối hai câu hỏi thành một quyết định phát hành có thể giải thích, mà không cần đẩy ứng dụng tới tình trạng cạn tài nguyên.

## Tài liệu tham khảo

- [Python 3.13: `contextlib.closing`](https://docs.python.org/3.13/library/contextlib.html#contextlib.closing) — Tra cứu hợp đồng gọi `close()` khi rời phạm vi, kể cả đường thoát do ngoại lệ; cơ sở cho mẫu lease giả lập.
- [Python 3.13: `tracemalloc`](https://docs.python.org/3.13/library/tracemalloc.html) — Tra cứu snapshot, so chênh lệch cấp phát và phạm vi bộ nhớ được theo dõi để đọc đúng báo cáo giữ lại bộ nhớ.
- [Python 3.13: quản lý bộ nhớ CPython](https://docs.python.org/3.13/c-api/memory.html) — Tra cứu các miền cấp phát và quan hệ giữa bộ quản lý Python với vùng nhớ khác, tránh đánh đồng RSS với đối tượng Python.
- [SQLAlchemy 2.0: Connection Pooling](https://docs.sqlalchemy.org/en/20/core/pooling.html) — Tra cứu cơ chế trả kết nối về pool và vòng đời pool, giúp phân biệt lease chưa trả với kết nối rảnh hợp lệ.
- [Python 3.13: hủy tác vụ `asyncio`](https://docs.python.org/3.13/library/asyncio-task.html#task-cancellation) — Tra cứu cleanup khi hủy và trách nhiệm quản lý tác vụ, tránh coi yêu cầu hủy là bằng chứng tài nguyên đã được thu hồi.
