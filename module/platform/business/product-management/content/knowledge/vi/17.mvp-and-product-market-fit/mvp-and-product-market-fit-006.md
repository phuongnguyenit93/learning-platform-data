# Lập kế hoạch hỗ trợ thủ công cho những phần chưa tự động hóa

> **Trọng tâm bài học:** Thiết kế phần hỗ trợ thủ công của MVP thành một luồng có đầu vào, đầu ra, chủ sở hữu và giới hạn nhận việc rõ ràng để vẫn kiểm chứng được giá trị sản phẩm. **Nguyên tắc cốt lõi:** Chỉ hứa mức phục vụ trong sức chứa đã tính, không đoán dữ liệu thay khách và luôn ghi nhận cả công sức con người lẫn kết quả khách nhận được.

## Mục tiêu học tập

Sau bài học, người học cần có thể:

- Chọn phần được làm thủ công và phần phải có kiểm soát ngay từ đầu.
- Mô tả luồng xử lý, người chịu trách nhiệm, thời hạn và cách chuyển cấp.
- Tính sức chứa, đặt giới hạn nhận việc và dự trù thời điểm nhu cầu tăng.
- Phân biệt giá trị của sản phẩm với giá trị do người hỗ trợ tạo thêm.
- Chọn việc nên tự động hóa tiếp theo dựa trên dữ liệu thay vì cảm giác bận rộn.

## Vì sao hỗ trợ thủ công là một phần của thiết kế MVP?

Một MVP không nhất thiết phải tự động hóa toàn bộ hành trình. Nhóm có thể để con người phân loại yêu cầu, chuẩn hóa dữ liệu hoặc chuẩn bị kết quả ở phía sau, miễn là cách vận hành này giúp kiểm chứng một giả thuyết sản phẩm rõ ràng và không gây rủi ro không chấp nhận được.

Ví dụ, trước khi xây bộ máy tự động chuyển bảng hàng của nhà cung cấp thành phiếu nhập nháp, nhóm có thể nhận bảng tính, nhờ nhân sự chuẩn hóa rồi trả bản xem trước cho cửa hàng duyệt. Điều cần học trước là: cửa hàng có thực sự cần kết quả này, có dùng lại và có sẵn sàng trả tiền cho giá trị nhận được không?

Tuy nhiên, “có người xử lý phía sau” không đồng nghĩa với “gặp gì giải quyết nấy”. Thiếu kế hoạch hỗ trợ có thể làm MVP thất bại vì thời gian chờ, sai sót hoặc quá tải, dù nhu cầu của khách là có thật. Ngược lại, người hỗ trợ quá giỏi có thể che lấp một trải nghiệm sản phẩm kém và khiến nhóm tưởng rằng đã đạt độ phù hợp sản phẩm với thị trường.

**Mục tiêu của kế hoạch hỗ trợ thủ công** là cung cấp được giá trị cốt lõi một cách kiểm soát, đồng thời nhìn thấy rõ chi phí, giới hạn và bằng chứng học được. Hỗ trợ thủ công là một lựa chọn triển khai, không phải bằng chứng tự thân rằng MVP hiệu quả hay đã đạt product-market fit.

## 1. Bắt đầu từ giả thuyết cần học, không bắt đầu từ danh sách việc thiếu

Một danh sách chức năng chưa xây không đủ để lập kế hoạch hỗ trợ. Trước tiên, hãy viết ba câu:

1. **Người dùng nào đang gặp vấn đề gì?**
2. **Kết quả nhỏ nhất nào đủ giúp họ giải quyết vấn đề đó?**
3. **Nếu dùng hỗ trợ thủ công, chúng ta vẫn kiểm chứng được điều gì và chưa kiểm chứng được điều gì?**

### Tình huống xuyên suốt: NhậpHàng Nhẹ

NhậpHàng Nhẹ là một MVP giả định dành cho cửa hàng nhỏ. Chủ cửa hàng thường phải nhập lại các dòng hàng từ bảng tính của nhà cung cấp vào hệ thống quản lý kho. MVP cho phép họ gửi bảng tính và nhận phiếu nhập nháp đã chuẩn hóa để tự kiểm tra, phê duyệt.

Giả thuyết trọng tâm:

> Các cửa hàng thường nhận bảng hàng theo mẫu lặp lại sẽ quay lại dùng dịch vụ nếu việc tạo phiếu nhập nháp làm giảm đáng kể thời gian tự nhập và sửa dữ liệu của họ.

Trong giai đoạn đầu, nhân sự vận hành đọc bảng tính và chuẩn hóa các dòng hàng. Sản phẩm chưa tự động nhận diện mọi mẫu tệp.

| Nội dung | Có thể học qua cách làm này | Chưa thể kết luận |
|---|---|---|
| Mức độ cần thiết | Khách có gửi dữ liệu thật và dùng kết quả không | Toàn bộ thị trường có cùng nhu cầu |
| Tần suất sử dụng | Khách có quay lại khi phát sinh đợt nhập mới không | Khách sẽ dùng hằng ngày nếu nghiệp vụ chỉ xảy ra hằng tuần |
| Giá trị đầu ra | Phiếu nháp có giảm công việc của khách không | Thuật toán tương lai sẽ tạo kết quả cùng chất lượng |
| Khả năng chi trả | Khách có chấp nhận mức phí đã thông báo không | Giá đó đủ tạo lợi nhuận khi mở rộng |
| Vận hành | Có những mẫu tệp, lỗi và ngoại lệ nào | Hệ thống tự động đã có khả năng xử lý ở quy mô lớn |

Phạm vi này giúp nhóm tránh xây sớm một bộ xử lý phức tạp. Nó cũng ngăn việc lấy lời khen dành cho một nhân sự tận tâm làm bằng chứng cho chất lượng của phần mềm chưa tồn tại.

## 2. Vẽ ranh giới giữa sản phẩm, con người và người dùng

### 2.1. Tách luồng nhìn thấy và luồng phía sau

Với mỗi bước trong hành trình, ghi cả điều người dùng nhìn thấy và công việc phía sau. Bản mô tả này có thể đơn giản như một bảng; chưa cần một công cụ quản trị quy trình lớn.

| Bước | Người dùng nhìn thấy | Việc thủ công phía sau | Điều kiện hoàn thành |
|---|---|---|---|
| Gửi yêu cầu | Biểu mẫu tải tệp, phạm vi hỗ trợ và thời gian dự kiến | Kiểm tra tệp có thuộc phạm vi thí điểm | Tệp đọc được, đủ trường bắt buộc |
| Nhận xử lý | Mã yêu cầu và trạng thái | Xếp hàng, gán người phụ trách | Có người chịu trách nhiệm và hạn xử lý |
| Chuẩn hóa | Trạng thái đang xử lý | Đối chiếu mã hàng, số lượng, đơn vị tính | Các dòng rõ nghĩa được chuyển sang bản nháp |
| Làm rõ | Câu hỏi cụ thể về dòng chưa rõ | Ghi vấn đề, chờ khách trả lời | Không còn điểm phải đoán |
| Giao bản nháp | Bản xem trước, các điểm cần chú ý | Tự kiểm tra hoặc kiểm tra chéo theo quy tắc | Có thể truy vết về dữ liệu nguồn |
| Phê duyệt | Chấp nhận hoặc yêu cầu sửa | Ghi nhận phản hồi và sửa đúng phạm vi | Khách xác nhận hoặc yêu cầu được đóng với lý do |

Trong ví dụ này, hỗ trợ chỉ tạo **bản nháp**. Hỗ trợ không tự ý ghi tăng tồn kho, thay giá, đặt hàng hay thực hiện thanh toán. Việc để khách phê duyệt là một ranh giới sản phẩm quan trọng, không phải một bước thừa để cắt bỏ cho nhanh.

### 2.2. Chọn đúng kiểu hỗ trợ

Có thể sử dụng ba cách, nhưng cần ghi rõ đang dùng cách nào:

- **Hỗ trợ có tương tác trực tiếp:** nhân sự hướng dẫn khách trong từng yêu cầu. Phù hợp khi cần hiểu sâu hành vi, nhưng giá trị nhận được có thể phụ thuộc nhiều vào người hướng dẫn.
- **Xử lý thủ công phía sau giao diện:** khách tự gửi yêu cầu và nhận kết quả; con người làm một phần công việc ở hậu trường. Phù hợp để kiểm chứng hành trình và chất lượng đầu ra trước khi xây tự động hóa.
- **Hỗ trợ ngoại lệ:** luồng thông thường đã hoạt động, con người chỉ xử lý trường hợp không đủ tin cậy hoặc nằm ngoài quy tắc.

Không cần công bố mọi thao tác nội bộ, nhưng không được làm người dùng hiểu sai về điều ảnh hưởng đến quyết định của họ. Ví dụ, không quảng bá “xử lý hoàn toàn tự động, không ai xem dữ liệu” khi nhân sự đang mở tệp của khách. Cần nói rõ việc nhân sự có thể xử lý dữ liệu, phạm vi sử dụng, thời gian phản hồi và các giới hạn liên quan trước khi nhận tệp.

### 2.3. Lập bảng phần chưa tự động hóa

Mỗi phần thủ công cần có lý do tồn tại và điều kiện xem xét lại.

| Công việc | Vì sao chưa tự động hóa? | Rủi ro chính | Kiểm soát tối thiểu | Tín hiệu xem xét tự động hóa |
|---|---|---|---|---|
| Nhận diện mẫu tệp | Chưa biết mẫu nào phổ biến | Nhận nhầm cột | Chỉ hỗ trợ các mẫu đã mô tả; kiểm tra bản xem trước | Một số mẫu chiếm phần lớn yêu cầu |
| Ghép tên với mã hàng | Cần hiểu cách khách đặt tên | Ghép sai sản phẩm | Không đoán khi có nhiều mã phù hợp; hỏi khách | Quy tắc ghép ổn định, có dữ liệu kiểm chứng |
| Kiểm tra số lượng, đơn vị | Tệp thường thiếu ngữ cảnh | Nhầm thùng với chiếc | Đánh dấu đơn vị chưa rõ, không tự quy đổi | Có quy tắc quy đổi được khách xác nhận |
| Gửi thông báo tiến độ | Số lượng còn ít | Quên hoặc báo trùng | Mẫu thông báo gắn với mã yêu cầu | Thông báo lặp lại, tốn thời gian đáng kể |
| Điều tra tệp lỗi | Ngoại lệ chưa rõ loại | Mất thời gian không giới hạn | Giới hạn thời gian điều tra và chuyển cấp | Một nhóm lỗi lặp lại đủ thường xuyên |

Không phải việc thủ công nào cũng cần tự động hóa. Một ngoại lệ hiếm có thể tiếp tục được con người xử lý nếu chi phí thấp, rủi ro được kiểm soát và không làm suy giảm lời hứa cốt lõi của sản phẩm.

## 3. Thiết kế luồng xử lý đủ rõ để bàn giao cho người khác

### 3.1. Mỗi yêu cầu cần một hồ sơ và một người chịu trách nhiệm

Hồ sơ tối thiểu nên có:

- Mã yêu cầu duy nhất và tài khoản gửi yêu cầu.
- Thời điểm gửi, thời điểm đủ dữ liệu, thời điểm nhận xử lý.
- Liên kết đến tệp trong nơi lưu trữ được phép sử dụng, không chép tệp vào mọi công cụ.
- Loại yêu cầu và mức độ phức tạp dự kiến.
- Người phụ trách, trạng thái hiện tại, hành động tiếp theo và hạn của hành động đó.
- Những điểm chưa rõ, câu trả lời đã được khách xác nhận.
- Kết quả đã giao, lần sửa và lý do đóng hoặc hủy.

Một yêu cầu không nên chỉ tồn tại trong tin nhắn riêng của một nhân sự. Nếu người đó nghỉ, người khác phải tiếp tục được mà không bắt khách kể lại từ đầu.

### 3.2. Dùng trạng thái có nghĩa vận hành

Một luồng đơn giản có thể là:

```mermaid
flowchart TD
    A["Mới gửi"] --> B["Kiểm tra đầu vào và ước lượng tải"]
    B --> C{"Đủ dữ liệu và trong sức chứa?"}
    C -->|Có| D["Đã nhận xử lý: gán chủ sở hữu và hạn"]
    C -->|Thiếu dữ liệu| E["Chờ khách bổ sung"]
    E --> B
    C -->|Ngoài phạm vi hoặc hết chỗ| F["Đề nghị lịch khác hoặc từ chối có lý do"]
    D --> G["Đang chuẩn hóa bản nháp"]
    G --> H{"Mã hàng và đơn vị đã rõ?"}
    H -->|Chưa| I["Dừng dòng mơ hồ, hỏi và lưu xác nhận"]
    I --> G
    H -->|Rồi| J["Kiểm tra chất lượng và phiên bản"]
    J -->|Đạt| K["Giao bản nháp cho khách duyệt"]
    J -->|Lỗi| G
    K -->|Xác nhận| L["Hoàn tất và ghi số liệu"]
    K -->|Yêu cầu sửa| G
    D -->|Khách hủy| M["Đóng có lý do và xử lý dữ liệu theo quy định"]
```

Với mỗi trạng thái, trả lời ba câu: ai được chuyển trạng thái, cần bằng chứng gì và bước tiếp theo thuộc về ai. “Đang xử lý” không nên là nơi chứa mọi yêu cầu chưa biết làm gì.

Không xóa lịch sử khi xử lý lại. Khi khách gửi lại tệp hoặc hệ thống nhận trùng, cần liên kết với yêu cầu cũ trước khi làm tiếp. Nếu một thao tác có thể thay đổi dữ liệu chính thức, phải có cách ngăn áp dụng cùng một kết quả hai lần; một ghi chú “nhớ đừng làm trùng” không đủ cho rủi ro này.

### 3.3. Viết hướng dẫn thao tác ngắn, có thể kiểm tra

Một hướng dẫn cho bước ghép mã hàng có thể gồm:

```text
Đầu vào:
- Tệp nguồn thuộc mẫu đã chấp nhận.
- Danh mục mã hàng được khách cung cấp hoặc cho phép truy cập.

Thực hiện:
1. Đối chiếu tên và các thuộc tính phân biệt của hàng hóa.
2. Giữ nguyên số lượng, giá trị và đơn vị từ nguồn khi chưa có xác nhận khác.
3. Nếu có nhiều mã phù hợp hoặc thiếu đơn vị: đánh dấu cần làm rõ.
4. Gửi câu hỏi chỉ rõ dòng, dữ liệu đang có và điều cần khách xác nhận.
5. Lưu câu trả lời gắn với yêu cầu trước khi cập nhật bản nháp.

Không được:
- Tự chọn mã gần giống để kịp hạn.
- Tự đổi đơn vị hoặc suy ra mức giá từ lần trước.
- Ghi thay đổi vào kho chính thức thay khách.

Đầu ra:
- Bản nháp đối chiếu được với nguồn.
- Danh sách điểm chưa xác nhận, nếu còn.
```

Hướng dẫn tốt không cố mô tả mọi tình huống trên đời. Nó giúp người xử lý nhận biết trường hợp thông thường, điểm phải dừng và người cần hỏi.

## 4. Đặt lời hứa dịch vụ phù hợp với sức chứa

### 4.1. Phân biệt thời gian thao tác và thời gian khách chờ

- **Thời gian thao tác:** tổng số phút nhân sự thực sự làm một yêu cầu, kể cả hỏi lại, kiểm tra và sửa.
- **Thời gian hoàn tất:** thời gian từ mốc đã định đến khi có kết quả, bao gồm thời gian nằm trong hàng đợi.
- **Thời gian toàn hành trình:** từ lúc khách gửi lần đầu đến khi nhận được kết quả dùng được, kể cả lúc thiếu thông tin hoặc phải sửa lại.

Một yêu cầu chỉ cần tám phút thao tác vẫn có thể làm khách chờ hai ngày. Vì vậy, không dùng thời gian thao tác trung bình để quảng bá thời gian nhận kết quả.

Trong thí điểm, có thể đặt mục tiêu nội bộ “90% yêu cầu đủ điều kiện được giao bản nháp trong một ngày làm việc kể từ khi nhận xử lý”. Cần định nghĩa giờ làm việc, ngày nghỉ, thời điểm nhận và cách tính. Đây là **mục tiêu vận hành giả định**, không phải mức cam kết mặc định phù hợp cho mọi sản phẩm.

Nếu dừng đồng hồ nội bộ trong lúc chờ khách, vẫn phải đo riêng thời gian toàn hành trình. Không chuyển yêu cầu sang “chờ khách” chỉ để làm đẹp tỷ lệ đúng hạn.

### 4.2. Tính năng lực bằng phút, không chỉ bằng số yêu cầu

Giả sử một nhân sự có ca sáu giờ mỗi ngày:

| Thành phần | Phút/ngày |
|---|---:|
| Tổng thời gian ca | 360 |
| Công việc cố định như bàn giao, họp ngắn, cập nhật hướng dẫn | 60 |
| Thời gian còn lại để phục vụ yêu cầu | 300 |
| Dự phòng biến động, bằng 20% của 300 phút | 60 |
| Ngân sách phút dùng để lập kế hoạch nhận việc | 240 |

Giả định thời gian thao tác đã gồm kiểm tra và sửa thông thường:

- Yêu cầu chuẩn: 8 phút.
- Yêu cầu phức tạp: 20 phút.
- Dự báo ngày đầu: 18 yêu cầu chuẩn và 3 yêu cầu phức tạp.

```text
Nhu cầu phút = 18 × 8 + 3 × 20 = 204 phút/ngày
Phần còn lại trong ngân sách kế hoạch = 240 − 204 = 36 phút/ngày
```

36 phút này nằm ngoài 60 phút dự phòng đã giữ lại. Không cộng hai con số thành số việc chắc chắn có thể nhận thêm: dự phòng tồn tại để hấp thụ biến động, không phải để bán hết ngay từ đầu.

Nếu tất cả yêu cầu đều chuẩn, 240 phút tương đương 30 yêu cầu. Nhưng 24 yêu cầu chuẩn và 6 yêu cầu phức tạp cần:

```text
24 × 8 + 6 × 20 = 312 phút
```

Cùng là 30 yêu cầu nhưng vượt ngân sách kế hoạch 72 phút, và còn vượt cả 300 phút phục vụ trước dự phòng. Vì vậy, một giới hạn “30 yêu cầu/ngày” duy nhất có thể gây quá tải khi cơ cấu công việc thay đổi.

Đây mới là kiểm tra sức chứa theo ngày. Muốn hứa thời hạn còn phải xét giờ yêu cầu đến, thời gian làm rõ, người kiểm tra chéo, khả năng xử lý đồng thời và biến động thời gian thao tác. Nếu mọi yêu cầu dồn vào cuối ca, tổng phút cả ngày có vẻ đủ vẫn không đảm bảo giao đúng hạn.

### 4.3. Quy định cách nhận thêm và cách từ chối

Kế hoạch cần trả lời trước khi hàng đợi đầy:

- Ngân sách nhận việc được tính theo loại yêu cầu hay theo phút ước tính?
- Bao nhiêu yêu cầu được phép ở trạng thái đang xử lý cùng lúc?
- Có giới hạn theo tài khoản để một khách không chiếm hết năng lực không?
- Khi vượt sức chứa, khách được chọn ngày khác, vào danh sách chờ hay ngừng gửi tạm thời?
- Ai được duyệt ngoại lệ và sẽ giảm việc gì để nhận ngoại lệ đó?

Với MVP giả định, nhóm có thể nhận việc trong giờ hỗ trợ, ước lượng tải trước khi xác nhận và thông báo thời điểm dự kiến. Yêu cầu nằm ngoài năng lực trong ngày được đưa vào lịch sau với sự đồng ý của khách, không được âm thầm nhận rồi để quá hạn.

Dừng nhận mới là một lựa chọn vận hành hợp lệ. Nó thường tốt hơn tiếp tục mở rộng thử nghiệm trong khi đội ngũ không còn khả năng giữ chất lượng cho người đã tham gia.

## 5. Phân vai, chuyển cấp và xử lý khi có sự cố

### 5.1. Phân vai theo trách nhiệm, không nhất thiết theo số người

Một nhóm nhỏ có thể để một người kiêm nhiều vai, nhưng vẫn cần phân biệt các trách nhiệm:

| Vai trò | Trách nhiệm chính |
|---|---|
| Chủ luồng vận hành | Giữ hàng đợi thông suốt, điều chỉnh nhận việc, bàn giao |
| Người xử lý | Làm theo hướng dẫn, ghi thời gian và điểm bất thường |
| Người kiểm tra | Đối chiếu đầu ra theo mức rủi ro đã quy định |
| Người quyết định ngoại lệ | Chọn tiếp tục, thu hẹp phạm vi, dời hạn hoặc dừng |
| Đầu mối sự cố | Điều phối khi sai dữ liệu, lộ dữ liệu hoặc mất khả năng phục vụ |
| Người phụ trách sản phẩm | Tổng hợp bằng chứng, thay đổi giả thuyết và ưu tiên phát triển |

Nếu cùng một người vừa làm vừa tự kiểm tra, phải ghi nhận giới hạn đó. Với thao tác có hậu quả khó đảo ngược, cần bổ sung kiểm tra độc lập hoặc giữ thao tác đó ngoài phạm vi MVP. Không ghi “đã kiểm tra chéo” khi thực tế không có người thứ hai kiểm tra.

### 5.2. Viết điều kiện chuyển cấp bằng dấu hiệu quan sát được

Ví dụ cho NhậpHàng Nhẹ:

| Dấu hiệu | Hành động ngay | Người quyết định tiếp theo |
|---|---|---|
| Không xác định được mã hoặc đơn vị | Dừng dòng liên quan, hỏi khách | Người xử lý trong phạm vi hướng dẫn |
| Yêu cầu vượt phạm vi tệp hoặc số dòng đã công bố | Không nhận như yêu cầu chuẩn | Chủ luồng vận hành |
| Dự báo không kịp hạn | Báo sớm, đưa lựa chọn tiếp tục hoặc dời lịch | Chủ luồng vận hành |
| Phát hiện bản nháp đã giao có lỗi | Đánh dấu bản cũ không còn hiệu lực, báo rõ phạm vi lỗi, kiểm tra bản sửa | Đầu mối sự cố và người kiểm tra |
| Nghi có truy cập dữ liệu không được phép | Ngăn truy cập tiếp, bảo toàn thông tin cần điều tra, kích hoạt quy trình sự cố | Đầu mối sự cố |

Không sửa lặng lẽ một kết quả đã giao rồi coi như chưa có gì xảy ra. Nếu khách có thể đã sử dụng kết quả đó, việc thông báo, khắc phục và kiểm tra ảnh hưởng là một phần của vận hành.

### 5.3. Chuẩn bị bàn giao và khả năng dừng an toàn

Trước mỗi ca kết thúc, cần thấy được: yêu cầu đang mở, ai đang chờ ai, hạn gần nhất và cảnh báo chưa giải quyết. Tệp, lịch sử và kết quả phải nằm trong nơi lưu trữ chung được phép, không phụ thuộc máy cá nhân.

Khi người chính vắng mặt hoặc công cụ lỗi, nhóm cần một phương án đã chọn: người dự phòng tiếp quản, giảm số việc nhận, hay tạm đóng luồng. Không có người dự phòng không nhất thiết ngăn việc thí điểm, nhưng phải làm phạm vi và lời hứa nhỏ đi tương ứng.

## 6. Kiểm soát dữ liệu và chất lượng từ ngày đầu

“Hệ thống còn là MVP” không phải lý do để bỏ qua quyền truy cập và giới hạn sử dụng dữ liệu.

Các kiểm soát tối thiểu trong tình huống này gồm:

- Chỉ thu thập trường cần để tạo bản nháp; yêu cầu khách loại bỏ dữ liệu không liên quan trước khi gửi.
- Thông báo rõ việc nhân sự có thể xem và xử lý tệp, theo cơ chế chấp thuận phù hợp với bối cảnh sử dụng.
- Dùng tài khoản riêng và phân quyền theo nhiệm vụ; không dùng chung mật khẩu quản trị.
- Không chuyển tệp sang tài khoản cá nhân, công cụ AI hay dịch vụ bên ngoài khi chưa được phép.
- Ghi lại người truy cập và các thao tác quan trọng ở mức phù hợp với rủi ro.
- Có quy định lưu giữ, xóa và thu hồi quyền truy cập; khi đóng yêu cầu, xử lý bản sao theo quy định đó.
- Dùng dữ liệu giả hoặc đã được xử lý phù hợp để huấn luyện người vận hành, thay vì tự tiện sao chép dữ liệu thật.

Những yêu cầu bảo vệ dữ liệu cụ thể còn phụ thuộc loại dữ liệu, thị trường và quan hệ với khách. Kế hoạch MVP cần xác định người kiểm tra yêu cầu áp dụng trước khi nhận dữ liệu nhạy cảm; không mặc định một thông báo trên giao diện đã giải quyết mọi nghĩa vụ.

Về chất lượng, xác định trước thế nào là một bản nháp đạt yêu cầu: đúng số dòng đã xử lý, mã hàng không mơ hồ, số lượng và đơn vị khớp nguồn, các điểm chưa rõ được hiển thị. Chia lỗi theo mức ảnh hưởng; sai mã hoặc số lượng không nên được gộp cùng lỗi trình bày nhỏ chỉ để có một tỷ lệ lỗi thấp.

Kiểm tra toàn bộ hay lấy mẫu cần tùy mức rủi ro và độ trưởng thành của luồng. Lấy mẫu không đảm bảo mọi kết quả đều đúng. Những dòng chưa đủ căn cứ vẫn phải dừng để làm rõ, kể cả khi yêu cầu được chọn vào nhóm không kiểm tra chéo.

## 7. Đo cả giá trị cho khách lẫn chi phí con người

### 7.1. Tách chỉ số sản phẩm khỏi chỉ số vận hành

| Câu hỏi | Chỉ số hoặc bằng chứng nên theo dõi |
|---|---|
| Khách có nhận được giá trị không? | Thời gian tự thao tác của khách trước và sau; tỷ lệ bản nháp được dùng |
| Giá trị có lặp lại không? | Tỷ lệ quay lại trong chu kỳ nhập hàng phù hợp; lý do không quay lại |
| Trải nghiệm có đủ tin cậy không? | Thời gian toàn hành trình, tỷ lệ giao đúng mục tiêu, khiếu nại |
| Công việc phía sau nặng đến đâu? | Phút thao tác theo loại yêu cầu; số lần hỏi lại; số lần sửa |
| Chất lượng có ổn định không? | Lỗi theo mức ảnh hưởng; tỷ lệ phải làm lại; khác biệt giữa người xử lý |
| Có đang phụ thuộc hỗ trợ đặc biệt không? | Phút tư vấn ngoài phạm vi, số lần nhân sự làm thay phần việc của khách |
| Có thể mở rộng không? | Chi phí trên yêu cầu hoàn tất, tồn đọng, tải giờ cao điểm |

Định nghĩa rõ mẫu số. Chẳng hạn, “tỷ lệ bản nháp được khách dùng” là số bản được khách xác nhận dùng chia cho số bản đã giao trong một nhóm yêu cầu đủ thời gian quan sát. Không loại bỏ những bản bị chê hoặc phải sửa khỏi mẫu số.

Với tần suất sử dụng thấp, một khách chưa quay lại trong ba ngày chưa chắc là rời bỏ. Cần kiểm tra họ đã có cơ hội phát sinh nhu cầu tiếp theo hay chưa.

### 7.2. Ghi thời gian theo loại công việc

Không cần theo dõi từng giây. Có thể ghi số phút cho các nhóm: kiểm tra đầu vào, xử lý, hỏi lại, kiểm tra đầu ra và sửa lỗi. Tránh ghi “8 phút xử lý” trong khi bỏ qua 15 phút nhắn tin giúp khách sửa tệp.

Quan sát cả trung vị và nhóm mất nhiều thời gian, không chỉ trung bình. Một vài yêu cầu quá phức tạp có thể làm vỡ kế hoạch dù phần lớn yêu cầu chạy tốt. Khi mẫu còn ít, nên xem từng trường hợp chậm thay vì diễn giải một phân vị như con số chắc chắn.

### 7.3. Tính chi phí mà không nhầm chi phí biên với chi phí duy trì ca

Tiếp tục ví dụ 21 yêu cầu/ngày và 204 phút thao tác. Giả sử chi phí nhân sự quy đổi là 120.000 đồng/giờ, tương đương 2.000 đồng/phút. Đây là giả định học tập, không phải mức giá thị trường.

```text
Chi phí thao tác trực tiếp = 204 × 2.000 = 408.000 đồng/ngày
Chi phí thao tác bình quân = 408.000 / 21 ≈ 19.429 đồng/yêu cầu
```

Nhưng nếu nhóm phải trả đủ ca sáu giờ để giữ khả năng phục vụ:

```text
Chi phí nhân sự cả ca = 6 × 120.000 = 720.000 đồng/ngày
Phân bổ chi phí cả ca = 720.000 / 21 ≈ 34.286 đồng/yêu cầu
```

Hai cách tính trả lời hai câu hỏi khác nhau:

- Chi phí thao tác giúp so sánh các loại yêu cầu và ước lượng phần công việc lặp lại.
- Chi phí cả ca cho thấy chi phí duy trì mức phục vụ ở sản lượng hiện tại, bao gồm việc cố định và thời gian chưa dùng hết.

Không cộng 19.429 với 34.286 vì phần thứ nhất đã nằm trong phần thứ hai. Cũng không mặc định chi phí ca là biến phí cho mỗi yêu cầu tăng thêm; trong ngắn hạn, nhận thêm một yêu cầu có thể chưa làm tăng tiền lương nhưng vẫn tiêu tốn năng lực.

Nếu giả định thu 39.000 đồng/yêu cầu và có 5.000 đồng chi phí khác cho mỗi yêu cầu, phần còn lại sau chi phí thao tác trực tiếp khoảng 14.571 đồng. Tuy nhiên, sau khi phân bổ cả ca, kết quả chỉ còn:

```text
39.000 − 5.000 − 34.286 ≈ −286 đồng/yêu cầu
```

Con số này chưa gồm chi phí phát triển, công cụ cố định và các khoản khác chưa mô hình hóa. Vì vậy, phản hồi tốt của khách và mức giá có vẻ cao hơn công xử lý chưa đủ để kết luận mô hình đang có lãi.

Nếu người sáng lập tự làm và chưa trả lương, ghi riêng tiền mặt thực chi với chi phí thời gian quy đổi. “Chưa phải trả tiền” không có nghĩa là công việc có thể tăng vô hạn mà không tốn nguồn lực.

## 8. Ngăn hỗ trợ thủ công làm sai lệch kết quả kiểm chứng

### 8.1. Bốn dạng sai lệch thường gặp

**Chọn khách quá dễ.** Chỉ nhận tệp của người quen, cùng một mẫu, rồi suy rộng cho mọi cửa hàng. Cách sửa là công bố phạm vi thử nghiệm và ghi lại các yêu cầu bị từ chối cùng lý do. Những yêu cầu đó giúp hiểu ranh giới, nhưng không được tính như đã phục vụ thành công.

**Nhân sự cứu mọi lỗi.** Mỗi lần khách lúng túng, người hỗ trợ tự điền hộ và không ghi nhận. Cách sửa là đánh dấu điểm cần trợ giúp, số phút và nguyên nhân. Khi cần kiểm chứng khả năng tự dùng, quan sát trong điều kiện hỗ trợ đã định, không rút hỗ trợ một cách gây bất ngờ hoặc rủi ro cho khách.

**Tặng thêm giá trị ngoài lời hứa.** Nhân sự còn phân tích tồn kho, gợi ý mua hàng và sửa cả dữ liệu lịch sử. Khách có thể quay lại vì dịch vụ tư vấn đó, không phải vì phiếu nhập nháp. Cách sửa là tách công việc chuẩn với công việc ngoài phạm vi và hỏi cụ thể phần nào khiến khách muốn quay lại.

**Nhầm trải nghiệm thủ công với khả năng tự động.** Một chuyên gia xử lý đúng không chứng minh phần mềm sẽ xử lý đúng. Cách sửa là lưu loại quyết định, dữ kiện cần dùng và những trường hợp phải hỏi thêm. Khi xây tự động hóa, phải kiểm chứng chất lượng riêng trước khi thay con người.

### 8.2. Giữ mức phục vụ đủ nhất quán để so sánh

Trong cùng một đợt thí điểm, dùng cùng định nghĩa yêu cầu hợp lệ, phạm vi trợ giúp và nguyên tắc tính thời gian. Nếu đổi người hỗ trợ, giá hoặc lời hứa thời gian, ghi thời điểm thay đổi để tránh gộp những nhóm có điều kiện khác nhau.

Không cần giữ nguyên một trải nghiệm gây hại chỉ để bảo toàn thử nghiệm. Khi phải can thiệp vì an toàn, quyền riêng tư hoặc sai dữ liệu, hãy can thiệp và đánh dấu dữ liệu bị ảnh hưởng. Bằng chứng trung thực có giá trị hơn một phép so sánh có vẻ sạch nhưng để khách chịu rủi ro.

## 9. Chọn bước tự động hóa tiếp theo

Sau mỗi đợt đủ nhỏ để xem lại từng ngoại lệ, nhóm tổng hợp:

1. Bước nào tiêu tốn nhiều phút nhất ở tổng sản lượng hiện tại?
2. Bước nào gây lỗi hoặc làm khách chờ nhiều nhất?
3. Quy tắc của bước đó đã ổn định chưa, hay sản phẩm vẫn đang đổi hướng?
4. Có đủ ví dụ được phép dùng để kiểm chứng kết quả tự động không?
5. Khi tự động hóa sai, có phát hiện và chuyển lại cho người xử lý được không?

Có thể ước lượng lợi ích ban đầu bằng:

```text
Phút có thể tiết kiệm trong kỳ
= số lần thao tác trong kỳ
  × phút thủ công mỗi lần
  × tỷ lệ trường hợp dự kiến tự động xử lý đạt yêu cầu
```

Sau đó trừ thời gian kiểm tra còn cần, thời gian bảo trì và xử lý ngoại lệ. Đây là ước lượng lập kế hoạch, không phải cam kết tiết kiệm.

Ví dụ, gửi thông báo tiến độ không phải chức năng gây ấn tượng nhất nhưng có thể có quy tắc rõ, rủi ro thấp và lặp lại thường xuyên. Ngược lại, tự ghép mã hàng có thể tiết kiệm nhiều hơn nhưng đòi hỏi kiểm chứng kỹ hơn vì sai kết quả ảnh hưởng trực tiếp đến dữ liệu nghiệp vụ.

Một thứ tự chuyển đổi có thể là:

- Chuẩn hóa biểu mẫu và hướng dẫn để giảm đầu vào thiếu.
- Dùng mẫu trả lời và kiểm tra định dạng để giảm thao tác lặp lại.
- Tự động tạo bản nháp nhưng vẫn để nhân sự kiểm tra.
- Chỉ cho qua tự động những trường hợp đạt tiêu chí đã kiểm chứng.
- Giữ hàng đợi ngoại lệ, cách quay lui và khả năng đối chiếu kết quả.

Không cần đợi quá tải mới bắt đầu cải thiện, nhưng cũng không nên xây một hệ thống tổng quát chỉ vì dự đoán sẽ có nhiều người dùng. Quyết định tốt gắn với rào cản đang quan sát được: thời gian tới giá trị, chất lượng, chi phí hay năng lực học về nhu cầu.

## 10. Sản phẩm mẫu: kế hoạch hỗ trợ NhậpHàng Nhẹ

Một kế hoạch ngắn có thể đủ nếu các quyết định quan trọng đều hiện diện. Bản dưới đây là ví dụ giả định để điều chỉnh, không phải mẫu cam kết với khách.

| Hạng mục | Quyết định cho NhậpHàng Nhẹ |
|---|---|
| Người dùng mục tiêu | Cửa hàng có bảng hàng lặp lại theo các mẫu thuộc phạm vi hỗ trợ |
| Giá trị kiểm chứng | Giảm công tự nhập và sửa phiếu nháp; có sử dụng lại ở chu kỳ tiếp theo |
| Đầu ra | Bản nháp đối chiếu được với tệp nguồn; khách tự phê duyệt |
| Công việc thủ công | Kiểm tra tệp, ghép mã có căn cứ, đánh dấu điểm cần hỏi, kiểm tra và giao bản nháp |
| Không làm | Không tự đoán dữ liệu; không ghi kho chính thức; không tư vấn mua hàng ngoài phạm vi |
| Minh bạch với khách | Thông báo có nhân sự xử lý, giới hạn tệp, cách dùng dữ liệu và thời gian dự kiến |
| Chủ sở hữu | Một người phụ trách mỗi yêu cầu; có người quyết định ngoại lệ và đầu mối sự cố |
| Sức chứa | Lập kế hoạch theo 240 phút/ngày; kiểm tra cơ cấu yêu cầu trước khi nhận thêm |
| Thời gian phục vụ | Công bố giờ hỗ trợ; xác nhận lịch giao khi nhận xử lý; theo dõi mục tiêu và thời gian thực tế |
| Quá tải | Hẹn ngày khác hoặc tạm dừng nhận; không âm thầm kéo dài thời hạn |
| Chất lượng | Tiêu chí đạt theo mã, số lượng, đơn vị và khả năng đối chiếu; dừng khi chưa rõ |
| Đo lường | Phút của khách, phút hỗ trợ, lỗi, thời gian chờ, tái sử dụng, chi phí trên yêu cầu |
| Rà soát | Xem lại hàng đợi hằng ngày; tổng hợp sau từng đợt thí điểm với các quyết định giữ, sửa hoặc dừng |
| Điều kiện dừng | Không kiểm soát được dữ liệu hoặc lỗi nghiêm trọng; không còn năng lực thực hiện lời hứa đã nhận |

Trước khi mời khách, cho một người không viết kế hoạch thử đi qua một yêu cầu bằng dữ liệu giả. Nếu họ không biết phải hỏi ai khi thiếu đơn vị tính hoặc không tìm thấy kết quả đã giao, kế hoạch chưa đủ khả năng vận hành dù giao diện MVP đã sẵn sàng.

### 10.1. Chạy một yêu cầu từ tiếp nhận đến đóng

Toàn bộ mã và dữ kiện dưới đây là giả định phục vụ học tập. Tài khoản cửa hàng C07 gửi yêu cầu NH-024 trong giờ hỗ trợ; tệp thuộc mẫu đã công bố và còn 20 phút trong ngân sách nhận việc. Tệp có ba dòng: gạo 5 kg, 12 bao; dầu 1 lít, số lượng 6 nhưng bỏ trống đơn vị; đường 1 kg, 10 túi. Danh mục khách cho phép dùng có các mã GR05, DL01 và DU01 tương ứng. Đây là yêu cầu phức tạp ước tính 20 phút vì cần làm rõ, không được tính như một yêu cầu chuẩn 8 phút.

1. **Tiếp nhận:** người vận hành kiểm tra quyền xử lý tệp, mẫu tệp và ngân sách còn lại, rồi xác nhận nhận NH-024. Hồ sơ ghi một chủ sở hữu, thời điểm đủ dữ liệu và hạn giao theo giờ hỗ trợ đã thông báo; chỉ liên kết tệp trong kho được phép.
2. **Chuẩn hóa:** hai dòng rõ được đối chiếu với danh mục. Dòng dầu bị chặn; người vận hành hỏi rõ “6 chai hay 6 thùng, và nếu là thùng thì quy cách nào?”. Không xuất phiếu hoàn chỉnh khi trường bắt buộc còn mơ hồ.
3. **Làm rõ:** khách xác nhận 6 chai, mỗi chai 1 lít. Lưu câu trả lời gắn NH-024, chuyển lại sang đang xử lý và cập nhật dòng DL01, không suy ra từ lần nhập trước.
4. **Kiểm tra và giao:** nhân sự đối chiếu đủ ba dòng, mã, số lượng và đơn vị, rồi giao bản nháp v1 bên dưới. Trong ca một người này, bước kiểm tra là **tự kiểm**, không được ghi thành kiểm tra độc lập; thao tác ghi kho chính thức vẫn ngoài phạm vi.
5. **Đóng và học:** khách xác nhận dùng bản nháp, yêu cầu được đóng với liên kết phiên bản. Ghi 15 phút thao tác thực tế, gồm 3 phút kiểm tra đầu vào, 6 phút chuẩn hóa, 2 phút hỏi/lưu xác nhận và 4 phút tự kiểm/giao. Ghi riêng 40 phút toàn hành trình, trong đó có 25 phút chờ khách; không trừ phần chờ đó khỏi trải nghiệm thực tế của khách.

**Đầu ra hoàn chỉnh được giao để duyệt, NH-024 / v1:**

| Dòng nguồn | Hàng hóa | Mã đã đối chiếu | Số lượng | Đơn vị | Căn cứ và trạng thái |
|---|---|---|---:|---|---|
| 1 | Gạo 5 kg | GR05 | 12 | bao | Khớp tệp nguồn và danh mục được phép dùng |
| 2 | Dầu 1 lít | DL01 | 6 | chai | Đơn vị theo xác nhận của C07, lưu trong NH-024 |
| 3 | Đường 1 kg | DU01 | 10 | túi | Khớp tệp nguồn và danh mục được phép dùng |

Thông tin đi kèm bản nháp: đã xử lý 3/3 dòng; không còn dòng cần làm rõ; thay đổi so với nguồn là chuẩn hóa mã và bổ sung đơn vị dòng 2 theo xác nhận; **chưa ghi tăng tồn kho**. Khách cần kiểm tra và tự phê duyệt trước khi sử dụng vào nghiệp vụ chính thức. Hồ sơ nội bộ lưu tệp nguồn, câu trả lời, người xử lý, lịch sử trạng thái và bản v1 để truy vết, không đính kèm các dữ liệu khách không cần xem.

**Quy tắc nghiệm thu đầu ra:**

| Given — điều kiện | When — sự kiện | Then — kết quả bắt buộc |
|---|---|---|
| Tệp đủ điều kiện và còn ngân sách | Xác nhận nhận xử lý | Hồ sơ có mã, chủ sở hữu, ước lượng tải và hạn giao đã thông báo |
| Có dòng thiếu đơn vị | Chuẩn bị bản giao | Chặn dòng đó và yêu cầu xác nhận; không suy đoán hay ghi kho |
| Ba dòng đã đối chiếu đủ căn cứ | Giao v1 | Hiển thị 3/3 dòng, đơn vị và điểm đã làm rõ; khách được duyệt hoặc yêu cầu sửa |
| Khách xác nhận dùng bản nháp | Đóng yêu cầu | Giữ liên kết phiên bản, phản hồi và số phút; việc đóng không tự kích hoạt ghi kho |

### 10.2. Phân tích thiết kế và nhánh ngoại lệ

- **Giữ ranh giới bản nháp:** trả kết quả đủ để khách dùng nhưng không thực hiện thay đổi khó đảo ngược, phù hợp với việc chỉ có tự kiểm trong ca.
- **Chặn theo dòng, không tự đoán:** vẫn chuẩn hóa được phần rõ trong khi chờ câu trả lời, nhưng bản giao hoàn chỉnh phải đạt tiêu chí dữ liệu bắt buộc. Nhờ vậy, tốc độ không đánh đổi bằng sai tồn kho.
- **Lưu nguồn và phiên bản:** giúp người nhận ca sau truy vết, sửa đúng bản và tránh việc khách dùng bản đã mất hiệu lực.
- **Ghi cả thời gian thao tác và toàn hành trình:** 15 phút phản ánh công sức, 40 phút phản ánh trải nghiệm; hai số phục vụ hai quyết định khác nhau. Việc đã dùng lại bản nháp chỉ là một tín hiệu, chưa chứng minh tự động hóa sẽ làm được như nhân sự.

**Ngoại lệ trùng yêu cầu:** khi C07 tải lại cùng tệp trong lúc chờ, người vận hành đối chiếu tài khoản, tệp và nghiệp vụ nhập hàng để xác nhận có trùng hay không. Nếu thực sự trùng, liên kết lần gửi mới về NH-024, thông báo giữ một bản đang xử lý và không tính thành hai lần thành công hay trừ thêm 20 phút tải. Không gộp chỉ vì tên tệp giống nhau: một đợt nhập khác có thể dùng cùng tên tệp.

**Ngoại lệ chưa được khách làm rõ trước hạn:** giữ dòng dầu ở trạng thái chờ, báo sớm lý do và đề nghị lịch giao mới; chỉ thay lời hứa sau khi khách đồng ý. Nếu khách hủy, đóng có lý do, áp dụng quy định lưu/xóa tệp và vẫn tính số phút đã bỏ ra vào chi phí thí điểm. Không xuất một con số đoán để bảo vệ tỷ lệ đúng hạn.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Hứa “gửi là có ngay” dù chỉ có người trực một ca | Nhầm phút thao tác với thời gian hoàn tất; yêu cầu đến cuối ca sẽ trễ | Công bố giờ hỗ trợ, kiểm tra hàng đợi rồi xác nhận hạn; đo riêng thời gian từ lần gửi đầu |
| Chặn ở 30 yêu cầu/ngày bất kể độ phức tạp | Đếm số yêu cầu thay vì tải; 24 chuẩn và 6 phức tạp đã cần 312 phút | Ước lượng theo loại và tổng phút; chỉ nhận trong 240 phút kế hoạch, giữ nguyên dự phòng |
| Tự chọn mã gần đúng hoặc đổi thùng thành chiếc | Áp lực đúng hạn che lấp thiếu bằng chứng; bản nháp có thể làm sai dữ liệu nghiệp vụ | Chặn dòng, hỏi mã/quy cách cụ thể, lưu xác nhận rồi mới giao; không tự ghi kho |
| Ghi “8 phút xử lý” nhưng bỏ thời gian nhắn tin và sửa | Đo thiếu công người nên tưởng giá bán đủ bù chi phí | Ghi đủ nhóm thao tác, tính chi phí cả ca riêng; không cộng hai lần chi phí trực tiếp vào chi phí ca |
| Cho người hỗ trợ xem mọi tài khoản bằng mật khẩu chung | MVP được dùng làm lý do bỏ kiểm soát; không truy vết được truy cập sai | Tài khoản riêng, quyền theo yêu cầu được phân công, kho tệp được phép và thu hồi quyền khi hết nhiệm vụ |
| Xử lý lại tệp gửi trùng như một đơn mới | Hồ sơ rời rạc làm tốn năng lực, thổi phồng tỷ lệ dùng và có thể tạo hai bản xung đột | Đối chiếu với hồ sơ cũ, xác nhận trùng, liên kết phiên bản và giữ một luồng có chủ sở hữu |

## Bài thực hành

Các bài dưới đây độc lập; mọi chi phí, tải và tỷ lệ đều là dữ kiện giả định để tính toán, không phải chuẩn chung cho MVP.

### Bài 1. Nhận việc trong giới hạn đã hứa

Nhóm của bạn vẫn chỉ có một nhân sự, ngân sách nhận việc 240 phút/ngày. Ngày tới dự kiến có 22 yêu cầu chuẩn, mỗi yêu cầu 8 phút, và 5 yêu cầu phức tạp, mỗi yêu cầu 20 phút. Không có người bổ sung và nhóm không muốn dùng hết phần dự phòng.

Hãy:

1. Tính tổng tải và mức vượt ngân sách.
2. Đề xuất một phương án nhận việc nằm trong ngân sách; nói rõ khách nào phải chờ và cách thông báo.
3. Viết quy tắc xử lý khi một dòng hàng có hai mã có vẻ phù hợp.
4. Chọn ba chỉ số để biết thí điểm vừa tạo giá trị vừa không phụ thuộc vào hỗ trợ vô hạn.
5. Giải thích vì sao khách quay lại chưa đủ để tuyên bố đã đạt product-market fit.

### Bài 2. Xử lý biên khi có yêu cầu gửi lại

Cửa hàng C12 có yêu cầu NH-108 đang chờ xác nhận một dòng “Bột giặt, 4, đơn vị để trống”. Danh mục có BG01 loại 1 kg và BG03 loại 3 kg. Khách gửi thêm tệp cùng tên, nói “mạng lỗi nên gửi lại”, nhưng một dòng khác tăng từ 5 lên 7 túi. Còn 12 phút trong ngân sách; việc đối chiếu và làm rõ ước tính 20 phút. Chưa có cam kết xử lý lần gửi mới trong ngày.

Hãy lập bảng quyết định ít nhất ba trường hợp: bản gửi thực sự trùng, bản sửa của cùng yêu cầu và đợt nhập khác. Nêu bằng chứng cần hỏi để phân biệt, trạng thái, chủ sở hữu, cách giữ phiên bản và xử lý dòng thiếu thông tin. Viết cách xử lý chênh lệch 8 phút tải mà không tự dùng phần dự phòng hoặc âm thầm đổi hạn NH-108.

### Bài 3. Chi phí thật của một ca hỗ trợ

Một thí điểm khác hoàn tất 16 yêu cầu chuẩn × 8 phút và 4 yêu cầu phức tạp × 20 phút trong ngày. Ca trả lương là 6 giờ, giá quy đổi 150.000 đồng/giờ; giá bán 52.000 đồng/yêu cầu, chi phí khác theo từng yêu cầu 6.000 đồng. Các phút đã gồm hỏi lại và kiểm tra, chưa có làm thêm giờ. Bỏ qua mọi khoản ngoài những dữ kiện được nêu.

Tính tổng phút, chi phí thao tác trực tiếp bình quân, chi phí cả ca bình quân và phần còn lại mỗi yêu cầu sau chi phí cả ca cùng chi phí khác. Kết luận điều gì có thể và chưa thể nói về khả năng có lãi; chọn hai bằng chứng ngoài chi phí cần quan sát trước khi mở rộng.

### Bài 4. Chọn tự động hóa mà không mất kiểm soát

Trong một tuần có 100 yêu cầu, nhóm ghi nhận hai phương án sau. Tỷ lệ bao phủ chỉ là giả thuyết, chưa phải kết quả chạy thật.

| Bước | Lượt/tuần | Phút thủ công/lượt | Tỷ lệ dự kiến xử lý đạt | Phút kiểm tra còn lại/tuần | Phút bảo trì và ngoại lệ/tuần | Rủi ro |
|---|---:|---:|---:|---:|---:|---|
| Gửi thông báo trạng thái | 100 | 2 | 90% | 10 | 30 | Gửi sai người hoặc sai trạng thái |
| Ghép mã hàng | 100 | 8 | 60% | 120 | 90 | Sai mã có thể làm sai nghiệp vụ; mới có 20 ví dụ đã xác nhận |

Tính số phút tiết kiệm ròng dự kiến cho từng phương án theo công thức của bài. Viết quyết định ưu tiên 5–7 dòng, nêu cả lợi ích và rủi ro, rồi xác định ít nhất ba điều kiện nghiệm thu và một điều kiện quay về thủ công. Chưa được giả định 20 ví dụ đủ đại diện cho mọi mẫu tệp.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

#### Bài 1

**Tải dự kiến:**

```text
22 × 8 + 5 × 20 = 176 + 100 = 276 phút
Mức vượt = 276 − 240 = 36 phút
```

Một phương án khả thi về tổng phút là nhận 22 yêu cầu chuẩn và 3 yêu cầu phức tạp:

```text
22 × 8 + 3 × 20 = 236 phút
```

Hai yêu cầu phức tạp còn lại được đề nghị lịch khác trước khi xác nhận nhận việc. Không nhất thiết ưu tiên yêu cầu chuẩn chỉ vì chúng nhanh hơn. Trong thực tế cần áp dụng thứ tự tiếp nhận hoặc nguyên tắc ưu tiên đã thông báo, và không được dời yêu cầu đã hứa mà không trao đổi với khách. Phương án 236 phút mới đạt kiểm tra sức chứa; nhóm vẫn phải kiểm tra giờ đến và khả năng giữ thời hạn.

**Dòng hàng mơ hồ:** dừng việc ghép dòng đó, gửi câu hỏi nêu hai mã và điểm cần phân biệt, lưu xác nhận, rồi mới sửa bản nháp. Không tự chọn mã “có vẻ đúng” để hoàn thành chỉ tiêu.

**Ba chỉ số có thể chọn:** thời gian tự thao tác của khách trên mỗi phiếu, phút hỗ trợ thực tế trên mỗi yêu cầu hoàn tất và tỷ lệ quay lại trong chu kỳ nhập hàng tiếp theo. Nên xem kèm lỗi theo mức ảnh hưởng và thời gian toàn hành trình như chỉ số bảo vệ; tiết kiệm thời gian không có ý nghĩa nếu đầu ra sai hoặc giao quá muộn.

**Chưa đủ bằng chứng về độ phù hợp:** khách có thể quay lại nhờ trợ giúp đặc biệt, trợ giá hoặc quan hệ cá nhân. Cần quan sát nhu cầu lặp lại ở đúng nhóm mục tiêu, giá trị có thể duy trì, lý do sử dụng và khả năng phục vụ với mô hình kinh tế phù hợp. Thí điểm nhỏ hỗ trợ một quyết định tiếp theo, không tự chứng minh được mọi khía cạnh của thị trường.

#### Bài 2

| Trường hợp | Bằng chứng và hành động | Trạng thái / trách nhiệm |
|---|---|---|
| Trùng thật | Khách xác nhận cùng nghiệp vụ và nội dung không đổi; liên kết lần gửi về NH-108, không tạo việc mới | Giữ chủ sở hữu và hạn hiện có; nhật ký ghi nhận gửi lại |
| Bản sửa cùng yêu cầu | Xác nhận dòng 5 thành 7 là thay đổi có chủ ý; lưu bản mới, đánh dấu bản trước không còn là bản làm việc | Người đang phụ trách đánh giá lại tải và báo tác động; không ghi đè mất vết |
| Đợt nhập khác | Khách xác nhận nghiệp vụ khác dù tên tệp giống nhau; tạo yêu cầu riêng và kiểm tra tải trước nhận | Chủ luồng xác nhận lịch mới; không tự nhập chung với NH-108 |

Với dữ kiện đang có, **không coi là bản trùng hoàn toàn** vì đã có thay đổi số lượng. Hỏi khách bản chất thay đổi, loại bột giặt 1 kg hay 3 kg và đơn vị của số 4; chặn dòng mơ hồ cho đến khi lưu được câu trả lời. Công cần 20 phút nhưng chỉ còn 12 phút, thiếu 8 phút. Chủ luồng phải kiểm tra nghĩa vụ NH-108 trước, đề nghị lịch cho phần việc mới hoặc bản sửa sau khi đánh giá tác động và xin khách đồng ý nếu đổi hạn. Không dùng im lặng thay cho thỏa thuận; cũng không ưu tiên tệp mới bằng cách bỏ yêu cầu đã nhận.

#### Bài 3

- Tổng tải: 16 × 8 + 4 × 20 = **208 phút** cho 20 yêu cầu.
- Đơn giá phút: 150.000 / 60 = **2.500 đồng/phút**; chi phí thao tác là 208 × 2.500 = **520.000 đồng**, bình quân **26.000 đồng/yêu cầu**.
- Chi phí ca: 6 × 150.000 = **900.000 đồng**, bình quân **45.000 đồng/yêu cầu**. Đây đã bao gồm phần công thao tác, không cộng thêm 26.000 đồng.
- Phần còn lại: 52.000 − 6.000 − 45.000 = **1.000 đồng/yêu cầu**, tương đương **20.000 đồng/ngày** sau những khoản đã nêu. Nếu chỉ trừ công trực tiếp sẽ thấy 20.000 đồng/yêu cầu, nhưng số đó chưa bù hết việc duy trì ca.

Kết quả dương nhỏ trong mô hình này chưa chứng minh lợi nhuận đầy đủ vì chưa có chi phí công cụ cố định, phát triển và các khoản ngoài đề. Trước mở rộng, có thể đo tỷ lệ dùng lại ở chu kỳ nhập kế tiếp và lỗi nghiêm trọng/thời gian toàn hành trình: chi phí thấp không đủ nếu khách không nhận giá trị ổn định.

#### Bài 4

- Thông báo: 100 × 2 × 90% − 10 − 30 = **140 phút/tuần**.
- Ghép mã: 100 × 8 × 60% − 120 − 90 = **270 phút/tuần**.

Một quyết định hợp lý là ưu tiên thông báo: lợi ích nhỏ hơn nhưng quy tắc trạng thái dễ xác định hơn; vẫn phải chặn gửi sai người. Chưa đưa ghép mã vào luồng tự động giao cho khách chỉ vì 270 lớn hơn 140, bởi độ bao phủ mới là giả thuyết và 20 ví dụ chưa đại diện. Có thể tiếp tục kiểm chứng ghép mã song song bằng dữ liệu được phép, trong khi người vận hành giữ quyền quyết định bản nháp. Sau khi có kết quả thật mới cập nhật phép tính và thứ tự ưu tiên.

Điều kiện nghiệm thu thông báo: (1) người nhận đúng tài khoản của yêu cầu, (2) chỉ gửi khi chuyển trạng thái hợp lệ và không gửi trùng khi chạy lại, (3) lưu trạng thái giao, lỗi và đường dẫn về hồ sơ để người trực xử lý, (4) đối chiếu phút tiết kiệm thực tế sau khi trừ kiểm tra và ngoại lệ. Nếu phát hiện gửi sai tài khoản, dừng tự động gửi, chặn truy cập trái phép nếu có và dùng luồng thủ công được kiểm tra trong lúc xử lý sự cố. Chọn thử ghép mã trước chỉ có thể chấp nhận khi giải thích được nút thắt quan sát, giữ kiểm tra con người và có tiêu chí sai số/rủi ro được thống nhất trước; không bỏ qua bằng chứng còn thiếu.

</details>

## Câu hỏi tự kiểm tra

1. Hỗ trợ thủ công phía sau giao diện kiểm chứng được giá trị nào và chưa chứng minh được năng lực nào của hệ thống tự động?
2. Vì sao dừng đồng hồ nội bộ khi chờ khách không có nghĩa là khách đã chờ ít hơn?
3. Khi nào một việc thủ công hiếm gặp có thể được giữ lại thay vì tự động hóa ngay?
4. Vì sao không cộng chi phí thao tác với chi phí nhân sự cả ca để tính tổng công trên một yêu cầu?
5. Điều gì xảy ra với kết luận về giá trị sản phẩm nếu người hỗ trợ âm thầm làm thêm tư vấn ngoài phạm vi?
6. Vì sao yêu cầu gửi lại cùng tên tệp chưa đủ để kết luận là bản trùng và tự động đóng?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. Có thể quan sát khách dùng đầu ra, tiết kiệm công, quay lại và chấp nhận giá trong phạm vi thử nghiệm. Chưa thể kết luận thuật toán sẽ đạt cùng chất lượng hay vận hành ở quy mô lớn, vì chuyên môn con người đang tạo một phần kết quả.
2. Đồng hồ nội bộ chỉ phục vụ định nghĩa mục tiêu vận hành. Khoảng chờ vẫn có trong thời gian toàn hành trình và có thể làm khách bỏ cuộc, nên cần giữ cả hai thước đo thay vì đổi trạng thái để làm đẹp báo cáo.
3. Khi tần suất thấp, chi phí chấp nhận được, có người chịu trách nhiệm, rủi ro và thời hạn được kiểm soát. Tự động hóa có thể tốn bảo trì nhiều hơn lợi ích nếu quy tắc chưa ổn định hoặc ngoại lệ quá ít.
4. Chi phí cả ca đã bao gồm phút trực tiếp làm yêu cầu. Cộng thêm lần nữa gây tính trùng; dùng công trực tiếp để so loại việc và dùng cả ca để xem mức phục vụ hiện tại có tự trang trải được không.
5. Tỷ lệ quay lại có thể phản ánh dịch vụ tư vấn riêng chứ không phải giá trị cốt lõi dự định xây. Cần tách phút ngoài phạm vi, ghi điều kiện hỗ trợ và hỏi phần giá trị khiến khách quay lại trước khi suy rộng.
6. Một lần gửi có thể là bản sửa hoặc nghiệp vụ nhập mới dùng cùng tên tệp. Phải đối chiếu nội dung và mục đích với hồ sơ, xác nhận khi chưa rõ rồi mới liên kết hoặc tách yêu cầu; đóng nhầm có thể làm mất việc thật của khách.

</details>

## Checklist nghiệm thu

- [ ] Viết được giả thuyết giá trị, nhóm khách và giới hạn kết luận chưa thể suy ra từ vận hành thủ công.
- [ ] Mỗi công việc chưa tự động có chủ sở hữu, đầu vào, đầu ra và điều kiện dừng để hỏi/chuyển cấp.
- [ ] Khách được thông báo nhân sự có thể xử lý dữ liệu, phạm vi hỗ trợ và giờ phục vụ trước khi gửi tệp.
- [ ] Tính tải bằng phút theo loại yêu cầu, so với ngân sách đã trừ việc cố định và dự phòng trước khi nhận thêm.
- [ ] Có quy tắc lịch chờ/từ chối khi hết năng lực và không tự đổi hạn đã nhận mà thiếu thông báo, thỏa thuận.
- [ ] Dòng thiếu mã hoặc đơn vị bị chặn đúng quy tắc; bản nháp không tự ghi kho, đổi giá hay thanh toán.
- [ ] Lưu liên kết tệp nguồn, xác nhận và phiên bản; thử được cả trường hợp gửi trùng lẫn bản sửa có nội dung khác.
- [ ] Quyền xem tệp theo nhiệm vụ, dùng tài khoản riêng; có quy định lưu giữ, xóa và xử lý sự cố trước nhận dữ liệu thật.
- [ ] Bản nháp đạt tiêu chí mã, số lượng, đơn vị và truy vết; ghi đúng tự kiểm hay kiểm tra độc lập, không đánh tráo hai loại.
- [ ] Báo cáo tách thời gian thao tác, thời gian toàn hành trình, lỗi, giá trị khách nhận và công hỗ trợ ngoài phạm vi.
- [ ] Mô hình chi phí phân biệt công trực tiếp với cả ca, không tính trùng; giả định giá và sản lượng được ghi rõ.
- [ ] Đã chạy thử bằng dữ liệu giả cả luồng thường và ngoại lệ, có người nhận ca, điều kiện dừng và cách quay lại thủ công.

## Kết luận

Một phần chưa tự động hóa vẫn cần được thiết kế như một phần của sản phẩm: có đầu vào, đầu ra, người chịu trách nhiệm, sức chứa, giới hạn và cách đo. Hỗ trợ thủ công tốt giúp nhóm học nhanh hơn mà không che giấu chi phí hoặc đẩy rủi ro sang người dùng. Điều cần tối ưu không phải là số việc con người cố làm cho xong, mà là lượng bằng chứng đáng tin thu được trong khi vẫn giữ lời hứa cốt lõi với khách.

## Tài liệu tham khảo

1. [Paul Graham — Do Things that Don't Scale](https://paulgraham.com/ds.html): bài viết gốc về việc làm thủ công, phục vụ người dùng ban đầu và học trước khi mở rộng; dùng để cân nhắc phạm vi hỗ trợ của MVP, không coi đây là bảo đảm product-market fit.
2. [The Lean Startup — Principles](https://theleanstartup.com/principles): tra nguyên tắc học hỏi có kiểm chứng và vòng xây dựng–đo lường–học hỏi để gắn công việc hỗ trợ với giả thuyết thay vì chỉ hoàn thành tác vụ.
3. [GOV.UK — Service Manual](https://www.gov.uk/service-manual): tra các mục hỗ trợ người dùng, thiết kế dịch vụ và đo thành công; hữu ích khi xác định trách nhiệm vận hành, hỗ trợ con người và chất lượng dịch vụ ngoài giao diện.
