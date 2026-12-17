# Đề xuất và áp dụng sửa lỗi dựa trên bằng chứng, so sánh cùng tải trước sau với ngưỡng bộ nhớ, độ trễ và tài nguyên đã định

> **Trọng tâm bài học:** nối bằng chứng giữ tham chiếu với một thay đổi vòng đời tài nguyên có thể thẩm định, rồi đối chiếu từng cặp trong cùng trace 12 yêu cầu. **Nguyên tắc cốt lõi:** chỉ giữ thay đổi khi đầu ra nghiệp vụ không đổi và mọi ngưỡng đã khóa đều đạt; giảm một chỉ số không bù được sai kết quả hoặc vượt ngân sách khác.

## Mục tiêu học tập

- Phân loại bằng chứng về nơi cấp phát, nơi giữ đối tượng và tài nguyên đang mượn để chọn giả thuyết sửa lỗi có thể bác bỏ.
- Lập phiếu đối chiếu khóa cùng trace A/B/C, trạng thái ban đầu và ranh giới chỉ số giữa hai phiên bản.
- Thẩm định mẫu sửa bỏ quyền sở hữu context dài hạn, giữ nguyên đầu ra và dọn session ở cả đường thành công lẫn ngoại lệ.
- Tính p95 nearest-rank, RSS tăng cuối và tổng CPU từ đúng các bảng tĩnh được cấp.
- Đưa ra quyết định theo toàn bộ gate, nêu phần đánh đổi và giới hạn của kết luận mà không suy diễn thành bằng chứng phát hành thực.

## Bài toán: sửa đúng nguyên nhân, không chỉ làm biểu đồ đẹp hơn

Trong phát triển và phát hành ứng dụng Python, một thay đổi chỉ đáng được chấp nhận khi vừa giữ đúng nghiệp vụ, vừa đáp ứng ngân sách vận hành. Giảm thời gian phản hồi bằng cách bỏ bớt đơn hàng là sai. Giảm RSS bằng cách khởi động lại tiến trình sau từng yêu cầu cũng không chứng minh lỗi giữ tham chiếu đã hết.

Bài này thuộc mạch chẩn đoán sự cố vận hành của ứng dụng Python, từ lệnh CLI đến dịch vụ web WSGI/ASGI và tác vụ nền. Trọng tâm là chuỗi lập luận:

```text
Dữ kiện có nguồn → giả thuyết có thể bác bỏ → thay đổi nhỏ có lý do
→ đối chiếu đúng cùng đầu vào → kiểm tra mọi ngưỡng → quyết định có giới hạn
```

Sau bài học, người học có thể phân biệt triệu chứng với nguyên nhân, viết phiếu đề xuất sửa lỗi, đọc một bản vá quản lý vòng đời đối tượng, tính các chỉ số trước/sau và đưa ra quyết định giữ hoặc loại thay đổi.

**Phạm vi an toàn:** toàn bộ ứng dụng, đơn hàng, trace, hồ sơ bộ nhớ và kết quả trong bài đều do tác giả dựng để học. Đây là bài phân tích hồ sơ tĩnh của ứng dụng hư cấu do nhóm sở hữu. Không có phép đo thực, không có kết quả chạy mã, không có chứng nhận năng lực tải. Không chạy dịch vụ, gửi HTTP, kết nối cơ sở dữ liệu, chạy kiểm thử hay công cụ tạo tải; không tăng dữ liệu đến cạn tài nguyên, thăm dò hệ thống hoặc tái hiện lỗ hổng. Mã chỉ để đọc và thẩm định mẫu sửa an toàn.

## 1. Hồ sơ ứng dụng và hợp đồng nghiệp vụ

Ứng dụng hư cấu **SổKho Mini** có chức năng xem tổng tiền đơn đã thanh toán trong một tập đơn được chọn. Cùng một hàm nghiệp vụ được gọi từ lớp API, lệnh CLI xuất báo cáo và tác vụ nền. Ca này chỉ xét đường đọc báo cáo, không ghi dữ liệu và không gửi báo cáo cho ai.

Mô hình tham chiếu được đóng băng cho cả hai phiên bản:

| Thuộc tính | Giá trị của hồ sơ học tập |
|---|---|
| Môi trường tham chiếu | CPython 3.12, SQLAlchemy 2.0, Linux |
| Tiến trình được xét | Một worker riêng, cùng cấu hình, không có công việc nền khác |
| Tài nguyên tham chiếu | 1 vCPU, giới hạn bộ nhớ 320 MiB |
| Trạng thái ban đầu | Sau cùng giai đoạn khởi tạo, RSS hiện tại 154 MiB |
| Lịch công việc | 12 yêu cầu nghiệp vụ tuần tự, mức đồng thời bằng 1 |
| Phần thay đổi | Chỉ vòng đời dữ liệu chẩn đoán của báo cáo |
| Phần giữ nguyên | Dữ liệu, quyền đọc, cách tính tiền, truy vấn, phụ thuộc, cấu hình, logger và cách ghi nhận chỉ số |

MiB = 1.048.576 byte. Giới hạn 320 MiB là thông tin cấu hình giả định, **không phải mục tiêu để cố chạm tới**. Ngưỡng chấp nhận bộ nhớ thấp hơn giới hạn đó để còn khoảng dự phòng.

### Bộ dữ liệu nghiệp vụ nhỏ, cố định

Một fixture gồm đúng 30 đơn, mã `D01` đến `D30`. Tất cả thuộc cửa hàng `shop-demo`, đã thanh toán, có giá trị ròng **125.000 VND/đơn**, không có hoàn tiền hoặc thuế cần tính thêm. Mã đơn có thứ tự tăng; đây là dữ liệu tổng hợp, không phải dữ liệu khách hàng.

| Ca | Tập đơn chọn chính xác | Số dòng kết quả | Tổng tiền kỳ vọng |
|---|---|---:|---:|
| A | D01–D10, bao gồm hai đầu | 10 | 1.250.000 VND |
| B | D01–D20, bao gồm hai đầu | 20 | 2.500.000 VND |
| C | D01–D30, bao gồm hai đầu | 30 | 3.750.000 VND |

Trace được đóng băng là `A, B, C, A, B, C, A, B, C, A, B, C`, gắn mã `r01` đến `r12`. Mỗi vòng gồm A/B/C, không sửa fixture giữa các vòng. Có tổng cộng 240 lượt dòng kết quả trong 12 yêu cầu, nhưng **không cộng doanh thu các yêu cầu lặp thành doanh thu thật của cửa hàng**.

Hợp đồng đầu ra gồm cửa hàng, số đơn và tổng tiền nguyên VND. Các yêu cầu của trace đều hợp lệ và phải trả đủ dữ liệu. Không được đổi C thành A để chạy nhanh hơn; không được chuyển một yêu cầu sang lỗi rồi loại khỏi mẫu độ trễ.

## 2. Khóa cách so sánh trước khi nhìn kết quả

“Cùng tải” ở đây nghĩa là cùng trace nghiệp vụ nhỏ ở trên, không phải cùng tên endpoint hoặc cùng số yêu cầu nhưng khác dữ liệu. Hai bộ hồ sơ trước/sau có cùng mã yêu cầu và được ghép từng cặp.

Cần khóa các điều kiện sau trong phiếu so sánh:

- Cùng thứ tự A/B/C, số vòng, mức đồng thời và phạm vi dữ liệu được phép đọc.
- Cùng mốc bắt đầu sau khởi tạo, trạng thái cache và cơ chế ghi nhận chỉ số.
- Mỗi phiên bản có một tiến trình tham chiếu riêng với cùng trạng thái ban đầu. Không cho bản sau thừa hưởng trạng thái đã nóng của bản trước.
- Không khởi động lại giữa 12 yêu cầu của cùng phiên bản. Các mốc cuối vòng là sau khi cả ba yêu cầu đã kết thúc và tài nguyên thuộc phạm vi yêu cầu đã được trả.
- Không bật profiler chỉ ở một phía rồi so thời gian như thể chi phí quan sát bằng nhau.
- Chỉ thay đổi vòng đời dữ liệu chẩn đoán. Nếu đồng thời đổi phiên bản thư viện, số worker hoặc truy vấn thì phải tách thành đề xuất khác.

Đây là **quy tắc đọc hồ sơ**, không phải hướng dẫn chạy một chiến dịch benchmark. Nếu một điều kiện không có dữ kiện xác nhận, ghi “chưa đủ bằng chứng so sánh”, không tự điền bằng suy đoán.

### Sơ đồ duyệt bằng chứng tĩnh

```mermaid
flowchart TD
    A["Khóa manifest của trace 12 yêu cầu"] --> B["Đọc E1 đến E7 và quyền sở hữu context"]
    B --> C["Viết giả thuyết cùng dự đoán bác bỏ được"]
    C --> D["Duyệt bản vá bỏ tham chiếu dài hạn"]
    D --> E["Ghép r01 đến r12 trong hai bảng có sẵn"]
    E --> F{"Đủ dữ kiện và đúng nghiệp vụ?"}
    F -->|Không| G["Ghi thiếu bằng chứng hoặc loại đề xuất"]
    F -->|Có| H{"Mọi ngưỡng cố định đều đạt?"}
    H -->|Không| I["Không chấp nhận dù một chỉ số tốt hơn"]
    H -->|Có| J["Chấp nhận ở mức duyệt bài tập và ghi giới hạn"]
```

Các mũi tên là bước đọc và ra quyết định trên tài liệu có sẵn, không phải lịch gửi yêu cầu hay chạy công cụ. Cả nhánh thiếu dữ kiện và nhánh vượt gate đều dừng kết luận chấp nhận.

### Định nghĩa chỉ số và ngưỡng chấp nhận

Nhóm đặt trước các gate, nghĩa là điều kiện bắt buộc để giữ thay đổi:

| Nhóm | Chỉ số, phạm vi | Ngưỡng cố định |
|---|---|---:|
| Nghiệp vụ | Kết quả khớp cả cửa hàng, số đơn, tổng tiền | 12/12 đúng |
| Lỗi | Yêu cầu thất bại hoặc thiếu kết quả | 0/12 |
| Độ trễ | p95 thời gian trọn một yêu cầu, 12 mẫu, nearest-rank | ≤ 180 ms |
| Bộ nhớ đỉnh | RSS lớn nhất trong cửa sổ 12 yêu cầu của worker | ≤ 192 MiB |
| Bộ nhớ cuối | RSS hiện tại cuối cửa sổ trừ RSS hiện tại đầu cửa sổ | ≤ 8 MiB |
| CPU | Tổng CPU user + system của worker trong cửa sổ | ≤ 1.800 ms CPU |
| Kết nối | Số kết nối DB đang được mượn, đỉnh / cuối cửa sổ | ≤ 2 / bằng 0 |
| Tệp | FD cuối trừ FD đầu, không tính kết nối DB | Bằng 0 |

Thời gian trọn yêu cầu trong hồ sơ được định nghĩa từ lúc lớp ứng dụng nhận đầu vào đã xác thực đến khi tạo xong đầu ra và hoàn tất dọn dẹp thuộc phạm vi yêu cầu; không bao gồm mạng người dùng. Không đổi ranh giới này giữa hai phía.

p95 dùng vị trí `ceil(0,95 × n)` trong dãy tăng dần, đánh số từ 1. Với n = 12, đó là mẫu thứ 12, tức giá trị lớn nhất. Phải ghi phương pháp vì công cụ dùng nội suy có thể cho con số khác. Mười hai mẫu chỉ đủ cho bài đối chiếu này, không đại diện cho phân vị của hệ thống sản xuất.

CPU tính bằng mili giây CPU, không phải phần trăm CPU. Không lấy tổng CPU chia một thời lượng không có trong hồ sơ để bịa mức sử dụng CPU.

## 3. Đọc bằng chứng trước khi chọn cách sửa

Dưới đây là hồ sơ **tổng hợp phục vụ giảng dạy**, không phải trích xuất từ một tiến trình có thật:

| Mã bằng chứng | Dữ kiện được cung cấp | Điều có thể kết luận |
|---|---|---|
| E1 | Đầu ra trước sửa đúng cả 12 yêu cầu | Ca này không bắt đầu từ lỗi cộng tiền |
| E2 | RSS hiện tại cuối bốn vòng lần lượt 178, 202, 226, 250 MiB | Có tăng trưởng qua các vòng đã kết thúc |
| E3 | Số context báo cáo còn được registry chẩn đoán giữ là 3, 6, 9, 12 | Có đối tượng sống lâu hơn yêu cầu |
| E4 | Chênh lệch snapshot Python đầu/cuối gán +96 MiB cho nhánh tạo context chẩn đoán | Nhánh này đáng ưu tiên đọc mã; chưa phải toàn bộ RSS |
| E5 | Đọc mã cho thấy registry ở cấp module giữ tham chiếu mạnh tới context đầy đủ; không có điểm kết thúc vòng đời | Có đường giữ đối tượng giải thích được E3 |
| E6 | Kết nối mượn đỉnh 1, cuối bằng 0; FD đầu/cuối đều 18 | Không có dấu hiệu rò hai loại tài nguyên này trong ca đã cho |
| E7 | Số truy vấn mỗi yêu cầu không đổi theo vòng; cùng ca cho cùng kết quả | Chưa có lý do ưu tiên thay truy vấn trong đề xuất này |

Các con số bộ nhớ là quan sát giả định của mô hình worker đầy đủ, bao gồm context dựng báo cáo. **Không suy ra rằng 30 bản ghi tiền đơn giản tự chiếm 96 MiB**, cũng không dùng kích thước của các DTO trong mã minh họa để giải thích toàn bộ RSS.

### Từ tương quan đến cơ chế

Giả thuyết ưu tiên: *registry chẩn đoán giữ context sau khi trả báo cáo, làm tập đối tượng sống tăng dần*. Dự đoán có thể bác bỏ: sau khi bỏ quyền sở hữu context khỏi registry, số context còn giữ sau mỗi vòng phải trở về 0, bộ nhớ cuối không tăng theo số vòng, và đầu ra không đổi.

Các giả thuyết khác vẫn phải được phân loại:

| Giả thuyết | Đối chiếu hồ sơ | Quyết định |
|---|---|---|
| Giữ tham chiếu vào context | E3, E4 và đường tham chiếu E5 cùng phù hợp | Sửa nhỏ tại điểm giữ tham chiếu |
| Kết nối không trả pool | E6 không hỗ trợ trong trace này | Giữ gate kết nối, không tăng pool |
| Một lần khởi tạo cache hợp lệ | Tăng đều cả bốn vòng chưa giống ổn định sau khởi tạo | Không lấy “cache” làm lời giải thích mặc định |
| Rò bộ nhớ native | Chỉ RSS thì chưa loại được; E4/E5 hỗ trợ nhánh Python cụ thể | Không khẳng định mọi rò native đều đã bị loại |
| Thiếu RAM | Là giới hạn tài nguyên, không giải thích vì sao context còn sống | Không tăng giới hạn thay cho sửa vòng đời |

Một dòng cấp phát đứng đầu snapshot chỉ cho biết nơi cấp phát, chưa tự chỉ ra nơi đang giữ đối tượng. Cần kết hợp chênh lệch snapshot với quyền sở hữu trong mã. `tracemalloc` theo dõi các cấp phát Python đã được ghi nhận; snapshot không chứa cấp phát xảy ra trước khi tracing bắt đầu, và tracing có chi phí riêng. Nó không phải phép đo thay thế cho RSS của tiến trình. [Tài liệu Python về tracemalloc](https://docs.python.org/3.12/library/tracemalloc.html).

Không diễn giải `ru_maxrss` là RSS hiện tại: đó là giá trị RSS cực đại được báo cáo cho tiến trình. Nó không giảm khi một đối tượng được giải phóng. Chỉ số “bộ nhớ cuối” cần nguồn RSS hiện tại riêng, cùng đơn vị và cùng phạm vi; hồ sơ này đã cho sẵn giá trị đó. [Tài liệu Python về resource](https://docs.python.org/3.12/library/resource.html).

## 4. Viết đề xuất sửa lỗi có thể kiểm tra

Một phiếu đề xuất đủ rõ cho ca này có thể viết như sau:

> **Vấn đề:** registry chẩn đoán giữ context báo cáo quá vòng đời yêu cầu.  
> **Bằng chứng:** E2–E5; không dùng việc “worker chậm” làm bằng chứng duy nhất.  
> **Thay đổi:** bỏ lưu context đầy đủ; chỉ chuyển metadata vô hướng đã cho phép sang logger hiện có, không giữ lịch sử báo cáo ở bộ nhớ ứng dụng.  
> **Bất biến:** giữ nguyên tập đơn, tổng tiền, quyền truy cập và đầu ra; không thay truy vấn hoặc cấu hình.  
> **Dự đoán:** context còn giữ cuối mỗi vòng = 0, RSS cuối tăng không quá 8 MiB, đầu ra vẫn đúng.  
> **Chấp nhận:** tất cả gate ở mục 2 cùng đạt trên đúng bộ hồ sơ A/B/C.  
> **Phạm vi kết luận:** ca tổng hợp của một worker, chưa chứng minh môi trường thật.  
> **Hoàn tác:** trả phiên bản trước theo quy trình đã duyệt nếu kết quả sai hoặc gate bất kỳ không đạt; lưu ý phiên bản cũ vẫn có khuyết điểm giữ context.

Đề xuất phải chỉ ra tác động mất đi: nhóm không còn mở lại toàn bộ context của báo cáo cũ trong RAM. Thay thế bằng mã yêu cầu, tên ca, số dòng, kết quả thành công/thất bại và số đo vô hướng. Không ghi tên khách, payload đơn, token, session, traceback có locals hoặc tham chiếu ORM vào metadata.

Không biến logger thành registry mới. Hàng đợi log, bộ đệm và thời hạn lưu thuộc cấu hình quan sát đã được duyệt, có giới hạn rõ. Không thêm một danh sách “tạm” ở module khác để lưu các sự kiện này.

## 5. Áp dụng mẫu sửa: giới hạn phạm vi sở hữu

### 5.1. Thay đổi ở mức thiết kế

Không cần tái hiện đoạn gây giữ bộ nhớ. Có thể duyệt thay đổi qua bảng trách nhiệm:

| Trước sửa trong hồ sơ | Sau sửa được đề xuất |
|---|---|
| Registry có quyền giữ toàn bộ render context sau yêu cầu | Không còn đường đăng ký context vào trạng thái dùng chung |
| Công cụ chẩn đoán phụ thuộc đối tượng nghiệp vụ còn sống | Chẩn đoán nhận metadata vô hướng, không nhận context |
| Dọn context phụ thuộc việc có ai xóa lịch sử hay không | Context chỉ có chủ sở hữu trong phạm vi yêu cầu |
| Đường trả lỗi cũng có thể để lại tham chiếu trong registry | Không lưu context kể cả khi xử lý thất bại |
| Tài nguyên DB đã có phạm vi riêng | Giữ nguyên cách đóng session, không chia sẻ session giữa yêu cầu |

Chỉ thêm `del context` ở cuối hàm không đủ nếu registry vẫn giữ tham chiếu. Ép chạy GC định kỳ không xóa được đối tượng vẫn còn được tham chiếu. Khởi động lại worker chỉ là biện pháp giảm tác động trong quy trình vận hành được duyệt, không phải bằng chứng sửa tận gốc.

### 5.2. Mã mẫu sau sửa, chỉ để đọc

Đoạn dưới minh họa ranh giới dữ liệu của ca nhỏ. Nó không dựng ứng dụng web, không mở kết nối và không được chạy trong bài. `session_factory` và `repository` là các thành phần đã tồn tại của ứng dụng hư cấu, không được khởi tạo ở đây.

```python
from dataclasses import dataclass


MAX_ROWS = 30  # Hợp đồng hiện có của báo cáo nhỏ, không phải tối ưu mới.


class ReportScopeTooLarge(ValueError):
    pass


@dataclass(frozen=True)
class ReportRow:
    # Repository đã trả về DTO vô hướng, không mang ORM/session/context.
    order_id: str
    net_vnd: int


@dataclass(frozen=True)
class ReportResult:
    shop_id: str
    order_count: int
    total_vnd: int


def calculate_report(
    shop_id: str,
    rows: tuple[ReportRow, ...],
) -> ReportResult:
    if len(rows) > MAX_ROWS:
        raise ReportScopeTooLarge("Phạm vi vượt hợp đồng báo cáo nhỏ")

    return ReportResult(
        shop_id=shop_id,
        order_count=len(rows),
        total_vnd=sum(row.net_vnd for row in rows),
    )


def build_report(session_factory, repository, selection) -> ReportResult:
    # selection đã được lớp ngoài xác thực quyền cửa hàng và tập đơn.
    with session_factory() as session:
        rows = repository.read_report_rows(
            session=session,
            shop_id=selection.shop_id,
            order_ids=selection.order_ids,
            limit=MAX_ROWS + 1,
        )
        result = calculate_report(selection.shop_id, rows)

    # Không đăng ký rows, session hay render context vào registry nào.
    # Logger hiện có chỉ nhận metadata vô hướng, không nhận đối tượng trên.
    return result
```

Hợp đồng của `read_report_rows`: chọn đúng cửa hàng và tập đơn, mỗi đơn đúng một dòng, thứ tự ổn định, trả tuple `ReportRow`, chỉ lấy các cột cần thiết. Giới hạn 31 dòng phải được áp dụng ở truy vấn, không phải đọc hết rồi mới cắt trong Python. Danh sách mã đơn đầu vào cũng đã bị chặn ở lớp xác thực theo hợp đồng 30 đơn.

Đọc thêm một dòng chỉ để phát hiện vượt phạm vi và báo lỗi rõ; không trả âm thầm 30 dòng của một báo cáo lớn hơn. Giới hạn này có sẵn ở cả trước và sau; nó **không** được dùng để thay đổi trace so sánh. Bài không mở rộng sang thiết kế báo cáo lớn.

Mã minh họa không bao gồm định nghĩa bảng, xác thực, logger hay adapter HTTP. Nó không phải gói ứng dụng có thể đưa lên máy chủ. Bản vá thật trong hồ sơ là bỏ điểm giữ context; các ranh giới DTO và session được giữ nguyên để không trộn thêm biến thay đổi.

Với SQLAlchemy 2.0, dùng `Session` trong `with` giúp gọi đóng session khi rời phạm vi. Đóng session trả tài nguyên giao dịch/kết nối; kết nối vật lý trong pool có thể vẫn tồn tại. Vì thế gate là “kết nối **đang mượn** cuối bằng 0”, không phải “DB không còn socket”. `with Session(...)` không tự có nghĩa là commit; đường đọc ở đây không ghi dữ liệu. [Session Basics của SQLAlchemy](https://docs.sqlalchemy.org/en/20/orm/session_basics.html#closing).

### 5.3. Đường thành công, lỗi và các kiểu ứng dụng

Trên bàn duyệt mã, lần theo cả hai đường:

- Thành công: chỉ `ReportResult` vô hướng đi ra ngoài; context tạm không có chủ sở hữu dài hạn.
- Lỗi khi đọc hoặc tính: thoát phạm vi session và truyền lỗi lên lớp điều phối; không biến lỗi thành báo cáo 0 VND hoặc kết quả thành công.
- CLI: phạm vi tài nguyên bao trùm một công việc đã định; không chờ tiến trình kết thúc mới dọn tài nguyên của từng báo cáo.
- Tác vụ nền: mỗi công việc sở hữu session/context riêng; không đưa context vào bộ nhớ toàn cục để dùng cho lần chạy tiếp theo.
- API WSGI/ASGI: không cất session vào biến dùng chung giữa các yêu cầu. Trong adapter bất đồng bộ, dùng cơ chế quản lý bất đồng bộ phù hợp thư viện; không đổi máy móc hàm đồng bộ thành `async def` để tuyên bố đã giải quyết độ trễ.

Nguyên tắc dọn tài nguyên là bảo đảm hành động giải phóng nằm trong phạm vi kết thúc được cả khi có ngoại lệ. `contextlib` mô tả mẫu context manager với `try/finally`; mẫu đó không tự quyết định transaction nên commit hay rollback, và không nên nuốt ngoại lệ chỉ để làm đẹp tỷ lệ thành công. [Tài liệu Python về contextlib](https://docs.python.org/3.12/library/contextlib.html#contextlib.contextmanager).

## 6. Đối chiếu cùng trace trước/sau

**Nhắc lại: mọi số trong các bảng tiếp theo đều tổng hợp.** Không có lần chạy thử nào tạo ra chúng. Ký hiệu “trước” và “sau” là hai bộ dữ kiện của bài tập. Việc bỏ registry không bảo đảm một ứng dụng thực sẽ có đúng mức cải thiện này.

### 6.1. Mười hai cặp thời gian

Tất cả cặp đều có cùng số dòng và tổng tiền như bảng A/B/C, lỗi bằng 0.

| Yêu cầu | Ca | Trước (ms) | Sau (ms) |
|---|---|---:|---:|
| r01 | A | 138 | 132 |
| r02 | B | 162 | 146 |
| r03 | C | 194 | 164 |
| r04 | A | 146 | 134 |
| r05 | B | 177 | 148 |
| r06 | C | 225 | 166 |
| r07 | A | 153 | 136 |
| r08 | B | 188 | 150 |
| r09 | C | 263 | 170 |
| r10 | A | 162 | 138 |
| r11 | B | 214 | 152 |
| r12 | C | 312 | 176 |

Không gộp p95 của từng vòng bằng cách lấy trung bình. Tính từ toàn bộ 12 mẫu theo định nghĩa đã khóa:

```text
Trước, tăng dần:
138, 146, 153, 162, 162, 177, 188, 194, 214, 225, 263, 312

Sau, tăng dần:
132, 134, 136, 138, 146, 148, 150, 152, 164, 166, 170, 176

Vị trí p95 = ceil(0,95 × 12) = 12
p95 trước = 312 ms; p95 sau = 176 ms
Mức giảm p95 = (312 - 176) / 312 × 100 ≈ 43,6%
```

Bản trước không đạt 180 ms; bản sau đạt, nhưng chỉ còn 4 ms dưới gate. Đây không phải khoảng dự phòng rộng. Không viết “nhanh hơn 43,6% trong mọi điều kiện”, vì đây chỉ là mức giảm p95 của bộ trace này. Bảng cũng không tự chứng minh toàn bộ chênh lệch độ trễ do GC; không có phân rã thời gian để khẳng định điều đó.

Đồng hồ đo thời lượng và đồng hồ CPU có ý nghĩa khác nhau: `perf_counter` đo thời gian trôi qua, còn `process_time` tính CPU user + system của tiến trình, không tính thời gian sleep. Chỉ lấy hiệu hai mốc cùng loại và đổi đơn vị nhất quán. Bài đã cung cấp số liệu nên không cần chạy mã đo. [Tài liệu Python về time](https://docs.python.org/3.12/library/time.html#time.perf_counter).

### 6.2. Bộ nhớ và CPU theo vòng

Mỗi vòng gồm đúng ba yêu cầu A/B/C. “RSS đỉnh vòng” là giá trị lớn nhất trong vòng; “RSS cuối” là RSS hiện tại sau khi cả ba yêu cầu hoàn tất.

| Vòng | RSS đỉnh trước/sau (MiB) | RSS cuối trước/sau (MiB) | Context giữ cuối trước/sau | CPU trước/sau (ms CPU) |
|---|---:|---:|---:|---:|
| 1 | 186 / 166 | 178 / 158 | 3 / 0 | 380 / 410 |
| 2 | 210 / 166 | 202 / 158 | 6 / 0 | 400 / 415 |
| 3 | 234 / 166 | 226 / 158 | 9 / 0 | 420 / 415 |
| 4 | 258 / 166 | 250 / 158 | 12 / 0 | 440 / 420 |

Trong hồ sơ giả định, đỉnh trước sửa 258 MiB chưa vượt giới hạn cấu hình 320 MiB nhưng đã vượt gate 192 MiB. Không được đổi gate thành giới hạn cấu hình để tuyên bố đạt. Các số này chỉ là dữ kiện học tập, không phải mục tiêu cần tạo lại bằng cách tăng dữ liệu. Nếu hồ sơ thực tế có tiến trình bị dừng hoặc thiếu mẫu, phải ghi đúng phần thiếu, không tiếp tục làm cạn tài nguyên chỉ để hoàn thành một bảng.

Phép tính:

- RSS đỉnh cửa sổ: trước 258 MiB, sau 166 MiB, giảm 92 MiB, khoảng 35,7%.
- RSS tăng cuối cửa sổ: trước `250 - 154 = 96 MiB`; sau `158 - 154 = 4 MiB`.
- RSS sau sửa ổn định tại 158 MiB qua bốn mốc cuối vòng. Điều này hỗ trợ dự đoán trong phạm vi bốn vòng, chưa chứng minh ổn định vô hạn.
- CPU trước: `380 + 400 + 420 + 440 = 1.640 ms`.
- CPU sau: `410 + 415 + 415 + 420 = 1.660 ms`. CPU tăng 20 ms, khoảng 1,2%, dù độ trễ giảm.

Đừng che phần CPU tăng. Nó vẫn đạt ngân sách 1.800 ms CPU đã định; không được đổi gate thành 1.700 ms sau khi xem số chỉ để kể câu chuyện dễ nghe hơn.

Hồ sơ bổ sung giả định của bản sau cho biết chênh lệch bộ nhớ Python được tracing là +0,5 MiB, context bị giữ cuối bằng 0. Con số +0,5 MiB không phải RSS tăng 4 MiB; hai phép đo có phạm vi khác nhau. Bằng chứng loại bỏ quyền sở hữu dài hạn mạnh hơn chỉ nhìn một điểm RSS thấp.

### 6.3. Các tài nguyên còn lại

| Quan sát toàn cửa sổ | Trước | Sau |
|---|---:|---:|
| Kết nối DB đang mượn, đỉnh | 1 | 1 |
| Kết nối DB đang mượn, cuối | 0 | 0 |
| FD đầu, không tính DB | 18 | 18 |
| FD cuối, không tính DB | 18 | 18 |
| Kết quả khớp nghiệp vụ | 12/12 | 12/12 |
| Yêu cầu lỗi hoặc thiếu kết quả | 0 | 0 |

Kết nối và FD không cải thiện vì hồ sơ không xác định chúng là lỗi ban đầu. Chúng vẫn cần được đối chiếu để tránh sửa bộ nhớ nhưng tạo ra một lỗi tài nguyên khác.

## 7. Quyết định chấp nhận và giới hạn của kết luận

| Gate đã đặt trước | Trước | Sau | Nhận định |
|---|---:|---:|---|
| Đúng nghiệp vụ 12/12 | 12/12 | 12/12 | Cả hai đạt |
| Lỗi = 0 | 0 | 0 | Cả hai đạt |
| p95 ≤ 180 ms | 312 | 176 | Sau đạt |
| RSS đỉnh ≤ 192 MiB | 258 | 166 | Sau đạt |
| RSS tăng cuối ≤ 8 MiB | 96 | 4 | Sau đạt |
| CPU ≤ 1.800 ms CPU | 1.640 | 1.660 | Cả hai đạt |
| Kết nối mượn đỉnh ≤ 2, cuối = 0 | 1 / 0 | 1 / 0 | Cả hai đạt |
| FD chênh cuối/đầu = 0 | 0 | 0 | Cả hai đạt |

Quy tắc quyết định là **AND**: mọi gate phải đạt. Không dùng điểm trung bình để bù kết quả tiền sai bằng bộ nhớ thấp, hoặc bù lỗi yêu cầu bằng p95 đẹp.

Kết luận phù hợp:

> Trong hồ sơ tổng hợp của SổKho Mini, bản sửa bỏ quyền giữ render context khỏi registry đáp ứng tất cả ngưỡng đã định trên cùng trace 12 yêu cầu A/B/C. Context không còn bị giữ sau vòng; RSS cuối và p95 đạt gate; CPU tăng nhẹ nhưng vẫn trong ngân sách. Chấp nhận thay đổi ở mức bài tập duyệt bản vá. Chưa có bằng chứng để tuyên bố đã triển khai, đo hiệu năng thực hoặc sẵn sàng phát hành.

Các kết luận **không** được phép suy ra:

- Mọi ứng dụng Python sẽ giảm 35,7% bộ nhớ khi bỏ một registry.
- Không còn bất kỳ lỗi bộ nhớ native nào.
- 12 yêu cầu tuần tự chứng minh đáp ứng tải đồng thời cao.
- Tất cả đường lỗi, hủy tác vụ, nền tảng và kiểu worker đều đã được xác minh.
- Có thể giảm số worker hoặc mua máy nhỏ hơn từ các số tổng hợp này.

## 8. Khi áp dụng vào quy trình phát hành thực

Bài học dừng ở đối chiếu tài liệu tĩnh, không thực hiện các hành động vận hành sau đây. Tuy vậy, một phiếu thay đổi cần ghi rõ các điều kiện trước khi người có thẩm quyền cân nhắc phát hành:

1. Liên kết thay đổi mã với đúng giả thuyết và bằng chứng; không gộp sửa vòng đời với nâng phiên bản phụ thuộc.
2. Ghi tác động nghiệp vụ và phần chẩn đoán bị loại bỏ. Bảo đảm thông tin thay thế đủ dùng nhưng không giữ payload riêng tư.
3. Chỉ sử dụng bằng chứng kiểm chứng phù hợp đã được phê duyệt cho môi trường thật; số tổng hợp trong bài không thay thế bằng chứng đó.
4. Xác định người quyết định, phạm vi phát hành, thời điểm đánh giá và điều kiện dừng theo quy trình tổ chức. Không tự coi quyền đọc hồ sơ là quyền thay đổi dịch vụ.
5. Chuẩn bị phương án quay lui có nhận thức rằng bản cũ vẫn giữ context. Nếu quay lui đưa lỗi cũ trở lại, cần phương án giảm tác động được duyệt, không chỉ một nút quay phiên bản.
6. Sau thay đổi thực tế, chỉ đóng sự cố khi bằng chứng xác nhận được mục tiêu và không có hồi quy; tránh đóng chỉ vì worker vừa được khởi động lại.

Không có hướng dẫn tạo tải, chạy probe hoặc tái hiện cạn bộ nhớ trong quy trình bài học. Nếu hồ sơ thực tế thiếu dữ kiện, lựa chọn đúng là ghi rõ khoảng trống và yêu cầu kênh bằng chứng được phép, không tự thăm dò một hệ thống khác.

## Sản phẩm mẫu: hồ sơ duyệt sửa của SổKho Mini

Đây là một kịch bản đầu-cuối **chỉ trên giấy**: nhận fixture 30 đơn và trace r01–r12 ở mục 1, chọn giả thuyết từ E2–E5, duyệt mã sau sửa ở mục 5.2, rồi dùng các bảng trước/sau ở mục 6 để hoàn thành phiếu dưới đây. Không tạo thêm mẫu đo, không thực thi mã và không thay đổi hệ thống nào. Sản phẩm gồm phần tính báo cáo với DTO đã định nghĩa đầy đủ ở mục 5.2, hợp đồng đầu ra và phiếu quyết định hoàn chỉnh.

### Đầu vào và đầu ra nghiệp vụ đã khóa

`calculate_report` nhận `shop_id="shop-demo"` cùng tuple DTO của đúng tập đơn A, B hoặc C. Phần tích hợp `build_report` chỉ truyền các dòng đã được repository chọn theo hợp đồng; bản vá không thay truy vấn hay phép cộng. Ba loại đầu ra phải được giữ nguyên trong cả bốn lần xuất hiện tương ứng của trace:

| Ca đầu vào | `ReportResult.shop_id` | `order_count` | `total_vnd` |
|---|---|---:|---:|
| A: D01–D10 | `shop-demo` | 10 | 1250000 |
| B: D01–D20 | `shop-demo` | 20 | 2500000 |
| C: D01–D30 | `shop-demo` | 30 | 3750000 |

Đây là bảng đầu ra kỳ vọng suy từ fixture, không phải log chạy hàm. Ghép bốn lần A/B/C cho đủ r01–r12; không cộng các tổng tiền lặp thành doanh thu mới.

### Phiếu quyết định hoàn chỉnh

| Trường cần bàn giao | Nội dung đã điền từ hồ sơ |
|---|---|
| Vấn đề và cơ chế | Registry giữ context sau yêu cầu; E3 thể hiện số context còn sống tăng, E5 chỉ ra đường sở hữu |
| Bản sửa được duyệt | Bỏ đăng ký context vào registry; chỉ cho phép metadata vô hướng tới logger hiện có; giữ nguyên hợp đồng và phạm vi session |
| Đối chiếu nghiệp vụ | Hai phía cùng A/B/C bốn vòng, 12/12 kết quả đúng, lỗi bằng 0 |
| Độ trễ | p95 từ vị trí 12: 312 → 176 ms; bản sau đạt 180 ms, còn 4 ms dự phòng |
| Bộ nhớ | Đỉnh 258 → 166 MiB; tăng cuối 96 → 4 MiB; bản sau đạt cả hai gate |
| CPU | 1640 → 1660 ms CPU; tăng 20 ms nhưng vẫn dưới 1800 ms CPU |
| Tài nguyên khác | Kết nối đang mượn đỉnh/cuối đều 1/0; FD chênh cuối/đầu đều 0; không phát sinh hồi quy trong hồ sơ |
| Ngoại lệ đã xét bằng đọc mã | Lỗi đọc hoặc tính truyền lên lớp điều phối, session rời phạm vi; không trả báo cáo 0 VND giả thành công và không cất context lỗi |
| Kết luận | Chấp nhận mẫu sửa trong phạm vi hồ sơ tĩnh này vì mọi gate đạt; không xác nhận đã triển khai hoặc đã đo trên hệ thống thật |
| Điều kiện không được kết luận đạt | Thiếu manifest, thiếu mẫu, đầu ra sai hoặc bất kỳ gate nào không đạt; ghi đúng nguyên nhân, không bỏ mẫu hoặc nới gate |

### Vì sao chọn thiết kế này?

1. **Sửa quyền sở hữu, không chỉ triệu chứng:** bỏ đường giữ context khớp E3/E5 và dự đoán context cuối vòng bằng 0. Chỉ hạ RSS bằng restart không kiểm chứng cùng cơ chế.
2. **Giữ biên nghiệp vụ:** DTO vô hướng và `ReportResult` tách dữ liệu trả ra khỏi session/context; tổng tiền và tập đơn không đổi nên so sánh không đánh tráo công việc.
3. **Khép vòng đời cả khi lỗi:** phạm vi `with` không chỉ phục vụ đường thành công. Việc truyền lỗi lên trên giữ cho thống kê lỗi phản ánh thất bại thay vì tạo đầu ra “đẹp” nhưng sai.
4. **Bảo toàn khả năng chẩn đoán có giới hạn:** metadata nhỏ thay thế context đầy đủ; không chuyển điểm giữ tham chiếu sang logger hoặc tác vụ nền. Đánh đổi mất lịch sử context trong RAM được ghi rõ trong phiếu.

**Biên của hợp đồng:** phạm vi vượt 30 đơn phải bị từ chối rõ theo hợp đồng hiện có; không biến nó thành báo cáo thành công bị cắt mất dòng. Đây là nhánh đọc mã riêng, không thêm yêu cầu thứ 13 vào trace hay đưa lỗi dự kiến này vào mẫu độ trễ. Nếu thiếu dữ kiện về đường lỗi, đánh dấu “chưa kiểm chứng bằng chứng thực”, không coi việc đọc `with` là chứng nhận mọi tình huống hủy tác vụ.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Vì sao chưa đủ | Cách sửa lập luận |
|---|---|---|
| “RSS cao nên tăng RAM” | Không xử lý đường tham chiếu E5 | Sửa quyền sở hữu trước; tài nguyên là đề xuất riêng |
| “GC không chạy” | Đối tượng vẫn được tham chiếu thì không thể coi là rác | Tìm ai giữ đối tượng sau yêu cầu |
| “Bản sau trả nhanh hơn” | Có thể đã thiếu dòng hoặc đổi ranh giới đo | Ghép cùng r01–r12 và kiểm kết quả nghiệp vụ |
| “Sau sửa không có lỗi ở log” | Log có thể bị nuốt hoặc yêu cầu bị loại | Đếm đủ 12 kết quả, không loại lỗi khỏi đánh giá |
| “Lấy p95 của bốn vòng rồi trung bình” | Không phải p95 của 12 mẫu | Tính lại từ dãy mẫu đầy đủ |
| “Session đóng thì RSS phải về đúng 154” | RSS và vòng đời đối tượng không có quan hệ một-một | Kết hợp RSS hiện tại, snapshot và quyền sở hữu |
| “Đỉnh thấp hơn nhưng cuối vẫn tăng là được” | Có thể còn tăng trưởng chưa chạm gate đỉnh | Kiểm cả đỉnh lẫn chênh cuối và xu hướng |
| “Đặt gate sau khi thấy kết quả” | Làm mất ý nghĩa của điều kiện chấp nhận | Khóa trước, chỉ đổi bằng quyết định có lý do độc lập |
| “Chuyển registry sang background task” | Chỉ chuyển nơi giữ đối tượng | Bỏ đường sở hữu dài hạn, chỉ truyền metadata nhỏ |

## Bài thực hành

Chỉ dùng dữ kiện đã cho, làm trên giấy hoặc trong ghi chú văn bản. Mỗi bài độc lập; không cần thực thi mã, chạy dịch vụ, tạo tải hay thu thêm mẫu.

### Bài 1 — Khóa hợp đồng so sánh

**Đầu vào:** fixture D01–D30, đơn giá 125.000 VND, trace A/B/C bốn vòng, mức đồng thời 1 và mô hình worker ở mục 1–2. **Đầu ra:** một manifest ngắn nêu thứ tự và số yêu cầu, trạng thái ban đầu, những thành phần phải giữ nguyên và ranh giới đo; kèm bảng ba ca ghi số đơn và tổng tiền. Giải thích vì sao cùng 12 yêu cầu nhưng đổi tập đơn C không còn hợp lệ.

### Bài 2 — Lập bảng nghiệm thu số học

**Đầu vào:** đủ 12 cặp độ trễ, bốn vòng RSS/CPU, bảng kết nối/FD và các gate đã khóa ở mục 2. **Đầu ra:** bảng trước/sau cho cả tám nhóm gate, có cách tính p95, RSS tăng cuối và CPU tổng; ghi đạt/không đạt và kết luận bằng quy tắc AND. Nêu một đánh đổi và phần dự phòng độ trễ còn lại, không suy ra CPU phần trăm.

### Bài 3 — Duyệt đường lỗi và quyền sở hữu

**Đầu vào:** mã ở mục 5.2, hợp đồng báo cáo tối đa 30 đơn, E3/E5 và mô tả đường lỗi ở mục 5.3. **Đầu ra:** bảng ba đường: thành công trong hợp đồng, lỗi khi đọc/tính và phát hiện vượt phạm vi. Mỗi dòng ghi đầu ra hoặc lỗi được truyền, phạm vi dọn session, đối tượng không được giữ dài hạn và điều không thể khẳng định chỉ bằng đọc mã. Không dựng dữ liệu vượt giới hạn để chạy thử.

### Bài 4 — Soạn quyết định có thể bị bác bỏ

**Đầu vào:** E1–E7, bảng tổng kết gate ở mục 7, thông tin context sau sửa bằng 0 và chỉ có bốn mốc cuối vòng. **Đầu ra:** một phiếu không quá 180 từ gồm cơ chế nghi ngờ, thay đổi duy nhất, bất biến, bằng chứng chấp nhận, đánh đổi CPU và phạm vi kết luận. Kèm hai điều kiện làm mất cơ sở chấp nhận khi rà soát hồ sơ, cùng cách ghi nhận nếu thiếu dữ kiện; không đề xuất phép đo mới hoặc tự triển khai.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

1. **Bài 1:** manifest giữ `A,B,C` lặp bốn lần, r01–r12 tuần tự, đồng thời 1, mỗi phiên bản một worker cùng trạng thái sau khởi tạo RSS 154 MiB, không restart giữa các yêu cầu. Giữ fixture, quyền đọc, truy vấn, phụ thuộc, cấu hình và cách quan sát; thời lượng gồm tạo đầu ra và dọn dẹp nhưng không gồm mạng người dùng. Bảng A/B/C lần lượt là 10/20/30 đơn và 1.250.000/2.500.000/3.750.000 VND. Đổi C làm đổi công việc và đầu ra, dù tổng số yêu cầu không đổi, nên mất tính ghép cặp.
2. **Bài 2:** tám nhóm trước/sau: nghiệp vụ 12/12 → 12/12 (đạt/đạt); lỗi 0 → 0 (đạt/đạt); p95 312 → 176 ms (không đạt/đạt); RSS đỉnh 258 → 166 MiB (không đạt/đạt); tăng RSS cuối 96 → 4 MiB (không đạt/đạt); CPU 1640 → 1660 ms CPU (đạt/đạt); kết nối đỉnh/cuối 1/0 → 1/0 (đạt/đạt); chênh FD 0 → 0 (đạt/đạt). p95 lấy mẫu thứ `ceil(0,95 × 12)=12`; tăng RSS cuối trừ 154 MiB; CPU cộng bốn vòng. Chỉ bản sau đạt AND. CPU tăng 20 ms và p95 chỉ còn 4 ms dưới gate, nên không được mô tả là cải thiện mọi mặt hay có dự phòng lớn.
3. **Bài 3:** thành công trả `ReportResult` sau khi rời phạm vi session; lỗi đọc/tính truyền lỗi chứ không trả kết quả giả; phát hiện vượt phạm vi truyền `ReportScopeTooLarge`, không trả báo cáo bị cắt. Cả ba đường không đưa rows, session hay context vào registry, logger hoặc trạng thái dùng chung. Khi đã vào `with`, việc rời phạm vi gọi cơ chế đóng session; kết nối vật lý trong pool không nhất thiết biến mất. Đọc mã không chứng minh mọi hành vi của repository, context manager, adapter hoặc hủy tác vụ trong môi trường thật; phải ghi giới hạn này.
4. **Bài 4:** phiếu mẫu: “E3–E5 hỗ trợ giả thuyết registry giữ context quá vòng đời. Chỉ bỏ điểm giữ context, giữ nguyên dữ liệu, quyền đọc, truy vấn và đầu ra. Hồ sơ cùng trace r01–r12 có 12/12 đúng, lỗi 0; p95 176 ms, RSS đỉnh 166 MiB, tăng cuối 4 MiB và các gate tài nguyên đều đạt. CPU tăng 20 ms nhưng còn trong ngân sách; context cuối vòng bằng 0 hỗ trợ cơ chế sửa. Chấp nhận ở mức duyệt hồ sơ tổng hợp, chưa chứng nhận phát hành.” Hai điều kiện bác bỏ là manifest không còn cùng đầu vào hoặc bất kỳ gate nào không đạt. Nếu thiếu mẫu hay nguồn RSS hiện tại, ghi chưa đủ bằng chứng thay vì suy ra đạt, vì AND đòi đủ từng điều kiện.

</details>

## Câu hỏi tự kiểm tra

Không viết chương trình tạo tải và không thực thi mã. Chỉ dùng bảng trong bài.

### Câu hỏi nhanh

1. Tính vị trí nearest-rank của p95 và xác định vì sao không dùng một mẫu “điển hình” thay thế.
2. Điền ba con số: RSS tăng cuối trước, RSS tăng cuối sau, CPU tăng tuyệt đối sau sửa.
3. Chọn bằng chứng quan trọng nhất để phân biệt “đã loại đường giữ context” với “tiến trình vừa khởi động lại”. Giải thích bằng một câu.
4. Một người đề nghị chỉ giữ 10 đơn trong ca C để p95 giảm thêm. Có thể dùng kết quả đó trong bảng trước/sau không?
5. Vì sao không thể chỉ dựa vào p95 và RSS đỉnh đạt để bỏ qua gate RSS tăng cuối ≤ 8 MiB, dù hồ sơ hiện tại đạt cả ba?
6. Nếu chỉ có `ru_maxrss` đầu và cuối, có thể điền gate RSS hiện tại tăng cuối không?
7. Viết một đoạn kết luận hai câu không biến kết quả tổng hợp thành thành tích triển khai thật.
8. Khi duyệt mẫu mã, vì sao `limit=31` không có nghĩa là được âm thầm trả 30 đơn cho mọi báo cáo lớn?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–8 sau khi tự kiểm tra</summary>

1. `ceil(0,95 × 12) = 12`; đây là mẫu lớn nhất trong tập nhỏ này. Chọn mẫu đẹp sẽ bỏ qua phần đuôi.
2. Lần lượt 96 MiB, 4 MiB và 20 ms CPU: lấy RSS hiện tại cuối trừ đầu là `250 - 154` và `158 - 154`; lấy CPU sau trừ trước là `1660 - 1640`. Đây là các hiệu cùng phạm vi và đơn vị, không phải cực đại RSS hay CPU phần trăm.
3. E5 kết hợp với đường sở hữu sau bản vá và số context cuối vòng bằng 0; đồng thời manifest cấm restart giữa các vòng. RSS thấp đơn lẻ không đủ.
4. Không. Đó là đổi đầu vào và kết quả nghiệp vụ, không còn cùng trace.
5. Quy tắc là AND: mỗi gate kiểm một khía cạnh riêng. Đỉnh và p95 thấp không loại trừ tăng trưởng cuối cửa sổ; vì vậy vẫn phải đối chiếu chênh 4 MiB của bản sau với gate 8 MiB, không được bỏ điều kiện này.
6. Không. Cực đại RSS không phải RSS hiện tại; phải ghi thiếu dữ kiện cho gate này.
7. Ví dụ: “Bản sửa đạt tất cả gate trong hồ sơ tổng hợp cùng trace 12 yêu cầu. Chưa có phép đo thực hoặc bằng chứng phát hành để suy rộng sang môi trường sản xuất.”
8. Dòng thứ 31 dùng phát hiện vượt hợp đồng; khi vượt phải báo lỗi theo thiết kế, không cắt mất dữ liệu rồi trả thành công.

</details>

## Checklist nghiệm thu

- [ ] Manifest ghi đúng fixture, trace r01–r12, thứ tự A/B/C bốn vòng và mức đồng thời 1 cho cả hai phía.
- [ ] Trạng thái sau khởi tạo, ranh giới đo, logger và công cụ ghi nhận được khóa giống nhau; không restart giữa các yêu cầu.
- [ ] Đủ 12 kết quả mỗi phía, khớp cả cửa hàng, số đơn và tổng tiền; không loại yêu cầu lỗi hoặc thiếu dữ liệu.
- [ ] Giả thuyết nối E3/E5 với đường giữ tham chiếu, không coi vị trí cấp phát đơn lẻ là bằng chứng về chủ sở hữu.
- [ ] Bản vá chỉ bỏ quyền giữ context dài hạn; không đổi truy vấn, phụ thuộc, tập đơn hoặc ngưỡng để làm đẹp kết quả.
- [ ] Đường thành công, lỗi và vượt hợp đồng được duyệt riêng; không nuốt lỗi và không cắt âm thầm dữ liệu.
- [ ] p95 ghi rõ nearest-rank với 12 mẫu; RSS đỉnh, RSS hiện tại tăng cuối và bộ nhớ được tracing không bị đánh đồng.
- [ ] Tổng CPU dùng ms CPU; đối chiếu kết nối đang mượn và chênh FD theo đúng phạm vi đã định.
- [ ] Phiếu quyết định kiểm đủ tám nhóm gate bằng AND, công khai CPU tăng và phần dự phòng p95 chỉ 4 ms.
- [ ] Metadata không giữ payload, token, session hoặc context; thiếu bằng chứng được ghi là chưa đủ, không tự suy ra đạt.
- [ ] Kết luận ghi rõ dữ kiện tổng hợp, giới hạn bốn vòng và không xác nhận đo thực, phát hành hoặc năng lực đồng thời.
- [ ] Hồ sơ chỉ được đọc/thẩm định tĩnh; không chạy mã, gửi yêu cầu, tạo tải, thăm dò hay tái hiện cạn tài nguyên.

## Kết lại

Sửa lỗi dựa trên bằng chứng là làm rõ **điều gì đang giữ tài nguyên, thay đổi nào loại được cơ chế đó, và dữ kiện nào có thể bác bỏ kết luận**. So sánh trước/sau chỉ có giá trị khi cùng đầu vào, cùng cách ghi nhận, cùng ngưỡng và vẫn đúng nghiệp vụ. Một bản sửa có thể giảm độ trễ nhưng tăng CPU; điều quan trọng là trình bày trung thực và đáp ứng toàn bộ ngân sách đã thống nhất.

## Tài liệu tham khảo

- [Python 3.12 — tracemalloc](https://docs.python.org/3.12/library/tracemalloc.html): tra phạm vi theo dõi cấp phát Python, snapshot và chi phí tracing; không thay thế phép đo RSS.
- [Python 3.12 — resource](https://docs.python.org/3.12/library/resource.html): tra ý nghĩa `ru_maxrss` để tránh dùng RSS cực đại làm RSS hiện tại cuối cửa sổ.
- [SQLAlchemy 2.0 — Closing a Session](https://docs.sqlalchemy.org/en/20/orm/session_basics.html#closing): tra đóng session, trả tài nguyên và phân biệt session với kết nối vật lý trong pool.
- [Python 3.12 — contextlib.contextmanager](https://docs.python.org/3.12/library/contextlib.html#contextlib.contextmanager): tra ranh giới context manager, dọn dẹp và truyền ngoại lệ.
- [Python 3.12 — time.perf_counter](https://docs.python.org/3.12/library/time.html#time.perf_counter): tra đồng hồ đo thời lượng và đối chiếu với `process_time` khi đọc thời gian trôi qua so với CPU.
