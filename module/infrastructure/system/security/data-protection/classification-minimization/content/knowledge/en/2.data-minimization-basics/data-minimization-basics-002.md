# Adequate data: Dữ liệu đủ cho mục đích sử dụng

> **Chương:** Khái niệm tối giản  
> **Phạm vi:** Phân loại và tối thiểu hóa dữ liệu trong hệ thống thông tin, từ lúc xác định mục đích, thu thập, xử lý và chia sẻ đến lưu giữ, xóa và kiểm soát các bản sao.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **adequate data** (dữ liệu *đủ*) và phân biệt tính đầy đủ với tính liên quan, tính cần thiết, tính chính xác.
2. Xác định tập dữ liệu tối thiểu **nhưng vẫn đủ** để thực hiện một mục đích cụ thể và có thể kiểm chứng.
3. Chỉ ra trường dữ liệu, độ chi tiết, thời điểm thu thập, đối tượng nhận và thời gian giữ dữ liệu đang vượt quá nhu cầu.
4. Áp dụng nguyên tắc này vào API, cơ sở dữ liệu, log, bản sao lưu và dữ liệu kiểm thử.
5. Xây dựng bằng chứng giải trình cho quyết định thu thập, sử dụng và loại bỏ một trường dữ liệu.

## 1. Adequate data nằm ở đâu trong tối thiểu hóa dữ liệu?

**Adequate data** là dữ liệu có **đủ thông tin ở mức chi tiết phù hợp** để thực hiện mục đích xử lý đã được xác định. Nếu thiếu thông tin cốt lõi, quy trình có thể thất bại, tạo ra quyết định sai hoặc buộc người dùng cung cấp bổ sung ngoài dự kiến. Nếu thu thập quá nhiều, hệ thống mở rộng diện tích dữ liệu phải bảo vệ mà không đem lại lợi ích cần thiết cho mục đích đó.

Nguyên tắc tối thiểu hóa dữ liệu thường được diễn đạt thành ba yêu cầu liên quan nhau:

| Yêu cầu | Câu hỏi kiểm tra | Hệ quả khi vi phạm |
| --- | --- | --- |
| **Adequate — đủ** | Có đủ dữ liệu để hoàn thành công việc và chứng minh kết quả không? | Thiếu thông tin, xử lý sai, phải thu thập lại. |
| **Relevant — liên quan** | Mỗi trường có liên hệ trực tiếp và có thể giải thích với mục đích không? | Thu thập thông tin không phục vụ hoạt động đã nêu. |
| **Limited to what is necessary — giới hạn ở mức cần thiết** | Có thể đạt cùng mục tiêu bằng ít trường hơn, ít chi tiết hơn, ít người nhận hơn hoặc thời gian ngắn hơn không? | Tạo bản sao, chia sẻ hoặc giữ dữ liệu quá mức. |

Ví dụ, để gửi một sản phẩm vật lý, hệ thống thường cần thông tin điểm giao và người nhận. Việc thêm ngày sinh hoặc số giấy tờ tùy thân chỉ vì biểu mẫu đăng ký đã có các trường đó không làm dữ liệu giao hàng trở nên “đủ” hơn. Ngược lại, nếu thiếu địa chỉ cần thiết để định tuyến, hệ thống vẫn chưa có dữ liệu *đủ* dù số trường thu thập rất ít.

**Dữ liệu đủ không có nghĩa là thu thập càng nhiều càng an toàn.** Nó cũng không đồng nghĩa với *data quality* (chất lượng dữ liệu): một địa chỉ đầy đủ các thành phần nhưng sai thực tế là vấn đề **accuracy**; một địa chỉ đúng nhưng không đủ chi tiết để giao hàng là vấn đề **adequacy**. Hai vấn đề cần được kiểm soát song song.

### 1.1. “Đủ” luôn gắn với một mục đích cụ thể

Không có danh sách trường “luôn cần” cho mọi hệ thống. Cùng một thông tin có thể cần thiết trong quy trình này nhưng dư thừa trong quy trình khác:

- **Sản phẩm số:** Có thể gửi đường dẫn nhận hàng qua email hoặc tài khoản, không nhất thiết phải có địa chỉ nhận hàng vật lý.
- **Giao hàng vật lý:** Cần dữ liệu để giao đúng nơi; số điện thoại chỉ được yêu cầu khi phương thức giao nhận thực sự cần kênh liên lạc đó hoặc có căn cứ vận hành cụ thể.
- **Kiểm tra điều kiện độ tuổi:** Kết quả “đủ tuổi/không đủ tuổi” có thể là đủ cho một quyết định. Ngày sinh chính xác hoặc bản chụp giấy tờ chỉ phù hợp khi quy trình xác minh hay nghĩa vụ áp dụng thực sự đòi hỏi.
- **Định danh theo nghĩa vụ chuyên ngành:** Một quy trình được điều chỉnh bởi yêu cầu xác minh danh tính có thể cần nhiều bằng chứng hơn đăng ký tài khoản thông thường. Sự cần thiết phải được ghi rõ cho chính quy trình đó.

Một nguyên tắc thực hành tốt là: **nêu được quyết định hoặc hành động cần thực hiện trước khi nêu tên trường dữ liệu cần lấy**.

## 2. Mô hình đánh giá tính đầy đủ

Xét mục đích xử lý `P` và tập dữ liệu `D`. `D` được xem là *đủ* cho `P` khi nó đáp ứng các điều kiện nghiệp vụ và nghĩa vụ áp dụng của `P` trong những tình huống đã xác định. Sau đó, phải tiếp tục đánh giá liệu `D` có chứa thuộc tính không liên quan, độ chi tiết quá mức hoặc dữ liệu được giữ/chia sẻ không cần thiết hay không.

Có thể mô tả dưới dạng quy tắc thiết kế:

```text
Mục đích P + các điều kiện thực hiện P
    -> Thông tin bắt buộc để thực hiện P
    -> Biểu diễn ít nhạy cảm nhất vẫn đáp ứng P
    -> Đúng thời điểm, đúng người nhận, đúng thời hạn
    -> Thử nghiệm: P có hoạt động chính xác và an toàn không?
```

Để một trường dữ liệu được đưa vào thiết kế, hãy trả lời đủ sáu câu hỏi:

1. **Mục đích:** Hoạt động hoặc quyết định cụ thể nào cần trường này?
2. **Tính cần thiết:** Nếu bỏ trường này, quy trình sẽ thất bại trong trường hợp hợp lệ nào? Có cách khác ít xâm lấn hơn không?
3. **Mức chi tiết:** Cần giá trị gốc, một khoảng giá trị, cờ có/không, mã tham chiếu hay số liệu tổng hợp?
4. **Thời điểm:** Cần ngay khi tạo tài khoản, lúc phát sinh giao dịch hay chỉ khi xảy ra ngoại lệ?
5. **Phạm vi tiếp cận:** Bộ phận, dịch vụ hoặc đối tác nào thật sự cần xem thông tin, và xem ở dạng nào?
6. **Vòng đời:** Khi nào mục đích kết thúc, có nghĩa vụ lưu giữ khác không, và cơ chế xóa hoặc giảm chi tiết là gì?

Chỉ có lý do “có thể hữu ích về sau” chưa xác định được mục đích đủ cụ thể. Nếu xuất hiện mục đích mới, hãy đánh giá lại trước khi dùng hoặc thu thập thêm.

### 2.1. Trường dữ liệu, bản ghi và tập dữ liệu

Adequacy cần được xét ở nhiều cấp, vì chỉ kiểm tra số lượng cột sẽ bỏ sót các vấn đề thực tế:

| Cấp độ | Câu hỏi | Ví dụ điều chỉnh |
| --- | --- | --- |
| **Thuộc tính** | Có cần số giấy tờ hay chỉ cần mã khách hàng nội bộ? | Dùng mã tham chiếu khi nghiệp vụ không cần giấy tờ. |
| **Độ chi tiết** | Cần tọa độ GPS chính xác hay chỉ cần tỉnh/thành? | Chỉ lưu vùng địa lý cho thống kê theo vùng. |
| **Số lượng bản ghi** | Cần toàn bộ lịch sử hay một khoảng thời gian? | Truy vấn theo kỳ cần thiết thay vì tải toàn bộ lịch sử. |
| **Thời điểm** | Có cần hỏi người dùng ngay bây giờ? | Chỉ hỏi địa chỉ khi bắt đầu giao hàng. |
| **Người nhận** | Đối tác cần hồ sơ đầy đủ hay một phần dữ liệu? | Gửi thông tin giao nhận thay vì toàn bộ hồ sơ khách hàng. |
| **Thời gian lưu** | Sau khi hoàn tất xử lý còn cần giá trị gốc không? | Xóa/ẩn giá trị thô khi hết thời hạn đã xác định, xét các ngoại lệ hợp lệ. |

“Đủ” có thể thay đổi theo **giai đoạn**. Địa chỉ là cần thiết cho dịch vụ giao hàng khi đang giao; sau khi hoàn thành và kết thúc các nhu cầu xử lý hợp lệ, hệ thống có thể chỉ cần mã đơn, trạng thái và bằng chứng giao hàng ở mức phù hợp.

## 3. Ví dụ xuyên suốt: Đơn hàng và giao hàng

Giả sử một nền tảng bán hàng cần tạo yêu cầu giao hàng cho đơn đặt mua sản phẩm vật lý. Mục đích được viết cụ thể là:

> “Chuyển kiện hàng đến đúng điểm nhận, cho phép đơn vị vận chuyển liên hệ khi việc giao hàng phát sinh trở ngại và cung cấp trạng thái giao hàng cho khách.”

Thiết kế chỉ xét dữ liệu cần để thực hiện mục đích này. Hệ thống thanh toán, chăm sóc khách hàng và phân tích hành vi có mục đích riêng, phải có bảng đánh giá riêng.

### 3.1. Lập ma trận quyết định theo trường

| Dữ liệu đề xuất | Đánh giá cho mục đích giao hàng | Lý do và hướng xử lý |
| --- | --- | --- |
| Mã đơn hàng tham chiếu | **Cần** | Gắn trạng thái giao nhận với đơn; không bắt buộc gửi toàn bộ thông tin mua sắm. |
| Tên người nhận | **Thường cần** | Hỗ trợ bàn giao; giới hạn cho bên vận chuyển thực hiện đơn. |
| Địa chỉ nhận hàng | **Cần với mức chi tiết phù hợp** | Đủ để định tuyến và giao đúng; cấu trúc địa chỉ tùy vùng và phương thức giao. |
| Kênh liên hệ giao hàng | **Có điều kiện** | Chỉ lấy hoặc chuyển tiếp số điện thoại nếu phương thức vận chuyển thực sự cần; có thể có cách liên hệ trung gian. |
| Danh mục sản phẩm chi tiết | **Thường không cần toàn bộ** | Chỉ gửi thông tin vận chuyển cần thiết như loại kiện, kích thước hoặc ràng buộc xử lý hàng hóa. |
| Ngày sinh | **Không cần trong tình huống thông thường** | Chỉ xem xét khi có yêu cầu giao hàng chuyên biệt, được giải thích và kiểm chứng. |
| Số giấy tờ tùy thân | **Không cần trong tình huống thông thường** | Nếu nghiệp vụ hoặc nghĩa vụ xác minh riêng đòi hỏi, phải thiết kế trường hợp ngoại lệ riêng. |
| Lịch sử duyệt web | **Không liên quan** | Không sử dụng làm đầu vào cho tác vụ giao hàng. |

Những đánh giá này **không phải danh mục bắt buộc cho mọi doanh nghiệp**. Chúng là ví dụ cách lập luận: mỗi trường cần một mục đích, điều kiện cần và hình thức xử lý có thể kiểm tra.

### 3.2. Giới hạn dữ liệu trong API

Đây là ví dụ một payload phục vụ giao hàng, sử dụng hoàn toàn dữ liệu giả:

```json
{
  "orderRef": "ORDER-DEMO-001",
  "recipient": {
    "name": "Nguoi Nhan Mau",
    "deliveryAddress": "Dia chi giao hang gia lap"
  },
  "deliveryContact": {
    "channel": "phone",
    "value": "<SO_DIEN_THOAI_GIA_LAP>"
  }
}
```

`deliveryContact` là dữ liệu **có điều kiện**. Nếu bên vận chuyển có thể thông báo qua nền tảng hoặc không cần liên lạc trực tiếp, hãy bỏ hẳn khối này trong request. Nếu họ cần số điện thoại, chỉ chuyển cho đúng dịch vụ và đúng giai đoạn. Mã đơn tham chiếu cũng nên hạn chế khả năng suy đoán hay tra cứu trái phép; sử dụng mã tham chiếu không tự động mang lại ẩn danh.

Thay vì gửi mọi cột của hồ sơ khách hàng sang dịch vụ vận chuyển, lớp ứng dụng nên tạo một **projection** rõ ràng:

```sql
-- Ví dụ khái niệm: chỉ lấy các trường phục vụ tạo yêu cầu giao hàng.
SELECT order_ref, recipient_name, delivery_address
FROM shipping_orders
WHERE order_ref = :order_ref;
```

Việc truy vấn rõ các cột làm tập dữ liệu được truyền dễ rà soát hơn so với truy vấn mọi cột. Tuy nhiên, `SELECT` ít cột **chưa đủ** nếu dữ liệu vẫn bị đẩy toàn bộ vào log, hàng đợi thông điệp, hệ thống kiểm thử hoặc bảng phân tích.

### 3.3. Xác định thiếu dữ liệu và thừa dữ liệu bằng tình huống

| Tình huống | Chẩn đoán | Cách sửa |
| --- | --- | --- |
| Địa chỉ chỉ có tên thành phố, bên giao hàng không xác định được điểm nhận | **Chưa đủ** | Bổ sung thành phần địa chỉ thực sự cần cho tuyến giao cụ thể. |
| Form giao hàng buộc nhập ngày sinh cho mọi đơn | **Không liên quan/quá mức** | Bỏ trường khỏi quy trình thường; mở luồng riêng nếu có căn cứ cho hàng hóa đặc thù. |
| Dịch vụ vận chuyển nhận cả lịch sử mua hàng | **Vượt phạm vi chia sẻ** | Chỉ truyền thông tin giao nhận và yêu cầu xử lý kiện hàng. |
| Log lưu nguyên tên, địa chỉ và điện thoại cho mỗi lần gọi API | **Sao chép quá mức** | Chỉ log mã tương quan, mã lỗi, thời điểm; hạn chế hoặc che các giá trị cá nhân. |
| Dữ liệu địa chỉ được giữ vô hạn vì “biết đâu cần tra cứu” | **Vượt nhu cầu lưu giữ** | Xác định lịch giữ theo mục đích, nghĩa vụ và cơ chế xóa/giảm chi tiết. |

## 4. Từ nguyên tắc đến thiết kế hệ thống

### 4.1. Lập bản kiểm kê dữ liệu có thể giải trình

Với mỗi trường dữ liệu được đề xuất, ghi lại tối thiểu các thuộc tính dưới đây trong tài liệu thiết kế hoặc data catalog:

| Thuộc tính kiểm kê | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `field` và nguồn | Dữ liệu đến từ đâu, có phải bản sao không? | `shipping_orders.delivery_address` từ thông tin nhận hàng. |
| `purpose` | Mục đích đủ cụ thể | Giao kiện hàng của đơn hiện tại. |
| `necessity` | Điều gì xảy ra nếu không có dữ liệu? | Không xác định được điểm giao. |
| `granularity` | Độ chi tiết tối thiểu | Địa chỉ đủ cho đơn vị giao nhận trong khu vực. |
| `classification` | Nhãn nhạy cảm theo chính sách nội bộ | Dữ liệu cá nhân, hạn chế truy cập. |
| `access/recipient` | Ai được sử dụng, ở dạng nào? | Dịch vụ giao hàng được cấp quyền theo đơn. |
| `collection_trigger` | Khi nào cần thu thập? | Khi người mua yêu cầu giao hàng. |
| `retention/deletion` | Điều kiện giữ, xóa, ẩn hoặc tổng hợp | Theo vòng đời giao nhận và các nghĩa vụ áp dụng. |
| `owner/review` | Người chịu trách nhiệm và điểm đánh giá lại | Chủ quy trình giao hàng, khi thay đổi đối tác. |

**Phân loại nhạy cảm** và **tính đầy đủ** là hai chiều đánh giá khác nhau: một trường có thể thực sự cần nhưng nhạy cảm cao, do đó cần quyền truy cập và biện pháp bảo vệ mạnh hơn. Ngược lại, một trường ít nhạy cảm cũng không được thu thập mặc định nếu không liên quan đến mục đích.

### 4.2. Thu thập dần theo nhu cầu (*progressive collection*)

Chia dữ liệu theo thời điểm sử dụng thay vì lấy tất cả ngay lần đầu:

1. **Đăng ký tài khoản:** Chỉ lấy thông tin cần để tạo và bảo vệ tài khoản theo phương thức đăng ký đã chọn.
2. **Tạo đơn giao hàng:** Yêu cầu thông tin người nhận và điểm giao ở mức cần thiết.
3. **Phát sinh ngoại lệ:** Chỉ bổ sung bằng chứng hoặc phương thức liên hệ khi có tình huống được xác định và có căn cứ phù hợp.
4. **Kết thúc xử lý:** Giảm phạm vi truy cập, xóa dữ liệu thô hoặc áp dụng chính sách giữ dữ liệu đã xác lập.

Không nên biến các trường *có thể cần trong trường hợp hiếm* thành trường bắt buộc cho **mọi** người dùng. Tuy nhiên, thu thập dần cũng cần thiết kế trải nghiệm rõ ràng để không làm gián đoạn tác vụ và không tạo ra các yêu cầu dữ liệu bất ngờ.

### 4.3. Chọn biểu diễn ít dữ liệu hơn nhưng vẫn đủ

| Nhu cầu đã xác định | Biểu diễn có thể đủ | Khi nào cần xem xét dữ liệu chi tiết hơn? |
| --- | --- | --- |
| Kiểm tra có đạt ngưỡng tuổi | Cờ `age_eligible` có nguồn xác minh đáng tin cậy | Khi quy trình bắt buộc xác minh ngày sinh hoặc chứng cứ cụ thể. |
| Báo cáo số lượng khách theo vùng | Số liệu tổng hợp theo vùng | Khi thống kê cần độ chính xác cao hơn có căn cứ rõ ràng. |
| Theo dõi trạng thái đơn | Mã đơn và trạng thái | Khi xử lý sự cố giao hàng cần thông tin bổ sung. |
| Phân quyền ứng dụng | Vai trò và quyền được gán | Khi một quyết định truy cập cụ thể yêu cầu thêm thuộc tính. |
| Đối soát với đối tác | Mã tham chiếu giao dịch và số tiền cần đối soát | Khi có sai lệch hợp lệ phải điều tra theo quyền hạn. |

Lưu ý: **hash, token, mã định danh giả hoặc dữ liệu được che một phần không mặc nhiên là dữ liệu ẩn danh**. Nếu vẫn có thể liên kết với một cá nhân bằng khóa, bảng ánh xạ hoặc dữ liệu bổ sung, vẫn phải quản lý chúng theo mức độ rủi ro tương ứng. Việc chuyển sang dữ liệu tổng hợp cũng cần kiểm tra nguy cơ suy ra cá nhân từ nhóm quá nhỏ.

### 4.4. Áp dụng quy tắc theo ranh giới thành phần

Một hệ thống có thể cần dữ liệu đầy đủ tại một điểm xử lý nhưng thành phần phía sau chỉ cần kết quả. Có thể tổ chức luồng như sau:

```mermaid
flowchart LR
    U[Người dùng] --> A[Ứng dụng: kiểm tra mục đích và dữ liệu đầu vào]
    A --> D[(Kho dữ liệu có kiểm soát)]
    A --> P[Đơn vị giao hàng: tập trường cần thiết]
    P --> E[Trạng thái và mã tham chiếu]
    E --> A
    A --> L[Log: mã tương quan, sự kiện, lỗi đã lọc]
```

Trong thiết kế này, mỗi mũi tên phải trả lời được: **dữ liệu nào đi qua, bên nhận cần nó để làm gì, ai được phép xem, giữ bao lâu và kiểm tra thế nào?** Có thể áp dụng quyền truy cập tối thiểu, lọc field ở API gateway/service, phân quyền theo mục đích, mã hóa phù hợp, kiểm toán truy cập và chính sách xóa ở từng nơi nhận.

## 5. Adequacy trong toàn bộ vòng đời dữ liệu

Tối thiểu hóa không dừng tại biểu mẫu thu thập. Các đường dữ liệu “phụ” có thể vô tình tạo ra bản sao còn chi tiết hơn hệ thống chính.

| Vị trí trong vòng đời | Dấu hiệu vượt mức cần thiết | Kiểm soát đề xuất |
| --- | --- | --- |
| **Biểu mẫu và API** | Trường bắt buộc không có lý do; server chấp nhận tùy ý các trường lạ | Thiết kế schema theo mục đích, loại bỏ trường thừa; kiểm tra đầu vào phía server. |
| **Cơ sở dữ liệu** | Bản sao của thông tin định danh ở nhiều bảng | Chuẩn hóa hoặc dùng tham chiếu có kiểm soát; giới hạn cột truy vấn. |
| **Service và event bus** | Event chứa toàn bộ object người dùng | Dùng sự kiện có schema riêng chỉ mang dữ liệu người nhận cần. |
| **Log và telemetry** | Ghi request/response thô, token, địa chỉ, nội dung nhạy cảm | Lọc và masking trước ghi; giới hạn quyền xem và thời gian lưu log. |
| **Phân tích và báo cáo** | Phân phối dữ liệu dòng chi tiết dù chỉ cần thống kê | Tổng hợp, giảm độ chi tiết, hạn chế trích xuất. |
| **Môi trường thử nghiệm** | Sao chép toàn bộ dữ liệu khách hàng thật sang dev/test | Ưu tiên dữ liệu tổng hợp hoặc dữ liệu giả lập; nếu phải dùng bản sao, kiểm soát và làm giảm định danh phù hợp. |
| **Bản sao lưu** | Giữ bản sao vượt thời hạn, phục hồi làm sống lại dữ liệu cần xóa | Có lịch hết hạn backup, phạm vi truy cập, thủ tục xử lý dữ liệu sau restore. |
| **Đối tác bên ngoài** | Chuyển nguyên hồ sơ, không giới hạn mục đích nhận | Hợp đồng/quy tắc chia sẻ, tập trường tối thiểu, kiểm soát tiếp nhận và xóa. |
| **Kết thúc mục đích** | Dữ liệu tồn tại vô thời hạn dù không còn nhiệm vụ xử lý hợp lệ | Lịch giữ, xóa/ẩn/tổng hợp và bằng chứng thực hiện; xét các nghĩa vụ lưu giữ còn hiệu lực. |

Ví dụ, đội hỗ trợ chỉ cần `orderRef`, loại lỗi và trạng thái để bắt đầu tra cứu. Khi phát sinh tranh chấp giao nhận, nhân viên được phân quyền mới truy cập phần địa chỉ liên quan. Cách này vẫn cung cấp **đủ dữ liệu đúng lúc** nhưng tránh mở toàn bộ hồ sơ từ đầu.

### 5.1. Masking có giúp giảm thu thập không?

Masking che giá trị hiển thị, chẳng hạn `***1234`, hữu ích khi người xem không cần toàn bộ thông tin. Nhưng masking ở giao diện **không giải quyết việc hệ thống đã thu thập hay lưu trữ dữ liệu thô quá mức**. Cần ưu tiên loại bỏ trường không cần từ nguồn, sau đó mới áp dụng masking/giới hạn quyền truy cập đối với trường thực sự phải có.

### 5.2. Giữ dữ liệu bao lâu là đủ?

Không có một số ngày phù hợp cho mọi loại dữ liệu. Thời hạn cần dựa trên thời điểm kết thúc mục đích, nghĩa vụ áp dụng, khả năng xử lý yêu cầu hợp lệ và nhu cầu bảo vệ quyền lợi liên quan. Mỗi nhóm dữ liệu nên có điểm bắt đầu tính thời hạn, điều kiện gia hạn, chủ sở hữu và cách xóa/ẩn sau khi hết hạn.

Khi xóa dữ liệu ở hệ thống chính, cần xét cả cache, chỉ mục tìm kiếm, event lưu lâu, kho phân tích, log, bản sao kiểm thử và backup. Không phải mọi hệ thống có thể sửa tức thì một bản backup bất biến; khi đó cần chính sách vòng đời backup, hạn chế sử dụng và quy trình tránh tái đưa dữ liệu đã hết hạn vào môi trường hoạt động sau phục hồi.

## 6. Các nhầm lẫn thường gặp

**Nhầm lẫn 1 — “Càng ít dữ liệu càng đúng nguyên tắc.”**  
Nếu không đủ để giao hàng, hỗ trợ người dùng hoặc đáp ứng yêu cầu hợp lệ, giải pháp đã thiếu tính đầy đủ. Hãy xác nhận các ca sử dụng hợp lệ và tình huống lỗi trước khi giảm dữ liệu.

**Nhầm lẫn 2 — “Người dùng đồng ý thì có thể thu thập mọi thứ.”**  
Việc có căn cứ xử lý hoặc sự đồng ý không tự nó giải thích sự cần thiết của từng trường đối với mục đích đã nêu. Vẫn cần kiểm tra tính liên quan và giới hạn ở mức cần thiết.

**Nhầm lẫn 3 — “Cần cho một bộ phận nghĩa là mọi bộ phận đều cần.”**  
Một hệ thống định danh có thể cần bằng chứng chi tiết nhưng dịch vụ phân tích tỷ lệ đăng nhập chỉ cần sự kiện và số liệu tổng hợp. Xem xét nhu cầu tại từng ranh giới chia sẻ.

**Nhầm lẫn 4 — “Ẩn thông tin trên UI là đã tối thiểu hóa.”**  
Giá trị gốc có thể vẫn hiện trong payload, log, debug trace hoặc snapshot. Phải kiểm tra dòng dữ liệu thực tế và các bản sao.

**Nhầm lẫn 5 — “Dữ liệu đã từng cần thì sẽ luôn cần.”**  
Yêu cầu thay đổi theo trạng thái xử lý, đối tác, tính năng và thời hạn lưu. Định kỳ đánh giá lại sự cần thiết; chỉ duy trì những ngoại lệ có căn cứ và chủ sở hữu.

## 7. Cách thực hiện một buổi rà soát Adequate data

Một buổi rà soát hiệu quả nên có chủ quy trình nghiệp vụ, người thiết kế dữ liệu, kỹ sư hệ thống và bên phụ trách quyền riêng tư/bảo mật theo mô hình tổ chức. Có thể dùng trình tự sau:

1. **Khóa phạm vi:** Viết thành một câu mục đích, tác nhân, đầu ra, trường hợp thường và ngoại lệ.
2. **Liệt kê quyết định:** Xác định từng quyết định, hành động hoặc bằng chứng tối thiểu cần có.
3. **Lập danh sách trường:** Ghi cả dữ liệu suy ra, dữ liệu từ bên thứ ba và bản sao, không chỉ các trường người dùng nhập.
4. **Thử loại từng trường:** Nếu bỏ một trường mà mục đích vẫn đạt với chất lượng chấp nhận được, đánh dấu để loại bỏ hoặc thay bằng dạng ít chi tiết hơn.
5. **Thử các ca thiếu:** Kiểm tra đường đi hợp lệ khi giá trị bị thiếu, sai, chỉ có một phần hoặc người dùng dùng phương thức thay thế.
6. **Xét thời điểm và người nhận:** Hoãn thu thập tới lúc cần và chỉ chuyển tập dữ liệu đủ cho bên nhận.
7. **Thiết lập bảo vệ:** Phân loại nhạy cảm, phân quyền, masking, log filtering, cơ chế truy cập khẩn cấp có kiểm soát nếu thực sự cần.
8. **Chốt vòng đời:** Quy định điều kiện giữ, xóa/ẩn/tổng hợp và xử lý các bản sao tại mọi hệ thống liên quan.
9. **Lưu quyết định:** Ghi lý do, chủ sở hữu, rủi ro còn lại và điều kiện cần xem xét lại.
10. **Kiểm tra khi thay đổi:** Rà soát lại khi mở rộng mục đích, thêm trường, kết nối đối tác, thay đổi nguồn dữ liệu hoặc nghĩa vụ xử lý.

### 7.1. Tiêu chí chấp nhận có thể kiểm tra

| Tiêu chí | Minh chứng nên có |
| --- | --- |
| Mỗi trường được thu thập có mục đích và lý do cụ thể | Ma trận field → purpose → necessity có chủ sở hữu. |
| Thiếu trường quan trọng gây ra hành vi được thiết kế trước | Kiểm thử ca thiếu và ca ngoại lệ cho các thao tác quan trọng. |
| Payload đến từng thành phần chỉ chứa các trường được duyệt | API schema, hợp đồng sự kiện, kiểm thử rò rỉ dữ liệu vào log. |
| Người nhận không mặc nhiên thấy dữ liệu ngoài phạm vi | Ma trận quyền, kiểm thử phân quyền và kiểm tra cấu hình xuất dữ liệu. |
| Thời hạn giữ và hành động kết thúc được thực thi | Quy tắc retention, kết quả chạy tác vụ xóa, nhật ký kiểm tra. |
| Phát sinh mục đích mới sẽ kích hoạt xem xét lại | Quy trình đánh giá thay đổi, người phê duyệt và lịch sử quyết định. |

Có thể theo dõi các chỉ số như **tỷ lệ trường có lý do được ghi nhận**, **số trường dư thừa được loại bỏ**, **số nơi nhận bản sao**, **số trường nhạy cảm xuất hiện trong log** và **số bản ghi quá hạn giữ**. Chỉ số cần được đọc cùng tỷ lệ hoàn thành nghiệp vụ, tỷ lệ lỗi do thiếu dữ liệu và phản hồi của người dùng; không nên tối ưu việc giảm số trường một cách cơ học.

## 8. Bài tập tình huống có lời giải

Một ứng dụng quản lý sự kiện muốn hiển thị thống kê “bao nhiêu người tham gia thuộc mỗi nhóm tuổi”. Nhóm phát triển đề xuất thu thập ngày sinh, họ tên, địa chỉ cư trú và ảnh giấy tờ của tất cả người tham gia, rồi xuất danh sách đầy đủ sang hệ thống báo cáo.

**Cách phân tích:**

- **Mục đích trực tiếp:** Đếm người theo nhóm tuổi, không phải xác minh danh tính từng người.
- **Dữ liệu có thể đủ:** Nhóm tuổi hoặc năm sinh được xử lý thành nhóm phù hợp, cùng một mã bản ghi cần thiết để tránh đếm trùng. Cần đánh giá độ tin cậy nguồn và độ rộng các nhóm tuổi theo mục tiêu thống kê.
- **Dữ liệu khó giải thích:** Địa chỉ, ảnh giấy tờ và họ tên không trực tiếp phục vụ việc đếm theo nhóm tuổi. Không thu thập các trường đó chỉ dựa trên yêu cầu thống kê này.
- **Phạm vi chia sẻ:** Hệ thống báo cáo thường chỉ cần số lượng theo nhóm, có biện pháp tránh công bố nhóm quá nhỏ khiến cá nhân bị suy ra.
- **Ngoại lệ:** Nếu sự kiện có quy trình xác minh độ tuổi riêng theo quy định hoặc yêu cầu an toàn hợp lệ, phải mô tả thành **mục đích riêng**, chứng minh dữ liệu và bằng chứng thực sự cần, giới hạn người truy cập và thời hạn giữ.

Bài học là **mỗi trường phải đủ cho một quyết định xác định; mỗi quyết định chỉ nên yêu cầu mức dữ liệu vừa đủ**. Dữ liệu cần thiết ở bước xác minh không mặc nhiên được quyền chuyển sang bước thống kê.

## 9. Ghi nhớ khi thiết kế

**Adequate** trả lời câu hỏi “có đủ để làm đúng việc cần làm không?”. **Relevant** trả lời “có thực sự phục vụ việc ấy không?”. **Limited to what is necessary** yêu cầu “có thể đạt mục đích với ít dữ liệu hơn ở bất kỳ khâu nào không?”. Ba yêu cầu được áp dụng cùng nhau cho từng mục đích và từng chặng trong vòng đời dữ liệu.

Đối với bài toán phân loại và tối thiểu hóa dữ liệu, kết quả cần đạt không chỉ là biểu mẫu ít trường hơn: đó là **một dòng dữ liệu có thể giải thích được**, nơi mục đích, mức chi tiết, quyền truy cập, phạm vi chia sẻ và thời hạn lưu giữ đều được xác định và kiểm chứng.
