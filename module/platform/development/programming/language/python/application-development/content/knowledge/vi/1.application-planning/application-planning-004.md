# Phân biệt mã thử nghiệm, script tự động hóa và ứng dụng có vòng đời vận hành

> **Trọng tâm bài học:** Phân biệt mã thử nghiệm, script tự động hóa và ứng dụng vận hành bằng mục đích, người phụ thuộc và hậu quả khi lỗi. **Nguyên tắc cốt lõi:** Chọn mức kiểm chứng và trách nhiệm theo cam kết sử dụng, không theo số dòng mã hay việc có giao diện web; khi cam kết tăng, phải bổ sung hợp đồng đầu vào/đầu ra, khả năng khôi phục và chủ sở hữu.

## Mục tiêu học tập

- Phân loại một tình huống theo hai trục: mục đích công việc và mức cam kết vận hành.
- Viết hợp đồng chạy cho một script, gồm đầu vào, đầu ra, mã thoát và chính sách chạy lại.
- Phân tích rủi ro tác dụng phụ, chạy trùng và mất tác vụ khi chuyển từ thử nghiệm sang sử dụng thật.
- Chọn biện pháp kiểm thử, đóng gói, giám sát và khôi phục tương ứng với rủi ro, tránh thêm kiến trúc không cần thiết.
- Thiết kế tiêu chí nghiệm thu và phân công trách nhiệm từ phát hành đến ngừng sử dụng một công cụ Python.

Một đoạn Python đọc CSV có thể là phép thử kéo dài mười phút, công cụ được chạy mỗi sáng hoặc một phần của dịch vụ phục vụ nhiều người. Cú pháp gần như không thay đổi, nhưng trách nhiệm của người xây dựng thay đổi rất nhiều.

Trong phát triển ứng dụng Python, câu hỏi định hướng không chỉ là **“mã đã chạy chưa?”** mà còn là **“ai sẽ dựa vào kết quả, trong bao lâu, và chuyện gì xảy ra nếu mã chạy sai hoặc dừng?”**. Trả lời câu hỏi đó giúp quyết định mức đầu tư phù hợp cho môi trường, phụ thuộc, cơ sở dữ liệu, API, tác vụ nền, kiểm thử, đóng gói và triển khai.

Bài học này dùng ba cách gọi để phân tích công việc:

- **Mã thử nghiệm**: tạo bằng chứng để trả lời một câu hỏi hoặc kiểm tra một giả thuyết.
- **Script tự động hóa**: thực hiện một chuỗi thao tác có đầu vào, đầu ra và cách kích hoạt xác định.
- **Ứng dụng có vòng đời vận hành**: phần mềm có cam kết sử dụng và có người chịu trách nhiệm từ khi phát hành đến khi thay thế hoặc ngừng hoạt động.

Ba khái niệm không loại trừ nhau hoàn toàn. Một ứng dụng dòng lệnh vẫn có thể được viết dưới dạng script. Một tác vụ tự động hóa có thể quan trọng đến mức cần đầy đủ kỷ luật vận hành. Ta phân loại theo **mục đích và cam kết**, không theo đuôi `.py`, số dòng, số thư mục hay việc có giao diện web.

## 1. Ba loại mã phục vụ ba loại quyết định

| Góc nhìn | Mã thử nghiệm | Script tự động hóa | Ứng dụng có vòng đời vận hành |
|---|---|---|---|
| Câu hỏi chính | Ý tưởng này có đúng hoặc khả thi không? | Có thể thực hiện công việc lặp lại một cách xác định không? | Có thể cung cấp chức năng này đáng tin cậy trong thời gian sử dụng không? |
| Kết quả cần đạt | Bằng chứng, nhận xét và giới hạn của thử nghiệm | Đầu ra đúng hoặc trạng thái thất bại rõ ràng cho mỗi lần chạy | Chức năng đáp ứng một hợp đồng sử dụng, kể cả khi có lỗi và thay đổi |
| Người sử dụng | Thường là người viết hoặc nhóm khảo sát nhỏ | Người vận hành, bộ lập lịch hoặc công cụ khác | Người dùng và hệ thống tích hợp, có thể không biết mã bên trong |
| Dữ liệu đầu vào | Mẫu nhỏ, giả định có thể còn hẹp | Dữ liệu thực có định dạng và phạm vi xác định | Dữ liệu thực, nhiều tình huống, có thể có nhiều người ghi đồng thời |
| Cách chạy | Thường là chạy thủ công theo nhu cầu khảo sát | Lệnh, lịch chạy hoặc sự kiện | CLI, dịch vụ web, worker nền, ứng dụng máy tính hoặc tổ hợp của chúng |
| Trách nhiệm khi lỗi | Không kết luận vượt quá bằng chứng; không làm hỏng dữ liệu thật | Báo lỗi, tránh đầu ra giả thành công và xử lý việc chạy lại | Phát hiện, khoanh vùng, khôi phục, bảo vệ dữ liệu và hỗ trợ người dùng |
| Thay đổi | Có thể bỏ đi sau khi học được điều cần biết | Điều chỉnh khi quy trình hoặc dữ liệu thay đổi | Phát hành có kiểm soát, giữ tương thích hoặc thông báo thay đổi |
| Kết thúc | Kết luận thử nghiệm, lưu bằng chứng hoặc loại bỏ | Thay thế quy trình, bỏ lịch chạy và quyền truy cập không còn cần thiết | Kế hoạch ngừng dịch vụ, chuyển dữ liệu và thu hồi tài nguyên |

Bảng này mô tả các điểm nhấn, không phải giấy phép để bỏ qua an toàn. Mã thử nghiệm vẫn phải bảo vệ bí mật và dữ liệu cá nhân. Một script xóa dữ liệu hoặc gửi hóa đơn cần biện pháp kiểm soát mạnh hơn một dịch vụ tra cứu chỉ đọc, dù script chỉ có vài chục dòng.

### Hai trục nên đánh giá riêng

Có thể dùng hai trục thay vì cố gắn một nhãn duy nhất:

1. **Mục đích công việc**: khám phá hay thực hiện nghiệp vụ đã xác định?
2. **Mức cam kết vận hành**: dùng một lần trong phạm vi kiểm soát hay được người khác phụ thuộc lâu dài?

Ví dụ, một chương trình tự động nhập đơn hàng chạy mỗi đêm là script về hình thức thực thi, nhưng là ứng dụng vận hành về trách nhiệm. Ngược lại, một trang web dựng trong buổi chiều để kiểm tra ý tưởng giao diện vẫn có thể chỉ là nguyên mẫu, chưa phải sản phẩm sẵn sàng vận hành.

## 2. Mã thử nghiệm: tối ưu cho việc học, không giả vờ là sản phẩm

Giả sử nhóm muốn biết: “Có thể cộng doanh thu của các đơn đã thanh toán từ dữ liệu hiện có không?”. Một thử nghiệm nhỏ nên làm rõ giả thuyết và đối chiếu kết quả bằng tay trước khi đầu tư vào hệ thống lớn.

```python
from decimal import Decimal

orders = [
    {"id": "DH-001", "status": "paid", "amount": "120000"},
    {"id": "DH-002", "status": "pending", "amount": "80000"},
    {"id": "DH-003", "status": "paid", "amount": "50000"},
]

revenue = sum(
    (Decimal(order["amount"]) for order in orders if order["status"] == "paid"),
    start=Decimal("0"),
)

assert revenue == Decimal("170000")
print(revenue)
```

Đoạn mã trả lời được câu hỏi trên **với ba bản ghi mẫu**. `Decimal` tránh dùng số thực nhị phân để biểu diễn số tiền trong phép cộng minh họa. Tuy nhiên, việc chọn `Decimal` không tự giải quyết quy tắc làm tròn, loại tiền, hoàn tiền, thuế hay ghi nhận doanh thu. Những điều đó phải được xác định theo nghiệp vụ.

Đây chưa phải công cụ xử lý dữ liệu thật vì nó chưa trả lời:

- Đầu vào có thể thiếu cột, có giá trị rỗng hoặc số tiền không hợp lệ không?
- Một đơn có xuất hiện nhiều lần không? Bản ghi đó là bản sao hay một lần thanh toán khác?
- Trạng thái `paid` có đồng nghĩa với doanh thu được ghi nhận trong báo cáo không?
- Báo cáo tính theo ngày nào, múi giờ nào và xử lý hoàn tiền ra sao?
- Người khác có thể chạy lại thử nghiệm trong cùng điều kiện không?

`assert` ở ví dụ chỉ là phép đối chiếu trong thử nghiệm. Không dùng `assert` để kiểm tra đầu vào không tin cậy trong ứng dụng vì Python có thể bỏ các câu lệnh này khi chạy ở chế độ tối ưu hóa. Kiểm tra dữ liệu thật cần nhánh xử lý và lỗi rõ ràng.

### Sản phẩm bàn giao của thử nghiệm là kết luận có giới hạn

Một kết luận tốt có thể là:

> Với dữ liệu mẫu gồm ba đơn duy nhất, trong đó hai đơn có trạng thái `paid`, phép cộng số tiền cho kết quả 170.000 đồng. Chưa kiểm chứng trường hợp hoàn tiền, đơn trùng và tập dữ liệu lớn.

Một kết luận không đạt là “đã hoàn thành hệ thống báo cáo doanh thu”. Nó biến một bằng chứng hẹp thành cam kết mà mã chưa đáp ứng.

Nên lưu tối thiểu:

- Câu hỏi cần trả lời và tiêu chí chấp nhận giả thuyết.
- Nguồn hoặc cách tạo dữ liệu mẫu, không đưa bí mật hay dữ liệu nhạy cảm vào mã.
- Cách chạy, phiên bản Python và những phụ thuộc có ảnh hưởng đến kết quả.
- Kết quả quan sát, giả định chưa kiểm chứng và quyết định tiếp theo.

Không nhất thiết phải thiết kế nhiều lớp hay triển khai máy chủ. Sau thử nghiệm, lựa chọn đúng có thể là giữ lại một hàm tính toán, viết lại phần bao quanh, đổi hướng hoặc dừng ý tưởng. Giá trị nằm ở điều đã học, không phải số dòng được tái sử dụng.

## 3. Script tự động hóa: biến thao tác lặp lại thành một hợp đồng chạy

Khi người phụ trách cần báo cáo từ một tệp CSV vào mỗi sáng, câu hỏi đã đổi: không còn chỉ là “có tính được không?” mà là “mỗi lần nhận tệp này, có tạo đúng báo cáo hoặc báo thất bại rõ ràng không?”.

Một hợp đồng cho script nên nêu rõ:

| Thành phần | Ví dụ trong công việc báo cáo |
|---|---|
| Đầu vào | Một CSV UTF-8 có các cột `order_id`, `status`, `amount_vnd` |
| Điều kiện dữ liệu | Mỗi đơn xuất hiện một lần; trạng thái thuộc tập đã quy định; số tiền là số nguyên đồng không âm |
| Thao tác | Cộng `amount_vnd` của các đơn có trạng thái `paid` |
| Đầu ra | Một báo cáo cho biết số đơn đã thanh toán và tổng tiền |
| Thành công | Kết quả được ghi xong; tiến trình trả mã thoát thành công |
| Thất bại | Có thông báo hữu ích; trả mã thoát khác 0; không giả báo cáo cũ là kết quả mới |
| Chạy lại | Phải biết có ghi đè, tạo bản mới hay từ chối khi kết quả đã tồn tại |

Trong ví dụ này, `amount_vnd` được giới hạn là **số nguyên đồng không âm** để đơn giản hóa mô hình học tập. Đây không phải quy tắc dùng chung cho mọi hệ thống tài chính.

### Ví dụ nhỏ: tách tính toán khỏi đọc tệp

Phần tính toán không cần biết ai gọi nó: người dùng dòng lệnh, bộ lập lịch hay API. Tách phần này giúp kiểm thử quy tắc trước khi thêm cơ chế vận hành.

```python
def summarize_orders(rows):
    seen_ids = set()
    paid_count = 0
    revenue_vnd = 0
    allowed_statuses = {"paid", "pending", "cancelled"}

    for row_number, row in enumerate(rows, start=1):
        order_id = row.get("order_id", "").strip()
        status = row.get("status", "").strip()
        raw_amount = row.get("amount_vnd", "").strip()

        if not order_id or order_id in seen_ids:
            raise ValueError(f"Bản ghi {row_number}: mã đơn rỗng hoặc trùng")
        if status not in allowed_statuses:
            raise ValueError(f"Bản ghi {row_number}: trạng thái không hợp lệ")
        if not raw_amount or not raw_amount.isascii() or not raw_amount.isdigit():
            raise ValueError(f"Bản ghi {row_number}: số tiền phải là số nguyên không âm")

        amount_vnd = int(raw_amount)
        seen_ids.add(order_id)
        if status == "paid":
            paid_count += 1
            revenue_vnd += amount_vnd

    return {"paid_count": paid_count, "revenue_vnd": revenue_vnd}
```

Hàm trên nhận các ánh xạ chứa giá trị chuỗi đã được lớp đọc CSV chuẩn hóa. Nếu dùng `csv.DictReader`, lớp đọc còn phải kiểm tra tên cột, số trường và trường bị thiếu trước khi gọi hàm. Không coi một hàm xử lý quy tắc là đã bao phủ mọi dạng dữ liệu thô.

Điểm cần quan sát không phải độ dài của hàm, mà là các quyết định đã trở nên tường minh:

- Đơn trùng bị từ chối thay vì âm thầm cộng hai lần.
- Trạng thái lạ bị báo lỗi thay vì coi như không có doanh thu.
- Đầu vào được kiểm tra trước khi cộng.
- Không có ghi tệp hay gọi mạng trong hàm, nên có thể kiểm thử độc lập.

Sau đó, lớp CLI có thể cung cấp giao diện như sau:

```text
python report_orders.py --input orders.csv --output report.json
```

Đây là **hình dạng giao diện dự kiến**, không phải lệnh chạy trực tiếp đoạn hàm ở trên. Một script hoàn chỉnh còn cần phân tích tham số, đọc CSV, gọi hàm, ghi JSON và xử lý lỗi ở điểm vào chương trình.

Khi triển khai lớp CLI, cần quyết định:

- `--help` giải thích rõ đường dẫn và định dạng nào được chấp nhận.
- Đường dẫn cấu hình không phụ thuộc ngầm vào thư mục mà người dùng tình cờ đứng khi chạy lệnh.
- Kết quả dành cho chương trình khác nằm ở `stdout` hoặc tệp đã thỏa thuận; chẩn đoán nên đi vào `stderr` để không trộn với dữ liệu.
- Mã thoát `0` biểu thị thành công. Mã khác `0` biểu thị lỗi; ý nghĩa chi tiết do công cụ quy định và tài liệu hóa.
- Việc đã có `report.json` phải có chính sách: từ chối, thay thế có kiểm soát hoặc tạo tệp mới. Không ghi đè im lặng chỉ vì `write_text()` làm việc đó thuận tiện.
- Nếu cần thay một tệp kết quả, có thể ghi tệp tạm cùng thư mục rồi thay thế bằng thao tác phù hợp như `os.replace()`. Cần kiểm tra tính chất của hệ tệp và xử lý dọn tệp tạm. Cách này giúp tránh việc người đọc nhìn thấy tệp đích mới ghi dở, nhưng không tự tạo giao dịch với cơ sở dữ liệu hoặc bảo đảm mọi dạng độ bền khi máy mất điện.

### Tự động chạy không đồng nghĩa tự vận hành tốt

Thêm lịch chạy chỉ thay đổi cách kích hoạt. Nó chưa giải quyết các câu hỏi:

- Nếu lần chạy hôm trước chưa kết thúc, lần tiếp theo có được bắt đầu không?
- Nếu thiếu tệp, cần chờ, bỏ qua hay báo lỗi?
- Nếu chạy sai một ngày, lấy lại dữ liệu ngày đó bằng cách nào?
- Nếu máy khởi động lại, ai biết công việc bị bỏ lỡ?
- Nếu báo cáo được tạo nhưng bước gửi báo cáo thất bại, có tạo lại hay chỉ gửi lại?

Một script chạy lịch có thể rất gọn nhưng vẫn cần giới hạn thời gian, khóa chống chồng lần chạy khi phù hợp, lịch sử kết quả và thông báo lỗi tới người chịu trách nhiệm. Không cần xây tất cả cơ chế cho mọi script; cần chọn theo tác động và tần suất xảy ra lỗi.

## 4. Ứng dụng có vòng đời vận hành: cam kết vượt ra ngoài một lần chạy

Khi nhiều nhân viên cần xem báo cáo, dữ liệu lấy từ cơ sở dữ liệu và một hệ thống khác gọi API để tạo báo cáo, chức năng đã trở thành một dịch vụ được phụ thuộc. Người dùng không thể tự mở mã và sửa lỗi thay cho người phát triển.

Một cấu trúc khả dĩ là:

```mermaid
flowchart LR
    User[Người dùng hoặc hệ thống tích hợp] --> API[API nhận yêu cầu]
    API --> DB[(Cơ sở dữ liệu: yêu cầu và trạng thái)]
    API --> Queue[Hàng đợi tác vụ]
    Queue --> Worker[Worker tạo báo cáo]
    Worker --> DB
    Worker --> Store[Kho báo cáo]
    User --> Result[Tra cứu trạng thái và tải kết quả]
    Result --> DB
    Result --> Store
```

Sơ đồ là một phương án khi công việc cần tác vụ nền, không phải cấu trúc bắt buộc cho mọi ứng dụng. Với báo cáo nhỏ hoàn tất nhanh, một CLI được đóng gói tốt hoặc một API xử lý đồng bộ có thể phù hợp hơn. Chỉ thêm hàng đợi khi có lý do về độ trễ, tải, tách tài nguyên hoặc khả năng phục hồi.

### Hợp đồng với người dùng và hệ thống khác

Ngoài quy tắc tính toán, ứng dụng cần xác định:

- Ai có quyền yêu cầu báo cáo và xem dữ liệu của phạm vi nào?
- Yêu cầu được coi là đã nhận lúc nào? Kết quả hoàn tất lúc nào?
- Báo cáo thể hiện dữ liệu tại thời điểm nào? Nếu dữ liệu nguồn thay đổi giữa lúc xử lý thì sao?
- Trạng thái công việc gồm những gì, chẳng hạn `queued`, `running`, `succeeded`, `failed`?
- Người dùng phải làm gì khi thất bại? Có được tạo lại cùng yêu cầu không?
- Kết quả lưu trong bao lâu? Ai được tải hoặc xóa nó?
- Khi đổi định dạng báo cáo hay API, các hệ thống cũ có tiếp tục hoạt động không?

Nếu API xử lý bất đồng bộ, phản hồi “đã nhận yêu cầu” không được trình bày như “đã tạo báo cáo thành công”. Một phản hồi nhận việc, chẳng hạn HTTP `202 Accepted`, nên đi cùng cách tra cứu tiến độ. Nó không thay thế bằng chứng rằng công việc nền đã hoàn thành.

### Tích hợp làm phát sinh trách nhiệm mới

| Thành phần thêm vào | Trách nhiệm cần xem xét |
|---|---|
| Cơ sở dữ liệu | Ràng buộc dữ liệu, giao dịch, quản lý kết nối, thay đổi lược đồ, sao lưu và khôi phục |
| API bên ngoài | Xác thực, thời gian chờ, giới hạn tốc độ, cách xử lý phản hồi lỗi và thử lại có kiểm soát |
| API do ứng dụng cung cấp | Kiểm tra đầu vào, phân quyền, hợp đồng phản hồi và tương thích với bên gọi |
| Tác vụ nền | Trạng thái bền vững, xử lý trùng, thử lại, công việc bị kẹt và quản lý worker |
| Tệp báo cáo | Quyền truy cập, tên/phiên bản kết quả, thời hạn lưu và tránh lộ dữ liệu qua liên kết |
| Máy chủ web | Cấu hình tiến trình, mạng, giới hạn tài nguyên, tắt an toàn và giám sát |

Việc gọi một thư viện không có nghĩa thư viện đó đã giải quyết trọn trách nhiệm. ORM không tự bảo đảm nghiệp vụ đúng; hàng đợi không tự bảo đảm chỉ xử lý đúng một lần; một framework web không tự tạo hệ thống phân quyền phù hợp.

### WSGI, ASGI và worker nền không phải cùng một việc

WSGI và ASGI là các giao diện giữa ứng dụng Python và máy chủ tương ứng. WSGI thường gắn với mô hình xử lý yêu cầu đồng bộ. ASGI hỗ trợ mô hình bất đồng bộ và các tương tác như WebSocket khi máy chủ, framework và ứng dụng cùng hỗ trợ.

Cần tách ba quyết định:

1. **Giao diện phục vụ web**: ứng dụng dùng WSGI hay ASGI, theo framework và nhu cầu giao tiếp.
2. **Cách triển khai tiến trình**: máy chủ nào khởi chạy ứng dụng, bao nhiêu tiến trình, cấu hình mạng và tài nguyên ra sao.
3. **Cách thực hiện công việc dài hoặc quan trọng**: làm trong vòng xử lý yêu cầu hay giao cho hệ thống tác vụ nền có cơ chế lưu trạng thái phù hợp.

`async def` không làm công việc tính toán nặng tự chạy nhanh hơn và không biến tác vụ trong bộ nhớ thành công việc bền vững. Nếu tiến trình web dừng, công việc chỉ nằm trong tiến trình đó có thể mất. Việc chọn ASGI cũng không thay thế đóng gói, kiểm thử, giám sát hay quy trình phát hành.

## 5. Vòng đời là tập hợp quyết định, không chỉ là nút triển khai

Một ứng dụng có thể trải qua vòng lặp sau nhiều lần:

```mermaid
flowchart LR
    Need[Xác định nhu cầu] --> Design[Thiết kế phạm vi và hợp đồng]
    Design --> Build[Xây dựng và kiểm thử]
    Build --> Release[Đóng gói và phát hành]
    Release --> Operate[Vận hành và hỗ trợ]
    Operate --> Change[Điều chỉnh hoặc nâng cấp]
    Change --> Design
    Operate --> Retire[Ngừng hoạt động có kế hoạch]
```

### Trước khi xây: xác định phạm vi và chủ sở hữu

Không chỉ ghi “làm ứng dụng Python”. Hãy mô tả một tình huống quan sát được, ví dụ:

> Người phụ trách chạy một lệnh với tệp đơn hàng hợp lệ, nhận báo cáo tổng số đơn đã thanh toán và tổng tiền. Khi tệp không hợp lệ, công cụ từ chối tạo kết quả mới và chỉ rõ nguyên nhân.

Sau đó xác định ai chịu trách nhiệm khi dữ liệu nguồn đổi, khi lịch chạy không hoạt động và khi người dùng báo kết quả bất thường. Không có chủ sở hữu là một khoảng trống vận hành, kể cả khi mã rất dễ đọc.

### Khi xây: giữ lõi nghiệp vụ tách khỏi phương tiện chạy

Có thể phân chia trách nhiệm ở mức đơn giản:

- **Lõi nghiệp vụ**: kiểm tra và tổng hợp dữ liệu đơn hàng.
- **Lớp tích hợp**: đọc CSV, truy vấn cơ sở dữ liệu, gọi API hoặc ghi kho báo cáo.
- **Điểm vào**: CLI, tuyến API hay hàm xử lý tác vụ nền.

Không cần tạo sẵn nhiều lớp trừu tượng cho khả năng chưa tồn tại. Nhưng tránh đặt quy tắc doanh thu rải rác trong lệnh CLI, tuyến web và worker. Nếu ba nơi tính khác nhau, cùng một dữ liệu sẽ cho ba kết quả.

### Khi phát hành: phải chạy được ngoài máy của người viết

Một bản phát hành dùng được cần biết:

- Phiên bản Python nào được hỗ trợ; hệ điều hành hoặc kiến trúc nào có ràng buộc.
- Các phụ thuộc được khai báo ở đâu, cách chọn phiên bản và tái tạo môi trường ra sao.
- Cấu hình nào thay đổi theo môi trường và cấu hình nào là bí mật.
- Cách cài, cách khởi chạy và cách kiểm tra công cụ đã sẵn sàng.
- Mã hoặc gói nào tương ứng với lần phát hành đó.

Môi trường ảo giúp tách phụ thuộc, nhưng tự nó không khóa phiên bản hay bảo đảm tái lập. Dự án có thể khai báo thông tin đóng gói trong `pyproject.toml` và dùng cơ chế khóa phụ thuộc phù hợp với công cụ đã chọn. Cần kiểm tra môi trường mục tiêu, đặc biệt khi phụ thuộc có thành phần biên dịch. Không chép thư mục môi trường ảo từ máy phát triển rồi mặc định rằng nó hoạt động ở nơi khác.

Một CLI nội bộ có thể được phát hành bằng gói cài đặt và tài liệu ngắn; dịch vụ web có thể cần thêm cấu hình tiến trình và triển khai. Container là một lựa chọn đóng gói môi trường, không phải điều kiện để phần mềm trở thành ứng dụng. Đưa mã vào container cũng không tự tạo sao lưu, giới hạn quyền hay khả năng khôi phục.

### Khi vận hành: biết đúng, sai và cách khôi phục

Với báo cáo tự động, “tiến trình vẫn chạy” chưa đủ. Tín hiệu hữu ích hơn có thể gồm:

- Lần chạy gần nhất hoàn thành vào thời điểm nào.
- Khoảng dữ liệu nào đã được xử lý và bản phát hành nào tạo kết quả.
- Có bao nhiêu bản ghi được chấp nhận hoặc bị từ chối.
- Thời gian xử lý, trạng thái thành công/thất bại và nguyên nhân có thể hành động.
- Ai nhận thông báo khi quá hạn hoặc khi sai dữ liệu.

Log nên giúp truy vết một yêu cầu bằng mã tương quan, nhưng không ghi token truy cập, mật khẩu hoặc toàn bộ dữ liệu nhạy cảm chỉ để thuận tiện gỡ lỗi. Theo dõi kỹ thuật và bảo vệ dữ liệu phải được thiết kế cùng nhau.

Khả năng khôi phục cần phù hợp với loại thay đổi. Quay về phiên bản mã cũ không nhất thiết đảo ngược thay đổi lược đồ hoặc dữ liệu đã ghi. Một bản sao lưu chưa từng được kiểm tra khôi phục chưa đủ để khẳng định có thể phục hồi khi sự cố xảy ra.

### Khi ngừng hoạt động: kết thúc trách nhiệm một cách rõ ràng

Ngừng một ứng dụng không chỉ là xóa thư mục mã. Cần xem xét lịch chạy, tiến trình, quyền API, tài khoản dịch vụ, dữ liệu còn phải giữ, liên kết người dùng đang dùng và ứng dụng khác còn gọi đến. Script được thay thế cũng cần được gỡ khỏi bộ lập lịch, nếu không phiên bản cũ có thể tiếp tục tác động dữ liệu sau khi mọi người nghĩ nó đã dừng.

## 6. Lỗi, thử lại và tác dụng phụ là ranh giới quan trọng

Giữa một thử nghiệm nhỏ và một công cụ vận hành, thay đổi lớn thường nằm ở **tác dụng phụ**: ghi tệp, sửa cơ sở dữ liệu, gửi thông báo, gọi API tạo đối tượng hoặc thanh toán. Không nên coi mọi lỗi là “chạy lại là được”.

### Phân biệt lỗi đầu vào với lỗi tạm thời

| Tình huống | Hướng xử lý cần cân nhắc |
|---|---|
| CSV thiếu cột bắt buộc | Dừng và yêu cầu sửa dữ liệu; thử lại nguyên tệp không có tác dụng |
| Một bản ghi có số tiền sai định dạng | Từ chối hoặc tách bản ghi theo hợp đồng; không âm thầm bỏ qua rồi báo đủ dữ liệu |
| Kết nối API tạm thời không thành công | Có thể thử lại có giới hạn nếu tác dụng của lời gọi cho phép |
| Không rõ API đã tạo đối tượng hay chưa sau khi hết thời gian chờ | Đối chiếu trạng thái hoặc dùng khóa chống trùng mà API hỗ trợ; không mặc định lời gọi chưa thực hiện |
| Hết dung lượng khi ghi báo cáo | Báo thất bại, bảo vệ kết quả cũ và xử lý tài nguyên trước khi chạy lại |

Một thao tác có tính **lũy đẳng** nếu thực hiện nhiều lần với cùng ý nghĩa yêu cầu vẫn cho hiệu lực tương đương một lần thực hiện. Ví dụ, ghi cập nhật theo khóa báo cáo đã xác định có thể được thiết kế để không tạo thêm bản ghi trùng. Gửi thêm một email mỗi lần thử lại thì thường không có tính chất đó.

Khóa yêu cầu, ràng buộc duy nhất trong cơ sở dữ liệu và cơ chế ghi trạng thái có thể hỗ trợ chống trùng. Chúng cần được thiết kế cho đúng phạm vi nghiệp vụ và tình huống đồng thời; chỉ thêm một biến `processed = True` trong bộ nhớ không đủ.

### Một tình huống gián đoạn cụ thể

Giả sử worker đã ghi báo cáo thành công, nhưng dừng trước khi đánh dấu công việc hoàn tất. Lần chạy lại phải biết báo cáo cũ thuộc yêu cầu nào và có thể tái sử dụng, thay thế hay cần kiểm tra. Nếu mỗi lần chạy lại tạo một báo cáo mới và gửi một thông báo mới, người dùng có thể nhận nhiều kết quả cho cùng yêu cầu.

Nếu ứng dụng vừa ghi cơ sở dữ liệu vừa đưa thông điệp vào hàng đợi, hai thao tác đó có thể không cùng thành công. Không mặc định một giao dịch của cơ sở dữ liệu tự bao gồm hàng đợi bên ngoài. Với yêu cầu tin cậy cao, cần cơ chế phối hợp phù hợp, chẳng hạn lưu ý định phát thông điệp cùng dữ liệu trong giao dịch rồi có tiến trình chuyển tiếp. Chưa cần triển khai mô hình này cho một bài toán chỉ đọc tệp một lần; cần nhận ra khi rủi ro đã xuất hiện.

## 7. Chọn mức đầu tư vừa đủ và nhận ra thời điểm chuyển cấp

Không phải mọi thử nghiệm đều cần biến thành ứng dụng. Không phải mọi script đều cần API, cơ sở dữ liệu và hàng đợi. Thiết kế quá mức làm tăng chi phí mà chưa chắc cải thiện kết quả.

### Những tín hiệu nên nâng mức kỷ luật

| Tín hiệu thực tế | Điều nên bổ sung trước tiên |
|---|---|
| Người khác bắt đầu chạy mã | Hướng dẫn cài/chạy, cấu hình rõ ràng, kiểm tra đầu vào và thông báo lỗi |
| Mã được chạy định kỳ không có người trông | Mã thoát, lịch sử lần chạy, phát hiện quá hạn, giới hạn thời gian và người xử lý lỗi |
| Chạy lại có thể tạo tác dụng phụ trùng | Mã yêu cầu, chính sách chạy lại, chống trùng và kiểm tra trạng thái |
| Dữ liệu ảnh hưởng quyết định kinh doanh | Quy tắc nghiệp vụ được xác nhận, kiểm thử đối chiếu và dấu vết nguồn kết quả |
| Có nhiều người hoặc tiến trình ghi dữ liệu | Ràng buộc cơ sở dữ liệu, giao dịch, kiểm soát truy cập và xử lý đồng thời |
| Có người dùng ngoài nhóm phát triển | Hợp đồng giao diện, quy trình hỗ trợ, phát hành và quản lý tương thích |
| Gián đoạn gây thiệt hại đáng kể | Tín hiệu giám sát, cách khôi phục, sao lưu phù hợp và kiểm tra phục hồi |

Có thể dùng một câu hỏi nhanh: **“Nếu người viết nghỉ một tuần, công việc còn chạy đúng và người thay thế có biết xử lý lỗi không?”** Nếu câu trả lời là không nhưng nhóm vẫn phụ thuộc vào công cụ, đó là khoản nợ vận hành cần giải quyết.

### Ba mức kiểm chứng có trọng tâm khác nhau

- **Thử nghiệm**: kiểm tra ví dụ đã biết, khả năng lặp lại và giới hạn của kết luận. Nếu thử hiệu năng, phải mô tả dữ liệu và điều kiện đo; một lần chạy nhanh không chứng minh hệ thống chịu tải thật.
- **Script tự động hóa**: kiểm thử hàm nghiệp vụ, dữ liệu rỗng/sai, đầu ra, mã thoát, quyền tệp và tình huống chạy lại. Với thao tác có tác dụng phụ, cần kiểm tra khi dừng giữa chừng.
- **Ứng dụng vận hành**: thêm kiểm thử tích hợp, giao diện, phân quyền, nâng cấp dữ liệu, cấu hình triển khai và khôi phục phù hợp với rủi ro. Phải kiểm tra cả cách phát hành, không chỉ mã trong môi trường phát triển.

Không có tỷ lệ bao phủ kiểm thử duy nhất chứng minh cả ba mức đã đạt yêu cầu. Một kiểm thử đúng tình huống ghi trùng dữ liệu có thể quan trọng hơn nhiều kiểm thử dòng mã không liên quan đến rủi ro chính.

## Sản phẩm mẫu: từ giả thuyết đến CLI báo cáo có hợp đồng

### Bối cảnh và tiêu chí chấp nhận

Một người phụ trách muốn kiểm tra tổng tiền đơn đã thanh toán mỗi sáng. Dữ liệu đầu vào là CSV nhỏ, UTF-8, có đúng ba cột theo thứ tự `order_id,status,amount_vnd`; trạng thái thuộc `paid`, `pending`, `cancelled`; số tiền là số nguyên đồng không âm. Mỗi mã đơn chỉ xuất hiện một lần. Không có hoàn tiền, nhiều loại tiền hay kết nối hệ thống thật trong phạm vi này.

Ban đầu, phép cộng trên ba đơn ở mục 2 chỉ chứng minh quy tắc cho mẫu đã biết. Bước bàn giao tiếp theo là một CLI đọc tệp thật, kiểm tra dữ liệu và cho kết quả có thể dùng bởi người khác. Sản phẩm dưới đây dùng Python 3.10 trở lên và chỉ thư viện chuẩn; chưa cần web, cơ sở dữ liệu hay hàng đợi.

Hợp đồng nghiệm thu của phiên bản mẫu:

- Given tệp có ba đơn bên dưới, When chạy lệnh hợp lệ, Then `stdout` có đúng một đối tượng JSON với `paid_count=2`, `revenue_vnd=170000`, mã thoát là `0`.
- Given tệp sai cột, thiếu trường, thừa trường, mã đơn trùng hoặc tiền sai định dạng, When đọc và xử lý, Then không xuất JSON kết quả, chẩn đoán vào `stderr`, mã thoát là `1`.
- Given dòng tiêu đề đúng nhưng không có đơn, Then trả tổng và số đơn bằng `0`. Tệp hoàn toàn rỗng bị từ chối vì thiếu lược đồ.
- Thiếu tham số bắt buộc hoặc dùng tham số không hợp lệ là lỗi sử dụng CLI, do `argparse` báo với mã thoát `2`.

### Sản phẩm đầu ra hoàn chỉnh

Lưu toàn bộ mã sau thành `report_orders.py`. Mã giữ nguyên lõi `summarize_orders` từ mục 3 và bổ sung lớp đọc, kiểm tra cấu trúc CSV cùng điểm vào CLI. Khác với giao diện dự kiến có `--output` ở mục 3, phiên bản tối thiểu này cố ý chỉ xuất JSON ra `stdout`, không ghi hoặc thay thế tệp báo cáo.

```python
import argparse
import csv
import json
import sys
from pathlib import Path


def summarize_orders(rows):
    seen_ids = set()
    paid_count = 0
    revenue_vnd = 0
    allowed_statuses = {"paid", "pending", "cancelled"}

    for row_number, row in enumerate(rows, start=1):
        order_id = row.get("order_id", "").strip()
        status = row.get("status", "").strip()
        raw_amount = row.get("amount_vnd", "").strip()

        if not order_id or order_id in seen_ids:
            raise ValueError(f"Bản ghi {row_number}: mã đơn rỗng hoặc trùng")
        if status not in allowed_statuses:
            raise ValueError(f"Bản ghi {row_number}: trạng thái không hợp lệ")
        if not raw_amount or not raw_amount.isascii() or not raw_amount.isdigit():
            raise ValueError(f"Bản ghi {row_number}: số tiền phải là số nguyên không âm")

        amount_vnd = int(raw_amount)
        seen_ids.add(order_id)
        if status == "paid":
            paid_count += 1
            revenue_vnd += amount_vnd

    return {"paid_count": paid_count, "revenue_vnd": revenue_vnd}


def checked_rows(reader):
    expected = ["order_id", "status", "amount_vnd"]
    if reader.fieldnames != expected:
        raise ValueError("Tiêu đề phải là order_id,status,amount_vnd theo đúng thứ tự")
    for record_number, row in enumerate(reader, start=1):
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Bản ghi {record_number}: thừa hoặc thiếu trường CSV")
        yield row


def main():
    parser = argparse.ArgumentParser(description="Tổng hợp các đơn đã thanh toán")
    parser.add_argument("--input", type=Path, required=True, help="Tệp CSV UTF-8")
    args = parser.parse_args()

    try:
        with args.input.open(encoding="utf-8", newline="") as source:
            reader = csv.DictReader(source, strict=True)
            result = summarize_orders(checked_rows(reader))
    except (OSError, UnicodeError, csv.Error, ValueError) as exc:
        print(f"Không tạo báo cáo: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Tạo `orders.csv` với nội dung:

```csv
order_id,status,amount_vnd
DH-001,paid,120000
DH-002,pending,80000
DH-003,paid,50000
```

Chạy từ thư mục chứa hai tệp:

```text
python report_orders.py --input orders.csv
```

Kết quả mong đợi trên `stdout`:

```json
{"paid_count": 2, "revenue_vnd": 170000}
```

Đối chiếu thủ công: chỉ `DH-001` và `DH-003` được tính, nên `120000 + 50000 = 170000`. Chạy lại cùng tệp không tạo bản ghi hay gửi thông báo nào, chỉ tính và xuất lại cùng kết quả. Nếu bên gọi muốn lưu báo cáo, bên gọi phải kiểm tra mã thoát và hoàn tất ghi tệp trước khi công bố kết quả; không coi `stdout` hay phép chuyển hướng của shell là cơ chế xuất bản tệp nguyên tử.

### Phân tích thiết kế và ngoại lệ

1. **Tách quy tắc khỏi I/O:** `summarize_orders` không đọc tệp hay gọi mạng, nên cùng quy tắc có thể dùng lại khi sau này thêm CLI đóng gói hoặc API. Việc dùng lại chỉ hợp lệ khi giả định nghiệp vụ vẫn đúng.
2. **Kiểm tra theo hai lớp:** `checked_rows` bảo vệ cấu trúc bảng; lõi nghiệp vụ bảo vệ mã đơn, trạng thái và số tiền. Nếu một hàng thiếu ô tiền, nó bị báo lỗi cấu trúc trước khi `.strip()` được gọi trên `None`.
3. **Chỉ công bố sau khi xử lý xong:** JSON được xuất sau khi kiểm tra hết đầu vào. Dữ liệu lỗi ở cuối tệp không tạo tổng tạm rồi bị hiểu là kết quả đầy đủ; chẩn đoán không trộn vào kênh dữ liệu.
4. **Giới hạn phạm vi rõ ràng:** công cụ không sửa nguồn và không có tác dụng phụ nghiệp vụ, nên chạy lại đơn giản. Tập mã đơn được giữ trong bộ nhớ để phát hiện trùng; dữ liệu rất lớn cần đánh giá tài nguyên và mô hình xử lý khác, không mặc định mã mẫu đáp ứng mọi kích thước.

**Nhánh ngoại lệ:** nếu đổi mã `DH-003` thành `DH-001`, công cụ dừng tại bản ghi 3 với thông báo mã rỗng hoặc trùng, mã thoát `1`, không có JSON kết quả. Người phụ trách phải xác minh đây là bản sao hay dữ liệu nghiệp vụ khác rồi sửa nguồn theo quy tắc đã chốt; không tự xóa một hàng chỉ để lệnh chạy qua. Với tệp chỉ có dòng tiêu đề hợp lệ, kết quả là `{"paid_count": 0, "revenue_vnd": 0}` vì hợp đồng cho phép tập đơn rỗng.

Để chuyển công cụ này thành báo cáo mà ba phòng ban phụ thuộc, phần còn thiếu không nhất thiết là web: cần gói phát hành xác định, môi trường được hỗ trợ, kiểm thử các nhánh trên, người xử lý khi quá giờ chưa có báo cáo và chính sách thay thế/ngừng bản cũ. Nếu thêm gửi báo cáo, phải đánh giá lại tác dụng phụ và chính sách chống gửi trùng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| “Có `main()` nên đã là ứng dụng hoàn chỉnh”; bàn giao chỉ một tệp mã | Nhầm cấu trúc điểm vào với hợp đồng sử dụng; người nhận không biết cài, chạy hay báo lỗi cho ai | Giữ `main()`, nhưng bổ sung lệnh cài/chạy, ví dụ đầu vào/đầu ra, mã thoát và chủ sở hữu. Nghiệm thu bằng việc người khác chạy được trên môi trường sạch |
| “Có web là chuyên nghiệp hơn CLI”; dựng API cho công việc chạy theo lô đơn giản | Chọn giao diện theo hình thức, làm phát sinh xác thực, mạng và máy chủ mà chưa có lợi ích sử dụng | Sai: thêm HTTP chỉ để đổi nhãn. Đúng: giữ CLI cho bộ lập lịch; chỉ thêm web khi cần truy cập đa người dùng hoặc tích hợp đã xác định |
| “Chỉ nội bộ nên không cần kiểm thử”; cộng trùng vẫn được coi là thành công | Đánh đồng phạm vi người dùng với mức rủi ro; có thể sai báo cáo, mất dữ liệu hay lộ thông tin | Viết ca đơn trùng, tiền sai, thiếu cột, lỗi quyền và kiểm tra kết quả/mã thoát. Che bí mật trong dữ liệu kiểm thử và log |
| “Chạy thành công một lần là có thể đặt lịch”; mỗi lần lỗi lại chạy lại nguyên quy trình | Mẫu dữ liệu thuận lợi không bao phủ thiếu tệp, quá hạn hoặc dừng giữa chừng; lịch chạy khuếch đại lỗi và tác dụng phụ trùng | Trước khi đặt lịch, quy định mã thoát, phát hiện lần chạy quá hạn, chống chồng khi cần và cách đối chiếu trước khi thử lại; phân công người nhận lỗi |
| “Viết lại toàn bộ mới là nâng cấp”; bỏ cả hàm nghiệp vụ đã kiểm chứng | Nhầm mức kỷ luật vận hành với nhu cầu thay mọi mã; tăng nguy cơ đổi sai quy tắc và mất bằng chứng cũ | Giữ hàm có giả định còn đúng, thêm kiểm thử hồi quy, rồi bổ sung đầu vào/đầu ra, cấu hình và đóng gói. Chỉ viết lại phần không đáp ứng hợp đồng mới |
| “Ứng dụng là tiến trình chạy mãi”; bỏ qua hỗ trợ CLI vì nó kết thúc sau mỗi lần chạy | Nhầm thời gian sống của tiến trình với vòng đời sản phẩm; công cụ vẫn được nhiều người phụ thuộc nhưng không ai bảo trì | Ghi phiên bản được hỗ trợ, người xử lý lỗi, chính sách tương thích và cách ngừng CLI. Đánh giá theo cam kết, dù mỗi tiến trình chỉ tồn tại vài giây |

## Bài thực hành

Giải riêng từng bài theo thứ tự cơ bản đến tổng hợp. Mỗi tình huống độc lập, không cộng dồn dữ liệu hoặc coi chúng là các bước bắt buộc của cùng một hệ thống.

### Bài 1 — Giới hạn của thử nghiệm (tình huống A)

**Đầu vào:** Một lập trình viên có 20 bản ghi giả, dùng notebook để so sánh hai cách phân loại đơn hàng. Kết quả chỉ dùng để chọn hướng thử tiếp, không kết nối hệ thống thật. Phương pháp X phân loại đúng 16/20 mẫu, phương pháp Y đúng 18/20 trên cùng bộ mẫu.

**Đầu ra yêu cầu:** Viết một kết luận tối đa ba câu, nêu mục đích và mức cam kết; chỉ ra rủi ro lớn nhất và ba việc nên làm tiếp. Kết luận phải phân biệt kết quả trên mẫu với hiệu quả trên dữ liệu thật, không tự cam kết phát hành sản phẩm.

### Bài 2 — Script một lần và biên ghi đè (tình huống E)

**Đầu vào:** Một script dùng một lần đọc CSV công khai để đổi thứ tự cột `id,name,city` thành `city,id,name`. Có 12 hàng dữ liệu, không sửa nguồn, có thể đối chiếu và tạo lại trong vài phút; tệp đích `reordered.csv` đã tồn tại từ lần thử trước.

**Đầu ra yêu cầu:** Phân loại công việc; viết hợp đồng chạy gồm đầu vào, đầu ra, xử lý tệp đích đã tồn tại và điều kiện thành công/thất bại. Nêu ba việc tiếp theo, trong đó có cách đối chiếu không mất hàng hoặc đổi sai giá trị. Không thêm cơ sở dữ liệu hay lịch chạy nếu không có nhu cầu mới.

### Bài 3 — Nhập dữ liệu có tác dụng phụ (tình huống B)

**Đầu vào:** Một tệp Python đọc CSV rồi nhập dữ liệu vào hệ thống bán hàng. Trưởng nhóm chạy thủ công mỗi chiều; chạy lại hiện tạo bản ghi trùng. Tệp hôm nay có mã `DH-101`, `DH-102`, `DH-103`; lần chạy dừng sau khi đã xác nhận nhập `DH-101`, còn trạng thái của `DH-102` chưa rõ. Tuần tới người viết nghỉ phép và đồng nghiệp sẽ chạy thay. Giả định mã đơn duy nhất trong phạm vi cửa hàng và hệ thống đích cho phép tra cứu theo mã này.

**Đầu ra yêu cầu:** Nêu mức cam kết và rủi ro chính; lập bảng quyết định cho ba mã khi chạy lại, có nhánh nếu tra cứu không thực hiện được. Chọn ba việc ưu tiên trước khi bàn giao, không coi xem trước dữ liệu là đủ để chống trùng khi ghi thật.

### Bài 4 — CLI là sản phẩm được hỗ trợ (tình huống C)

**Đầu vào:** Một CLI tạo báo cáo cuối ngày đã được đóng gói cho ba phòng ban; không mở cổng mạng nhưng có người hỗ trợ, lịch phát hành và quy định giữ tương thích đầu vào. Bản `1.0` đọc cột `amount_vnd`; nhóm muốn bản `1.1` đổi tên cột thành `total_vnd`, trong khi một phòng ban chưa sửa tệp nguồn.

**Đầu ra yêu cầu:** Giải thích vì sao đây là ứng dụng có vòng đời; đề xuất kế hoạch phát hành ngắn gồm chính sách tương thích, hai tiêu chí kiểm thử và cách hỗ trợ/ngừng định dạng cũ. Nêu ba việc ưu tiên; không bắt buộc thêm web để triển khai kế hoạch.

### Bài 5 — Nhận việc khác hoàn tất (tình huống D)

**Đầu vào:** Một API nhận yêu cầu tạo báo cáo dài, trả “thành công” rồi chỉ giữ tác vụ trong bộ nhớ tiến trình web. Khởi động lại làm mất tác vụ mà người dùng không biết. Yêu cầu `R-204` đã được nhận nhưng chưa tạo kết quả; người dùng có thể gửi lại cùng yêu cầu.

**Đầu ra yêu cầu:** Viết hợp đồng trạng thái gồm ít nhất `queued`, `running`, `succeeded`, `failed`; quy định khi nào phản hồi đã nhận được phép gửi và cách tra cứu. Viết ba tiêu chí Given–When–Then cho khởi động lại, gửi trùng và hoàn tất; chọn ba việc ưu tiên để hợp đồng không hứa quá khả năng thực tế.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1 (A):** Đây chủ yếu là mã thử nghiệm, cam kết nằm ở tính trung thực của kết luận chứ chưa ở cung cấp dịch vụ. Có thể kết luận: “Trên cùng 20 bản ghi giả, X đúng 16 mẫu và Y đúng 18 mẫu. Y tốt hơn trên bộ mẫu này, chưa đủ bằng chứng để kết luận tốt hơn trên dữ liệu thật.” Rủi ro lớn nhất là suy rộng từ mẫu hẹp hoặc so sánh không công bằng. Ba việc tiếp theo: chốt tiêu chí đúng/sai; giữ cùng dữ liệu và điều kiện cho hai phương pháp; lưu kết quả, cách chạy và giới hạn để thử tiếp. Chưa có lý do tạo API hoặc hệ thống triển khai.

**Bài 2 (E):** Script dùng một lần là đủ vì chỉ biến đổi tệp có thể tái tạo, tác động được kiểm soát. Hợp đồng mẫu: nhận UTF-8 có đúng ba cột; xuất ba cột theo thứ tự mới và đủ 12 hàng; nếu đích tồn tại thì từ chối, báo lỗi khác `0`, giữ nguyên cả hai tệp; thành công chỉ khi ghi hoàn tất và đối chiếu đạt. Ba việc tiếp theo: ghi cách chạy và chính sách đích; kiểm tra đầu vào/quyền ghi; đối chiếu số hàng và bộ ba giá trị theo `id` trước/sau. Không chỉ so tổng số hàng, vì đủ 12 hàng vẫn có thể gán nhầm giá trị giữa các cột. Chọn tên đích mới sau khi xem lại tệp cũ thay vì ghi đè ngầm.

**Bài 3 (B):** Đây là script tự động hóa đã có trách nhiệm vận hành và tác dụng phụ đáng kể; rủi ro chính là nhập trùng hoặc không biết đã nhập tới đâu. Bảng quyết định gợi ý:

| Mã / trạng thái | Hành động khi chạy lại | Lý do |
|---|---|---|
| `DH-101` đã xác nhận nhập | Đối chiếu bản ghi và bỏ qua nếu khớp | Không tạo lần hai cho cùng mã nghiệp vụ |
| `DH-102` chưa rõ | Tra cứu đích; nếu có và khớp thì ghi nhận đã xong; nếu chưa có mới cho phép nhập | Hết thời gian chờ hoặc dừng không chứng minh thao tác trước chưa xảy ra |
| `DH-103` chưa thực hiện | Nhập sau khi kiểm tra trùng và dữ liệu | Giữ cùng quy tắc chống trùng cho cả dữ liệu mới |
| Không tra cứu được hoặc cùng mã khác nội dung | Dừng phần chưa rõ, báo người phụ trách đối chiếu | Tự đoán rồi nhập lại có thể gây hỏng dữ liệu |

Ba việc ưu tiên: chốt khóa nghiệp vụ và cơ chế ghi chống trùng được hệ thống đích hỗ trợ; lưu/đối chiếu tiến độ đủ bền vững cùng kiểm thử gián đoạn; viết hướng dẫn chạy, báo lỗi và bàn giao người thay thế. Tra cứu trước rồi ghi chưa đủ chống hai tiến trình đồng thời: cần ràng buộc duy nhất hoặc cơ chế chống trùng ở phía đích. Chế độ xem trước hỗ trợ rà soát nhưng không thay thế giao dịch hay chống trùng khi chạy thật.

**Bài 4 (C):** Đây là ứng dụng vận hành qua CLI vì có người dùng phụ thuộc, phiên bản được phát hành và trách nhiệm hỗ trợ, không vì có hay không có HTTP. Ba việc ưu tiên: chốt chính sách chuyển đổi; kiểm tra gói trên môi trường mục tiêu; công bố hướng dẫn, chủ sở hữu và mốc bỏ định dạng cũ sau khi các phòng ban xác nhận chuyển đổi. Một kế hoạch khả thi là `1.1` nhận cả hai tên cột nhưng từ chối tệp có cả hai để tránh mơ hồ, chuyển nội bộ về một trường chuẩn và cảnh báo định dạng cũ qua `stderr`. Hai tiêu chí: tệp chỉ có `amount_vnd` vẫn cho kết quả cũ; tệp có cả hai cột bị từ chối rõ ràng. Nên thêm ca chỉ có `total_vnd` để kiểm chứng đường mới. Chưa chốt ngày ngừng hỗ trợ thì ghi “đợi xác nhận”, không giả định các phòng ban đã đồng ý. Không cần web để thực hiện thay đổi này.

**Bài 5 (D):** Dịch vụ đang hứa nhiều hơn cơ chế hiện tại bảo đảm. Hợp đồng mẫu: chỉ trả phản hồi nhận việc sau khi yêu cầu và mã `R-204` đã được lưu bền vững theo thiết kế; `queued` là chờ xử lý, `running` là đang thực hiện, `succeeded` chỉ khi kết quả hoàn tất và có thể truy cập, `failed` có mã lỗi và hướng xử lý. Phản hồi nhận việc, chẳng hạn `202 Accepted`, kèm mã yêu cầu và cách tra cứu, không đồng nghĩa đã có báo cáo.

- Given `R-204` đã được xác nhận nhận việc, When tiến trình web khởi động lại, Then vẫn tra cứu được yêu cầu và cơ chế khôi phục đưa việc chưa xong trở lại xử lý hoặc báo trạng thái cần xử lý rõ ràng, không mất việc im lặng.
- Given cùng khóa yêu cầu và cùng nội dung được gửi lại, When hệ thống tiếp nhận, Then trả về công việc hiện có; cùng khóa nhưng khác nội dung bị từ chối để không gộp nhầm yêu cầu.
- Given worker tạo xong và lưu kết quả truy cập được, When cập nhật trạng thái, Then mới công bố `succeeded`; lỗi trước mốc này không được báo hoàn tất.

Ba việc ưu tiên: tách nhận việc khỏi hoàn tất trong hợp đồng; lưu trạng thái/yêu cầu bền vững và có cơ chế phát việc nhất quán, khôi phục việc đang dở; kiểm thử gửi trùng, dừng giữa chừng và phân công xử lý công việc kẹt. Nếu tách cơ sở dữ liệu với hàng đợi, phải xử lý cả khoảng trống giữa lưu yêu cầu và phát việc. Đổi WSGI thành ASGI hoặc thêm `async def` không tự khắc phục mất tác vụ trong bộ nhớ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một chương trình có thể đồng thời là script tự động hóa về cách chạy và ứng dụng vận hành về trách nhiệm?
2. `assert` trong phép thử khác kiểm tra đầu vào thật bằng nhánh lỗi ở điểm nào?
3. Vì sao mã thoát `0` của tiến trình chưa đủ chứng minh báo cáo đúng về nghiệp vụ?
4. Điều gì xảy ra nếu thử lại một lời gọi API có tác dụng phụ sau khi hết thời gian chờ mà chưa biết phía đích đã thực hiện hay chưa?
5. Phân biệt môi trường ảo, khai báo phụ thuộc và khóa phụ thuộc; môi trường ảo tự bảo đảm tái lập không?
6. Vì sao quay lui phiên bản mã chưa chắc khôi phục được toàn bộ ứng dụng sau một bản phát hành lỗi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Hai cách nhìn đo hai điều khác nhau:** script mô tả chuỗi thao tác/cách kích hoạt; ứng dụng vận hành mô tả cam kết, người phụ thuộc và trách nhiệm qua thời gian. Vì vậy một lệnh chạy vài giây mỗi đêm vẫn cần phát hành và hỗ trợ lâu dài.
2. **`assert` phục vụ kiểm tra giả định khi phát triển/thử nghiệm:** Python có thể loại bỏ nó ở chế độ tối ưu hóa. Dữ liệu không tin cậy phải được kiểm tra bằng nhánh rõ ràng rồi báo lỗi, để không biến dữ liệu sai thành kết quả thành công.
3. **Mã thoát phản ánh quy ước mà chương trình thực hiện:** nếu quy tắc tính sai hoặc chương trình nuốt lỗi rồi vẫn trả `0`, kết quả vẫn sai. Cần kiểm thử đối chiếu nghiệp vụ, kiểm tra độ đầy đủ dữ liệu và chỉ đánh dấu thành công sau các bước bắt buộc.
4. **Có nguy cơ thực hiện tác dụng phụ hai lần:** hết thời gian chờ chỉ cho biết bên gọi chưa nhận được kết quả. Phải đối chiếu trạng thái hoặc dùng khóa chống trùng được phía đích hỗ trợ; không thử lại vô hạn và không mặc định lời gọi chưa xảy ra.
5. **Môi trường ảo tách nơi cài gói; khai báo phụ thuộc nêu gói/ràng buộc mà dự án cần; khóa phụ thuộc ghi lựa chọn phiên bản theo cơ chế của công cụ.** Môi trường ảo không tự khóa phiên bản hoặc bảo đảm chạy giống nhau trên hệ điều hành khác, nên cần kiểm chứng việc cài ở môi trường mục tiêu.
6. **Mã chỉ là một phần trạng thái hệ thống:** thay đổi lược đồ, dữ liệu đã ghi, thông điệp đã gửi hoặc API đối tác không tự đảo ngược khi cài lại mã cũ. Phải có kế hoạch tương thích, sao lưu/khôi phục và đối chiếu tác dụng phụ tương ứng với thay đổi.

</details>

## Checklist nghiệm thu

- [ ] Đã ghi mục đích, người sử dụng và mức cam kết; không phân loại chỉ bằng số dòng hay có web.
- [ ] Thử nghiệm có câu hỏi, dữ liệu mẫu, điều kiện chạy và kết luận giới hạn; không tuyên bố sẵn sàng vận hành từ một mẫu nhỏ.
- [ ] Hợp đồng CLI/API xác định đầu vào, đầu ra, điều kiện thành công/thất bại và cách báo lỗi cho bên gọi.
- [ ] Có ca kiểm chứng dữ liệu rỗng, thiếu/thừa trường, giá trị sai và mã đơn trùng, với kết quả mong đợi rõ ràng.
- [ ] Kênh dữ liệu không lẫn chẩn đoán; chương trình không trả thành công khi bước bắt buộc thất bại hoặc công việc mới chỉ được nhận.
- [ ] Mọi thao tác ghi, gửi hoặc gọi API có chính sách chạy lại; đã xem xét dừng giữa chừng, kết quả chưa rõ và chạy đồng thời khi có rủi ro.
- [ ] Bản phát hành ghi phiên bản Python, phụ thuộc và cách cài/chạy; người không viết mã có thể làm theo trên môi trường mục tiêu.
- [ ] Bí mật nằm ngoài mã và dữ liệu minh họa; log không chứa token hay toàn bộ dữ liệu nhạy cảm; quyền truy cập phù hợp phạm vi sử dụng.
- [ ] Công việc định kỳ có người chịu trách nhiệm, tín hiệu phát hiện lỗi/quá hạn và hướng dẫn đối chiếu trước khi chạy lại.
- [ ] Công cụ được nhiều người phụ thuộc có chính sách tương thích, nâng cấp và cách khôi phục phù hợp cả mã lẫn dữ liệu.
- [ ] Khi ngừng công cụ, đã lập danh sách lịch chạy, tiến trình, quyền, dữ liệu cần giữ và bên tích hợp cần chuyển đổi.

## Kết luận

Mã thử nghiệm tạo **bằng chứng để quyết định**. Script tự động hóa tạo **kết quả cho một công việc lặp lại**. Ứng dụng có vòng đời vận hành tạo **chức năng mà người khác có thể dựa vào qua thời gian**.

Ranh giới quan trọng không nằm ở kích thước mã hoặc việc có framework web. Nó xuất hiện khi kết quả bắt đầu được tin dùng, dữ liệu thật bị tác động và người viết không còn trực tiếp quan sát mọi lần chạy. Chọn mức đầu tư theo rủi ro và cam kết đó: giữ phần đơn giản đủ đơn giản, nhưng đừng để một thử nghiệm vô tình trở thành hệ thống quan trọng mà không ai chịu trách nhiệm vận hành.

## Tài liệu tham khảo

- [Python: argparse](https://docs.python.org/3/library/argparse.html) — Tra cách định nghĩa hợp đồng tham số CLI, trợ giúp và lỗi sử dụng ở điểm vào chương trình.
- [Python Packaging User Guide: Packaging Python Projects](https://packaging.python.org/en/latest/tutorials/packaging-projects/) — Tra cấu trúc gói, `pyproject.toml`, tạo bản phân phối và bước chuyển từ mã trên máy cá nhân sang sản phẩm phát hành.
- [Python: Logging HOWTO](https://docs.python.org/3/howto/logging.html) — Tra cách ghi nhận sự kiện và mức độ lỗi để vận hành, chẩn đoán công cụ thay vì chỉ quan sát một lần chạy bằng tay.
- [PEP 3333: Python Web Server Gateway Interface](https://peps.python.org/pep-3333/) — Tra phạm vi giao diện WSGI giữa máy chủ và ứng dụng; phân biệt giao diện phục vụ web với trách nhiệm triển khai, hỗ trợ và tác vụ nền.
- [ASGI: Main Specification](https://asgi.readthedocs.io/en/stable/specs/main.html) — Tra mô hình giao tiếp ứng dụng/máy chủ ASGI, tránh suy diễn rằng giao diện bất đồng bộ tự cung cấp độ bền cho công việc nền.
