# Điều tra rò rỉ bộ nhớ bằng snapshot, xu hướng tài nguyên và bằng chứng đối tượng bị giữ qua nhiều đợt tải

> **Trọng tâm bài học:** Nối xu hướng tài nguyên, chênh lệch snapshot và đường tham chiếu để chứng minh cache đang giữ báo cáo quá vòng đời nghiệp vụ. **Nguyên tắc cốt lõi:** Chỉ kết luận trong phạm vi các mốc so sánh tương đương và sửa chính sách sở hữu, không đồng nhất peak, RSS hay số khối cấp phát với số đối tượng bị giữ.

## Mục tiêu học tập

- Phân biệt bộ nhớ đang dùng, đỉnh sử dụng và dữ liệu còn bị giữ sau công việc.
- Đọc chênh lệch snapshot mà không đánh đồng số khối nhớ với số đối tượng nghiệp vụ.
- Nối vị trí cấp phát với một đường tham chiếu còn tồn tại qua các mốc.
- Đề xuất sửa chính sách sở hữu và đánh giá bằng chứng trước/sau mà không hứa rằng RSS phải giảm ngay.

Một dịch vụ Python trả kết quả đúng vẫn có thể giữ các đối tượng lâu hơn quy định nghiệp vụ. Để giải thích hiện tượng này, cần nối được ba loại bằng chứng: bộ nhớ thay đổi ra sao, phần cấp phát nào tăng, và chủ sở hữu nào còn giữ dữ liệu sau khi công việc kết thúc.

Bài học thuộc chương **Chẩn đoán sự cố vận hành** của **PYTHON_APPLICATION_DEVELOPMENT**. Phương pháp áp dụng cho ứng dụng dòng lệnh xử lý nhiều công việc trong cùng tiến trình, dịch vụ WSGI/ASGI và worker tác vụ nền. Trọng tâm là một lỗi cache nghiệp vụ thông thường trong ứng dụng báo cáo giả lập do nhóm phát triển sở hữu.

**Phạm vi thực hành:** toàn bộ bảng, nhãn đối tượng và sơ đồ dưới đây là dữ liệu tĩnh được biên soạn cho bài học. Có đúng ba đợt, mỗi đợt hai báo cáo mẫu. “Đợt tải” chỉ là tên mốc trong hồ sơ giả lập, không phải yêu cầu tạo tải. Người học phân tích trên giấy; không cần chạy mã, gọi dịch vụ, gắn vào tiến trình, lấy process dump hoặc đọc bản ghi thật. Đoạn Python chỉ để đọc luồng tham chiếu, không dùng để tái tạo số byte trong các bảng.

## 1. Xác định điều gì thực sự sai

### 1.1. Vòng đời nghiệp vụ quan trọng hơn tuổi của biến cục bộ

Giả sử ứng dụng chỉ cần giữ tối đa **hai bản tóm tắt gần đây** để xem lại. Sau đợt thứ ba, sáu bản vẫn nằm trong cache. Đây là lỗi giữ dữ liệu vượt chính sách, dù các đối tượng vẫn hợp lệ và vẫn có thể truy cập.

Cần phân biệt:

| Hiện tượng | Câu hỏi cần đặt |
| --- | --- |
| Cấp phát tạm khi đang làm việc | Sau khi hoàn thành, dữ liệu tạm có còn cần thiết không? |
| Cache có giới hạn đang được lấp đầy | Đã tới giới hạn và có thay thế phần tử cũ chưa? |
| Đối tượng còn được tham chiếu ngoài nhu cầu | Ai giữ nó, và khi nào phải bỏ tham chiếu đó? |
| Số đo cấp tiến trình chưa giảm | Đối tượng còn sống, hay cách cấp phát/ghi nhận tài nguyên giải thích được hiện tượng? |

Đối tượng còn truy cập được không bị thu hồi chỉ vì hàm tạo nó đã trả về. CPython dùng đếm tham chiếu cùng cơ chế xử lý chu trình; không nên dựa vào thời điểm hủy đối tượng như một bảo đảm chung của mọi bản Python. Công cụ gỡ lỗi cũng có thể làm đối tượng sống lâu hơn. Đây là nền tảng để đọc sơ đồ sở hữu trong bài. [Python 3.13: mô hình đối tượng](https://docs.python.org/3.13/reference/datamodel.html#objects-values-and-types).

Với ca cache này, “rò rỉ bộ nhớ” được dùng theo nghĩa **giữ đối tượng quá vòng đời mong muốn**. Chưa có bằng chứng về lỗi trong trình thông dịch hoặc thư viện cấp phát.

### 1.2. Ba mảnh bằng chứng trả lời ba câu khác nhau

1. **Xu hướng tài nguyên:** phần còn lại sau công việc có nhích lên qua các mốc tương đương không?
2. **Snapshot cấp phát:** nhóm vị trí tạo dữ liệu nào đóng góp vào thay đổi đó?
3. **Sơ đồ sở hữu:** đường tham chiếu nào khiến dữ liệu cũ vẫn tồn tại?

Một traceback cấp phát mô tả đường đi khi tạo khối nhớ, không phải danh sách các chủ sở hữu hiện tại. Việc theo dõi các khối nhớ là ý tưởng thiết kế của `tracemalloc`; phân tích theo kiểu đối tượng và phân tích tham chiếu giải quyết những câu hỏi bổ sung. [PEP 454: lý do và thiết kế](https://peps.python.org/pep-0454/#rationale).

Ví dụ, hàm dựng báo cáo có thể là nơi cấp phát nhiều nhất, nhưng lỗi lại nằm ở cache nhận kết quả rồi không loại bỏ bản cũ. Sửa hàm dựng chỉ vì nó đứng đầu bảng có thể làm hỏng nghiệp vụ mà không sửa vòng đời dữ liệu.

## 2. Đọc điều kiện so sánh trước khi đọc con số

### 2.1. Hợp đồng của hồ sơ giả lập

Ứng dụng **Bản Tin Mẫu** dựng các bản tóm tắt chỉ chứa nhãn và chuỗi văn bản mẫu. Không có kết nối cơ sở dữ liệu, yêu cầu mạng hay dữ liệu cá nhân trong ca này.

Hồ sơ quy định:

- Nhãn tiến trình là `worker-demo-a`, bản ứng dụng `cache-review-a`, CPython 3.13 thông thường, cùng cấu hình trong bốn mốc `S0` đến `S3`.
- `S0` là sau khởi tạo và warm-up, trước sáu công việc mẫu. Cache báo cáo lúc đó rỗng.
- Ba đợt đã được mô tả sẵn: đợt 1 tạo A/B, đợt 2 tạo C/D, đợt 3 tạo E/F. Mỗi báo cáo có cùng hình dạng và cùng quy mô dữ liệu mẫu.
- Mỗi mốc sau đợt là sau khi hai công việc hoàn thành. Số công việc đang chạy và số công việc chờ đều bằng 0. Không có callback nghiệp vụ đang chờ giữ báo cáo.
- Bản tổng hợp snapshot giả định cùng phiên theo dõi, cùng số frame lưu, cùng bộ lọc, cùng cách nhóm không cộng dồn. Không có thay bản ứng dụng, đổi worker hoặc khởi động lại xen giữa.
- Đơn vị được ghi rõ: `B` là byte; `1 KiB = 1.024 B`; `1 MiB = 1.048.576 B`.
- Cache phải giữ tối đa hai báo cáo mới nhất sau mỗi công việc hoàn thành. Việc bỏ báo cáo cũ khỏi cache không làm mất kết quả mà công việc đã trả về.

Các nhãn A–F là tên đối tượng trong mô hình học tập. Chúng không phải địa chỉ bộ nhớ, mã khách hàng hay giá trị `id()` lấy từ một tiến trình.

### 2.2. Vì sao phải có các điều kiện này?

So sánh giữa lúc còn hai công việc và lúc không còn công việc sẽ trộn bộ nhớ đang phục vụ nghiệp vụ với phần giữ lại sau nghiệp vụ. So sánh trước warm-up với sau warm-up lại trộn chi phí khởi tạo với thay đổi cần điều tra.

Tương tự, tổng bộ nhớ của nhiều worker có thể tăng vì số worker tăng. Đổi bản ứng dụng có thể làm đường dẫn và số dòng cấp phát thay đổi. Vì thế, nếu hồ sơ thiếu thông tin nhận diện tiến trình hoặc trạng thái hàng đợi, kết luận đúng là **chưa đủ điều kiện so sánh**, không phải tự điền các giả định thuận lợi.

Đối với bài này, mọi điều kiện đã cho phép so sánh. Không cần thu thập thêm thông tin ngoài bảng và sơ đồ.

## 3. Đọc xu hướng tài nguyên ở các điểm nghỉ tương đương

### 3.1. Bảng tài nguyên trước sửa

| Mốc | Báo cáo mới trong đợt | Tổng công việc hoàn thành | Đang chạy / đang chờ | Traced current (KiB) | Traced peak (KiB) | RSS hiện tại (MiB) | Số mục cache |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: |
| S0 | Không có | 0 | 0 / 0 | 512 | 520 | 48,00 | 0 |
| S1 | A, B | 2 | 0 / 0 | 513 | 520 | 48,00 | 2 |
| S2 | C, D | 4 | 0 / 0 | 514 | 520 | 48,25 | 4 |
| S3 | E, F | 6 | 0 / 0 | 515 | 520 | 48,25 | 6 |

`get_traced_memory()` trả về kích thước hiện tại và đỉnh của phần được theo dõi. Snapshot thống kê các khối nhớ được theo dõi, không đại diện mặc nhiên cho mọi vùng nhớ của tiến trình. `compare_to()` so sánh snapshot mới với snapshot cũ; `size_diff` là chênh lệch byte, `count_diff` là chênh lệch số khối. Nhóm `lineno` dựa trên tệp và số dòng, còn `traceback` dựa trên vết gọi cấp phát. [Python 3.13: tracemalloc](https://docs.python.org/3.13/library/tracemalloc.html).

Trong bảng giả lập, đỉnh 520 KiB đã xuất hiện ở giai đoạn warm-up và chưa bị vượt. Đỉnh không tăng nhưng phần hiện tại vẫn tăng. Không thể lấy đường peak nằm ngang để bác bỏ việc giữ thêm dữ liệu.

RSS là bộ nhớ cư trú nhìn từ hệ điều hành; nó khác với phần cấp phát Python đang được theo dõi. Trên Linux, `VmRSS` là số đo hiện tại còn `VmHWM` là mức đỉnh, và các số đo này có giới hạn độ chính xác được ghi trong tài liệu. Không đổi tên một cột đỉnh thành “bộ nhớ hiện tại”. [Linux man-pages: proc_pid_status](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html).

Một cạm bẫy khác là dùng `resource.ru_maxrss`: trường đó biểu thị **maximum resident set size**, không phải RSS hiện tại tại từng mốc. Đơn vị của số liệu tài nguyên phải theo nguồn và nền tảng của hồ sơ, không đoán từ tên field. [Python 3.13: resource usage](https://docs.python.org/3.13/library/resource.html#resource.getrusage).

### 3.2. Tính phần tăng, giữ đúng đơn vị

Từ S0 đến S3:

```text
Traced current tăng = 515 - 512 = 3 KiB = 3.072 B
Số mục cache tăng   = 6 - 0     = 6 mục
Mỗi đợt             = 2 công việc hoàn thành
Mức tăng quan sát   = 1 KiB/đợt = 512 B/công việc
```

Đây là phép mô tả **ba đợt hữu hạn**, không phải định luật dự báo. Không có cơ sở nhân tỷ lệ đó lên vô hạn, suy ra lúc cạn bộ nhớ hoặc khẳng định mọi loại đầu vào đều giống nhau.

Điểm đáng chú ý nhất là cache vượt giới hạn hai mục ở S2 rồi vẫn giữ sáu mục ở S3, trong khi hàng đợi đã rỗng. RSS chỉ đổi một bậc nhỏ và không phân giải được sáu đối tượng. Hồ sơ cần bằng chứng snapshot và sở hữu để giải thích cụ thể hơn.

## 4. Nối xu hướng với chênh lệch snapshot

### 4.1. Bản tổng hợp đã chuẩn bị

Bảng sau là số liệu **mô phỏng** của ba nhóm cấp phát. Tên tệp và số dòng là nhãn trong ứng dụng hư cấu đầy đủ, không phải số dòng của đoạn minh họa ở phần sau.

| Nhóm cấp phát, không cộng dồn | Size ở S0 (B) | Size ở S3 (B) | Size diff (B) | Count diff (khối) |
| --- | ---: | ---: | ---: | ---: |
| `report_model.py:12` | 0 | 1.536 | +1.536 | +12 |
| `cache_store.py:27` | 128 | 512 | +384 | +3 |
| Các vị trí còn lại, gộp riêng | 524.160 | 525.312 | +1.152 | +6 |
| **Tổng** | **524.288** | **527.360** | **+3.072** | **+21** |

Đối chiếu số học:

```text
1.536 + 384 + 1.152 = 3.072 B
524.288 B / 1.024 = 512 KiB
527.360 B / 1.024 = 515 KiB
```

Hàng “các vị trí còn lại” đã được gộp cho bài tập, không phải một dòng traceback thật. Nhóm này vẫn được giữ trong tổng để tránh chỉ chọn phần số liệu có lợi cho giả thuyết cache.

Hồ sơ còn cung cấp diễn biến riêng của nhóm `report_model.py:12`:

| Mốc | Size của nhóm (B) | Số khối trong nhóm | Số Report theo bảng sở hữu độc lập |
| --- | ---: | ---: | ---: |
| S0 | 0 | 0 | 0 |
| S1 | 512 | 4 | 2 |
| S2 | 1.024 | 8 | 4 |
| S3 | 1.536 | 12 | 6 |

Như vậy, nhóm tạo dữ liệu báo cáo tăng đều ở những mốc cache cũng tăng. Tuy nhiên, `+12` khối không có nghĩa là “12 báo cáo”. Trong mô hình này, bảng sở hữu độc lập mới cho biết có sáu Report.

### 4.2. Kết luận nào được phép rút ra?

**Có cơ sở:** nhóm tạo báo cáo là ứng viên ưu tiên vì tăng 1.536 B qua các mốc nghỉ và gắn với đối tượng cũ còn trong cache.

**Chưa có cơ sở:** toàn bộ 3.072 B tăng thêm đều do sáu Report. Chỉ riêng bảng này đã cho thấy 1.152 B tăng ở các nhóm khác. Cũng không nên gọi 256 B là “kích thước thật của một Report”: đó chỉ là thương số 1.536/6 cho nhóm cấp phát được chọn trong dữ kiện giả lập.

Nếu hồ sơ chỉ gồm hai bảng số, chưa biết Report cũ còn sống hay đã được thay bằng Report mới tại cùng vị trí tạo. Cần bảng sở hữu theo mốc để phân biệt hai khả năng đó.

`sys.getsizeof()` chỉ tính phần trực tiếp gắn với đối tượng, không tự cộng toàn bộ đối tượng mà nó tham chiếu. Vì vậy, kích thước trực tiếp của dictionary không thể thay cho tổng dữ liệu mà cache đang giữ. [Python 3.13: sys.getsizeof](https://docs.python.org/3.13/library/sys.html#sys.getsizeof).

### 4.3. Giữ phép so sánh có thể kiểm tra lại

Khi đọc một báo cáo snapshot đã có sẵn, cần thấy rõ:

- Đâu là mốc cũ, đâu là mốc mới; đảo chiều sẽ đảo dấu chênh lệch.
- Bảng đang hiển thị toàn bộ hay chỉ vài nhóm; phần bị lược có được hạch toán không.
- Các bảng dùng cùng bộ lọc và cách nhóm hay không.
- Phần cấp phát trước thời điểm bắt đầu theo dõi có nằm ngoài hồ sơ không.

Không cộng các nhóm cộng dồn dọc nhiều frame như thể mỗi frame là vùng nhớ riêng. Bài này cố ý dùng dữ liệu không cộng dồn và ba nhóm không trùng nhau. Snapshot không ghi lại những khối đã được giải phóng trước mốc chụp; vì thế một thao tác từng dùng bộ nhớ tạm không nhất thiết xuất hiện trong phần còn lại. [Python 3.13: snapshot và thống kê](https://docs.python.org/3.13/library/tracemalloc.html#snapshot).

## 5. Chứng minh đối tượng cũ vẫn bị giữ

### 5.1. Bảng sở hữu theo các mốc

Đây là bảng chú giải được cung cấp trong mô hình, không được suy ra từ `count_diff`:

| Đối tượng | Tạo trong đợt | Có trong cache ở S1 | Có trong cache ở S2 | Có trong cache ở S3 | Chính sách mong muốn ở S3 |
| --- | --- | --- | --- | --- | --- |
| A | 1 | Có | Có | Có | Không giữ |
| B | 1 | Có | Có | Có | Không giữ |
| C | 2 | Chưa tạo | Có | Có | Không giữ |
| D | 2 | Chưa tạo | Có | Có | Không giữ |
| E | 3 | Chưa tạo | Chưa tạo | Có | Giữ |
| F | 3 | Chưa tạo | Chưa tạo | Có | Giữ |

Bằng chứng “qua nhiều đợt” thể hiện rõ nhất ở A và B: chúng được tạo trong đợt 1, vẫn xuất hiện ở cả S2 lẫn S3. Số lượng tăng chỉ là tín hiệu; sự tồn tại của các đối tượng cũ cùng đường giữ chúng mới giải thích vòng đời sai.

### 5.2. Sơ đồ tham chiếu sau công việc

Mũi tên dưới đây chỉ **tham chiếu mạnh** theo hướng từ bên giữ tới bên được giữ:

```mermaid
flowchart TD
    M["Module ứng dụng trong worker"] --> K["report_cache tại S3"]
    K --> A["Report A: phải loại"]
    K --> B["Report B: phải loại"]
    K --> C["Report C: phải loại"]
    K --> D["Report D: phải loại"]
    K --> E["Report E: được giữ"]
    K --> F["Report F: được giữ"]
    A --> T["Tuple văn bản mẫu A"]
```

Sơ đồ Mermaid giữ nguyên hướng sở hữu của mô hình; cạnh tới A–D là các cạnh cache cần loại theo chính sách. Các tuple của B–F được ghi đầy đủ trong sơ đồ văn bản sau, không phải không tồn tại.

```text
Module ứng dụng, tồn tại suốt vòng đời worker
  |
  +--> report_cache
         |
         +--> mục "A" --> Report A --> tuple văn bản mẫu A
         +--> mục "B" --> Report B --> tuple văn bản mẫu B
         +--> mục "C" --> Report C --> tuple văn bản mẫu C
         +--> mục "D" --> Report D --> tuple văn bản mẫu D
         +--> mục "E" --> Report E --> tuple văn bản mẫu E
         +--> mục "F" --> Report F --> tuple văn bản mẫu F

Biến cục bộ của công việc: đã kết thúc, không còn là bên giữ Report
Hàng đợi công việc: rỗng
```

Đường cần sửa là `module → report_cache → Report`, không phải cạnh từ biến cục bộ đã biến mất. Trong sơ đồ này không cần có chu trình để xảy ra lỗi giữ dữ liệu. Một cache sống lâu hơn công việc đã đủ giữ báo cáo cũ.

Tên biến bị xóa không đồng nghĩa mọi tham chiếu tới cùng đối tượng đều bị xóa. Tương tự, đóng tài nguyên I/O không tự làm một bản tóm tắt đã đưa vào cache biến mất. Trong hồ sơ này không có tài nguyên I/O để đóng; vấn đề thuần túy là chính sách sở hữu.

### 5.3. Vai trò và giới hạn của thông tin GC

GC bổ sung xử lý chu trình, nhưng không thực hiện chính sách “chỉ giữ hai báo cáo” thay ứng dụng. `gc.get_objects()` không phải danh sách mọi đối tượng Python; `get_referrers()` chỉ thấy các bên giữ phù hợp với cơ chế GC và có cảnh báo chỉ dùng cho gỡ lỗi. `DEBUG_LEAK` còn bao gồm `DEBUG_SAVEALL`, có thể giữ lại đối tượng để kiểm tra. Vì vậy, không bật tùy chọn đó như một cách sửa cache. [Python 3.13: giao diện gc](https://docs.python.org/3.13/library/gc.html).

Bài học không yêu cầu gọi các API này. Sơ đồ nhỏ đã được cung cấp đủ để phân tích. Một con số GC, dù bằng 0 hay khác 0, cũng không thay thế được câu trả lời “đối tượng A vẫn có đường đi từ cache”.

## 6. Sản phẩm mẫu: sửa chính sách sở hữu, không chỉ che triệu chứng

### 6.1. Quyết định cho ca Bản Tin Mẫu

Yêu cầu nghiệp vụ là xem lại tối đa hai bản gần đây, nên cache cần cơ chế loại bỏ bản cũ. Không cần lưu cả đối tượng công việc, dữ liệu thô hay lịch sử vô hạn chỉ để phục vụ yêu cầu đó.

Thiết kế sửa cần nêu rõ:

| Quyết định | Lựa chọn trong ca này |
| --- | --- |
| Đơn vị lưu | Bản tóm tắt bất biến, chỉ có dữ liệu mẫu cần hiển thị |
| Giới hạn | Tối đa hai mục |
| Khi thêm mục mới lúc đầy | Loại mục ít được dùng gần đây nhất |
| Phạm vi sở hữu | Một cache trong từng worker, không phải kho lưu trữ lâu dài |
| Ngoài cache | Công việc đã kết thúc không tiếp tục giữ bản tóm tắt |

Giới hạn theo số mục chưa phải giới hạn theo byte nếu kích thước mỗi mục thay đổi. Ca này cố định hình dạng dữ liệu để tập trung vào việc giữ quá số mục. Trong thiết kế ứng dụng rộng hơn, cần quy định thêm kích thước dữ liệu được lưu hoặc ngân sách byte; không lấy số hai của bài tập làm cấu hình chung cho mọi dịch vụ.

### 6.2. Minh họa Python nhỏ, chỉ đọc tĩnh

Đoạn độc lập sau chỉ có ba lời gọi với ba nhãn cố định, không có vòng lặp, tác vụ nền hoặc tạo tải. Nó minh họa cache có giới hạn; không phải chương trình thu thập snapshot hay bản tái tạo các số đo ở trên.

```python
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class ReportSummary:
    label: str
    lines: tuple[str, str]


@lru_cache(maxsize=2)
def make_summary(label: str) -> ReportSummary:
    return ReportSummary(label, ("Dữ liệu mẫu", "Đã tổng hợp"))


# Ba biểu thức độc lập; kết quả không được lưu vào danh sách khác.
make_summary("A")
make_summary("B")
make_summary("C")
```

Đọc lần lượt, cache chứa A; rồi A/B; cuối cùng B/C. Khi C được thêm, A là mục ít được dùng gần đây nhất và bị loại khỏi cache. Nếu một chủ sở hữu khác vẫn giữ A thì bỏ khỏi cache chưa đủ để A hết được tham chiếu; minh họa đã loại trường hợp đó bằng việc không lưu kết quả ở nơi khác.

`lru_cache` giữ tham chiếu tới đối số và giá trị trả về cho tới khi bị loại hoặc xóa cache. `maxsize` giới hạn số mục, không phải byte hay TTL; `maxsize=None` bỏ giới hạn LRU. Cache của method còn có thể giữ `self`. `cache_info()` cung cấp các trường như `currsize`, nhưng không thay thế sơ đồ sở hữu. [Python 3.13: functools.lru_cache](https://docs.python.org/3.13/library/functools.html#functools.lru_cache).

Bản tóm tắt trong minh họa dùng chuỗi và tuple để tránh việc bên đọc sửa trực tiếp kết quả dùng chung. Nếu yêu cầu thật là “hai bản mới tạo nhất bất kể truy cập”, chính sách LRU có thể không trùng yêu cầu; cần chính sách theo thứ tự tạo. Trong ba đợt của hồ sơ không có truy cập lại xen giữa, nên hai chính sách cùng cho kết quả E/F tại mốc cuối.

**Đầu-cuối của sản phẩm minh họa:** Đầu vào là đúng ba nhãn A, B, C ở ba biểu thức cố định trong khối Python trên. Sản phẩm là đoạn Python độc lập, đủ phần khai báo mô hình, hàm tạo và chính sách cache; bài học chỉ yêu cầu đọc tĩnh, không thực thi. Đầu ra nghiệp vụ của từng biểu thức là `ReportSummary` có nhãn tương ứng và hai dòng `("Dữ liệu mẫu", "Đã tổng hợp")`; không có lệnh in nên không coi trạng thái cache là đầu ra màn hình.

| Bước đọc tĩnh | Giá trị hàm trả về | Các nhãn còn trong cache sau bước |
| --- | --- | --- |
| Nhãn A | Bản tóm tắt A với hai dòng mẫu | A |
| Nhãn B | Bản tóm tắt B với hai dòng mẫu | A, B |
| Nhãn C | Bản tóm tắt C với hai dòng mẫu | B, C |

Ba điểm phân tích thiết kế cần nghiệm thu:

1. **Giới hạn nằm ở chủ sở hữu sống lâu:** `maxsize=2` gắn trực tiếp với hàm được cache, nên thêm C buộc chính cache loại A thay vì trông chờ biến cục bộ kết thúc.
2. **Dữ liệu trả về bất biến trong mô hình:** dataclass đóng băng kết hợp chuỗi và tuple giúp bên đọc không sửa nội dung dùng chung; chỉ `frozen=True` sẽ chưa đủ nếu trường bên trong là cấu trúc có thể sửa.
3. **Tách kết quả nghiệp vụ khỏi số đo bộ nhớ:** bảng trên kiểm chứng nhãn và nội dung, còn bảng S/P đánh giá vòng đời trong hồ sơ sáu công việc. Ba lời gọi minh họa không tái tạo kích thước byte hay kết quả đo ở các bảng đó.

**Nhánh biên:** Nếu danh sách ngoài cache vẫn giữ bản A thì sau bước C, cache đúng giới hạn nhưng A vẫn còn đường tham chiếu. Khi đó chỉ nghiệm thu được giới hạn cache, chưa nghiệm thu được việc A không còn chủ sở hữu; phải ghi rõ đường giữ bổ sung trong kết luận tĩnh.

### 6.3. Các thay đổi không chứng minh đã sửa nguyên nhân

- **Chỉ xóa biến cục bộ:** không tác động tới cạnh giữ từ cache trong sơ đồ.
- **Chỉ yêu cầu GC thu gom:** không thể thay quyết định nghiệp vụ rằng A–D không còn cần trong cache.
- **Chỉ khởi động lại worker:** làm mất trạng thái cũ, nhưng không thay chính sách của bản ứng dụng kế tiếp.
- **Chỉ tăng bộ nhớ cấp cho tiến trình:** không thay giới hạn lưu trữ; hồ sơ chưa đủ để biện minh cho thay đổi này.
- **Xóa sạch cache tùy tiện:** có thể che được hiện tượng ở một mốc mà chưa xác định ai có quyền xóa và khi nào.

Trong phạm vi ca này, bản sửa hợp lý là giới hạn cache và bỏ đường giữ không cần thiết. Không cần thay đổi tham số GC, trình cấp phát hoặc hạ tầng.

## 7. Đánh giá hồ sơ sau sửa bằng cùng hợp đồng

### 7.1. Dữ liệu ứng viên sau sửa

Bảng dưới đây là **hồ sơ giả lập độc lập** cho bản `cache-review-b`. Không lấy snapshot S3 của bản cũ trừ trực tiếp cho snapshot của bản mới. Mỗi bản có mốc gốc riêng sau warm-up; so sánh xu hướng và bất biến của từng bản.

Các đợt vẫn là A/B, C/D, E/F; trạng thái đang chạy/chờ tại mọi mốc vẫn là 0/0, không có bên giữ Report khác ngoài cache.

| Mốc | Traced current (KiB) | RSS hiện tại (MiB) | Số mục cache | Report trong cache | Size nhóm tạo báo cáo (B) |
| --- | ---: | ---: | ---: | --- | ---: |
| P0 | 512 | 48,00 | 0 | Không có | 0 |
| P1 | 513 | 48,25 | 2 | A, B | 512 |
| P2 | 513 | 48,25 | 2 | C, D | 512 |
| P3 | 513 | 48,25 | 2 | E, F | 512 |

Bản gốc có cache 0 → 2 → 4 → 6; ứng viên có 0 → 2 → 2 → 2. Nhóm tạo báo cáo của ứng viên tăng lúc lấp đầy rồi ổn định trong hai mốc tiếp theo. Không còn A/B tại P2 và không còn C/D tại P3 theo bảng sở hữu đã cho.

### 7.2. Định nghĩa tiêu chí đạt trước khi kết luận

Với đúng hồ sơ hữu hạn này, các tiêu chí là:

1. Cache không quá hai mục ở các mốc nghỉ sau đợt.
2. Sau đợt 3, cache chỉ giữ E/F theo hợp đồng của chuỗi đầu vào đã cho.
3. Không còn đường giữ A–D ở sơ đồ sở hữu của ứng viên sau đợt 3.
4. Nhóm tạo báo cáo không tăng thêm từ P1 đến P3.
5. Sáu kết quả trả về đã được mô tả là giữ nguyên nhãn và hai dòng nội dung mẫu; việc loại cache không làm sai kết quả công việc.

Bảng P thỏa các tiêu chí số lượng và kích thước đã nêu. Tiêu chí kết quả dựa trên dữ kiện nghiệp vụ đi kèm, không được suy ra từ đường bộ nhớ phẳng. Nếu thiếu đối chiếu đầu ra, phải ghi riêng “chưa xác minh tính đúng của kết quả”.

Kết luận phù hợp là: **hồ sơ ứng viên ủng hộ việc đã sửa lỗi giữ báo cáo trong ba đợt mẫu**. Chưa thể tuyên bố toàn ứng dụng không còn rò rỉ, mọi đầu vào đều an toàn hoặc các đường lỗi đều đã được kiểm tra.

### 7.3. Vì sao không bắt RSS quay đúng về mốc gốc?

Python quản lý heap qua nhiều tầng cấp phát, có các cơ chế giữ lại và dùng lại bộ nhớ. Việc một đối tượng không còn được giữ và việc bộ nhớ được trả ngay cho hệ điều hành là hai câu hỏi khác nhau. Không có bảo đảm chung rằng bỏ một mục cache sẽ làm RSS giảm đúng bằng số byte của mục đó. [Python 3.13: quản lý bộ nhớ](https://docs.python.org/3.13/c-api/memory.html#overview).

Trong hồ sơ ứng viên, RSS ở 48,25 MiB sau khi cache đã lấp đầy. Bằng chứng có ích hơn cho lỗi đang xét là: cache vẫn chỉ hai mục, đối tượng cũ đã rời sơ đồ sở hữu và phần cấp phát liên quan không tăng thêm qua P2/P3. RSS không giảm không tự phủ nhận ba bằng chứng này.

Ngược lại, nếu chỉ biết RSS tăng mà không có sự gia tăng ở phần được theo dõi, chưa thể quy lỗi cho cache. Hồ sơ có thể thiếu phần tài nguyên khác; cần ghi giới hạn bằng chứng, không tự kết luận về thư viện hay cơ chế bên ngoài.

## 8. Tránh các kết luận vượt dữ kiện

| Quan sát trong một hồ sơ | Kết luận nên ghi | Điều chưa được chứng minh |
| --- | --- | --- |
| Chỉ peak tăng, điểm nghỉ trở lại mức cũ | Có đỉnh sử dụng lớn hơn | Đối tượng cũ bị giữ lâu hơn |
| Current tăng, số công việc chờ cũng tăng | Có thêm dữ liệu khi còn công việc | Có rò rỉ sau khi đã xử lý xong |
| Cùng dòng cấp phát tăng ở hai snapshot | Vị trí đó cần được xem xét | Cùng các đối tượng cũ sống qua hai mốc |
| Report A còn trong cache ở S1, S2, S3 | Có đường giữ A qua nhiều đợt trong mô hình | GC hoặc trình thông dịch có lỗi |
| Cache tăng rồi dừng đúng giới hạn | Phù hợp chính sách cache trong phạm vi quan sát | Mọi kích thước đầu vào đều nằm trong ngân sách byte |
| Traced current ổn định, RSS thay đổi | Hai thước đo diễn biến khác nhau | Nguyên nhân chắc chắn là đối tượng Python đang theo dõi |
| Worker mới có bộ nhớ thấp hơn worker cũ | Hai trạng thái tiến trình khác nhau | Bản sửa đã loại nguyên nhân giữ đối tượng |

Một báo cáo điều tra tốt cũng ghi rõ phần chưa giải thích. Trong bản cũ, nhóm “các vị trí còn lại” tăng 1.152 B. Không được tự gán phần này cho cache để làm câu chuyện gọn hơn. Đối với lỗi vượt hai mục, sơ đồ sở hữu đã đủ chỉ ra sai lệch; đối với toàn bộ mức tăng bộ nhớ, hồ sơ vẫn chưa phân rã hết nguyên nhân.

Có thể tóm tắt bằng chứng thành một chuỗi ngắn:

```text
Cùng điều kiện điểm nghỉ
  → cache vượt giới hạn hai mục
  → nhóm cấp phát báo cáo tăng
  → A/B vẫn được cache giữ tại S2 và S3
  → lỗi chính sách loại bỏ mục cũ
  → ứng viên giữ đúng hai mục và không giữ A–D tại P3
```

Mỗi mũi tên phải có bảng hoặc sơ đồ hỗ trợ. Nếu thiếu mắt xích, ghi là giả thuyết và nêu chính xác thông tin còn thiếu; không biến giả thuyết thành kết quả đo.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Gọi `ru_maxrss` hoặc cột peak là bộ nhớ hiện tại | Đó là mức đỉnh; dùng nó để so phần còn lại sau công việc sẽ đánh giá sai xu hướng | Giữ tên cột đúng ý nghĩa; ở hồ sơ này đọc `traced current` tại S0–S3 và RSS hiện tại riêng, không thay bằng peak 520 KiB |
| Ghi “12 Report” từ `count_diff=+12` | Khối cấp phát không cùng đơn vị với đối tượng nghiệp vụ; một Report có thể liên quan nhiều khối | Ghi `+12 khối` và đối chiếu bảng sở hữu để kết luận sáu Report A–F tại S3 |
| Xóa biến cục bộ hoặc yêu cầu GC rồi coi đã sửa | Cache còn tham chiếu mạnh, nên vòng đời sai vẫn còn dù công việc kết thúc | Chỉ rõ cạnh `report_cache → Report A` cần bỏ theo giới hạn; kiểm tra cả chủ sở hữu khác bằng sơ đồ tĩnh |
| Lấy `maxsize=2` làm bảo đảm về byte hoặc về hai bản mới tạo | Giới hạn số mục khác ngân sách byte; thứ tự truy cập LRU cũng khác thứ tự tạo khi có truy cập lại | Nghiệm thu số mục riêng, ghi giới hạn kích thước dữ liệu riêng; nếu hợp đồng là thứ tự tạo thì không coi LRU tương đương ngoài chuỗi đã cho |
| Trừ snapshot S3 của bản cũ với P3 của bản mới | Khác bản ứng dụng và phiên theo dõi làm mất điều kiện so sánh cấp phát | Tính S3–S0 cho bản cũ và P3–P0 cho ứng viên; so xu hướng và bất biến, không diễn giải phép trừ chéo thành chênh lệch snapshot |
| Bác bỏ bản sửa chỉ vì RSS còn 48,25 MiB | Đường sở hữu đối tượng và bộ nhớ cư trú không đổi đồng bộ từng byte | Kiểm tra P3 chỉ còn E/F, cache không quá hai mục và nhóm báo cáo ổn định từ P1; ghi RSS riêng, không hứa giảm ngay |
| Gán toàn bộ 3.072 B tăng thêm cho Report | Bỏ qua 384 B ở nhóm cache và 1.152 B ở các nhóm khác làm kết luận vượt dữ kiện | Hạch toán đủ ba nhóm; chỉ quy 1.536 B cho nhóm tạo báo cáo, giữ 1.152 B là phần chưa phân rã chi tiết |

## Bài thực hành

Chỉ dùng hồ sơ tĩnh trong bài, không chạy mã hay tạo thêm công việc. Các bài độc lập, đi từ tính toán và đọc sở hữu đến tình huống biên, rồi tổng hợp kết luận.

1. **Hạch toán mức tăng:** Cho S0 = 512 KiB, S3 = 515 KiB, sáu công việc hoàn thành; ba nhóm tăng 1.536 B, 384 B và 1.152 B. Tính tổng tăng bằng byte, mức trung bình mỗi công việc, rồi viết một câu phân biệt phần thuộc nhóm tạo báo cáo với phần còn chưa giải thích chi tiết.
2. **Vẽ đường giữ:** Bảng sở hữu cho A/B được tạo ở đợt 1 và còn trong cache tại S2, S3; cache chỉ được giữ hai mục cuối E/F sau đợt 3. Chọn một đối tượng sống qua ít nhất hai đợt sau khi được tạo, viết đường tham chiếu tại S3 và chỉ rõ cạnh phải thay đổi theo chính sách.
3. **Hồ sơ thiếu điều kiện:** Giữ nguyên bảng S nhưng bỏ dữ kiện “hàng đợi rỗng”. Viết hai câu: kết luận nào về tăng bộ nhớ sau công việc phải hạ mức chắc chắn, và sai lệch cache vượt giới hạn còn kết luận được với điều kiện nào. Không tự điền thông tin thiếu.
4. **Chủ sở hữu bổ sung:** Trong minh họa ba nhãn A/B/C, giả sử có thêm một danh sách ngoài cache giữ A sau khi A bị LRU loại. Vẽ hai đường sở hữu trước khi loại, đánh dấu đường còn lại sau khi loại và kết luận cache đúng giới hạn có đủ chứng minh A không còn được giữ hay không.
5. **Biên bản nghiệm thu:** Bản cũ giữ 0 → 2 → 4 → 6 mục; ứng viên giữ 0 → 2 → 2 → 2, P3 chỉ có E/F, không có bên giữ khác, nhóm báo cáo ở P1/P2/P3 đều 512 B và RSS vẫn 48,25 MiB. Đầu ra nghiệp vụ được hồ sơ xác nhận không đổi. Viết kết luận 3–4 câu nêu ít nhất ba tiêu chí đạt, ý nghĩa của RSS và giới hạn phạm vi kết luận.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Mức tăng là `(515 - 512) × 1.024 = 3.072 B`. Có sáu công việc, nên thương số quan sát là `3.072 / 6 = 512 B/công việc`. Nhóm tạo báo cáo đóng góp 1.536 B, nhóm cache 384 B và các vị trí còn lại 1.152 B, cộng đúng 3.072 B. Không có chi tiết để phân bổ tiếp 1.152 B, cũng chưa có căn cứ coi toàn bộ chi phí dictionary là chi phí riêng của Report. Không ngoại suy ngoài ba đợt đã cho.
2. Chọn A hoặc B. Ví dụ: `module → report_cache → mục A → Report A`. A vẫn ở S2 và S3 dù tạo ở đợt 1. Cache phải bỏ cạnh tới A khi A không còn thuộc hai mục được phép giữ; không cần sửa cạnh biến cục bộ đã kết thúc. Đường giữ từ chủ sở hữu sống lâu giải thích vì sao kết thúc công việc chưa giải phóng được quyền sở hữu.
3. Không còn bảo đảm các mốc đều sau khi hoàn tất công việc; dữ liệu tạm hoặc công việc còn chờ có thể giải thích một phần hiện tượng, nên quan hệ giữa tăng bộ nhớ và giữ sai vòng đời cần được xem lại. Không được tự bổ sung điều kiện còn thiếu; riêng cache vượt giới hạn vẫn là sai lệch nếu hợp đồng giới hạn đó áp dụng tại các mốc đang xét.
4. Trước khi loại có `module → cache → A` và `module → danh sách ngoài → A`. Sau khi loại khỏi LRU, đường qua cache mất nhưng đường qua danh sách còn. Vì vậy chưa đủ: cache đúng giới hạn chỉ chứng minh quy tắc của cache, không chứng minh A hết được tham chiếu từ mọi chủ sở hữu.
5. Cache ứng viên không vượt hai mục, P3 chỉ giữ E/F và A–D không có đường giữ trong mô hình; nhóm báo cáo không tăng từ P1 đến P3. Đầu ra nghiệp vụ đã được xác nhận không đổi trong hồ sơ. RSS 48,25 MiB không tự bác bỏ các bằng chứng vòng đời vì bộ nhớ cư trú không bắt buộc giảm ngay khi bỏ đối tượng. Kết quả ủng hộ bản sửa chính sách cache trong sáu công việc mẫu, chưa chứng minh toàn ứng dụng không còn vấn đề bộ nhớ.

</details>

## Câu hỏi tự kiểm tra

1. Một đồng nghiệp nói: “`count_diff=+12` ở nhóm báo cáo chứng minh có 12 Report bị rò rỉ”. Chỉ ra lỗi suy luận và dữ kiện đúng về Report.
2. Vì sao peak không tăng không đủ bác bỏ việc giữ thêm dữ liệu sau công việc?
3. Traceback cấp phát có trả lời trực tiếp ai đang giữ đối tượng ở thời điểm hiện tại không?
4. `lru_cache(maxsize=2)` có đồng nghĩa giữ hai bản mới tạo nhất khi có truy cập lại bản cũ không?
5. Vì sao số đo hiện tại của worker mới thấp hơn không tự chứng minh bản sửa đã loại nguyên nhân?
6. Nếu `traced current` ổn định nhưng RSS tăng, có thể kết luận chắc chắn cache Python đang theo dõi là thủ phạm không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `count_diff` đếm chênh lệch khối nhớ của nhóm cấp phát. Bảng sở hữu riêng cho thấy sáu Report A–F trong cache ở S3; hai con số không cùng đơn vị, nên không suy ra số Report từ `+12` khối.
2. Peak giữ mức cao nhất đã quan sát, còn current phản ánh phần hiện còn được theo dõi. Trong hồ sơ, 520 KiB đã có từ warm-up nên current tăng từ 512 lên 515 KiB vẫn chưa làm peak đổi.
3. Không. Traceback cho biết đường cấp phát lúc tạo khối nhớ, không liệt kê chủ sở hữu hiện tại; cần bảng hoặc sơ đồ tham chiếu để nối nơi tạo với bên giữ.
4. Không. Truy cập lại làm thay đổi thứ tự gần đây của LRU dù thời điểm tạo không đổi. Hai chính sách chỉ trùng trong chuỗi mẫu không có truy cập lại xen giữa.
5. Worker mới có trạng thái khởi tạo khác và chưa chắc đã đi qua cùng các mốc nghiệp vụ. Phải đánh giá giới hạn cache, đối tượng cũ và xu hướng sau các mốc tương đương thay vì dùng khởi động lại làm bằng chứng sửa chính sách.
6. Không. Phần được `tracemalloc` theo dõi không mặc nhiên bao gồm mọi vùng nhớ của tiến trình. Chỉ có sự khác biệt giữa hai thước đo; hồ sơ còn thiếu bằng chứng để quy nguyên nhân.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận hồ sơ chỉ gồm ba đợt A/B, C/D, E/F với dữ liệu mẫu; không dùng dữ liệu thật hoặc thêm công việc.
- [ ] Ghi đủ bản ứng dụng, worker, mốc sau warm-up và trạng thái đang chạy/chờ ở mỗi mốc để xác định khả năng so sánh.
- [ ] Ghi rõ đơn vị B/KiB/MiB, phân biệt current với peak và RSS hiện tại với mức đỉnh.
- [ ] Đối chiếu tổng ba nhóm snapshot bằng 3.072 B và không cộng trùng các frame cộng dồn.
- [ ] Giữ `count_diff` ở đơn vị khối; lấy số Report từ bảng sở hữu độc lập.
- [ ] Chỉ rõ đường giữ A hoặc B tại S2 và S3 cùng cạnh cache cần loại, thay vì chỉ nêu dòng cấp phát.
- [ ] Kiểm tra ứng viên không quá hai mục, P3 chỉ có E/F và không còn chủ sở hữu khác giữ A–D trong mô hình.
- [ ] Phân biệt giới hạn số mục với ngân sách byte và LRU với thứ tự tạo khi xét trường hợp truy cập lại.
- [ ] Đối chiếu đầu ra nghiệp vụ và nhóm báo cáo ổn định P1–P3; không lấy RSS giảm làm điều kiện duy nhất.
- [ ] Giữ 1.152 B chưa phân rã là giới hạn bằng chứng và giới hạn kết luận trong sáu công việc; toàn bộ nghiệm thu chỉ là đọc hồ sơ tĩnh, không thực thi mã hay thu thập thêm.

## Tổng kết

### Mẫu kết luận ngắn cho ca này

> Trong hồ sơ giả lập của bản cache-review-a, cache tăng từ 0 lên 6 mục qua ba đợt, vượt giới hạn 2 mục. A/B vẫn được cache giữ ở S2 và S3 dù công việc đã hoàn thành. Nhóm cấp phát báo cáo tăng 1.536 B; tổng traced current tăng 3.072 B, trong đó các nhóm khác chưa được giải thích hết. Hồ sơ ứng viên cache-review-b giữ tối đa 2 mục, chỉ còn E/F ở P3 và nhóm báo cáo ổn định sau P1. Kết quả ủng hộ bản sửa chính sách cache trong phạm vi sáu công việc mẫu, chưa chứng minh toàn ứng dụng không còn vấn đề bộ nhớ.

Điều cần mang theo là thói quen nối **điều kiện so sánh → xu hướng → nơi cấp phát → bên giữ đối tượng → chính sách vòng đời → bằng chứng sau sửa**. Một đồ thị bộ nhớ hoặc một dòng snapshot riêng lẻ không làm được công việc của cả chuỗi đó.

## Tài liệu tham khảo

- [Python 3.13: tracemalloc](https://docs.python.org/3.13/library/tracemalloc.html) — Tra ý nghĩa snapshot, `compare_to()`, `size_diff`, `count_diff`, current/peak và giới hạn phần cấp phát được theo dõi.
- [Python 3.13: mô hình đối tượng](https://docs.python.org/3.13/reference/datamodel.html#objects-values-and-types) — Tra vòng đời đối tượng, tham chiếu và giới hạn của việc dựa vào thời điểm hủy đối tượng.
- [Python 3.13: functools.lru_cache](https://docs.python.org/3.13/library/functools.html#functools.lru_cache) — Tra chính sách LRU, `maxsize`, thông tin cache và việc giữ tham chiếu tới đối số, kết quả trả về.
- [Python 3.13: giao diện gc](https://docs.python.org/3.13/library/gc.html) — Tra phạm vi GC, giới hạn của các API gỡ lỗi và tác động giữ đối tượng của `DEBUG_SAVEALL`.
- [Python 3.13: resource usage](https://docs.python.org/3.13/library/resource.html#resource.getrusage) — Tra ý nghĩa `ru_maxrss` để tránh coi mức đỉnh tài nguyên là RSS hiện tại.
- [Python 3.13: quản lý bộ nhớ](https://docs.python.org/3.13/c-api/memory.html#overview) — Tra các tầng quản lý bộ nhớ để phân biệt bỏ tham chiếu với việc trả bộ nhớ ngay cho hệ điều hành.
