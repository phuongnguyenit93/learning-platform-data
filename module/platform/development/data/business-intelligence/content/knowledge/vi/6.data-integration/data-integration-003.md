# Kết nối dữ liệu qua cơ sở dữ liệu, tệp và API có xác thực

Trong **Business Intelligence (BI)**, một bảng điều khiển thường không lấy dữ liệu từ một nơi duy nhất. Đơn hàng có thể nằm trong cơ sở dữ liệu giao dịch; hoàn tiền được xuất thành tệp CSV; còn chi phí quảng cáo được cung cấp qua API có xác thực. Muốn tính chỉ số nhất quán trong Excel, Power BI, Tableau hoặc Looker, cần kết nối được cả ba nguồn, hiểu cấu trúc của chúng, kiểm soát quyền truy cập và đối soát dữ liệu trước khi công bố.

Kết nối thành công về mặt kỹ thuật **chưa đồng nghĩa** với dữ liệu phù hợp để ra quyết định. Tải được 200 dòng nhưng bỏ sót một trang API, nối một đơn hàng với hai bản ghi hoàn tiền rồi cộng lặp doanh thu, hoặc coi nguồn lỗi là “0 đồng” đều có thể làm sai KPI.

Sau bài học, bạn có thể:

- Lựa chọn cách kết nối phù hợp cho **cơ sở dữ liệu**, **tệp** và **API** trong một hệ thống báo cáo.
- Nhận biết các cơ chế xác thực, quyền tối thiểu, bảo vệ bí mật và kết nối mã hóa.
- Thiết kế luồng **trích xuất → kiểm tra → chuẩn hóa → ghép nối → công bố** có thể chạy lại và truy vết.
- Xử lý phân trang, giới hạn API, tải tăng dần, thay đổi lược đồ và dữ liệu đến muộn.
- Đối chiếu số lượng, tổng tiền và chỉ số qua một ví dụ tích hợp có đáp án.

## 1. Bắt đầu từ nhu cầu báo cáo, không bắt đầu từ nút “Connect”

Giả sử doanh nghiệp cần báo cáo **doanh thu sau hoàn tiền theo chiến dịch quảng cáo** trong tháng 7/2026. Ba nguồn dữ liệu giả định:

| Nguồn | Dữ liệu cung cấp | Phương thức kết nối | Rủi ro chính |
|---|---|---|---|
| Cơ sở dữ liệu bán hàng | Đơn đã thanh toán, doanh thu gộp, mã chiến dịch gắn với đơn | PostgreSQL qua driver/connector có xác thực | Truy vấn làm nặng hệ thống, lộ thông tin khách hàng, đếm trùng đơn |
| Tệp đối soát hoàn tiền | Mã giao dịch hoàn tiền, mã đơn, thời điểm và số tiền | CSV trong thư mục kiểm soát, SFTP hoặc vùng lưu trữ đối tượng | Tệp cũ/thiếu, sai kiểu số, mã hóa, cột thay đổi, tải trùng |
| API chi phí quảng cáo | Chi phí theo chiến dịch và kỳ báo cáo | HTTPS với token hoặc cơ chế OAuth 2.0 | Token hết hạn, thiếu quyền, phân trang, giới hạn tốc độ, lệch kỳ |

Trước khi kết nối, nhóm BI phải chốt **hợp đồng dữ liệu**: ý nghĩa trường, cấp độ một bản ghi (*grain*), đơn vị, thời gian nghiệp vụ, múi giờ, quy tắc hợp nhất và thời điểm chốt (*as-of*). Chẳng hạn, doanh thu gộp tính theo **đơn hàng đã thanh toán**, hoàn tiền tính theo **giao dịch hoàn tiền**; hai bảng không có cùng grain và không được nối rồi cộng trực tiếp.

Một kiến trúc tối giản:

```mermaid
flowchart LR
    DB["CSDL đơn hàng<br/>kết nối chỉ đọc"] --> R["Tầng dữ liệu nguồn<br/>raw / landing"]
    F["Tệp hoàn tiền<br/>manifest và kiểm tra"] --> R
    API["API chi phí<br/>HTTPS + xác thực"] --> R
    R --> V["Kiểm tra, chuẩn hóa<br/>và loại bản sao"]
    V --> M["Mô hình dữ liệu<br/>và chỉ số thống nhất"]
    M --> BI["Excel / Power BI<br/>Tableau / Looker"]
    V --> Q["Báo cáo chất lượng<br/>và nhật ký cập nhật"]
```

Các bước thực tế có thể nằm trong một công cụ ETL/ELT, một kho dữ liệu và nền tảng BI; sơ đồ mô tả **trách nhiệm xử lý**, không bắt buộc triển khai thành sáu hệ thống riêng biệt.

## 2. Chuẩn bị kết nối: phạm vi, hợp đồng dữ liệu và bảo mật

### 2.1. Bảng kiểm trước khi lấy dữ liệu

| Câu hỏi | Quyết định cần ghi rõ | Ví dụ |
|---|---|---|
| Dùng để trả lời điều gì? | KPI, đối tượng và phép tính | Doanh thu ròng = doanh thu đơn đã thanh toán − tiền hoàn hợp lệ của các đơn đó |
| Một dòng biểu diễn gì? | Grain và khóa tự nhiên | Một dòng/`order_id` ở đơn hàng; một dòng/`refund_id` ở hoàn tiền |
| Chốt thời gian theo trường nào? | Kỳ nghiệp vụ, múi giờ, ranh giới | Đơn thanh toán từ `2026-07-01` đến trước `2026-08-01`, giờ Việt Nam |
| Lấy bản ghi phiên bản nào? | Thời điểm tải và chốt dữ liệu | Ảnh chụp tại `2026-08-02 00:00:00 +07:00` |
| Định danh xuyên nguồn là gì? | Khóa ghép và bảng ánh xạ nếu cần | Hoàn tiền dùng `order_id`; chi phí dùng `campaign_id` |
| Đơn vị, kiểu dữ liệu? | Tiền tệ, cách làm tròn, kiểu timestamp | VND, số nguyên đồng; thời gian lưu UTC, trình bày theo Việt Nam |
| Mức nhạy cảm? | Dữ liệu cá nhân, quyền xem và thời gian lưu | Chỉ lấy mã đơn, mã chiến dịch, số tiền, thời gian; bỏ trường không cần |
| Dữ liệu thiếu xử lý thế nào? | Chờ đồng bộ, không áp dụng, lỗi nguồn, số không thật | Không mặc nhiên đổi thiếu tệp hoặc API thất bại thành doanh thu/chi phí `0` |

**Nguyên tắc tối thiểu quyền (least privilege):** sử dụng danh tính chuyên cho báo cáo có quyền **đọc đúng bảng/cột hoặc endpoint cần thiết**. Không dùng tài khoản quản trị để refresh dashboard; không cấp quyền ghi/xóa khi chỉ đọc. Giới hạn kết nối theo mạng, người dùng, vùng dữ liệu và thời gian lưu trữ theo quy định tổ chức.

**Bí mật đăng nhập:** mật khẩu, API key, refresh token, private key và chuỗi kết nối chứa mật khẩu phải được đặt trong kho bí mật hoặc nơi quản lý credential của nền tảng. Không ghi vào Markdown, tệp cấu hình đưa lên Git, công thức Power Query được chia sẻ, URL có thể bị log, hay ảnh chụp màn hình. Ghi nhật ký chỉ nên lưu **mã yêu cầu, trạng thái, số dòng, thời gian, mã lỗi**, không lưu token hay dữ liệu cá nhân không cần thiết.

**Truyền dữ liệu an toàn:** dùng TLS và xác minh chứng chỉ máy chủ; với tệp truyền từ xa, ưu tiên SFTP hoặc kênh tải an toàn được quản lý. Không tắt xác minh chứng chỉ để “sửa nhanh” lỗi kết nối. Nếu dùng tệp trên máy cá nhân, cần tính tới lịch refresh và cơ chế gateway khi xuất bản lên dịch vụ BI.

## 3. Kết nối với cơ sở dữ liệu có xác thực

### 3.1. Các thành phần của kết nối

Để kết nối PostgreSQL, SQL Server, MySQL hoặc một kho dữ liệu, thường cần:

1. **Địa chỉ máy chủ và cổng** (hoặc endpoint dịch vụ), tên cơ sở dữ liệu và driver/connector tương thích.
2. **Phương thức xác thực** do đơn vị quản trị chọn: tài khoản dịch vụ và mật khẩu, danh tính đám mây/SSO, chứng chỉ hoặc token ngắn hạn tùy nền tảng.
3. **Kết nối TLS**, quy tắc mạng/VPN/allowlist, kiểm tra chứng chỉ.
4. **Quyền đọc** trên bảng/view đã phê duyệt; nếu có thể, dùng replica hoặc kho báo cáo thay vì truy vấn trực tiếp hệ thống giao dịch.
5. **Giới hạn tải**: lọc theo thời gian, chỉ lấy cột cần dùng, có phân đoạn dữ liệu và lịch refresh phù hợp.

Trong **Power BI Desktop**, có thể chọn **Get data → PostgreSQL database**, nhập máy chủ và tên cơ sở dữ liệu, sau đó cấu hình cách xác thực được tổ chức cho phép. Trong **Excel Power Query**, **Tableau** hoặc **Looker**, chọn connector/driver tương ứng và thiết lập credential ở phần quản lý kết nối. Tên nút có thể khác nhau theo phiên bản; các điều kiện về quyền, mạng và TLS vẫn giữ nguyên.

**Import/extract** phù hợp khi báo cáo không cần cập nhật theo từng giây và muốn giảm tải nguồn; **DirectQuery/live connection** có thể phản ánh dữ liệu gần thời điểm truy vấn nhưng phụ thuộc độ trễ, quyền và năng lực của nguồn. Không chọn live chỉ vì muốn “dữ liệu mới nhất”: trước hết phải kiểm tra mức độ mới cần thiết cho quyết định kinh doanh.

### 3.2. Truy vấn có phạm vi và tham số

Ví dụ dữ liệu `sales.orders`: một hàng cho mỗi đơn, có `order_id`, `paid_at` (timestamp có múi giờ), `campaign_id`, `gross_amount_vnd` và trạng thái thanh toán. Trong PostgreSQL, truy vấn sau lấy các đơn đã thanh toán có **thời điểm thanh toán trong tháng 7/2026 theo giờ Việt Nam**:

```sql
SELECT
    order_id,
    paid_at,
    campaign_id,
    gross_amount_vnd
FROM sales.orders
WHERE payment_status = 'PAID'
  AND paid_at >= TIMESTAMPTZ '2026-07-01 00:00:00+07:00'
  AND paid_at <  TIMESTAMPTZ '2026-08-01 00:00:00+07:00';
```

Dùng **khoảng nửa mở** (`>=` đầu kỳ, `<` đầu kỳ sau) để không bỏ sót các timestamp có phần giây nhỏ. Trong hệ thống thực, thay ngày cố định bằng **tham số bind của driver** (ví dụ `:period_start` và `:period_end` nếu driver hỗ trợ), không nối dữ liệu đầu vào của người dùng thành chuỗi SQL. Cần chốt chính sách loại đơn hủy/hoàn tiền; trong ví dụ này hoàn tiền là luồng riêng, không xóa đơn đã thanh toán khỏi nguồn gộp.

Với trường hợp đơn có nhiều dòng sản phẩm, cần xác minh `sales.orders` thực sự ở grain **một đơn**. Nếu truy vấn từ `order_items`, hãy tổng hợp lên `order_id` trước khi nối nguồn khác, hoặc dùng bảng fact đúng cấp độ.

### 3.3. Làm mới toàn phần, tăng dần và thay đổi muộn

- **Toàn phần:** đọc lại toàn bộ kỳ hoặc tập dữ liệu, dễ đối soát nhưng tốn thời gian và tải nguồn.
- **Tăng dần:** đọc bản ghi có `updated_at` trong khoảng thay đổi kể từ lần chạy trước; tải nhanh hơn nhưng phải xử lý bản ghi **được cập nhật**, xóa hoặc đảo trạng thái.
- **CDC (Change Data Capture):** theo dõi thay đổi từ nguồn nếu nền tảng hỗ trợ; cần cơ chế xử lý sự kiện đến muộn và tính đúng thứ tự/phiên bản.

Ví dụ mẫu cho tải tăng dần:

```sql
SELECT order_id, paid_at, campaign_id, gross_amount_vnd,
       payment_status, updated_at
FROM sales.orders
WHERE updated_at >= :window_start_utc
  AND updated_at <  :window_end_utc;
```

Hai tham số là timestamp UTC do chương trình kết nối cung cấp. Chỉ nâng **watermark** (mốc đồng bộ thành công) khi đã kiểm tra và ghi dữ liệu đích thành công. Lưu `last_successful_window_end`, `run_id`, số dòng và mã lỗi. Khi đọc có vùng chồng lấn để bắt cập nhật đến muộn, phải **upsert theo khóa và phiên bản**, nếu không báo cáo sẽ tăng số đơn giả. Nếu có thay đổi kiểu xóa hoặc đơn hoàn tiền, phải cập nhật ảnh chụp ở kho báo cáo, không chỉ chèn thêm bản ghi mới.

## 4. Kết nối dữ liệu từ tệp: CSV, Excel và vùng lưu trữ

### 4.1. Cách nhận tệp có kiểm soát

Nguồn tệp thường đến từ **thư mục nội bộ được phân quyền**, **SFTP**, **SharePoint/OneDrive** hoặc **object storage** có danh tính truy cập riêng. Dù dùng Power Query để đọc file Excel/CSV hay pipeline đổ vào kho dữ liệu, cần một quy ước giao nhận:

| Thành phần | Ví dụ quy ước |
|---|---|
| Tên và phiên bản tệp | `refunds_2026-07_v1.csv`, không ghi đè âm thầm sau khi chốt |
| Định dạng | UTF-8, dấu phẩy làm delimiter, dòng đầu là header, dấu chấm làm dấu thập phân nếu có |
| Schema | `refund_id`, `order_id`, `refunded_at`, `refund_amount_vnd` |
| Thời điểm và phạm vi | Tệp hoàn tiền đã xác nhận đến thời điểm chốt báo cáo |
| Kiểm tra bàn giao | Số bản ghi, tổng tiền, checksum/hash và thông tin lô tải trong manifest |
| An toàn | Quyền chỉ đọc ở bước nhập; giới hạn thư mục, tài khoản và vòng đời tệp |

Không nên chọn “tệp mới nhất” chỉ bằng thời gian sửa tệp nếu quy trình nguồn có thể tạo bản tạm hoặc tải lại. Khi nhận một tệp, kiểm tra rằng tệp **đã hoàn tất bàn giao**, khớp manifest và chưa được nhập hai lần dưới tên khác. Với tệp Excel, cần khóa rõ tên sheet/table, vị trí header và kiểu dữ liệu; không dựa vào vị trí một ô có thể bị người nhập thêm dòng tiêu đề.

### 4.2. Ví dụ CSV hoàn tiền

```csv
refund_id,order_id,refunded_at,refund_amount_vnd
R001,D102,2026-07-15T10:00:00+07:00,200000
R002,D104,2026-07-30T11:30:00+07:00,500000
```

Trong ví dụ, mỗi dòng là **một giao dịch hoàn tiền**; một đơn có thể có nhiều lần hoàn. `refund_amount_vnd` là số tiền dương cần **trừ** khỏi doanh thu gộp khi tính doanh thu sau hoàn tiền. Nếu nguồn lưu hoàn tiền bằng số âm, phải chuẩn hóa quy ước dấu trước khi tính, không trừ một số âm lần nữa.

Các kiểm tra cần thực hiện khi nạp tệp:

1. Đọc đúng encoding, delimiter và header; loại BOM nếu có nhưng không làm mất ký tự tiếng Việt.
2. Ép kiểu `refund_amount_vnd` sang số nguyên hoặc `DECIMAL`, timestamp sang kiểu ngày giờ có múi giờ; đưa dòng chuyển kiểu thất bại vào **vùng lỗi**.
3. Kiểm tra `refund_id` không trùng, `order_id` không rỗng và `refund_amount_vnd > 0` theo quy tắc ví dụ.
4. Giữ nguyên bản gốc và thông tin `source_file`, `file_checksum`, `loaded_at`, `run_id` để truy vết.
5. Kiểm tra **2 giao dịch, tổng 700.000 VND** trước khi nhập dữ liệu sang mô hình báo cáo.

Nếu một tệp chưa đến hoặc chưa được xác nhận đủ số dòng, trạng thái là **thiếu dữ liệu**, không phải “không có hoàn tiền”. Chỉ có thể coi một đơn là hoàn tiền 0 sau khi biết luồng giao dịch hoàn tiền đã được tải **đầy đủ đến thời điểm chốt** và đơn không xuất hiện trong tập đã đối soát.

### 4.3. Dùng Power Query đúng mục đích

Trong **Excel** hoặc **Power BI**, có thể dùng **Get data → Text/CSV** để xem trước dữ liệu, chỉnh encoding, định dạng cột, loại dòng lỗi rồi tải vào bảng hoặc mô hình. Nên lưu thao tác chuyển đổi thành bước có tên rõ ràng và **kiểm tra `Changed Type`** thay vì tin hoàn toàn vào bước tự phát hiện kiểu. Nếu số tiền hiển thị `200.000` hay `200,000`, cần biết đó là hàng nghìn hay phần thập phân theo locale trước khi ép kiểu.

Khi thư mục chứa nhiều tệp kỳ, chỉ kết hợp những tệp **cùng hợp đồng schema và không trùng lô**; thêm cột tên tệp để truy vết. Tránh tự động đọc cả file tạm, file backup và file thử nghiệm trong thư mục.

## 5. Kết nối API có xác thực

### 5.1. API khác tải tệp ở điểm nào?

API thường trả JSON/XML qua HTTPS theo từng yêu cầu. Mỗi lần gọi có thể bị giới hạn số bản ghi, thời gian, quyền hoặc tốc độ. Khi đưa dữ liệu API vào BI, cần đọc **tài liệu API của hệ thống cung cấp** để xác nhận endpoint, phạm vi ngày, múi giờ, pagination, đơn vị tiền tệ, trường có thể vắng và ý nghĩa khi trả tập rỗng. Không suy luận rằng phản hồi HTTP 200 luôn chứa đủ dữ liệu cần báo cáo.

Các phương thức xác thực hay gặp:

| Cơ chế | Cách dùng | Lưu ý bảo mật/vận hành |
|---|---|---|
| **API key** | Gửi khóa trong header theo quy định dịch vụ | Khóa thường gắn với ứng dụng/dự án; giới hạn quyền, luân phiên khóa, tránh đặt trong URL/log. |
| **Bearer access token** | Gửi `Authorization: Bearer <access_token>` | Token có thời hạn và phạm vi quyền; quản lý vòng đời và làm mới. |
| **OAuth 2.0 client credentials** | Ứng dụng máy–máy nhận access token từ authorization server | Phù hợp một số hệ thống không cần người dùng tương tác; chỉ dùng nếu nhà cung cấp hỗ trợ và cấp scope. |
| **OAuth 2.0 authorization code** | Người dùng đăng nhập, cấp quyền cho ứng dụng; token có thể được làm mới | Phù hợp API cần sự đồng ý theo tài khoản người dùng; bảo vệ refresh token. |
| **Basic authentication / mTLS** | Gửi credential theo chuẩn hỗ trợ hoặc chứng chỉ phía máy khách | Chỉ dùng qua TLS và đúng chính sách nhà cung cấp; không đưa bí mật vào URL. |

**OAuth 2.0 là khuôn khổ cấp quyền**, không phải một cách đảm bảo dữ liệu đã sạch hay đủ. Cơ chế nào được chọn phụ thuộc vào loại ứng dụng, dịch vụ và quyền cần thiết; không tự triển khai lại quy trình cấp token nếu connector chính thức đã quản lý an toàn giúp bạn.

### 5.2. Luồng gọi minh họa với bearer token

Giả sử API giả định cung cấp chi phí quảng cáo theo chiến dịch. Hệ thống kết nối lấy access token qua quy trình của nhà cung cấp, giữ token trong bộ nhớ/kho credential được quản lý, rồi gọi endpoint bằng HTTPS:

```http
GET /v1/campaign-spend?from=2026-07-01&to=2026-08-01&page_size=100 HTTP/1.1
Host: api.example.invalid
Authorization: Bearer <access_token_chi_la_vi_du>
Accept: application/json
```

Địa chỉ `api.example.invalid` và token trên là **ký hiệu minh họa**, không phải API sử dụng được. Trong ví dụ này `from` **bao gồm**, `to` **không bao gồm** ngày đích; hệ thống thật có thể có quy tắc khác, phải xác nhận trong tài liệu nguồn.

Một phản hồi minh họa đã lấy đủ trang:

```json
{
  "period_start": "2026-07-01",
  "period_end": "2026-08-01",
  "timezone": "Asia/Ho_Chi_Minh",
  "currency": "VND",
  "data": [
    {"campaign_id": "SUMMER", "spend_vnd": 500000},
    {"campaign_id": "ALWAYS_ON", "spend_vnd": 600000}
  ],
  "next_cursor": null
}
```

`next_cursor: null` ở đây có nghĩa đã hết trang **theo hợp đồng API giả định**. Nếu `next_cursor` có giá trị, tiếp tục gọi trang kế tiếp với cursor mà máy chủ trả về; đừng tự chế cursor bằng cách cộng 1 trừ khi API định nghĩa như vậy. Kiểm tra tiền tệ là **VND**, kỳ là tháng 7 theo cùng múi giờ, khóa `campaign_id` và **tổng chi phí = 1.100.000 VND**.

### 5.3. Xử lý lỗi, phân trang và giới hạn tốc độ

Quy trình gọi API tối thiểu:

1. Nạp credential từ nguồn an toàn; lấy token hợp lệ cho đúng `scope`.
2. Gọi API với tham số kỳ đã chốt; ghi mã yêu cầu, kỳ, `run_id` và thời gian gọi, **không ghi token**.
3. Kiểm tra mã HTTP và cấu trúc phản hồi; đọc đủ các trang theo cursor/next link.
4. Kiểm tra bản ghi trùng khi các trang chồng nhau; nếu API trả phiên bản/thời điểm sửa, giữ quy tắc chọn bản ghi mới nhất.
5. Kiểm tra schema, đơn vị, số bản ghi, tổng chi phí và dấu hiệu thiếu trang.
6. Chỉ đánh dấu lô API **complete** khi tất cả trang được lấy và kiểm tra thành công; khi đó mới cho phép dashboard dùng số liệu.

| Tình huống | Xử lý khuyến nghị |
|---|---|
| `200 OK` nhưng `next_cursor` còn giá trị | Lấy tiếp trang; chưa được coi dữ liệu hoàn chỉnh. |
| `401 Unauthorized` | Kiểm tra token hết hạn; làm mới qua luồng hợp lệ và thử lại có kiểm soát, tránh vòng lặp vô hạn. |
| `403 Forbidden` | Kiểm tra scope/quyền tài khoản, yêu cầu cấp quyền phù hợp; không tự tăng quyền. |
| `429 Too Many Requests` | Tôn trọng `Retry-After` nếu có; dùng backoff, giảm tần suất hoặc kích thước lô. |
| `500`/`502`/`503`/timeout | Thử lại có giới hạn với backoff; thiết kế ghi đích chống nhân đôi. |
| `400 Bad Request` | Sửa tham số/cấu trúc yêu cầu; không thử lại y nguyên liên tục. |
| `200 OK` nhưng thiếu `currency`, sai kỳ, thiếu trang | Đánh dấu lỗi hợp đồng dữ liệu; không biến tập thiếu thành tổng 0. |

Nếu API hỗ trợ **ETag/If-None-Match**, **idempotency key**, mốc đồng bộ `updated_since` hoặc webhook, có thể sử dụng theo hợp đồng của dịch vụ. Không mặc định mọi API đều có các tính năng này. Với API trả dữ liệu có thể điều chỉnh sau kỳ, lập kế hoạch **tải lại cửa sổ gần đây và ghi đè theo khóa**, giữ vết phiên bản để báo cáo kỳ cũ có thể tái hiện.

Trong Power BI, Tableau hoặc Excel, sử dụng connector có sẵn và cơ chế quản lý OAuth/credential nếu nền tảng hỗ trợ. Với API cần quy trình token, phân trang hay làm mới phức tạp, thường hợp lý hơn khi **nạp API vào bảng staging/kho dữ liệu được quản lý**, sau đó để công cụ BI đọc dữ liệu đã chuẩn hóa. Cách này giúp thực thi lịch refresh, phân quyền và đối soát tập trung.

## 6. Ví dụ tích hợp ba nguồn thành một KPI

Tất cả dữ liệu ở phần này là **giả định**. Doanh nghiệp cần báo cáo theo chiến dịch cho **các đơn đã thanh toán trong tháng 7/2026 theo giờ Việt Nam**, trừ các khoản hoàn tiền liên quan đến những đơn đó đã ghi nhận **trước `2026-08-02 00:00:00 +07:00`**. Chi phí quảng cáo là tổng của tháng 7/2026 cùng múi giờ. Mỗi đơn được gắn một `campaign_id` tại lúc thanh toán; ví dụ giả định đây là quy tắc phân bổ đã được duyệt, không khẳng định quảng cáo là nguyên nhân duy nhất tạo ra đơn hàng.

### 6.1. Dữ liệu đơn hàng từ cơ sở dữ liệu

| `order_id` | `paid_at` (giờ Việt Nam) | `campaign_id` | `gross_amount_vnd` |
|---|---|---|---:|
| D101 | 05/07/2026 09:00 | SUMMER | 1.200.000 |
| D102 | 06/07/2026 15:00 | SUMMER | 800.000 |
| D103 | 20/07/2026 12:30 | ALWAYS_ON | 500.000 |
| D104 | 25/07/2026 18:00 | ALWAYS_ON | 1.500.000 |
| **Tổng** | | **4 đơn** | **4.000.000** |

Điều kiện trước khi tính: `order_id` duy nhất, trạng thái thanh toán hợp lệ, số tiền là VND không âm theo hợp đồng, thời điểm thanh toán thuộc kỳ. Nếu một đơn có nhiều dòng trong nguồn, phải chuẩn hóa về **một dòng/đơn** trước khi ghép với hoàn tiền.

### 6.2. Dữ liệu hoàn tiền từ tệp

Hai dòng CSV ở mục 4 thuộc các đơn đã thanh toán ở trên:

| `refund_id` | `order_id` | Hoàn tiền (VND) |
|---|---|---:|
| R001 | D102 | 200.000 |
| R002 | D104 | 500.000 |
| **Tổng** | **2 giao dịch** | **700.000** |

Để không nhân số tiền đơn hàng nếu có nhiều giao dịch hoàn tiền cho cùng đơn, phải tính **tổng hoàn tiền theo `order_id` trước khi JOIN**. Ví dụ nếu D102 có hai giao dịch hoàn tiền 100.000 và 100.000, kết quả vẫn chỉ có **một dòng D102** ở tầng doanh thu theo đơn.

### 6.3. Dữ liệu chi phí từ API

| `campaign_id` | Kỳ quảng cáo | Chi phí (VND) |
|---|---|---:|
| SUMMER | 01/07–31/07/2026 | 500.000 |
| ALWAYS_ON | 01/07–31/07/2026 | 600.000 |
| **Tổng** | **Tháng 7/2026** | **1.100.000** |

Chỉ sử dụng kết quả khi luồng API đã tải **đủ trang** và thông báo lô dữ liệu hoàn chỉnh. Nếu API báo lỗi, không lấy chi phí = 0 để tính một tỷ lệ hiệu quả giả.

### 6.4. Ghép đúng grain và tính chỉ số

Giả sử các bảng staging đã chuẩn hóa:

- `stg_orders`: một dòng/đơn đã thanh toán, có `order_id`, `paid_at` kiểu timestamp có múi giờ, `campaign_id`, `gross_amount_vnd`.
- `stg_refunds`: một dòng/giao dịch hoàn tiền, có `refund_id`, `order_id`, `refunded_at` kiểu timestamp có múi giờ, `refund_amount_vnd`.
- `stg_campaign_spend`: một dòng/chiến dịch/kỳ, có `campaign_id`, `period_start`, `period_end` dạng `DATE`, `spend_vnd`.

Sau khi xác nhận **đủ dữ liệu** từ tệp hoàn tiền và API cho kỳ báo cáo, một truy vấn PostgreSQL minh họa:

```sql
WITH refunds_per_order AS (
    SELECT
        order_id,
        SUM(refund_amount_vnd) AS refund_vnd
    FROM stg_refunds
    WHERE refunded_at < TIMESTAMPTZ '2026-08-02 00:00:00+07:00'
    GROUP BY order_id
),
orders_per_campaign AS (
    SELECT
        o.campaign_id,
        COUNT(*) AS paid_orders,
        SUM(o.gross_amount_vnd) AS gross_vnd,
        SUM(COALESCE(r.refund_vnd, 0)) AS refund_vnd
    FROM stg_orders AS o
    LEFT JOIN refunds_per_order AS r
        ON o.order_id = r.order_id
    WHERE o.paid_at >= TIMESTAMPTZ '2026-07-01 00:00:00+07:00'
      AND o.paid_at <  TIMESTAMPTZ '2026-08-01 00:00:00+07:00'
    GROUP BY o.campaign_id
),
spend_per_campaign AS (
    SELECT
        campaign_id,
        SUM(spend_vnd) AS spend_vnd
    FROM stg_campaign_spend
    WHERE period_start = DATE '2026-07-01'
      AND period_end   = DATE '2026-08-01'
    GROUP BY campaign_id
)
SELECT
    o.campaign_id,
    o.paid_orders,
    o.gross_vnd,
    o.refund_vnd,
    o.gross_vnd - o.refund_vnd AS net_revenue_vnd,
    s.spend_vnd,
    ROUND(
        (o.gross_vnd - o.refund_vnd)::numeric
        / NULLIF(s.spend_vnd, 0),
        2
    ) AS net_revenue_per_ad_spend
FROM orders_per_campaign AS o
LEFT JOIN spend_per_campaign AS s
    ON o.campaign_id = s.campaign_id
ORDER BY o.campaign_id;
```

Trong `orders_per_campaign`, **`COALESCE(r.refund_vnd, 0)` chỉ hợp lệ** vì ví dụ đã giả định tệp hoàn tiền hoàn chỉnh; sau đối soát, đơn không có giao dịch hoàn tiền thực sự có số tiền hoàn bằng 0. Với API, khi không thấy dòng chi phí của chiến dịch, truy vấn **để `spend_vnd = NULL`** và tỷ số cũng thành `NULL`, cần điều tra trước khi quyết định đây có phải chi phí 0 thật không. `NULLIF` tránh chia cho 0 nếu nguồn xác nhận chi phí thực sự bằng 0.

Kết quả kỳ vọng:

| Chiến dịch | Đơn | Doanh thu gộp | Hoàn tiền | Doanh thu sau hoàn | Chi phí | Doanh thu sau hoàn / chi phí |
|---|---:|---:|---:|---:|---:|---:|
| SUMMER | 2 | 2.000.000 | 200.000 | 1.800.000 | 500.000 | 3,60 |
| ALWAYS_ON | 2 | 2.000.000 | 500.000 | 1.500.000 | 600.000 | 2,50 |
| **Tổng** | **4** | **4.000.000** | **700.000** | **3.300.000** | **1.100.000** | **3,00** |

Đơn vị các cột tiền là **VND**; tỷ số cuối là **lần**, không phải phần trăm. **Tỷ số tổng** phải tính lại bằng `3.300.000 / 1.100.000 = 3,00`, không lấy trung bình cộng `(3,60 + 2,50)/2`. Trong ví dụ, tỷ số dùng **doanh thu sau hoàn tiền theo quy tắc gán chiến dịch đã duyệt**; nếu muốn gọi là ROAS theo chuẩn của nền tảng quảng cáo, cần xác minh lại attribution window, mô hình phân bổ và đơn vị ghi nhận để tránh so sánh hai định nghĩa khác nhau.

### 6.5. Những lỗi dễ làm sai ví dụ

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Nối `orders` trực tiếp với nhiều `refunds` rồi `SUM(gross_amount_vnd)` | Doanh thu gộp tăng giả khi một đơn có nhiều refund | Tổng hợp refund theo `order_id` trước khi nối |
| Lấy đơn theo UTC nhưng API chi phí tính theo ngày Việt Nam | Lệch ranh giới kỳ | Chốt múi giờ và giới hạn thời gian cho từng nguồn |
| Coi API lỗi thành tập chi phí 0 | Tỷ số hiệu quả tăng sai hoặc chia 0 | Chỉ xuất bản lô đã tải đủ trang và xác nhận hoàn tất |
| Tải cùng tệp CSV hai lần | Hoàn tiền bị nhân đôi | Đối soát checksum, batch id và khóa `refund_id` |
| Ghép tên chiến dịch thay cho mã ổn định | Thiếu hoặc sai phép nối sau khi đổi tên | Dùng `campaign_id` hoặc bảng ánh xạ có hiệu lực thời gian |
| Giữ tiền tệ khác nhau và cộng trực tiếp | Tổng doanh thu/chi phí không có nghĩa | Kiểm tra `currency` và quy tắc chuyển đổi tỷ giá được phê duyệt |
| Dùng dữ liệu cập nhật ở các thời điểm khác nhau | Một nguồn thay đổi trong khi nguồn khác vẫn cũ | Lưu phiên bản snapshot, `as_of` và trạng thái từng nguồn |

## 7. Thiết kế cập nhật định kỳ và khả năng chạy lại

Kết nối chạy được một lần chưa đủ cho hệ thống báo cáo phục vụ quyết định thường xuyên. Một pipeline cần **tải lặp không nhân đôi**, phân biệt lô lỗi với lô thành công và cho phép dựng lại kết quả lịch sử.

### 7.1. Một chu kỳ cập nhật đề xuất

1. **Khởi tạo phiên chạy:** tạo `run_id`, ngày báo cáo, phạm vi lấy dữ liệu, thời điểm chốt và phiên bản hợp đồng dữ liệu.
2. **Lấy dữ liệu nguồn:** kết nối CSDL bằng credential chỉ đọc; nhận tệp có manifest; gọi API bằng credential hợp lệ và lấy đủ trang.
3. **Ghi vùng raw/landing:** lưu phiên bản nguồn, checksum hoặc mã request, thời gian lấy, đơn vị và dấu hiệu hoàn chỉnh.
4. **Xác minh và chuẩn hóa:** kiểm tra schema, kiểu số/ngày, khóa, số dòng, tổng tiền, múi giờ, bản ghi trùng hoặc lỗi; cách ly lỗi cần xử lý.
5. **Ghi vào staging một cách an toàn:** dùng khóa ổn định và upsert/thay thế theo lô; không chèn thêm lần thứ hai khi chạy lại cùng dữ liệu.
6. **Tính và đối soát KPI:** kiểm tra doanh thu gộp, hoàn tiền, chi phí, doanh thu ròng và nhóm không khớp khóa.
7. **Công bố có điều kiện:** chỉ đánh dấu bản dữ liệu mới là sẵn sàng khi các nguồn bắt buộc đã đầy đủ và kiểm tra đạt; nếu thất bại, giữ phiên bản công bố cuối cùng cùng nhãn thời điểm cập nhật.
8. **Ghi nhật ký và cảnh báo:** thời gian tải, số dòng, tổng tiền, tỷ lệ lỗi, số lần thử lại, mốc đồng bộ và người phụ trách.

Để chạy lại an toàn, ví dụ có thể dùng `refund_id` làm khóa bất biến của giao dịch hoàn, `(order_id, updated_at)` để chọn phiên bản đơn hàng cuối cùng theo chính sách, và `(campaign_id, period_start, period_end)` làm khóa chi phí tháng. **Khóa kỹ thuật phải khớp hợp đồng của nguồn**: nếu API có nhiều tài khoản quảng cáo hoặc nhiều loại chi phí, phải bổ sung `account_id` hoặc dimension liên quan vào khóa.

### 7.2. Quản lý dữ liệu đến muộn và chỉnh sửa hồi tố

Một hoàn tiền của đơn tháng 7 có thể được ghi nhận trong tháng 8. Cần chọn rõ một trong hai câu hỏi khác nhau: (a) **kết quả theo trạng thái đã biết tại thời điểm chốt**; (b) **kết quả mới nhất được điều chỉnh hồi tố**. Ví dụ trong bài dùng (a) với `as_of` 02/08/2026. Nếu cần (b), hãy lưu phiên bản công bố lại và lý do thay đổi; không âm thầm ghi đè số cũ mà người dùng đã trích dẫn.

Watermark chỉ xác định **mốc đọc thay đổi thành công**, không phải bằng chứng rằng dữ liệu nguồn đã đầy đủ. Với API trả dữ liệu tháng nhưng có thể điều chỉnh sau này, cần tái truy vấn các kỳ còn mở theo lịch hoặc theo thông báo điều chỉnh của nhà cung cấp. Với tệp, không coi tên file thay đổi là một giao dịch mới nếu nội dung và định danh lô giống nhau.

## 8. Kiểm soát chất lượng, an toàn và vận hành

### 8.1. Những phép kiểm tra tối thiểu

| Kiểm tra | Tiêu chí đạt trong ví dụ |
|---|---|
| **Kết nối** | CSDL đọc được bằng tài khoản chỉ đọc; tệp nhận đủ; API xác thực hợp lệ, các trang hoàn tất |
| **Phạm vi** | Đơn thanh toán tháng 7 theo giờ Việt Nam; hoàn tiền trước as-of; chi phí đúng tháng 7 và VND |
| **Độ duy nhất** | 4 `order_id` khác nhau, 2 `refund_id` khác nhau; không nhân bản khi chạy lại |
| **Giá trị hợp lệ** | Doanh thu gộp, hoàn tiền, chi phí đúng kiểu số và đơn vị |
| **Đối soát nguồn** | CSDL: 4 đơn/4.000.000 VND; CSV: 2 giao dịch/700.000 VND; API: 2 chiến dịch/1.100.000 VND |
| **Ghép nối** | Refund có đơn tương ứng; mã chiến dịch của doanh thu và chi phí được ánh xạ đúng |
| **KPI cuối** | Doanh thu sau hoàn: 3.300.000 VND; tỷ số doanh thu/chi phí: 3,00 lần |
| **Tính tái lập** | Cùng nguồn, cùng phiên bản, cùng thời điểm chốt → cùng kết quả |

Khi một phép kiểm tra thất bại, ghi **nguyên nhân và nguồn chịu trách nhiệm**. Ví dụ API thiếu trang là lỗi tích hợp; refund tham chiếu đơn không tồn tại trong phạm vi có thể là hoàn tiền của đơn kỳ khác hoặc sai khóa — không nhất thiết phải xóa bản ghi ngay. Báo cáo cần có số lượng bản ghi bị cách ly, không chỉ thông báo “refresh thành công”.

### 8.2. Khắc phục lỗi thường gặp theo nguồn

| Triệu chứng | Kiểm tra ưu tiên | Hành động thích hợp |
|---|---|---|
| Không kết nối được CSDL | DNS/host, cổng, TLS, quyền mạng, credential | Xác minh cấu hình và liên hệ người quản trị kết nối |
| Truy vấn rất chậm | Index/cột lọc, lượng dữ liệu, giờ tải, join | Giảm cột và phạm vi đọc, lập lịch, dùng replica/kho báo cáo |
| CSV nhập sai dấu hoặc số | Encoding, delimiter, locale, kiểu cột | Xác nhận hợp đồng tệp, nhập lại có kiểm soát |
| CSV bị nhân bản khi chạy lại | Manifest, checksum, khóa giao dịch | Khử trùng theo khóa và đánh dấu lô đã xử lý |
| API báo 401/403 | Token hết hạn hay thiếu scope | Làm mới token hợp lệ hoặc xử lý cấp quyền |
| API trả thiếu dữ liệu | Cursor, rate limit, lỗi trang, lọc ngày | Lấy đủ trang, kiểm tra kỳ và đối soát hoàn chỉnh |
| Số KPI khác giữa công cụ | Grain, múi giờ, loại join, bộ lọc và phiên bản nguồn | So sánh số lượng và tổng theo từng bước, trước khi so biểu đồ |
| Dashboard vẫn hiển thị kết quả cũ | Lịch refresh, gateway, quyền credential, tình trạng pipeline | Kiểm tra log, thời điểm dữ liệu cuối cùng được công bố |

Khi triển khai lên **Power BI Service** hoặc các nền tảng BI tương đương, xác nhận chính sách credential và lịch làm mới sau khi xuất bản. Một truy vấn hoạt động trên máy cá nhân chưa chắc chạy được trên dịch vụ: có thể cần gateway được cấp quyền, kết nối cloud được hỗ trợ hoặc một pipeline nạp dữ liệu trước. Đặt cảnh báo khi refresh thất bại, số liệu thiếu quá ngưỡng hoặc thời gian dữ liệu không đáp ứng mức dịch vụ đã thỏa thuận.

## 9. Mẫu đặc tả kết nối để bàn giao

Với mỗi nguồn dữ liệu, lưu một bản ghi thiết kế ngắn có thể kiểm tra:

| Trường đặc tả | Nội dung cần điền |
|---|---|
| Tên nguồn và chủ sở hữu | Tên hệ thống, nhóm quản lý nghiệp vụ/kỹ thuật |
| Loại kết nối | CSDL/driver; tệp và kênh nhận; API/endpoint và phiên bản |
| Danh tính truy cập | Tài khoản dịch vụ, loại credential và vị trí quản lý bí mật (**không ghi bí mật**) |
| Quyền truy cập | Bảng/cột hoặc endpoint/scope được phép đọc |
| Phạm vi, grain, khóa | Kỳ, múi giờ, khóa chính, khóa liên kết, nguồn đối soát |
| Schema và đơn vị | Kiểu cột, `NULL`, tiền tệ, mã hóa, hợp đồng thay đổi schema |
| Chính sách tải | Toàn phần/tăng dần, pagination, watermark, retry, giờ làm mới |
| Cam kết dữ liệu | Điều kiện đủ trang/đủ tệp, manifest, số dòng, tổng tiền, cảnh báo |
| Lưu vết và phục hồi | `run_id`, checksum, thời điểm chốt, lịch sử phiên bản, quy trình chạy lại |
| Sử dụng ở BI | Dataset/semantic model, mức độ mới, người xem, tên KPI và cách hiển thị lỗi |

Một bản đặc tả tốt giúp người lập báo cáo biết phải lấy **đúng nguồn, đúng quyền, đúng kỳ và đúng ý nghĩa**, dù kết quả được hiển thị bằng Excel, Power BI, Tableau hay Looker.

## 10. Thực hành và tự đối chiếu

**Đề bài.** Dựa vào ba nguồn giả định ở mục 6, hãy trả lời trước khi xem phần đối chiếu:

1. Một API trả `200 OK`, có 100 dòng chi phí nhưng vẫn còn `next_cursor`. Có thể công bố số chi phí vừa nhận không? Vì sao?
2. Nếu D102 có **hai** giao dịch hoàn tiền 100.000 VND thay cho một giao dịch 200.000 VND, cần nối bảng như thế nào để doanh thu gộp SUMMER vẫn là 2.000.000 VND?
3. Nếu chạy lại cùng một tệp hoàn tiền hai lần và mỗi lần đều `INSERT` thêm bản ghi, tổng hoàn tiền và doanh thu ròng sẽ sai ra sao?
4. Tính doanh thu sau hoàn của hai chiến dịch và tỷ số tổng doanh thu sau hoàn/chi phí quảng cáo.
5. Trong kỳ sau, API chi phí không trả hàng `ALWAYS_ON`. Có được thay bằng 0 để dashboard tiếp tục tính không? Nêu điều kiện cần kiểm tra.
6. Một bản ghi đơn được cập nhật sau lần refresh trước. Nếu chỉ truy vấn theo `paid_at` kể từ lần chạy trước thì có chắc nhận được bản cập nhật? Trường/mô hình nào nên được cân nhắc?

**Tự đối chiếu:**

1. **Chưa.** `200 OK` chỉ cho biết lần gọi hiện tại thành công; cần lấy hết trang, xác minh kỳ và số liệu trước khi đánh dấu lô hoàn chỉnh.
2. Tổng hợp `refund_amount_vnd` theo `order_id` trước khi nối với bảng đơn; D102 vẫn có tiền hoàn 200.000 và chỉ một dòng đơn khi tính doanh thu gộp.
3. Hoàn tiền bị đếm hai lần thành **1.400.000 VND**; doanh thu sau hoàn bị báo sai thành `4.000.000 − 1.400.000 = 2.600.000 VND`. Cần chống nạp lại bằng khóa `refund_id` và thông tin lô.
4. SUMMER: **1.800.000 VND**, tỷ số **3,60 lần**; ALWAYS_ON: **1.500.000 VND**, tỷ số **2,50 lần**; tổng **3.300.000 VND**, tỷ số tổng `3.300.000/1.100.000 = 3,00 lần`.
5. **Chưa được.** Phải kiểm tra API đã đủ trang, đúng quyền và phạm vi, có thật sự ghi nhận chiến dịch không phát sinh chi phí hay đang thiếu dữ liệu. Nếu chưa chắc, giữ trạng thái chưa xác định.
6. **Không chắc.** Đơn thanh toán từ trước có thể được chỉnh sửa nhưng `paid_at` không đổi. Nên dùng `updated_at`, CDC hoặc tải lại một cửa sổ dữ liệu và upsert theo khóa/phiên bản đã thỏa thuận.

**Ghi nhớ:** Tích hợp dữ liệu trong BI không chỉ là mở được kết nối. Chất lượng báo cáo phụ thuộc vào **xác thực an toàn, phạm vi và grain nhất quán, độ đầy đủ của từng nguồn, khả năng chạy lại, và đối soát chỉ số** trước khi công bố cho người ra quyết định.
