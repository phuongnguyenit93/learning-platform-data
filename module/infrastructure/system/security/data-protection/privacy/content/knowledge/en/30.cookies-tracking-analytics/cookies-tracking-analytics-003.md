# Tracking pixel và fingerprinting: Cơ chế theo dõi và kiểm soát quyền riêng tư

## 1. Bối cảnh và mục tiêu học tập

Một trang thương mại điện tử muốn biết chiến dịch quảng cáo nào dẫn đến đơn hàng. Nhóm sản phẩm dự định nhúng mã của đối tác phân tích vào mọi trang, còn bộ phận tiếp thị muốn theo dõi lượt mở email. Những yêu cầu này có thể được thực hiện bằng **tracking pixel** và nhiều hình thức nhận diện thiết bị, trong đó có **fingerprinting**. Vấn đề là một lần đo lường có thể tạo ra luồng dữ liệu vượt xa một con số thống kê: địa chỉ IP, thời điểm truy cập, thông tin trình duyệt, mã người dùng, nguồn giới thiệu và dấu hiệu liên kết hành vi giữa nhiều trang.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, việc tìm hiểu hai kỹ thuật này phục vụ mục tiêu bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu: xác định mục đích, giảm thu thập, thông báo minh bạch, Privacy by Design, kiểm soát chia sẻ, lưu giữ và xóa dữ liệu, đáp ứng quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

Sau bài học, người học có thể:

1. Giải thích tracking pixel và fingerprinting hoạt động ở mức trình duyệt, email và máy chủ.
2. Nhận diện loại dữ liệu mà hai kỹ thuật có thể thu thập và các khả năng liên kết người dùng.
3. Phân biệt pixel, cookie, định danh tài khoản và fingerprint; hiểu vì sao không có cookie vẫn có thể phát sinh xử lý dữ liệu cá nhân.
4. Đề xuất thiết kế analytics tối thiểu, có kiểm soát sự đồng ý hoặc cơ sở xử lý phù hợp.
5. Kiểm thử việc ngừng thu thập, rút lại đồng ý, quản lý đối tác và giới hạn vòng đời dữ liệu.

## 2. Tracking pixel là gì?

**Tracking pixel** (pixel theo dõi, web beacon) là cơ chế ghi nhận một sự kiện thông qua yêu cầu mạng được kích hoạt khi người dùng xem trang, mở nội dung hoặc thực hiện thao tác. Hình thức cổ điển là một ảnh rất nhỏ, đôi khi kích thước 1 × 1 pixel hoặc trong suốt, được tải từ một địa chỉ do bên đo lường quản lý.

Ví dụ minh họa trong HTML:

```html
<img
  src="https://metrics.example.test/pixel.gif?event=page_view&campaign=summer"
  width="1"
  height="1"
  alt=""
/>
```

Khi trình duyệt quyết định tải ảnh, nó gửi một yêu cầu HTTP đến `metrics.example.test`. Máy chủ nhận yêu cầu có thể ghi nhận thời gian, địa chỉ IP nguồn, một số HTTP header, đường dẫn truy cập và các tham số trên URL. Tùy cấu hình trình duyệt, chính sách `Referrer-Policy`, cookie và cơ chế chống theo dõi, yêu cầu **có thể** kèm thông tin nguồn giới thiệu hoặc cookie thuộc phạm vi được phép. Không phải mọi yêu cầu pixel đều mang cùng bộ dữ liệu.

Ảnh 1 × 1 chỉ là cách triển khai dễ hình dung. Trong thực tế, tên “pixel” còn được dùng cho:

- **Pixel dựa trên ảnh:** một URL tài nguyên ảnh được yêu cầu khi nội dung hiển thị.
- **Pixel dựa trên JavaScript:** đoạn script/SDK ghi nhận sự kiện như lượt xem trang, thêm sản phẩm, đăng ký hoặc mua hàng, rồi gọi endpoint đo lường.
- **Email open pixel:** ảnh từ xa được đặt trong email HTML để suy đoán thời điểm nội dung được mở hoặc ảnh được tải.
- **Server-side event / conversion API:** máy chủ của website chuyển sự kiện đo lường cho đối tác. Cách này có thể không dùng ảnh pixel, nhưng đôi khi được bán dưới cùng tên sản phẩm đo lường hoặc pixel.

**Không phải mọi pixel đều là theo dõi hành vi.** Một request tải ảnh bình thường chỉ trở thành cơ chế tracking khi dữ liệu được ghi, liên kết hoặc sử dụng để suy ra hoạt động. Phải xem mục đích, trường dữ liệu, bên nhận và chính sách lưu giữ.

### Pixel được dùng để làm gì?

| Mục đích | Sự kiện thường được đo | Giá trị nghiệp vụ | Điều phải đánh giá |
| --- | --- | --- | --- |
| Phân tích sản phẩm | Xem trang, tìm kiếm, nhấn nút | Tìm điểm nghẽn trong luồng sử dụng | Có cần theo dõi từng người hay chỉ cần số liệu tổng hợp? |
| Đo lường chiến dịch | Truy cập từ chiến dịch, chuyển đổi | Ước lượng hiệu quả kênh tiếp thị | Có chuyển mã nhận diện cho đối tác không? |
| Remarketing | Xem sản phẩm, bỏ giỏ hàng | Tạo nhóm đối tượng quảng cáo | Rủi ro theo dõi đa trang và lập hồ sơ |
| Email marketing | Tải ảnh trong email, nhấp liên kết | Đánh giá khả năng tiếp cận nội dung | Lượt tải ảnh không đồng nghĩa chắc chắn với lượt đọc |
| An ninh/chống gian lận | Dấu hiệu hoạt động tự động, lưu lượng bất thường | Phát hiện bot hoặc rủi ro giao dịch | Cần giới hạn theo mục đích bảo mật và tránh tái sử dụng để quảng cáo |

## 3. Luồng dữ liệu của một tracking pixel

Ví dụ: website của đơn vị A tích hợp endpoint phân tích từ đơn vị B.

```mermaid
sequenceDiagram
    actor U as Người truy cập
    participant B as Trình duyệt
    participant W as Website A
    participant P as Máy chủ đo lường B
    participant D as Kho phân tích

    U->>B: Mở trang sản phẩm
    B->>W: GET /products/123
    W-->>B: HTML có tài nguyên đo lường
    Note over B: Kiểm tra điều kiện được phép tải công cụ
    B->>P: GET /pixel.gif?event=view
    Note over B,P: Request có thể lộ IP, header, thời điểm, Referrer
    P->>D: Ghi sự kiện theo chính sách
    P-->>B: Trả ảnh hoặc phản hồi
    Note over D: Liên kết sự kiện tùy định danh và phạm vi cho phép
```

Nếu tích hợp được tải **trước khi xác định lựa chọn quyền riêng tư**, dữ liệu có thể đã đi tới bên nhận từ lần truy cập đầu tiên. Chỉ ẩn giao diện sau đó không thu hồi được yêu cầu đã gửi.

### Những dữ liệu nào có thể đến máy chủ đo lường?

| Nguồn dữ liệu | Ví dụ | Điều kiện và giới hạn |
| --- | --- | --- |
| Thông tin kết nối | IP, thời gian, điểm đến mạng | Thường thấy ở phía nhận yêu cầu; IP có thể qua proxy/NAT |
| HTTP header | User-Agent, Accept-Language | Phụ thuộc trình duyệt, phiên bản và cơ chế giảm thông tin |
| URL pixel | `event=page_view`, `campaign=summer` | Do người tích hợp quyết định; tránh mã cá nhân và trường nhạy cảm |
| Cookie | Định danh đã đặt trên phạm vi cookie thích hợp | Phụ thuộc thuộc tính cookie và chính sách chặn/hạn chế của trình duyệt |
| Referrer | Nguồn giới thiệu hoặc origin | Phụ thuộc `Referrer-Policy`, trình duyệt và chuyển hướng |
| JavaScript bổ sung | Sự kiện nhấn, thông tin trang, dữ liệu do ứng dụng cung cấp | Chỉ có khi code được thực thi và cấu hình để thu thập |
| Liên kết từ hệ thống nguồn | User ID, mã đơn, email băm | Chỉ có khi được gắn hoặc gửi; băm không mặc nhiên làm dữ liệu trở nên vô danh |

**Ví dụ rủi ro:** URL trang chứa `?email=lan@example.test` hoặc mã khôi phục tài khoản. Nếu dữ liệu này bị đưa vào URL pixel, tham số sự kiện hoặc thông tin giới thiệu, bên nhận có thể thấy dữ liệu mà người dùng không kỳ vọng được chia sẻ. Phải thiết kế URL không chứa bí mật và kiểm soát cách truyền `Referrer`. Chính sách trình duyệt hiện đại có thể rút gọn Referrer, nhưng không nên dựa hoàn toàn vào điều đó để bảo vệ dữ liệu.

### First-party và third-party

- **First-party:** endpoint đo lường nằm trong bối cảnh website đang sử dụng hoặc được website quản lý. Dữ liệu vẫn có thể được chuyển tiếp cho đối tác ở hậu trường.
- **Third-party:** trình duyệt trực tiếp gửi request tới domain của bên khác. Bên đó có thể nhận metadata mạng và thông tin do website cung cấp.
- **Server-side tagging/proxy:** website chuyển dữ liệu qua máy chủ do mình kiểm soát rồi gửi tiếp cho đối tác. Cách này tạo cơ hội lọc bớt trường dữ liệu, nhưng cũng có thể che khuất luồng chia sẻ nếu không được quản trị minh bạch.

Việc đổi tên miền hay đặt proxy **không tự biến hoạt động theo dõi thành hoạt động bảo vệ quyền riêng tư**. Cần đánh giá bên nào thực sự nhận dữ liệu và sử dụng dữ liệu để làm gì.

## 4. Tracking pixel trong email và giới hạn đo lường

Một email HTML có thể chứa ảnh từ xa với URL riêng cho từng người nhận, ví dụ:

```html
<img
  src="https://mail-metrics.example.test/o.gif?message_ref=msg_7P9A"
  width="1"
  height="1"
  alt=""
/>
```

Hệ thống gửi email có thể gắn `message_ref` với một bản ghi người nhận trong hệ thống nội bộ. Khi một client tải ảnh, máy chủ ghi nhận một sự kiện “ảnh được yêu cầu”. Tuy nhiên:

1. Một số ứng dụng email **chặn ảnh từ xa** hoặc chỉ tải khi người dùng chọn.
2. Một số ứng dụng **tải trước, lưu cache hoặc dùng proxy bảo vệ quyền riêng tư**, dẫn đến một request không chứng minh người dùng đã thật sự đọc.
3. Cơ chế quét an toàn, bot hoặc phần mềm kiểm tra liên kết có thể tạo sự kiện trước khi người dùng tương tác.
4. Nếu ảnh đã được cache, lần xem tiếp theo có thể không tạo request mới.
5. IP và vị trí suy từ IP có thể phản ánh proxy thay vì vị trí thiết bị của người nhận.

Vì vậy, **tỷ lệ mở email từ pixel chỉ là chỉ số ước lượng có sai lệch**, không nên coi là bằng chứng chắc chắn rằng một cá nhân đã đọc hoặc bỏ qua thông điệp. Đặc biệt tránh dùng riêng chỉ số này để đưa ra quyết định bất lợi cho một người.

Thực hành bảo vệ quyền riêng tư gồm thông báo rõ hoạt động đo lường trong bối cảnh phù hợp, giới hạn thời gian lưu, tránh gắn dữ liệu nhạy cảm vào URL pixel và ưu tiên các chỉ số tổng hợp khi không cần hồ sơ ở cấp cá nhân.

## 5. Fingerprinting là gì?

**Fingerprinting (tạo dấu vân tay thiết bị/trình duyệt)** là kỹ thuật sử dụng tổ hợp đặc điểm của môi trường truy cập để tạo một dấu hiệu nhận biết hoặc ước đoán rằng những lần truy cập khác nhau có thể đến từ cùng một trình duyệt, thiết bị hoặc thực thể.

Khác với cookie là giá trị lưu và gửi lại từ trình duyệt theo quy tắc cookie, fingerprint thường được **suy ra từ các đặc điểm quan sát được**. Ví dụ ở mức khái niệm:

- Thông tin HTTP như User-Agent, phiên bản trình duyệt hoặc nhóm ngôn ngữ.
- Múi giờ, cấu hình ngôn ngữ, kích thước vùng hiển thị và một số thông số màn hình.
- Đặc điểm kết xuất đồ họa (Canvas/WebGL), âm thanh hoặc phần cứng khi API cho phép truy cập.
- Sự khác biệt trong phông chữ, khả năng hỗ trợ tính năng hoặc cấu hình trình duyệt.
- Địa chỉ IP, mẫu kết nối, một số đặc điểm giao thức mạng.
- Dấu hiệu thời gian và hành vi tương tác nếu hệ thống thu thập thêm.

Độ sẵn có của từng thuộc tính thay đổi theo trình duyệt, nền tảng, quyền người dùng và biện pháp chống fingerprinting. Ví dụ danh sách phông chữ, dữ liệu đồ họa hoặc chỉ số phần cứng có thể bị giới hạn, chuẩn hóa hoặc làm nhiễu.

### Fingerprint có phải mã định danh duy nhất?

**Không bảo đảm.** Một fingerprint có thể:

- **Va chạm:** hai thiết bị có nhiều thuộc tính giống nhau cho ra dấu hiệu giống nhau.
- **Thay đổi:** cập nhật hệ điều hành, cấu hình màn hình, trình duyệt, mạng hoặc quyền có thể thay đổi dấu hiệu.
- **Bị làm giả:** tự động hóa, phần mềm bảo vệ quyền riêng tư hoặc môi trường ảo có thể thay đổi/giả lập các thuộc tính.
- **Liên kết sai:** một thiết bị dùng chung có thể đại diện cho nhiều người; một người có thể dùng nhiều thiết bị.

Cần xem fingerprint là **ước lượng có sai số và có rủi ro liên kết cá nhân**, không phải bằng chứng xác thực danh tính tuyệt đối. Không nên dựa riêng vào nó để khóa tài khoản, tố cáo gian lận hoặc đưa ra quyết định ảnh hưởng lớn tới chủ thể dữ liệu mà thiếu cơ chế kiểm tra bổ sung.

## 6. Cách fingerprinting tạo khả năng nhận diện

Về mặt khái niệm, hệ thống quan sát các đặc điểm, chuẩn hóa chúng rồi tạo một biểu diễn dùng để so sánh những lần truy cập:

```mermaid
flowchart LR
    A[Trình duyệt hoặc thiết bị] --> B[Thuộc tính được phép quan sát]
    B --> C[Chuẩn hóa và kiểm tra chất lượng]
    C --> D[Biểu diễn hoặc điểm tương đồng]
    D --> E{Có khớp với phiên khác?}
    E -->|Có khả năng| F[Liên kết theo chính sách]
    E -->|Không chắc| G[Không gộp hoặc yêu cầu bằng chứng khác]
```

Một số hệ thống dùng mã băm của tổ hợp thuộc tính; hệ thống khác tính điểm tương đồng, chấp nhận một số thuộc tính thay đổi theo thời gian. **Hashing fingerprint không phải ẩn danh hóa**: nếu cùng đầu vào cho cùng kết quả và kết quả đó dùng để liên kết hành vi, hệ thống vẫn có thể theo dõi một thực thể; nếu thông tin liên quan đến người dùng có thể xác định được thì nghĩa vụ bảo vệ dữ liệu vẫn có thể áp dụng.

### Độ phân biệt, tính ổn định và tính chính xác

Ba mục tiêu này có thể xung đột:

| Thuộc tính đánh giá | Ý nghĩa | Ví dụ đánh đổi |
| --- | --- | --- |
| Độ phân biệt | Khả năng phân biệt nhiều môi trường truy cập | Thu thập nhiều đặc điểm có thể tăng tính xâm nhập |
| Độ ổn định | Dấu hiệu ít thay đổi giữa các lần truy cập | Ổn định hơn có thể làm tăng khả năng theo dõi dài hạn |
| Tỷ lệ khớp đúng | Hạn chế liên kết sai người/thiết bị | Ngưỡng khớp lỏng làm tăng false positive |
| Tác động quyền riêng tư | Khả năng bị theo dõi ngoài mong đợi | Liên kết đa website có thể vượt xa mục đích đo lường ban đầu |

Dù fingerprint có sai số, hệ thống dùng nó để tạo hồ sơ lâu dài vẫn có thể xâm phạm kỳ vọng quyền riêng tư. Mức độ rủi ro phụ thuộc vào mục đích, thời gian lưu, quy mô thu thập và khả năng liên kết với tài khoản hoặc dữ liệu ngoài hệ thống.

## 7. Phân biệt cookie, tracking pixel, fingerprint và định danh tài khoản

| Cơ chế | Dữ liệu/đặc điểm cốt lõi | Cách nhận diện | Rủi ro nổi bật |
| --- | --- | --- | --- |
| Cookie | Giá trị được trình duyệt lưu và gửi theo phạm vi cookie | Đọc hoặc ghi mã định danh khi quy tắc trình duyệt cho phép | Theo dõi kéo dài, chia sẻ định danh cho nhiều mục đích |
| Tracking pixel | Một request mạng và metadata/sự kiện đi kèm | Ghi một sự kiện; có thể kết hợp cookie hoặc ID khác | Chia sẻ dữ liệu cho bên nhận, đo lường ngầm |
| Fingerprinting | Tổ hợp đặc điểm thiết bị, trình duyệt hoặc kết nối | So khớp dấu hiệu suy ra từ đặc điểm | Khó nhận biết, khó đặt lại, có thể tiếp tục liên kết khi chặn cookie |
| Định danh tài khoản | ID liên kết với người đã đăng nhập | Xác thực hoặc liên kết phía máy chủ | Tập trung hồ sơ người dùng, nguy cơ sử dụng vượt mục đích |
| Mã giả danh (pseudonymous ID) | Token/ID thay cho tên hoặc email | Ánh xạ hoặc liên kết gián tiếp | Vẫn có thể là dữ liệu cá nhân nếu tái liên kết được |

**Một pixel không nhất thiết cần cookie; một website không cần pixel vẫn có thể fingerprint; và xóa cookie không tự động xóa dữ liệu lịch sử đã gửi tới đối tác.** Các cơ chế có thể được kết hợp để tăng độ chắc chắn của việc liên kết phiên truy cập.

### Có phải chặn third-party cookie là đã ngăn theo dõi?

Không. Tùy cách triển khai, việc theo dõi có thể dựa trên ID tài khoản, các sự kiện gửi từ máy chủ, URL chứa mã giới thiệu, first-party storage hoặc fingerprint. Ngược lại, biện pháp chống tracking của trình duyệt có thể chặn hoặc giới hạn nhiều kỹ thuật này. Do đó, phải kiểm chứng **luồng dữ liệu thực tế**, không suy luận chỉ từ trạng thái cookie.

## 8. Rủi ro đối với quyền riêng tư

| Tình huống | Tác động có thể xảy ra | Biện pháp giảm thiểu |
| --- | --- | --- |
| Pixel quảng cáo được nhúng trên mọi trang, kể cả trang nhạy cảm | Bên thứ ba suy đoán mối quan tâm hoặc hoạt động của người dùng | Chỉ triển khai trên trang/mục đích đã phê duyệt; loại trang nhạy cảm |
| URL/Referrer mang email, mã tài khoản hoặc mã phục hồi | Rò rỉ thông tin ngoài mục đích | Làm sạch URL, điều chỉnh Referrer-Policy, không gửi trường PII cho pixel |
| Fingerprint dùng chung nhiều website | Liên kết hoạt động đa bối cảnh mà người dùng khó nhận biết | Không xây nhận diện xuyên dịch vụ khi không cần; tách phạm vi và giảm thuộc tính |
| Đối tác hợp nhất sự kiện với dữ liệu khác | Lập hồ sơ và định danh lại người dùng | Ràng buộc mục đích hợp đồng, kiểm soát đối tác và đánh giá chuyển dữ liệu |
| Mở email bị hiểu là đã đọc | Đánh giá sai hoạt động của cá nhân | Coi open rate là tín hiệu không chắc chắn; không dùng riêng cho quyết định quan trọng |
| Thu thập tiếp sau khi rút đồng ý | Trái lựa chọn của người dùng và tăng lượng dữ liệu xử lý | Chặn SDK/network ở cả client và server, truyền trạng thái rút đồng ý khi cần |
| Giữ fingerprint và sự kiện vô thời hạn | Theo dõi tích lũy, tăng thiệt hại nếu lộ dữ liệu | TTL theo mục đích, xóa hoặc tổng hợp, giới hạn liên kết |
| Dùng dữ liệu chống gian lận cho quảng cáo | Mở rộng mục đích mà người dùng không mong đợi | Phân tách hệ thống, quyền truy cập và chính sách sử dụng |

Rủi ro cũng tăng khi dữ liệu kết hợp với lịch sử mua hàng, vị trí, thiết bị, loại nội dung nhạy cảm hoặc mã tài khoản. Một trường không trực tiếp chứa tên vẫn có thể giúp nhận diện một cá nhân khi đối chiếu với dữ liệu khác.

## 9. Mục đích xử lý, tính minh bạch và sự đồng ý

Trước khi tích hợp pixel hoặc fingerprinting, phải trả lời:

1. **Tại sao cần đo?** Đo độ ổn định hệ thống, thống kê nội bộ, quảng cáo hay chống gian lận là các mục đích khác nhau.
2. **Cần theo dõi ở cấp nào?** Tổng số lượt xem hay lịch sử của một người qua nhiều phiên?
3. **Bên nào nhận dữ liệu?** Website, nhà cung cấp analytics, nền tảng quảng cáo, bên xử lý dữ liệu hoặc các bên nhận tiếp theo?
4. **Dữ liệu nào được xử lý?** IP, định danh, sự kiện, thông tin thiết bị, giao dịch, dữ liệu nhạy cảm?
5. **Cơ chế pháp lý và quyền lựa chọn nào áp dụng?** Xem yêu cầu của pháp luật, địa điểm cung cấp dịch vụ, loại công nghệ và mục đích xử lý.
6. **Dữ liệu được lưu bao lâu, có chia sẻ hoặc chuyển ra nước ngoài không?** Có thể đáp ứng yêu cầu truy cập/xóa và rút lại đồng ý như thế nào?

Không có quy tắc chung rằng “không dùng cookie thì không cần quan tâm đến đồng ý”. Trong một số chế độ pháp lý, việc lưu hoặc truy cập thông tin trên thiết bị, kể cả một số dạng fingerprinting, có thể chịu yêu cầu riêng về đồng ý hoặc ngoại lệ kỹ thuật; việc xử lý dữ liệu cá nhân cũng cần cơ sở xử lý phù hợp. Các yêu cầu cụ thể **thay đổi theo khu vực pháp lý và mục đích**, vì vậy không nên xem một mẫu banner chung là đủ cho mọi sản phẩm.

### Thiết kế lựa chọn quyền riêng tư

Nếu một công nghệ **đòi hỏi đồng ý trước khi kích hoạt** theo quy định và bối cảnh áp dụng, cần:

- Không thực thi script, tải ảnh pixel hoặc gửi sự kiện đo lường trước khi có lựa chọn hợp lệ; chặn cả preload/prefetch có thể tạo request.
- Tách mục đích, chẳng hạn analytics và quảng cáo cá nhân hóa, khi cần để lựa chọn có ý nghĩa.
- Trình bày rõ đối tác hoặc nhóm bên nhận, dữ liệu và mục đích ở mức người dùng có thể hiểu.
- Ghi nhận phiên bản thông báo, mục đích, lựa chọn và thời điểm ở mức cần thiết để chứng minh tuân thủ.
- Cho phép thay đổi/rút lại đồng ý theo quy trình áp dụng; ngừng thu thập tương lai và xử lý dữ liệu đã có theo nghĩa vụ tương ứng.
- Không dùng fingerprinting để âm thầm khôi phục định danh mà người dùng đã đặt lại hoặc từ chối theo dõi.

Nếu xử lý dựa trên căn cứ khác với đồng ý, vẫn phải đáp ứng yêu cầu về tính cần thiết, minh bạch, giới hạn mục đích, giảm thiểu và quyền của chủ thể theo luật áp dụng. Không tự động xếp mọi hoạt động “đo lường”, “chống gian lận” hay “analytics” vào nhóm thiết yếu.

## 10. Privacy by Design: Thiết kế đo lường tối thiểu

Một cách tiếp cận tốt là bắt đầu từ **câu hỏi ra quyết định**, rồi thiết kế đúng số liệu cần có.

Ví dụ, thay vì hỏi “Ai đã xem mọi trang và quay lại những ngày nào?”, hãy hỏi “Có bao nhiêu phiên gặp lỗi ở bước thanh toán?”. Câu hỏi thứ hai có thể được trả lời bằng thống kê tỷ lệ lỗi, không nhất thiết phải duy trì một fingerprint dài hạn.

### Bảng lựa chọn giải pháp

| Nhu cầu | Thiết kế ưu tiên | Trường hợp cần xem xét sâu hơn |
| --- | --- | --- |
| Đếm lượt xem nội dung | Tổng hợp phía máy chủ; tránh ID bền vững nếu không cần | Chống đếm lặp hoặc phân tích cohort |
| Đo lỗi và độ trễ | Sự kiện kỹ thuật với trace ID giới hạn và không có PII | Điều tra lỗi của người dùng cụ thể |
| Phân tích phễu mua hàng | Sự kiện tối thiểu, ID phiên ngắn hạn, phân quyền và TTL | Theo dõi qua nhiều phiên/thiết bị |
| Đánh giá chiến dịch | Báo cáo tổng hợp và phương pháp attribution ít dữ liệu | Matching user-level với nền tảng quảng cáo |
| Phòng chống bot | Tín hiệu rủi ro phù hợp, ngưỡng và thời hạn giới hạn | Fingerprinting mạnh, khả năng gây false positive |
| Chăm sóc khách hàng | Mã yêu cầu hoặc mã ticket do khách cung cấp | Liên kết hồ sơ xuyên sản phẩm |

**Một số phép đo tổng hợp vẫn có thể được tạo từ dữ liệu cá nhân tạm thời.** Cần kiểm tra cả giai đoạn thu thập trước khi tổng hợp, không chỉ xem kết quả cuối cùng là bảng số liệu.

### Kiến trúc gợi ý

```mermaid
flowchart TD
    A[Người truy cập] --> B[Website / ứng dụng]
    B --> C{Mục đích được phép theo chính sách?}
    C -->|Không| D[Không kích hoạt tracking không cần thiết]
    C -->|Có| E[Thu sự kiện tối thiểu]
    E --> F[Lọc PII và dữ liệu nhạy cảm]
    F --> G[Endpoint phân tích được kiểm soát]
    G --> H[Chính sách lưu giữ, quyền truy cập, phân tách tenant]
    H --> I[Báo cáo tổng hợp]
    G --> J{Có bên nhận thứ ba?}
    J -->|Có| K[Kiểm tra mục đích, quyền chia sẻ và trường xuất]
    K --> L[Đối tác được phê duyệt]
```

Tại mỗi bước cần thực thi chính sách ở phía server hoặc hạ tầng đáng tin cậy; không chỉ dựa vào một điều kiện JavaScript trong giao diện.

## 11. Ví dụ kỹ thuật: Chỉ gửi sự kiện phù hợp với quyền riêng tư

### 11.1. Sự kiện tối thiểu

Thay vì gửi toàn bộ đối tượng người dùng hoặc URL chứa tham số nhạy cảm, sự kiện có thể có dạng:

```json
{
  "event_name": "checkout_error",
  "page_group": "checkout",
  "error_category": "validation",
  "timestamp_bucket": "2026-11-30T03:15Z",
  "schema_version": 1
}
```

Nếu muốn đo tỷ lệ lỗi theo sản phẩm hoặc nhóm phiên, xem xét mức độ hạt cần thiết. Không tự động gửi email, số điện thoại, tên, địa chỉ, full URL, cookie ID hay fingerprint. Giá trị timestamp được làm tròn chỉ là một biện pháp giảm chi tiết, chưa đủ để khẳng định sự kiện đã ẩn danh.

### 11.2. Chặn kích hoạt trước khi hợp lệ

Ví dụ mã giả mô tả cách tổ chức kiểm tra ở giao diện:

```text
on_page_load():
    render_core_site()
    choices = privacy_preference_manager.get_current_choices()
    if policy.permits("analytics", choices, context):
        initialize_approved_analytics_with_minimal_fields()
    if policy.permits("marketing", choices, context):
        initialize_approved_marketing_measurement()

on_privacy_choices_changed(new_choices):
    stop_disallowed_sdk_and_future_events()
    block_new_requests_from_disallowed_integrations()
    apply_vendor_withdrawal_process_when_required()
    persist_updated_choices_securely()

on_business_event(event):
    if not policy.permits(event.purpose, current_choices, context):
        return
    safe_event = allowlist_and_validate_fields(event)
    send_to_authorized_endpoint(safe_event)
```

Đây là mã giả, không phải một SDK hoàn chỉnh. Triển khai thực tế cần bảo đảm quyết định hợp lệ trước khi **khởi tạo** script/tải ảnh; chặn request ở cả các đường như tag manager, SPA route change, iframe, retry queue, service worker và luồng server-side. Khi rút đồng ý, việc dừng SDK thường không thu hồi được dữ liệu đã gửi; phải có quy trình riêng cho dữ liệu đã nhận hoặc đã chia sẻ theo nghĩa vụ áp dụng.

### 11.3. Endpoint phân tích của bên thứ nhất

Ví dụ một hợp đồng API tối giản:

```http
POST /api/telemetry/events
Content-Type: application/json

{
  "event_name": "checkout_error",
  "page_group": "checkout",
  "error_category": "validation"
}
```

Máy chủ nhận phải áp dụng allowlist cho `event_name` và các trường, giới hạn khối lượng, từ chối dữ liệu nhạy cảm, kiểm tra quyền và mục đích ở mức thích hợp, đặt TTL, giới hạn truy cập và kiểm toán chia sẻ ra bên ngoài. **Việc dùng endpoint của bên thứ nhất không đồng nghĩa người dùng đã đồng ý** hoặc mặc định cho phép chuyển tiếp sang bên thứ ba.

### 11.4. Cấu hình URL và Referrer

- Tránh đưa email, số điện thoại, token đăng nhập, mã khôi phục và dữ liệu sức khỏe/tài chính vào URL.
- Không tạo pixel URL với query string chứa thông tin định danh cá nhân nếu không thật sự cần và không có cơ sở xử lý phù hợp.
- Cấu hình `Referrer-Policy` theo mức chia sẻ nguồn giới thiệu cần thiết. Ví dụ chính sách `strict-origin-when-cross-origin` có thể hạn chế dữ liệu đường dẫn khi gửi khác origin, nhưng không xử lý mọi rò rỉ.
- Cấu hình CSP, danh sách domain kết nối/tải script và quy trình duyệt thay đổi tag để hạn chế tích hợp ngoài kế hoạch.
- Rà soát log máy chủ, APM và hệ thống bảo mật để tránh những bản sao dữ liệu đo lường không cần thiết.

## 12. Fingerprinting trong chống gian lận: Lợi ích và giới hạn

Trong an ninh, đặc điểm môi trường truy cập đôi khi hỗ trợ phân biệt lưu lượng tự động, phát hiện bất thường hoặc tạo tín hiệu đánh giá rủi ro. Nhưng **mục đích chống gian lận không tự động cho phép thu thập mọi thuộc tính hoặc tái sử dụng để quảng cáo**.

Thiết kế thận trọng nên:

1. Xác định dấu hiệu nào thực sự cần cho mối đe dọa đã mô tả và mức sai số chấp nhận được.
2. Ưu tiên dữ liệu ít xâm nhập hơn khi hiệu quả tương đương, chẳng hạn giới hạn tần suất, xác minh theo ngữ cảnh hoặc phát hiện mẫu yêu cầu bất thường.
3. Không dùng fingerprint làm bằng chứng duy nhất về danh tính, ý định hoặc gian lận.
4. Giới hạn quyền truy cập, thời gian lưu và phạm vi chia sẻ; tránh liên kết với hệ thống quảng cáo.
5. Có quy trình xử lý trường hợp nhận diện sai, nhất là nếu quyết định ảnh hưởng đến quyền sử dụng dịch vụ.
6. Đánh giá yêu cầu pháp lý và tác động quyền riêng tư trước khi áp dụng fingerprint ổn định xuyên phiên hoặc xuyên dịch vụ.

Ví dụ: một hệ thống xác thực đánh dấu nhiều lần thử đăng nhập bất thường từ cấu hình kết nối tương tự. Kết quả này có thể kích hoạt bước xác minh bổ sung thay vì lập tức quy kết các lần đăng nhập thuộc cùng một con người. Quyết định cuối nên dựa trên nhiều tín hiệu phù hợp và có khả năng giải thích.

## 13. Quản lý đối tác, chia sẻ và chuyển dữ liệu

Khi nhúng script hoặc pixel của bên thứ ba, website có thể mở thêm một tuyến gửi dữ liệu trực tiếp từ thiết bị người dùng sang đối tác. Khi tích hợp server-side, website có trách nhiệm xác định rõ những trường sẽ gửi tiếp.

Trước khi thêm bất kỳ tag nào, nên lập **bản đồ luồng dữ liệu**:

| Câu hỏi | Ví dụ câu trả lời cần tài liệu hóa |
| --- | --- |
| Ai sở hữu script/endpoint? | Nhà cung cấp analytics hoặc quảng cáo cụ thể |
| Dữ liệu nào rời khỏi hệ thống? | Event type, thời gian, IP do bên nhận nhìn thấy, ID chiến dịch |
| Dữ liệu có thể liên kết với tài khoản không? | Có/không; nếu có, qua trường hoặc ánh xạ nào |
| Đối tác được dùng cho mục đích gì? | Đo hiệu quả chiến dịch, không tự dùng cho mục đích khác khi chưa được phép |
| Đối tác lưu và chuyển tiếp bao lâu? | Theo cam kết, cấu hình và thời gian thực tế được xác minh |
| Có bên xử lý phụ hay chuyển dữ liệu quốc tế không? | Danh sách, khu vực và cơ chế quản lý tương ứng |
| Cách rút đồng ý hoặc xóa dữ liệu đã chia sẻ? | API/quy trình do đối tác hỗ trợ, xác nhận kết quả và giới hạn |

Cần xem xét chính sách hợp đồng, quyền truy cập, biện pháp bảo vệ và khả năng audit. Thông số cấu hình như “không cá nhân hóa quảng cáo” cần được kiểm chứng trong tài liệu và luồng mạng thực tế; không chỉ dựa vào tên checkbox của nhà cung cấp.

Một rủi ro điển hình là **pixel được thêm qua tag manager** mà đội bảo mật và quyền riêng tư không biết. Vì vậy, quản trị tag cần danh mục sở hữu, kiểm tra thay đổi, môi trường thử nghiệm, quy trình phê duyệt và rà soát định kỳ. Đối tác có thể thay đổi script từ xa, nên cần theo dõi thay đổi hành vi và miền đích.

## 14. Lưu giữ, xóa dữ liệu và quyền của chủ thể dữ liệu

Tracking pixel và fingerprinting tạo ra sự kiện có dấu thời gian, địa chỉ mạng, mã nhận diện và khả năng liên kết với hành vi cá nhân. Phải quản lý theo vòng đời dữ liệu:

| Giai đoạn | Biện pháp |
| --- | --- |
| Xác định mục đích | Chọn sự kiện thật sự cần cho mục tiêu đã thông báo và được phép |
| Thu thập | Chặn công cụ không hợp lệ; giảm trường, độ chi tiết và định danh |
| Sử dụng | Phân quyền theo mục đích; tách analytics sản phẩm, quảng cáo và an ninh |
| Chia sẻ | Chỉ gửi trường cần thiết cho bên nhận được phê duyệt |
| Lưu giữ | TTL theo loại sự kiện, độ nhạy cảm và nghĩa vụ áp dụng; tổng hợp/xóa dữ liệu hạt khi phù hợp |
| Quyền của chủ thể | Có quy trình truy cập, chỉnh sửa, xóa, phản đối hoặc rút đồng ý theo phạm vi luật áp dụng |
| Kết thúc | Thu hồi tích hợp, ngừng gửi sự kiện, xóa dữ liệu và bản sao/đối tác theo chính sách |

### Vấn đề với dữ liệu pseudonymous

Nếu cookie ID hoặc fingerprint được liên kết với tài khoản, hệ thống có thể tìm sự kiện liên quan. Tuy nhiên, thiết kế cho phép liên kết cũng làm tăng khả năng theo dõi. Khi xử lý yêu cầu từ chủ thể, cần có phương án tìm đúng dữ liệu liên quan với mức bảo đảm phù hợp, đồng thời tránh mở thêm khả năng tra cứu toàn bộ lịch sử hành vi cho những người không được phép.

Không nên thu thập thêm định danh cá nhân chỉ để “có thể tìm dữ liệu để xóa” nếu mục đích đo lường ban đầu không cần đến định danh đó. Cần thiết kế phương pháp xử lý yêu cầu phù hợp với cấu trúc dữ liệu và nghĩa vụ thực tế.

### Khi người dùng rút đồng ý

Ví dụ người dùng từ chối quảng cáo cá nhân hóa sau khi đã chấp thuận trước đó. Hệ thống nên ngừng tải pixel/script liên quan, ngừng sự kiện phía máy chủ và cập nhật cơ chế chuyển dữ liệu cho đối tác. Việc xử lý các bản ghi cũ, yêu cầu xóa hoặc duy trì bằng chứng đồng ý/rút đồng ý tùy vào cơ sở và nghĩa vụ áp dụng. Xóa một cookie ở trình duyệt không đủ để xóa mọi bản ghi đã thu thập, ánh xạ và file xuất trước đó.

## 15. Đánh giá tác động quyền riêng tư (PIA/DPIA)

Không phải mọi cấu hình đo lường có cùng mức độ rủi ro. Có thể dùng ma trận sau để ưu tiên đánh giá:

| Yếu tố | Rủi ro thấp hơn | Rủi ro tăng khi |
| --- | --- | --- |
| Mục đích | Đo tổng số lỗi sản phẩm | Xây hồ sơ hành vi cá nhân cho quảng cáo |
| Định danh | Không có ID bền vững hoặc chỉ tổng hợp | Fingerprint/ID ổn định qua nhiều trang và thiết bị |
| Dữ liệu | Sự kiện kỹ thuật tối thiểu | Nội dung nhạy cảm, vị trí, thông tin sức khỏe/tài chính |
| Phạm vi | Một dịch vụ, thời gian ngắn | Đa website, đa đối tác, lưu giữ dài hạn |
| Kiểm soát lựa chọn | Dễ hiểu, dễ thay đổi, thực thi nhất quán | Theo dõi trước khi có lựa chọn hoặc khó từ chối |
| Chia sẻ | Một bên nhận được kiểm soát | Nhiều bên có khả năng hợp nhất dữ liệu |
| Hậu quả sai sót | Thống kê tổng hợp | Chấm điểm, phân nhóm hoặc từ chối dịch vụ theo fingerprint |

Các bước PIA/DPIA có thể gồm mô tả mục đích và luồng dữ liệu, đánh giá tính cần thiết/tương xứng, xác định tác động tới chủ thể, đo rủi ro từ liên kết/tái nhận diện và đưa ra biện pháp giảm thiểu có chủ sở hữu, mốc kiểm tra. Việc đánh giá tác động có bắt buộc theo luật hay không phải được xác định theo chế độ pháp lý và đặc tính xử lý cụ thể.

### Những câu hỏi cần trả lời trước khi phê duyệt

- Có lựa chọn đo lường ít dữ liệu hơn không?
- Nếu bỏ fingerprint hoặc ID ổn định, quyết định nghiệp vụ có còn thực hiện được không?
- Bên nhận có thể ghép dữ liệu với hồ sơ ngoài hệ thống không?
- Chủ thể có thể biết, điều chỉnh hoặc phản đối hoạt động thu thập ở mức luật yêu cầu không?
- Khi ngừng tích hợp, còn luồng chuyển dữ liệu nào qua backend, tag manager hoặc SDK không?
- Có bằng chứng rằng cơ chế giới hạn thu thập và xóa dữ liệu đang hoạt động không?

## 16. Kiểm thử tích hợp thực tế

Đánh giá không chỉ bằng việc kiểm tra banner hoặc xem mã nguồn. Cần quan sát **request mạng và dữ liệu tại đích** qua các trạng thái quyền riêng tư, đồng thời kiểm tra sự kiện phía máy chủ.

| Tình huống | Kỳ vọng cần xác minh |
| --- | --- |
| Người dùng mới chưa chọn mục đích cần đồng ý | Pixel/SDK không được yêu cầu trước khi có lựa chọn hợp lệ |
| Người dùng từ chối marketing nhưng chấp thuận analytics | Chỉ luồng được phép hoạt động; không có marketing pixel chạy nhờ route khác |
| Người dùng rút lại đồng ý khi SPA đang mở | Không phát sinh sự kiện mới trái lựa chọn; cập nhật cơ chế chia sẻ |
| Người dùng truy cập URL có query nhạy cảm | Pixel, Referrer và log không làm lộ các giá trị đó |
| Chuyển trang, mở modal, dùng lịch sử browser | Không có tag bị khởi tạo lại sai hoặc gửi event ngoài phạm vi |
| Trình duyệt chặn cookie hoặc dùng privacy protection | Hệ thống hoạt động đúng; không dùng fingerprint để tự động vượt lựa chọn |
| API gửi conversion từ server | Backend kiểm tra mục đích, điều kiện và danh sách trường cho phép |
| Email client dùng proxy hoặc chặn ảnh | Open metrics được hiểu là tín hiệu ước lượng, không kết luận về người nhận |
| Xóa cookie hoặc yêu cầu xóa dữ liệu | Quy trình xử lý bản ghi liên quan được thực hiện trong phạm vi áp dụng |
| Cập nhật tag manager/SDK | Không có domain hoặc trường dữ liệu mới xuất hiện ngoài danh mục được phê duyệt |
| Đối tác hoặc nhà cung cấp thay đổi endpoint | Luồng dữ liệu được xem xét và chính sách chặn vẫn hiệu lực |

Cách kiểm thử có thể gồm xem Network requests, audit cấu hình tag manager, kiểm tra log proxy/backend, đối chiếu payload trước khi chia sẻ và thử các hành trình người dùng quan trọng. Thử trên cấu hình thiết bị/trình duyệt đại diện; các cơ chế chặn tracking và tải ảnh thay đổi theo nền tảng. Đối với email pixel, dùng dữ liệu thử nghiệm và không coi kết quả một lần mở là số liệu chính xác cho mọi client.

## 17. Tình huống áp dụng và thảo luận

### Tình huống A: Pixel quảng cáo trên trang tư vấn sức khỏe

Website có một trang nội dung sức khỏe. Nhóm tiếp thị muốn dùng pixel để tạo tệp đối tượng quảng cáo gồm những người đã xem trang. Ngay cả khi URL không có tên người dùng, hành vi truy cập có thể bộc lộ mối quan tâm nhạy cảm và được đối tác liên kết với ID khác.

**Hướng xử lý:** cân nhắc loại bỏ pixel quảng cáo khỏi nhóm trang nhạy cảm, đánh giá tính cần thiết và cơ sở xử lý, tránh chia sẻ danh mục nội dung nhạy cảm, sử dụng thống kê tổng hợp nếu đủ cho mục tiêu, thực hiện PIA/DPIA khi phù hợp.

### Tình huống B: Email “đã mở” nhưng người nhận phủ nhận

Hệ thống thông báo báo rằng email đã được mở lúc 8:00, nhưng người nhận nói họ chưa xem. Một proxy email có thể tự tải ảnh; sự kiện pixel có thể phản ánh request từ proxy.

**Hướng xử lý:** không kết luận người nhận đã đọc dựa trên tracking pixel. Nếu cần bằng chứng nhận được thông điệp, phải xác định loại bằng chứng hợp lệ khác và không nhầm giữa gửi thành công, giao thư, tải ảnh, nhấn liên kết hay xác nhận đọc.

### Tình huống C: Fingerprinting để thay cookie sau khi người dùng từ chối

Đội tăng trưởng đề xuất nhận diện cùng một người bằng Canvas và đặc điểm trình duyệt sau khi họ từ chối cookie quảng cáo. Mục đích của thay đổi là duy trì khả năng theo dõi dù người dùng đã chọn không tham gia.

**Hướng xử lý:** không dùng fingerprinting để né lựa chọn đã được áp dụng; xem lại mục đích đo lường, quyền lựa chọn và thiết kế thống kê ít dữ liệu. Nếu tồn tại mục đích bảo mật độc lập, cần phân tách nghiêm ngặt và đánh giá riêng.

### Tình huống D: Chuyển pixel qua server-side endpoint

Đội kỹ thuật thay request trực tiếp đến đối tác bằng endpoint nội bộ rồi chuyển toàn bộ user ID, email băm, IP và lịch sử sự kiện cho cùng đối tác. Tên domain thay đổi nhưng quy mô chia sẻ có thể vẫn giữ nguyên hoặc tăng thêm.

**Hướng xử lý:** kiểm tra payload thực tế, loại trường không cần thiết, áp dụng cơ chế mục đích và lựa chọn tại cả frontend lẫn backend, giám sát đối tác và thời hạn lưu. Kiến trúc server-side có thể hỗ trợ bảo vệ nếu thật sự dùng để **giảm và kiểm soát dữ liệu chuyển đi**.

## 18. Checklist trước khi triển khai pixel hoặc fingerprinting

- [ ] Xác định rõ mục đích nghiệp vụ, chỉ số cần đo và lý do không thể dùng dữ liệu ít chi tiết hơn.
- [ ] Phân loại dữ liệu thu thập, kể cả IP, metadata, URL, ID, tín hiệu fingerprint và khả năng liên kết.
- [ ] Xác định yêu cầu pháp lý, cơ sở xử lý và quyền lựa chọn theo từng mục đích/khu vực áp dụng.
- [ ] Tài liệu thông báo phù hợp mô tả mục đích, bên nhận, cách thay đổi lựa chọn và quyền của chủ thể.
- [ ] Công cụ không thiết yếu chỉ kích hoạt khi đáp ứng điều kiện được phép; kiểm tra cả request tải script, ảnh và sự kiện server-side.
- [ ] Không đưa bí mật xác thực, PII không cần thiết hoặc nội dung nhạy cảm vào URL pixel, query, Referrer hay log.
- [ ] Có danh sách trường sự kiện cho phép, cơ chế lọc dữ liệu và giới hạn phạm vi ID.
- [ ] Rà soát tag manager, SDK, domain bên thứ ba và thay đổi cấu hình trong quy trình phát hành.
- [ ] Quy định quyền truy cập, mục đích sử dụng, các bên nhận, điều kiện chuyển tiếp và thời hạn lưu.
- [ ] Có cơ chế ngừng thu thập khi rút đồng ý và xử lý dữ liệu đã có theo nghĩa vụ áp dụng.
- [ ] Đánh giá sai số đo lường, nhất là email open pixel và việc so khớp fingerprint.
- [ ] Cân nhắc PIA/DPIA khi có theo dõi diện rộng, liên kết xuyên bối cảnh, dữ liệu nhạy cảm hoặc quyết định có tác động lớn.
- [ ] Kiểm thử các trạng thái từ chối/chấp thuận/rút lại, đường truyền backend, log và yêu cầu xóa.
- [ ] Có chủ sở hữu chịu trách nhiệm kiểm tra định kỳ mục đích, cấu hình, đối tác và việc lưu giữ.

### Câu hỏi tự kiểm tra

1. Một trang không đặt cookie nhưng gọi pixel của đối tác khi tải trang. Dữ liệu nào bên nhận vẫn có thể quan sát và vì sao?
2. Vì sao fingerprinting không bảo đảm nhận diện chính xác tuyệt đối, dù có thể giúp liên kết nhiều phiên truy cập?
3. Tại sao băm email hoặc fingerprint không tự động biến dữ liệu thành dữ liệu ẩn danh?
4. Một người rút lại đồng ý quảng cáo. Ngoài xóa cookie, hệ thống cần xem xét những luồng nào?
5. Khi nào thống kê tổng hợp đủ để đáp ứng mục đích, và khi nào cần đánh giá riêng việc giữ một mã nhận diện bền vững?
6. Vì sao sự kiện “email pixel được tải” không chứng minh người nhận đã đọc email?

## 19. Tổng kết

**Tracking pixel** ghi nhận sự kiện qua request mạng hoặc tích hợp SDK/server-side; **fingerprinting** suy ra dấu hiệu nhận diện bằng cách kết hợp đặc điểm của môi trường truy cập. Cả hai có thể giúp đo lường hoặc bảo vệ hệ thống, nhưng cũng có thể dẫn đến liên kết hành vi, chia sẻ dữ liệu ngoài dự kiến và xâm nhập quyền riêng tư khi triển khai thiếu kiểm soát.

Trong thực hành **Privacy by Design**, hãy bắt đầu từ mục đích cần thiết, chọn dữ liệu ít nhất đủ dùng, giới hạn định danh, minh bạch với chủ thể, quản lý lựa chọn và cơ sở xử lý phù hợp, kiểm soát đối tác, phân quyền, lưu giữ và xóa dữ liệu. Việc chặn cookie, thay domain hoặc băm một định danh **không tự chứng minh hoạt động theo dõi đã trở nên vô danh hay phù hợp với quyền riêng tư**.
