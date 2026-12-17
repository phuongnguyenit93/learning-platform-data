# Đặc điểm quản trị sản phẩm số, sản phẩm nội bộ và sản phẩm nền tảng

> **Trọng tâm bài học:** Phân tích đối tượng phục vụ và cơ chế tạo giá trị để điều chỉnh cách khám phá, ưu tiên, ra mắt và đo lường sản phẩm số, nội bộ, nền tảng. **Nguyên tắc cốt lõi:** Ba khái niệm nằm trên các trục khác nhau và có thể cùng mô tả một sản phẩm; sử dụng bắt buộc, số API hay số tính năng không thay thế bằng chứng người dùng đạt kết quả tốt hơn.

## Mục tiêu học tập

- Phân loại một sáng kiến trên ba trục: phương thức cung cấp giá trị, đối tượng phục vụ và vai trò tạo giá trị cho bên khác.
- Xác định người dùng trực tiếp, người hưởng lợi, người tài trợ và trách nhiệm vận hành trong từng bối cảnh.
- Thiết kế hệ đo gồm kết quả, tín hiệu dẫn đường và chỉ số bảo vệ với mẫu số, phạm vi, thời gian rõ ràng.
- Tính năng lực được giải phóng mà không cộng trùng thời gian làm lại hoặc nhầm với tiết kiệm tiền mặt.
- Lập phạm vi thí điểm, tiêu chí nghiệm thu và cách xử lý ngoại lệ trước khi mở rộng thành nền tảng.

Một nhóm có thể đang phát triển ứng dụng cho khách hàng, công cụ cho nhân viên hoặc dịch vụ dùng chung cho nhiều đội kỹ thuật. Cả ba đều cần xác định vấn đề, kiểm chứng giả thuyết, ưu tiên đầu tư và theo dõi kết quả. Tuy nhiên, cách tìm người dùng, chứng minh giá trị, tổ chức ra mắt và vận hành sẽ khác nhau.

Trong quản trị sản phẩm, phân biệt những bối cảnh này giúp tránh ba sai lầm phổ biến: dùng doanh thu trực tiếp để đánh giá mọi sản phẩm; coi việc bắt buộc sử dụng là bằng chứng sản phẩm tốt; xây một hệ thống dùng chung rồi mặc định rằng các đội khác sẽ muốn tích hợp.

Bài học này tập trung vào cách điều chỉnh quyết định sản phẩm theo đối tượng phục vụ và cơ chế tạo giá trị. Các tổ chức, tình huống và số liệu trong ví dụ đều là giả định để học tập, không phải dữ liệu của một doanh nghiệp cụ thể.

## 1. Hiểu đúng ba khái niệm trước khi lựa chọn cách quản trị

### 1.1. Sản phẩm số: giá trị được cung cấp chủ yếu thông qua phần mềm và dữ liệu

Sản phẩm số giúp người dùng đạt một kết quả thông qua trải nghiệm được triển khai bằng phần mềm, dữ liệu hoặc dịch vụ số. Ví dụ gồm ứng dụng học ngoại ngữ, phần mềm quản lý kho, cổng duyệt chi phí và dịch vụ xác thực tài khoản.

Người dùng thường cần một kết quả cụ thể hơn bản thân phần mềm: học được một kỹ năng, giao hàng đúng hạn, được hoàn ứng hoặc đăng nhập an toàn. Vì thế, “đã xây màn hình” và “đã có người đăng nhập” mới cho biết một phần hoạt động, chưa chứng minh rằng vấn đề đã được giải quyết.

### 1.2. Sản phẩm nội bộ: phục vụ người dùng trong một tổ chức

Sản phẩm nội bộ được xây hoặc quản trị nhằm hỗ trợ hoạt động của tổ chức, với người dùng chính là nhân viên, bộ phận hoặc đơn vị liên quan trong tổ chức đó. Người dùng trực tiếp thường không tự trả tiền. Ngân sách có thể do lãnh đạo, một khối nghiệp vụ hoặc bộ phận công nghệ cấp.

Ví dụ, cổng duyệt mua sắm nội bộ phục vụ người đề nghị, người duyệt và bộ phận mua hàng. Giá trị có thể nằm ở thời gian xử lý, chất lượng quyết định, khả năng kiểm soát chi phí và giảm sai sót, thay vì doanh thu từ việc bán cổng này.

Một bảng tính hay công cụ nhỏ cũng có thể được quản trị theo tư duy sản phẩm nếu nó phục vụ nhu cầu lặp lại và cần người chịu trách nhiệm lâu dài. Không phải mọi yêu cầu tự động hóa ngắn hạn đều cần lập một đội sản phẩm độc lập.

### 1.3. Sản phẩm nền tảng: tạo khả năng để bên khác xây hoặc cung cấp giá trị

Sản phẩm nền tảng cung cấp các năng lực dùng chung để nhiều nhóm, ứng dụng hoặc bên tham gia có thể tạo ra giá trị phía trên nó. Ví dụ gồm nền tảng thanh toán, danh tính, dữ liệu hoặc công cụ triển khai phần mềm cho nhiều đội sản phẩm.

Một đặc điểm quan trọng là có người sử dụng trực tiếp năng lực nền tảng và người hưởng lợi ở phía sau:

```text
Đội nền tảng
    ↓ cung cấp API, công cụ, tài liệu, dịch vụ
Đội sản phẩm sử dụng nền tảng
    ↓ xây hành trình hoặc dịch vụ cho người dùng
Người dùng cuối nhận kết quả
```

Không phải mọi hệ thống lớn hay mọi thư viện dùng chung đều là một sản phẩm nền tảng. Cần làm rõ có những nhóm sử dụng nào, nhu cầu chung gì, hợp đồng sử dụng ra sao và ai chịu trách nhiệm duy trì năng lực đó. Một thành phần chỉ phục vụ riêng một ứng dụng có thể đơn giản là một phần của ứng dụng ấy.

### 1.4. Ba khái niệm không loại trừ nhau

“Số” mô tả phương thức cung cấp giá trị; “nội bộ” mô tả đối tượng phục vụ; “nền tảng” mô tả vai trò trong hệ thống tạo giá trị. Chúng nằm trên những trục khác nhau.

| Ví dụ | Là sản phẩm số? | Phục vụ nội bộ? | Có vai trò nền tảng? |
|---|---|---|---|
| Ứng dụng đặt lịch cho khách hàng cá nhân | Có | Không phải đối tượng chính | Chưa đủ dữ kiện để kết luận |
| Cổng nộp đề nghị công tác cho nhân viên | Có | Có | Không nhất thiết |
| Dịch vụ danh tính dùng chung cho các ứng dụng của công ty | Có | Có, nếu chỉ phục vụ các đội trong công ty | Có, nếu được cung cấp như năng lực dùng chung |
| Dịch vụ thanh toán cung cấp cho doanh nghiệp bên ngoài | Có | Không phải đối tượng chính | Có |

Một nền tảng nội bộ vẫn có thể ảnh hưởng trực tiếp đến khách hàng bên ngoài. Ngược lại, một sản phẩm bán ra thị trường có nhiều tính năng chưa chắc đã là nền tảng. Khi phân tích, hãy mô tả rõ người dùng và dòng giá trị thay vì chỉ gắn nhãn.

## 2. Những đặc điểm chung của quản trị sản phẩm số

### 2.1. Có thể thay đổi nhanh, nhưng chi phí thay đổi không bằng không

Phần mềm thường cho phép cập nhật trải nghiệm mà không phải sản xuất lại một vật thể. Điều này mở ra khả năng thử nghiệm, phát hành từng phần và học từ hành vi thực tế.

Tuy vậy, tốc độ thay đổi phụ thuộc vào kiến trúc, dữ liệu, kiểm thử, yêu cầu an toàn, quy trình triển khai và mức độ phụ thuộc. Một thay đổi nhỏ ở giao diện có thể dễ hoàn tác; thay đổi mô hình dữ liệu hoặc hành vi của API mà hàng chục đội đang dùng có thể khó đảo ngược.

Hệ quả đối với quản trị sản phẩm:

- Chia giả thuyết lớn thành các bước có thể kiểm chứng được.
- Phân biệt thử nghiệm có thể đảo ngược với quyết định tạo cam kết dài hạn.
- Dành năng lực cho bảo trì, an toàn và xử lý nợ kỹ thuật, không chỉ tính năng mới.
- Tính đến chi phí chuyển đổi của người dùng, không chỉ công sức lập trình.

Chi phí phục vụ thêm một người dùng có thể thấp trong một số mô hình, nhưng không luôn gần bằng không. Hạ tầng, hỗ trợ, xử lý dữ liệu và các dịch vụ tính phí theo lượt dùng có thể làm chi phí tăng theo quy mô.

### 2.2. Dữ liệu hành vi hữu ích nhưng không tự giải thích nguyên nhân

Một nhóm thấy tỷ lệ hoàn tất biểu mẫu giảm sau khi phát hành. Có thể biểu mẫu khó dùng hơn; cũng có thể lượng người dùng mới tăng, nguồn truy cập đổi hoặc hệ thống gặp lỗi. Dữ liệu cho biết nơi cần điều tra, còn phỏng vấn, quan sát, phân đoạn và thiết kế kiểm chứng giúp hiểu nguyên nhân.

Trước khi đo, cần thống nhất:

- Ai được tính vào tập người dùng đủ điều kiện?
- Một lượt hoàn tất có nghĩa là gửi biểu mẫu hay được nghiệp vụ chấp nhận?
- Cửa sổ thời gian là bao lâu?
- Có loại tài khoản kiểm thử và sự kiện trùng lặp không?
- Dữ liệu nào thực sự cần thu thập, ai được xem và lưu trong bao lâu?

Đo lường cần tương xứng với mục tiêu và tôn trọng quyền riêng tư. Không nên ghi mọi dữ liệu có thể thu được chỉ vì việc ghi nhận thuận tiện.

### 2.3. Chất lượng vận hành là một phần của giá trị sản phẩm

Khách hàng không tách riêng “tính năng tốt” khỏi “không truy cập được khi cần”. Một cổng nội bộ chậm vào cuối kỳ quyết toán hoặc một API thanh toán lỗi cũng có thể phá hỏng kết quả kinh doanh.

Do đó, lộ trình cần cân bằng giữa mở rộng giá trị và duy trì khả năng cung cấp giá trị đã hứa. Các hạng mục về độ tin cậy, khả năng tiếp cận, bảo mật và hỗ trợ không chỉ là việc kỹ thuật bên lề. Người quản trị sản phẩm phải làm rõ tác động của chúng đến hành trình người dùng và rủi ro của tổ chức.

### 2.4. Đầu ra phát triển phải nối được với kết quả

Một cách lập luận có ích là:

```text
Vấn đề được quan sát
    → giả thuyết về thay đổi
    → khả năng hoặc trải nghiệm được phát hành
    → hành vi người dùng thay đổi
    → kết quả có giá trị
```

Ví dụ, “bổ sung tra cứu trạng thái đề nghị” là đầu ra. “Nhân viên tự biết hồ sơ đang ở đâu” là thay đổi hành vi. “Giảm thời gian hỏi đáp mà không làm tăng hồ sơ quá hạn” là kết quả có thể kiểm chứng.

Khi thiếu một mắt xích, nhóm nên nói rõ điều chưa biết. Một bản đồ lập luận không thay cho bằng chứng thực tế, nhưng giúp tránh nhầm giao hàng đúng hạn với tạo giá trị.

## 3. Quản trị sản phẩm nội bộ: hiểu quy trình thật và động lực của từng vai trò

### 3.1. Tách người dùng, người tài trợ và người có quyền quyết định

Với sản phẩm nội bộ, các vai trò thường không trùng nhau:

| Vai trò | Ví dụ trong cổng duyệt mua sắm | Điều họ quan tâm |
|---|---|---|
| Người dùng trực tiếp | Nhân viên lập đề nghị | Làm đúng, ít nhập lại, biết trạng thái |
| Người dùng nghiệp vụ | Nhân viên mua hàng | Hồ sơ đầy đủ, ít phải hỏi lại |
| Người duyệt | Quản lý bộ phận | Có đủ thông tin để quyết định, rõ trách nhiệm |
| Người tài trợ | Lãnh đạo khối vận hành | Hiệu quả vận hành và giá trị đầu tư |
| Bên quản lý rủi ro | Bộ phận kiểm soát, bảo mật | Phân quyền, dấu vết xử lý, kiểm soát phù hợp |
| Đội vận hành sản phẩm | Hỗ trợ và kỹ thuật | Có thể duy trì, chẩn đoán và khôi phục |

Một yêu cầu từ người tài trợ có thể phản ánh vấn đề quan trọng, nhưng không tự động mô tả đầy đủ trải nghiệm người dùng. Ngược lại, một bước mà người dùng thấy bất tiện có thể phục vụ một kiểm soát cần thiết. Vai trò của nhóm sản phẩm là làm rõ mục đích và tìm phương án đáp ứng được cả kết quả nghiệp vụ lẫn trải nghiệm hợp lý.

### 3.2. Khám phá nhu cầu tại nơi công việc xảy ra

Phỏng vấn “Anh/chị muốn thêm tính năng gì?” dễ tạo ra danh sách giải pháp. Quan sát một công việc thật thường cho thấy nhiều hơn:

- Tác vụ bắt đầu từ sự kiện nào?
- Người dùng cần dữ liệu từ đâu trước khi mở hệ thống?
- Bước nào phải chờ người khác hoặc chuyển sang email, bảng tính, tin nhắn?
- Khi hồ sơ bị trả lại, người dùng có hiểu lý do không?
- Ngoại lệ nào xảy ra ít nhưng gây thiệt hại lớn?
- Ai xử lý công việc khi người phụ trách vắng mặt?

Nên xem cả trường hợp điển hình và trường hợp khó. Chỉ quan sát một nhân viên thành thạo có thể bỏ sót khó khăn của người mới; chỉ nghe người khiếu nại nhiều nhất có thể làm lệch ưu tiên.

Sơ đồ quy trình cần phản ánh cả thời gian thao tác lẫn thời gian chờ. Tự động điền giúp tiết kiệm vài phút, nhưng chưa chắc giải quyết được việc hồ sơ chờ duyệt nhiều ngày. Đồng thời, không nên chuyển một quy trình thừa thành phần mềm nhanh hơn mà chưa hỏi liệu bước đó còn cần thiết không.

### 3.3. Bắt buộc dùng không đồng nghĩa với chấp nhận giá trị

Khi công cụ cũ bị khóa, tỷ lệ đăng nhập vào công cụ mới có thể đạt gần toàn bộ nhân viên. Đây là bằng chứng việc chuyển kênh đã diễn ra, không phải bằng chứng công việc tốt hơn.

Cần kiểm tra thêm:

- Người dùng có hoàn thành công việc đúng ngay lần đầu không?
- Có nhập lại cùng thông tin ở ngoài hệ thống không?
- Tổng thời gian từ lúc bắt đầu đến khi nhận kết quả thay đổi thế nào?
- Gánh nặng có bị chuyển từ bộ phận này sang bộ phận khác không?
- Người dùng có hiểu và xử lý được ngoại lệ không?

Nếu nhân viên phải lập bảng tính riêng rồi chép vào hệ thống, lượt sử dụng cao có thể đang che một chi phí vận hành. Những cách làm ngoài luồng là tín hiệu cần nghiên cứu, không nên vội quy kết là người dùng chống đối.

### 3.4. Ưu tiên dựa trên giá trị toàn quy trình

Một tính năng tiết kiệm 3 phút cho 1.000 nhân viên nhưng làm bộ phận hỗ trợ tăng hàng trăm giờ xử lý ngoại lệ có thể không đáng đầu tư. Cần nhìn tổng tác động đến các vai trò, bao gồm khối lượng công việc và rủi ro chuyển tiếp.

Các nhóm giá trị thường gặp:

1. **Năng suất:** giảm thao tác hoặc giảm thời gian chờ có thể tác động.
2. **Chất lượng:** ít sai dữ liệu, ít làm lại, quyết định nhất quán hơn.
3. **Kiểm soát:** phân quyền phù hợp, truy vết được, giảm rủi ro trong phạm vi đã xác định.
4. **Khả năng mở rộng hoạt động:** xử lý thêm khối lượng mà không cần tăng tương ứng nguồn lực.
5. **Trải nghiệm nhân viên:** công việc dễ hiểu, dễ hoàn tất, giảm gián đoạn.

Không phải giá trị nào cũng quy được thành tiền với độ tin cậy như nhau. Cần ghi rõ giả định thay vì cộng mọi lợi ích thành một con số có vẻ chính xác.

### 3.5. Ra mắt là thay đổi cách làm việc

Một sản phẩm nội bộ có thể đúng về phần mềm nhưng thất bại vì vai trò, quy định và dữ liệu cũ chưa được chuẩn bị. Kế hoạch ra mắt thường cần:

- Chọn nhóm thí điểm có công việc thật và đại diện cho phạm vi ban đầu.
- Chỉ rõ ai thay đổi thao tác gì, từ thời điểm nào.
- Chuẩn bị dữ liệu chuyển đổi và kiểm tra quyền truy cập.
- Đào tạo theo tác vụ, không chỉ trình diễn danh sách màn hình.
- Có đầu mối hỗ trợ, xử lý ngoại lệ và phương án khi hệ thống gặp sự cố.
- Quyết định khi nào dừng công cụ cũ, ai phê duyệt và cách bảo toàn dữ liệu cần thiết.

Vận hành song song có thể giảm rủi ro ban đầu nhưng tạo nhập liệu kép. Nhóm cần giới hạn thời gian, tiêu chí kết thúc và trách nhiệm đối chiếu, thay vì coi chạy song song vô thời hạn là phương án an toàn mặc định.

## 4. Quản trị sản phẩm nền tảng: làm cho việc tạo giá trị phía trên trở nên dễ và đáng tin cậy

### 4.1. Xác định khách hàng trực tiếp và kết quả ở phía sau

Với nền tảng danh tính, khách hàng trực tiếp có thể là các đội xây ứng dụng. Người dùng cuối cần đăng nhập, khôi phục tài khoản và truy cập đúng quyền. Đội tích hợp cần tài liệu rõ, môi trường thử, công cụ chẩn đoán và hành vi ổn định.

Nếu chỉ tối ưu số lượng API, nhóm có thể tạo ra giao diện rất phong phú nhưng khó sử dụng. Nếu chỉ nhìn trải nghiệm kỹ sư, nhóm có thể bỏ sót việc một lỗi quyền truy cập làm người dùng cuối không hoàn thành được công việc.

Một mô tả giá trị có ích phải nối được cả hai lớp:

> Giúp các đội ứng dụng triển khai luồng đăng nhập tiêu chuẩn nhanh hơn và vận hành ổn định hơn, để người dùng cuối truy cập đúng dịch vụ mà không phải tạo nhiều tài khoản rời rạc.

### 4.2. Tìm phần chung có thật, không gom mọi nhu cầu thành một hệ thống

Nền tảng có thể giảm việc nhiều đội tự xây cùng năng lực. Nhưng các nhu cầu bề ngoài giống nhau chưa chắc có cùng quy tắc, mức độ quan trọng hoặc lịch thay đổi.

Trước khi dùng chung, cần hỏi:

- Những nhóm nào có cùng vấn đề, và bằng chứng lặp lại nằm ở đâu?
- Phần nào thực sự chung, phần nào phải để nhóm sử dụng tự quyết?
- Chi phí tích hợp và thay đổi có thấp hơn việc mỗi nhóm tự làm không?
- Sự phụ thuộc mới có làm chậm nhóm sử dụng hoặc tạo điểm lỗi lan rộng không?
- Có người chịu trách nhiệm hỗ trợ và đầu tư sau lần phát hành đầu không?

Một nền tảng khả thi không phải là bộ tổng hợp mọi yêu cầu riêng. Nó cần một ranh giới rõ: giải quyết các trường hợp chung đã chọn, cung cấp cơ chế mở rộng có kiểm soát và từ chối phần nằm ngoài phạm vi khi cần.

### 4.3. Trải nghiệm tích hợp cũng là trải nghiệm sản phẩm

Hành trình của người dùng nền tảng thường gồm:

```mermaid
flowchart TD
    A["Biết đến năng lực"] --> B{"Phù hợp với hành trình cần phục vụ?"}
    B -->|Có| C["Được cấp quyền thử"]
    B -->|Không| X["Ghi nhận khoảng trống và chọn phương án khác"]
    C --> D["Tích hợp thử"]
    D --> E{"Đạt tiêu chí tích hợp và vận hành?"}
    E -->|Chưa| F["Chẩn đoán lỗi hoặc bổ sung điều kiện sẵn sàng"]
    F --> D
    E -->|Đạt| G["Đưa vào môi trường thật"]
    G --> H["Vận hành và xử lý sự cố"]
    H --> I["Nâng cấp hoặc rời bỏ có kế hoạch"]
```

Ở mỗi bước, nhóm có thể mất người dùng. Một API hoạt động đúng nhưng phải chờ nhiều tuần để được cấp quyền vẫn tạo ra trải nghiệm kém. Tài liệu, ví dụ, thông báo lỗi, trang trạng thái và công cụ hỗ trợ đều là một phần của sản phẩm nền tảng.

“Thời gian đến giá trị đầu tiên” nên kết thúc ở một kết quả có ý nghĩa, chẳng hạn tích hợp thành công một hành trình thật trong môi trường phù hợp. Việc tạo khóa truy cập hoặc gọi được một API mẫu chưa chắc đã đủ.

Tự phục vụ là mục tiêu hữu ích khi có nhu cầu lặp lại, nhưng không nhất thiết loại bỏ mọi hỗ trợ con người. Tích hợp phức tạp hoặc có rủi ro cao vẫn có thể cần tư vấn, kiểm tra và phê duyệt phù hợp.

### 4.4. Tính ổn định và hợp đồng sử dụng tạo ra niềm tin

Khi nhiều sản phẩm phụ thuộc vào nền tảng, một thay đổi có thể ảnh hưởng đến nhiều hành trình cùng lúc. Vì thế, nhóm cần quản trị rõ:

- Hành vi được cam kết và giới hạn sử dụng.
- Cách cấp quyền, bảo vệ dữ liệu và phân chia trách nhiệm.
- Mục tiêu chất lượng dịch vụ cùng cách đo.
- Chính sách phiên bản, thay đổi không tương thích và ngừng hỗ trợ.
- Kênh thông báo, thời gian chuyển đổi và đầu mối xử lý sự cố.

Mục tiêu mức dịch vụ, thường gọi là SLO, là mục tiêu đo lường về chất lượng dịch vụ, ví dụ tỷ lệ thành công hoặc độ trễ trong một khoảng thời gian xác định. Cam kết mức dịch vụ, thường gọi là SLA, có thể là thỏa thuận với nghĩa vụ và hệ quả cụ thể. Không nên dùng hai thuật ngữ này thay thế nhau hoặc tự hứa cam kết khi tổ chức chưa có khả năng đáp ứng.

Một ví dụ mục tiêu cần định nghĩa đủ là “tỷ lệ yêu cầu hợp lệ được xử lý thành công trong tháng”. Nhóm vẫn phải thống nhất thế nào là hợp lệ, nguồn đo, phạm vi lỗi và cửa sổ tính. Một tỷ lệ đẹp nhờ loại bỏ phần lớn lỗi khỏi mẫu số không giúp khách hàng tin tưởng hơn.

### 4.5. Phân biệt nền tảng kỹ thuật với nền tảng nhiều phía

Một chợ trực tuyến kết nối người bán và người mua có thể là nền tảng nhiều phía. Khi đó, quản trị sản phẩm cần xem xét sự cân bằng giữa các phía, chất lượng nguồn cung, độ tin cậy và khả năng hình thành giao dịch.

Một nền tảng triển khai phần mềm nội bộ không nhất thiết có cơ chế tương tự. Nó có thể tạo giá trị chủ yếu nhờ tiêu chuẩn hóa, giảm việc lặp lại và phân bổ chi phí dùng chung.

Không nên mặc định mọi nền tảng đều có hiệu ứng mạng. Hiệu ứng mạng xuất hiện khi việc có thêm người hoặc bên tham gia làm giá trị đối với người khác tăng lên trong một cơ chế cụ thể. Nhiều đội dùng chung hơn cũng có thể chỉ làm tăng tải và hỗ trợ. Muốn lập luận có hiệu ứng mạng, cần nêu rõ ai được lợi, lợi như thế nào và bằng chứng nào kiểm chứng được lập luận đó.

## 5. So sánh để chọn cách khám phá, ưu tiên và ra mắt

Bảng dưới đây đối chiếu các bối cảnh thường gặp. Cột sản phẩm số cho khách hàng bên ngoài chỉ là một trường hợp của sản phẩm số, không phải nhóm tách biệt hoàn toàn với nội bộ và nền tảng.

| Khía cạnh | Sản phẩm số cho khách hàng bên ngoài | Sản phẩm nội bộ | Sản phẩm nền tảng |
|---|---|---|---|
| Người dùng chính cần hiểu | Cá nhân hoặc tổ chức sử dụng sản phẩm | Các vai trò trong quy trình nội bộ | Đội tích hợp, đơn vị sử dụng và người hưởng lợi phía sau |
| Người cấp ngân sách | Có thể là người dùng, người mua hoặc bên tài trợ khác | Thường là lãnh đạo hoặc khối chức năng | Có thể là doanh nghiệp khách hàng hoặc ngân sách dùng chung |
| Cơ chế tạo giá trị thường gặp | Giải quyết nhu cầu để tạo sử dụng, chi trả hoặc kết quả kinh doanh | Nâng hiệu quả, chất lượng và khả năng kiểm soát công việc | Giúp bên khác cung cấp giá trị nhanh, ổn định hoặc hiệu quả hơn |
| Cách tìm hiểu quan trọng | Nghiên cứu nhu cầu, hành vi và lựa chọn thay thế | Quan sát quy trình thật, ngoại lệ và ràng buộc tổ chức | Theo dõi hành trình tích hợp, vận hành và nhu cầu chung của nhiều đội |
| Rủi ro đo sai | Đếm lượt tải, đăng ký thay cho giá trị và duy trì sử dụng | Đếm đăng nhập bắt buộc thay cho hiệu quả công việc | Đếm API, lưu lượng hoặc đội đã đăng ký thay cho sử dụng thành công |
| Ưu tiên thường cần cân bằng | Giá trị khách hàng, kinh doanh, chi phí và rủi ro | Giá trị toàn quy trình, kiểm soát và chi phí thay đổi | Giá trị tái sử dụng, nhu cầu chung, độ tin cậy và gánh nặng tích hợp |
| Trọng tâm ra mắt | Tìm đúng người dùng, truyền đạt giá trị, hỗ trợ bắt đầu sử dụng | Chuyển đổi quy trình, dữ liệu, vai trò và cách hỗ trợ | Tài liệu, môi trường thử, nhóm tích hợp sớm và kế hoạch chuyển đổi |

### 5.1. Cùng một phương pháp, khác đơn vị phân tích

Phỏng vấn, quan sát, thử nguyên mẫu và đo hành vi đều có thể áp dụng cho cả ba bối cảnh. Điều thay đổi là đơn vị cần phân tích:

- Một ứng dụng học tập có thể tập trung vào một người học và hành trình học lặp lại.
- Cổng mua sắm cần xem một đề nghị đi qua nhiều vai trò, không chỉ một màn hình.
- Nền tảng danh tính cần xem một đội tích hợp và hành trình người dùng cuối mà đội đó triển khai.

Nếu chọn đơn vị quá hẹp, nhóm có thể tối ưu một bước nhưng làm toàn hệ thống tệ hơn. Nếu chọn quá rộng, vấn đề trở nên mơ hồ và khó kiểm chứng. Hãy bắt đầu bằng một hành trình có điểm đầu, điểm cuối, đối tượng và điều kiện thành công rõ ràng.

### 5.2. Ưu tiên không chỉ là cho điểm tính năng

Một khung ưu tiên đơn giản có thể xem xét:

1. Vấn đề quan trọng đến mức nào và xảy ra thường xuyên đến đâu?
2. Có bao nhiêu người hoặc nhóm thực sự chịu tác động?
3. Bằng chứng về lợi ích dự kiến mạnh đến đâu?
4. Tổng công sức, chi phí vận hành và chi phí chuyển đổi là gì?
5. Có phụ thuộc, nghĩa vụ hoặc rủi ro nào cần xử lý trước không?

Số điểm chỉ hỗ trợ thảo luận. Một công việc bắt buộc để duy trì an toàn hoặc đáp ứng nghĩa vụ đã xác định không nên bị bỏ qua chỉ vì khó gắn doanh thu. Ngược lại, “lãnh đạo yêu cầu” hay “đây là nền tảng chiến lược” không thay được lý do đầu tư.

Với sản phẩm nội bộ, cần tránh để bộ phận đông người luôn thắng dù vấn đề ít nghiêm trọng. Với nền tảng, cần tránh để một khách hàng lớn kéo toàn bộ lộ trình sang các trường hợp riêng. Với sản phẩm bên ngoài, cần tránh ưu tiên thu hút người mới trong khi hành trình tạo giá trị hiện có đang hỏng.

### 5.3. Lộ trình cần thể hiện kết quả và điều kiện học hỏi

Thay vì chỉ ghi “Quý tới: xây cổng tự phục vụ”, có thể mô tả:

> Mục tiêu: giúp các đội ứng dụng đủ điều kiện tích hợp luồng danh tính tiêu chuẩn với ít chờ đợi hơn. Bắt đầu bằng hai đội thí điểm; xác minh các bước đang tốn thời gian trước khi đầu tư tự động hóa rộng. Chỉ mở rộng khi hành trình tích hợp hoàn tất và chất lượng vận hành đạt ngưỡng đã thống nhất.

Cách viết này vẫn cần kế hoạch giao hàng, nhưng làm rõ tại sao đầu tư và khi nào nên điều chỉnh. Nếu phát hiện nút thắt nằm ở quyền phê duyệt chứ không nằm ở công cụ, nhóm có thể đổi giải pháp mà không đánh mất mục tiêu.

## 6. Đo thành công đúng với cơ chế tạo giá trị

### 6.1. Dùng một hệ chỉ số có quan hệ, không tìm một con số cho mọi việc

Một hệ đo lường gọn thường cần ba lớp:

- **Kết quả:** điều gì tốt hơn cho người dùng và tổ chức?
- **Tín hiệu dẫn đường:** hành vi hoặc điều kiện nào cho thấy nhóm đang tiến gần kết quả?
- **Chỉ số bảo vệ:** điều gì không được xấu đi trong khi tối ưu kết quả?

| Bối cảnh | Ví dụ kết quả | Ví dụ tín hiệu dẫn đường | Ví dụ chỉ số bảo vệ |
|---|---|---|---|
| Ứng dụng đặt lịch | Nhiều lịch hẹn phù hợp được thực hiện thành công hơn | Tỷ lệ người dùng đủ điều kiện đặt được lịch | Hủy lịch, khiếu nại, chi phí hỗ trợ |
| Cổng duyệt mua sắm nội bộ | Giảm thời gian hoàn tất đề nghị hợp lệ | Tỷ lệ hồ sơ đúng ngay lần đầu | Sai phê duyệt, công việc ngoài luồng, tải hỗ trợ |
| Nền tảng danh tính | Đội ứng dụng đưa luồng tiêu chuẩn vào sử dụng nhanh và ổn định hơn | Tích hợp thử thành công, hoàn thành các bước sẵn sàng | Sự cố, lỗi phân quyền, chi phí phục vụ |

Tín hiệu dẫn đường vẫn là giả thuyết về mối liên hệ với kết quả. Có thể nhiều đội tích hợp thử nhưng không đưa vào sử dụng thật. Khi đó cần tìm nút thắt thay vì báo thành công dựa trên thử nghiệm ban đầu.

### 6.2. Định nghĩa mẫu số, phạm vi và thời gian

Giả sử một nền tảng có sáu đội được nhắc đến trong kế hoạch. Chỉ năm đội có nhu cầu và đáp ứng điều kiện sử dụng ở giai đoạn hiện tại; ba trong số năm đội đã chạy hành trình tiêu chuẩn trong môi trường thật.

```text
Tỷ lệ áp dụng trong nhóm đủ điều kiện = 3 / 5 = 60%
```

Báo cáo cần ghi đây là tỷ lệ theo đội trong nhóm đủ điều kiện ở thời điểm đo. Nếu muốn báo tỷ lệ trên toàn bộ sáu đội, con số là 50% và có ý nghĩa khác. Không nên thay mẫu số giữa các kỳ mà không giải thích. Cũng không nên gọi “đã đăng ký tài khoản” là “đã áp dụng” nếu chưa có sử dụng thực tế.

Với công việc diễn ra theo tháng, không hoạt động trong một tuần chưa chắc là rời bỏ sản phẩm. Tần suất đo cần tương ứng với tần suất phát sinh nhu cầu. Đối với quy trình nhiều vai trò, nên theo dõi theo loại hồ sơ, bộ phận hoặc mức độ phức tạp để không so sánh những tập công việc khác nhau.

### 6.3. Tách thời gian thao tác, thời gian chờ và thời gian làm lại

Ba loại thời gian này dẫn đến những quyết định khác nhau:

- **Thời gian thao tác:** người dùng trực tiếp thực hiện công việc.
- **Thời gian chờ:** hồ sơ chưa được xử lý vì hàng đợi, thiếu thông tin hoặc phụ thuộc.
- **Thời gian làm lại:** công sức sửa lỗi hoặc bổ sung sau lần xử lý đầu.

Giảm thời gian thao tác không đảm bảo giảm thời gian toàn hành trình. Tối ưu trung bình cũng có thể che các trường hợp chờ rất lâu. Khi thích hợp, nên xem thêm trung vị, các phân vị cao và tỷ lệ quá hạn, thay vì chỉ xem một số trung bình.

Với nền tảng, tương tự cần phân biệt thời gian kỹ sư thực sự tích hợp với thời gian lịch từ lúc bắt đầu đến khi đưa vào vận hành. Tự động hóa phần thao tác không giải quyết được mọi thời gian chờ phê duyệt.

### 6.4. Không đánh đồng năng lực được giải phóng với tiết kiệm tiền mặt

Nếu nhân viên tiết kiệm 100 giờ mỗi tháng nhưng tổng chi phí nhân sự không đổi, tổ chức có thêm năng lực xử lý công việc. Đó có thể là lợi ích đáng kể, nhưng chưa phải 100 giờ chi phí đã biến mất.

Muốn tuyên bố tiết kiệm tiền mặt, cần chỉ rõ khoản chi thực tế nào được giảm và trong thời gian nào. Muốn tuyên bố tăng sản lượng nhờ thời gian tiết kiệm, cần kiểm tra thời gian đó có thực sự được dùng cho công việc khác không. Chi phí xây dựng, vận hành, đào tạo và chuyển đổi cũng phải được tính ở cùng phạm vi đánh giá.

### 6.5. Kiểm tra tác động thay vì chỉ nhìn trước và sau

So sánh trước và sau là bước khởi đầu, chưa đủ để khẳng định nguyên nhân. Khối lượng công việc, chất lượng đầu vào, chính sách và nhân sự có thể cùng thay đổi.

Tùy bối cảnh, nhóm có thể dùng thí điểm theo giai đoạn, nhóm so sánh phù hợp hoặc thử nghiệm có kiểm soát nếu khả thi và không gây rủi ro không chấp nhận được. Nếu chưa có thiết kế đủ mạnh, báo cáo nên nói “ghi nhận thay đổi sau khi triển khai” và nêu các yếu tố khác, thay vì khẳng định mọi cải thiện đều do sản phẩm gây ra.

## 7. Sản phẩm mẫu: cổng mua sắm và nền tảng quy trình

### 7.1. Bối cảnh và vấn đề cần giải quyết

Một công ty giả định đang xử lý đề nghị mua sắm qua email. Nhân viên nhập thông tin không đồng nhất; bộ phận mua hàng thường phải hỏi lại; người đề nghị không biết hồ sơ đang chờ ai.

Người tài trợ đề nghị “xây một cổng có nhiều màn hình hơn và một báo cáo tổng hợp”. Nhóm sản phẩm chuyển yêu cầu đó thành câu hỏi khám phá:

> Làm sao để nhân viên gửi đề nghị hợp lệ ngay lần đầu và biết được bước tiếp theo, đồng thời giúp bộ phận mua hàng xử lý mà không phải thu thập lại cùng thông tin?

Nhóm quan sát nhân viên lập đề nghị, người duyệt và bộ phận mua hàng. Họ tách các trường hợp thông thường khỏi mua sắm cần kiểm tra đặc biệt. Giai đoạn đầu chỉ phục vụ trường hợp thông thường; các ngoại lệ vẫn có đường xử lý rõ ràng, không bị âm thầm loại khỏi quy trình.

### 7.2. Giả thuyết và phạm vi giải pháp ban đầu

Giả thuyết ban đầu gồm:

1. Hướng dẫn theo ngữ cảnh và kiểm tra dữ liệu trước khi gửi sẽ giảm hồ sơ phải bổ sung.
2. Trạng thái cùng người phụ trách bước tiếp theo sẽ giảm số lần hỏi thủ công.
3. Một hàng đợi tập trung giúp bộ phận mua hàng ưu tiên và phát hiện hồ sơ chờ lâu.

Nhóm thử nguyên mẫu với người dùng thật trước khi tự động hóa toàn bộ. Họ kiểm tra người dùng có hiểu yêu cầu đầu vào và phân biệt được “đã gửi”, “đang duyệt”, “cần bổ sung” hay không. Với các trường hợp cần kiểm soát đặc biệt, nhóm làm việc cùng người chịu trách nhiệm để không vô tình bỏ qua bước cần thiết.

Phạm vi ban đầu chưa bao gồm một bộ máy quy trình có thể tùy biến cho mọi phòng ban. Nhu cầu giải quyết một quy trình có thật không tự động chứng minh cần một nền tảng tổng quát.

### 7.3. Diễn giải số liệu về năng suất

Giả sử cùng một loại công việc có 1.200 hồ sơ mỗi tháng. Số liệu dùng để lập phương án ban đầu như sau:

| Đại lượng | Trước thay đổi | Sau thay đổi trong kịch bản đánh giá |
|---|---:|---:|
| Số hồ sơ mỗi tháng | 1.200 | 1.200 |
| Thời gian thao tác ban đầu trung bình mỗi hồ sơ | 9 phút | 4 phút |
| Tỷ lệ hồ sơ cần làm lại | 8% | 3% |
| Thời gian làm lại thêm cho mỗi hồ sơ lỗi | 20 phút | 20 phút |

Giả định thời gian thao tác ban đầu chưa bao gồm thời gian làm lại và mỗi hồ sơ cần làm lại chỉ phát sinh một lần làm lại theo mức trung bình nêu trên. Phép tính minh họa:

```text
Thời gian thao tác trước = 1.200 × 9 / 60 = 180 giờ/tháng
Thời gian thao tác sau   = 1.200 × 4 / 60 =  80 giờ/tháng
Năng lực thao tác được giải phóng                  = 100 giờ/tháng

Hồ sơ làm lại trước = 1.200 × 8% = 96 hồ sơ/tháng
Hồ sơ làm lại sau   = 1.200 × 3% = 36 hồ sơ/tháng
Thời gian làm lại giảm = (96 − 36) × 20 / 60       =  20 giờ/tháng

Tổng năng lực được giải phóng trong phạm vi tính  = 120 giờ/tháng
```

Không cộng thêm 20 giờ nếu con số 9 phút và 4 phút đã bao gồm làm lại. Không gọi 120 giờ là tiền mặt tiết kiệm nếu chưa có khoản chi thực tế được giảm. Cũng không cộng các ngày chờ duyệt vào giờ công được giải phóng, vì thời gian chờ không đồng nghĩa nhân viên làm việc liên tục trong toàn bộ khoảng đó.

Trước khi kết luận, nhóm cần kiểm tra số liệu có cùng phạm vi vai trò, cùng loại hồ sơ và cùng cách đo không; có công việc mới chuyển sang người khác không; chi phí hỗ trợ sau triển khai là bao nhiêu. Đồng thời theo dõi thời gian toàn hành trình và các sai sót kiểm soát, vì năng suất không phải kết quả duy nhất.

### 7.4. Khi nào nên cân nhắc phát triển thành nền tảng?

Sau thí điểm, hai đơn vị khác muốn dùng một số năng lực tương tự: phân quyền theo vai trò, luồng duyệt và thông báo trạng thái. Đây là tín hiệu để khám phá khả năng dùng chung, chưa phải quyết định lập nền tảng.

Nhóm cần kiểm tra:

- Cấu trúc công việc của các đơn vị giống nhau đến đâu?
- Phần luồng duyệt có thật sự dùng chung hay mỗi nơi có quy tắc khác hẳn?
- Các đơn vị có sẵn sàng dùng năng lực tiêu chuẩn và chịu chi phí chuyển đổi không?
- Ai sở hữu quy tắc nghiệp vụ, ai vận hành năng lực dùng chung?
- Lợi ích giảm xây lặp có lớn hơn chi phí trừu tượng hóa, hỗ trợ và phối hợp không?

Nếu có bằng chứng đủ mạnh, có thể tách năng lực chung ở mức phù hợp, giữ phần nghiệp vụ đặc thù tại từng sản phẩm và thử với một đội sử dụng bổ sung. Nếu chưa có, tiếp tục tối ưu cổng mua sắm như một sản phẩm nội bộ vẫn là lựa chọn hợp lý.

Sau khi có vai trò nền tảng, nhóm phải bổ sung kết quả cần đo: thời gian đội mới tích hợp, tỷ lệ tích hợp đi đến vận hành thật, mức hỗ trợ cần thiết và độ tin cậy của năng lực dùng chung. Số liệu hồ sơ mua sắm vẫn quan trọng nhưng không còn mô tả toàn bộ giá trị nền tảng.

### 7.5. Đầu ra hoàn chỉnh: bản quyết định thí điểm và tiêu chí nghiệm thu

Bản dưới đây cụ thể hóa tình huống ở mục 7.1–7.4. Các quy tắc và ngưỡng là **đề xuất giả định của ca học tập**, không phải chính sách mua sắm chung. Số liệu 1.200 hồ sơ/tháng, 9 → 4 phút và 8% → 3% vẫn là kịch bản đánh giá, chưa phải kết quả thí điểm đã quan sát.

| Thành phần quyết định | Nội dung dùng để bàn giao |
|---|---|
| Định vị và người dùng | Sản phẩm số nội bộ cho người đề nghị, người duyệt và bộ phận mua hàng; chưa định vị là nền tảng dùng chung cho mọi quy trình. Người tài trợ là khối vận hành. |
| Phạm vi ban đầu | Hai phòng ban thí điểm trong bốn tuần với đề nghị thông thường; thu thập loại hàng, mục đích, số tiền dự kiến, trung tâm chi phí và tài liệu chứng minh. Mua sắm đặc biệt chuyển tuyến kiểm tra riêng. |
| Luồng cốt lõi | Nháp → kiểm tra dữ liệu → đang duyệt → bộ phận mua hàng xử lý → hoàn tất hoặc từ chối có lý do. Khi cần bổ sung, trả về người đề nghị, ghi rõ trường cần sửa rồi gửi lại cùng mã hồ sơ. |
| Trách nhiệm | Khối vận hành sở hữu quy tắc và quyết định mở rộng; bộ phận mua hàng quản lý hàng đợi và ngoại lệ; đội sản phẩm theo dõi số liệu; kỹ thuật chịu trách nhiệm khôi phục và phân quyền. |
| Kết quả và phép đo | Đo trung vị và P90 thời gian lịch từ lần gửi đầu đến quyết định cuối, theo cùng loại hồ sơ; báo riêng thời gian thao tác và làm lại. P90 là mức mà 90% hồ sơ đã hoàn tất không vượt quá; báo thêm số hồ sơ còn mở và tuổi chờ để không che tồn đọng. |
| Tín hiệu và bảo vệ | Tỷ lệ hồ sơ thông thường không cần trả bổ sung trong nhóm đã có quyết định cuối; theo dõi riêng hồ sơ chưa kết thúc. Chỉ số bảo vệ: sai phê duyệt, giờ hỗ trợ, công việc ngoài luồng và hồ sơ quá hạn. Không tính đăng nhập là hoàn thành công việc. |
| Quyết định sau thí điểm | Chỉ cân nhắc mở rộng nếu P90 giảm ít nhất 20% so với bốn tuần nền cùng loại hồ sơ, tỷ lệ làm lại ≤ 3%, giờ hỗ trợ không vượt kỳ nền và không phát hiện phê duyệt trái quyền. Nếu ít hơn 100 hồ sơ có quyết định cuối, kéo dài quan sát thay vì kết luận đạt. Các ngưỡng phải được chấp thuận trước khi đo. |
| Phương án dự phòng | Khi cổng lỗi, đầu mối mua hàng nhận đề nghị qua kênh dự phòng được kiểm soát, cấp mã để đối chiếu; khi khôi phục, nhập và kiểm tra trùng trước khi xử lý tiếp. Không tự phê duyệt vì sự cố. |

**Bảng quy tắc định tuyến:** đánh giá theo thứ tự từ trên xuống; quy tắc đầu tiên phù hợp quyết định hành động.

| Điều kiện | Hành động | Dữ liệu và trách nhiệm phải giữ |
|---|---|---|
| Tài khoản không có quyền tạo hoặc xem hồ sơ | Từ chối thao tác; không trả nội dung hồ sơ của phòng ban khác | Ghi sự kiện truy cập phục vụ điều tra theo quyền được giao |
| Thiếu dữ liệu bắt buộc | Giữ ở Nháp, chỉ rõ trường thiếu, chưa đưa vào hàng đợi duyệt | Người đề nghị bổ sung; không tạo một hồ sơ mới sau mỗi lần sửa |
| Đủ dữ liệu nhưng thuộc mua sắm đặc biệt | Chuyển hàng đợi kiểm tra đặc biệt, không chạy luồng tự động thông thường | Bộ phận mua hàng nhận trách nhiệm; giữ mã hồ sơ và lý do chuyển tuyến |
| Đề nghị thông thường, người duyệt đã được cấu hình và có mặt | Chuyển Đang duyệt, hiển thị người chịu trách nhiệm bước tiếp theo | Người duyệt quyết định; lưu thời điểm và lý do nếu trả bổ sung hoặc từ chối |
| Không xác định được người duyệt hoặc người duyệt vắng mặt | Giữ Chờ phân công và báo đầu mối mua hàng; không tự bỏ qua bước duyệt | Đầu mối xác minh người thay thế có thẩm quyền trước khi phân công |

**Tiêu chí nghiệm thu Given–When–Then:**

1. **Given** đề nghị thông thường đủ dữ liệu và có người duyệt hợp lệ, **When** nhân viên gửi, **Then** hồ sơ có một mã, trạng thái Đang duyệt và người chịu trách nhiệm tiếp theo; chưa được coi là mua sắm đã hoàn tất.
2. **Given** đề nghị thiếu trung tâm chi phí, **When** nhân viên gửi, **Then** hệ thống chỉ rõ trường thiếu, giữ Nháp và không tạo công việc duyệt.
3. **Given** hồ sơ đủ dữ liệu nhưng gắn cờ kiểm tra đặc biệt, **When** gửi, **Then** hồ sơ đến hàng đợi riêng, người đề nghị thấy lý do chuyển và không có phê duyệt tự động.
4. **Given** người duyệt vắng mặt, **When** hồ sơ cần phân công, **Then** hồ sơ ở Chờ phân công, đầu mối nhận thông báo và chỉ người thay thế đã xác minh mới được duyệt.
5. **Given** nhân viên không được phép xem hồ sơ của phòng ban khác, **When** mở đường dẫn hồ sơ đó, **Then** yêu cầu bị từ chối mà không lộ chi tiết; báo cáo tổng hợp không mở rộng quyền xem hồ sơ gốc.

Thí điểm đi từ quan sát công việc, thử nguyên mẫu với ba vai trò, nghiệm thu các nhánh trên, đào tạo và bật cho hai phòng ban đến rà soát kết quả hằng tuần. Cuối bốn tuần, người tài trợ xem cả dữ liệu định lượng lẫn phản hồi và yếu tố gây nhiễu để chọn mở rộng, điều chỉnh hoặc dừng. Chênh lệch trước–sau chỉ là tín hiệu đánh giá, không tự chứng minh quan hệ nhân quả. Hai đơn vị mới chỉ tham gia khám phá nhu cầu chung, không tự động bị chuyển sang cổng.

### 7.6. Vì sao chọn thiết kế này?

1. **Giới hạn phạm vi trước khi trừu tượng hóa:** hai phòng ban và một loại quy trình giúp kiểm chứng vấn đề cụ thể. Chỉ tách năng lực nền tảng khi đơn vị mới có nhu cầu chung và hành trình tích hợp kiểm chứng được.
2. **Đo giá trị toàn hành trình:** thời gian lịch, giờ thao tác và làm lại trả lời các câu hỏi khác nhau. Giữ cả tuổi chờ hồ sơ mở và tải hỗ trợ tránh làm đẹp số liệu bằng cách bỏ hồ sơ khó hoặc đẩy việc sang đội khác.
3. **Ngoại lệ có người nhận trách nhiệm:** mua sắm đặc biệt và người duyệt vắng mặt không bị loại khỏi hệ thống hay được duyệt mặc định. Mã hồ sơ và lý do chuyển giúp theo dõi tiếp mà vẫn giữ kiểm soát.
4. **Ra mắt gồm con người và vận hành:** phân quyền, đào tạo, dự phòng và đối chiếu trùng quan trọng không kém màn hình mới. Không đóng kênh cũ trước khi phương án dự phòng đã được thử và trách nhiệm được thống nhất.

## 8. Các đánh đổi và dấu hiệu lệch hướng cần nhận biết

### 8.1. Chuẩn hóa hay đáp ứng từng trường hợp riêng?

Chuẩn hóa giúp giảm chi phí và tăng tính nhất quán. Nhưng chuẩn hóa quá mức có thể làm người dùng thực hiện công việc không phù hợp. Tùy biến mọi thứ lại tạo chi phí bảo trì lớn và khiến sản phẩm khó dùng.

Cách xử lý là phân loại phần bắt buộc thống nhất, phần có thể cấu hình và phần không phục vụ. Quyết định dựa trên sự lặp lại của nhu cầu, tác động và chi phí dài hạn, không chỉ khả năng kỹ thuật có thể làm được.

### 8.2. Tốc độ của một đội hay hiệu quả của nhiều đội?

Một đội có thể tự xây nhanh hơn chờ nền tảng. Nền tảng có thể tạo lợi ích dài hạn cho nhiều đội, nhưng cũng có thể trở thành hàng đợi tập trung.

Nhóm nền tảng cần thấy rõ thời gian chờ và mức phụ thuộc mà mình tạo ra. Nhóm sử dụng cần nhìn cả chi phí tự vận hành và duy trì giải pháp riêng. Khi không có lợi ích dùng chung đủ lớn, buộc mọi đội đi qua nền tảng chỉ để tăng tỷ lệ áp dụng là ưu tiên sai.

### 8.3. Thu thập dữ liệu hay bảo vệ sự tin tưởng?

Đo hành vi giúp cải thiện sản phẩm, nhưng dữ liệu nội bộ có thể tiết lộ hiệu suất làm việc, thông tin cá nhân hoặc hoạt động nhạy cảm. Nên ưu tiên dữ liệu cần cho câu hỏi sản phẩm, quyền truy cập phù hợp và mức tổng hợp hợp lý.

Một chỉ số quy trình bị dùng để xếp hạng cá nhân mà không tính độ khó công việc có thể làm người dùng thay đổi hành vi theo hướng né trường hợp khó. Khi đo lường tạo động lực méo mó, số liệu tăng nhưng kết quả thật có thể giảm.

### 8.4. Tối ưu khả năng thu hút hay giữ lời hứa với người đang dùng?

Đầu tư tính năng mới có thể giúp mở rộng thị trường hoặc thu hút thêm đội tích hợp. Nhưng nếu chất lượng hiện tại thấp, mở rộng làm tăng số người bị ảnh hưởng và chi phí hỗ trợ.

Nhóm cần xem xét mức độ sẵn sàng vận hành trước mỗi đợt mở rộng. “Có thể bật cho nhiều người” khác với “có thể cung cấp ổn định cho nhiều người”. Điều này đặc biệt quan trọng khi một nền tảng trở thành phụ thuộc của nhiều sản phẩm khác.

### 8.5. Một số dấu hiệu cần dừng lại để xem xét

| Dấu hiệu | Câu hỏi nên đặt ra |
|---|---|
| Lộ trình chỉ là danh sách yêu cầu từ các bên | Vấn đề và kết quả chung nào đang dẫn dắt ưu tiên? |
| Báo cáo nội bộ chỉ có số tài khoản và đăng nhập | Người dùng làm việc tốt hơn ở điểm nào? |
| Nền tảng có nhiều API nhưng ít tích hợp đi đến vận hành | Người dùng mắc ở đâu trong hành trình từ thử đến dùng thật? |
| Mọi khách hàng nền tảng đều cần mã riêng | Phần chung có thực sự đủ lớn hay phạm vi đang quá rộng? |
| Chi phí vận hành tăng mà không rõ ai nhận giá trị | Có thể nối chi phí với nhóm sử dụng và kết quả cụ thể không? |
| Chỉ số đẹp nhưng hỗ trợ và cách làm ngoài luồng tăng | Phạm vi đo có bỏ sót công việc hoặc tác hại không? |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn một nhãn duy nhất: “Đây là nền tảng nên không phải sản phẩm nội bộ” | Nhầm các trục phân loại, từ đó bỏ qua thay đổi quy trình và vai trò trong tổ chức | Ghi cả ba trục; ví dụ dịch vụ danh tính cho các đội công ty là sản phẩm số, nội bộ và nền tảng nếu có năng lực dùng chung cùng trách nhiệm cung cấp rõ ràng. |
| Báo thành công vì 100% nhân viên đã đăng nhập sau khi khóa công cụ cũ | Đánh đồng chuyển kênh bắt buộc với giá trị; việc nhập lại ngoài hệ thống có thể tăng | Đo hoàn thành đúng ngay lần đầu, thời gian toàn hành trình và công việc ngoài luồng trên nhóm có nhu cầu thật. |
| Gọi hệ thống phục vụ một đội là nền tảng rồi xây cơ chế tùy biến cho mọi phòng ban | Chưa kiểm chứng phần chung, dễ làm tăng chi phí và kéo dài chờ đợi | Khám phá thêm đội sử dụng; tách phần thực sự lặp lại, giữ nghiệp vụ riêng ở sản phẩm và thử tích hợp với một đội bổ sung trước. |
| Gộp đội đã tạo khóa thử với đội đang vận hành để báo tỷ lệ áp dụng | Chọn sai mốc giá trị và mẫu số khiến báo cáo không phản ánh sử dụng thật | Định nghĩa áp dụng là hành trình tiêu chuẩn chạy ở môi trường thật; tách thử nghiệm, đủ điều kiện và bị chặn; ghi rõ cửa sổ đo. |
| Cộng giờ làm lại giảm vào thời gian thao tác đã bao gồm làm lại | Đếm hai lần một lợi ích; phương án đầu tư bị thổi phồng | Kiểm tra thành phần thời gian trước khi tính. Nếu đã bao gồm làm lại, chỉ tính chênh lệch tổng; nếu tách riêng như mục 7.3 mới cộng hai phần. |
| Đổi giờ được giải phóng thành “tiền đã tiết kiệm”, bỏ qua tải hỗ trợ | Giờ rảnh không tự làm chi phí biến mất; công việc có thể chuyển sang vai trò khác | Báo năng lực ròng sau hỗ trợ và chuyển đổi; chỉ ghi tiết kiệm tiền mặt khi xác định được khoản chi thực sự giảm. |
| Buộc mọi đội chuyển sang nền tảng ngay để đạt mục tiêu áp dụng | Ưu tiên con số thay cho độ phù hợp và sẵn sàng vận hành; lỗi có thể lan rộng | Thí điểm theo hành trình phù hợp, chuẩn bị hỗ trợ, phiên bản và dự phòng; chỉ mở rộng khi đạt tiêu chí tích hợp và chỉ số bảo vệ. |

## Bài thực hành

Các dữ kiện dưới đây là giả định độc lập để học tập, không cộng gộp giữa các bài.

### Bài 1. Phân loại trên ba trục

**Đầu vào:** A là ứng dụng theo dõi đơn hàng cho khách mua lẻ; B là cổng chấm công chỉ cho nhân viên; C là dịch vụ xác thực có tài liệu, hỗ trợ và hợp đồng sử dụng cho bốn đội ứng dụng trong công ty. Không có bằng chứng A hoặc B cung cấp năng lực cho đội khác xây lên.

**Đầu ra:** Lập bảng ba dòng, ghi mỗi sáng kiến có thuộc sản phẩm số, nội bộ, nền tảng hay chưa đủ bằng chứng. Nêu người dùng trực tiếp và giải thích vì sao C có thể mang cả ba đặc điểm.

### Bài 2. Sửa báo cáo áp dụng nền tảng

**Đầu vào:** Tại cuối tháng, tám đội nằm trong kế hoạch; hai đội chưa có hành trình thuộc phạm vi hỗ trợ nên chưa đủ điều kiện. Trong sáu đội đủ điều kiện, bốn đội đã chạy hành trình tiêu chuẩn trong môi trường thật, một đội chỉ chạy thử, một đội đang chờ quyền. Báo cáo hiện ghi “6/6 đội đã áp dụng vì đã tạo tài khoản”.

**Đầu ra:** Tính tỷ lệ áp dụng thực tế trong nhóm đủ điều kiện và tỷ lệ trên toàn kế hoạch. Viết lại báo cáo trong ba câu, nêu mốc giá trị, mẫu số, trạng thái bị chặn và dữ liệu cần giữ để so sánh kỳ sau.

### Bài 3. Tính lợi ích khi dữ liệu đã bao gồm làm lại

**Đầu vào:** Một quy trình có 600 hồ sơ/tháng. Tổng thời gian lao động trung bình mỗi hồ sơ, **đã gồm làm lại**, giảm từ 10 xuống 6 phút trên cùng phạm vi vai trò. Kịch bản sau triển khai phát sinh thêm 20 giờ hỗ trợ/tháng ngoài phạm vi thời gian trên. Tỷ lệ làm lại giảm từ 10% xuống 4%; mỗi hồ sơ lỗi mất thêm 15 phút, nhưng thời gian đó đã được tính trong số trung bình. Thời gian lịch từ gửi đến kết thúc giảm từ 5 xuống 3 ngày; chưa có khoản chi nào bị cắt giảm.

**Đầu ra:** Tính số giờ được giải phóng trước và sau khi trừ hỗ trợ mới; chỉ ra phép cộng trùng phải tránh. Viết hai câu báo cáo phân biệt năng lực, thời gian lịch và tiết kiệm tiền mặt; nêu một kiểm tra trước khi quy thay đổi cho sản phẩm.

### Bài 4. Thiết kế cách khám phá, đo lường và ra mắt

Một doanh nghiệp giả định có ba sáng kiến:

1. Ứng dụng để khách hàng tra cứu đơn hàng và gửi yêu cầu hỗ trợ.
2. Công cụ để nhân viên hỗ trợ phân loại và xử lý yêu cầu từ ứng dụng đó.
3. Dịch vụ thông báo dùng chung mà nhiều đội ứng dụng có thể tích hợp, cung cấp quyền truy cập, tài liệu và trách nhiệm vận hành rõ ràng.

Với mỗi sáng kiến, hãy viết ngắn gọn:

- Ai sử dụng trực tiếp, ai hưởng lợi và ai quyết định ngân sách?
- Sáng kiến thuộc những phạm vi nào trong ba khái niệm đã học?
- Một vấn đề cần khám phá trước khi quyết định giải pháp là gì?
- Một kết quả, một tín hiệu dẫn đường và một chỉ số bảo vệ phù hợp là gì?
- Việc gì cần chuẩn bị ngoài viết phần mềm để ra mắt thành công?

Sau đó phân tích đề xuất: “Bắt buộc tất cả các đội dùng dịch vụ thông báo ngay tháng sau để đạt 100% áp dụng”. Những dữ kiện nào còn thiếu để đánh giá đề xuất này?

**Đầu ra:** Một bảng ba dòng trả lời đủ năm nhóm câu hỏi trên, kèm quyết định cho đề xuất chuyển đổi bắt buộc và ít nhất ba điều kiện cần kiểm chứng trước khi mở rộng. Không tự coi người dùng, người trả tiền và người hưởng lợi là một vai trò.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Sáng kiến | Số | Nội bộ | Nền tảng | Người dùng trực tiếp |
|---|---|---|---|---|
| A | Có | Không phải đối tượng chính | Chưa có bằng chứng | Khách mua lẻ |
| B | Có | Có | Chưa có bằng chứng | Nhân viên |
| C | Có | Có | Có | Các đội tích hợp xác thực |

C cung cấp năng lực số dùng chung cho các đội nội bộ tạo hành trình phía trên, nên ba đặc điểm không mâu thuẫn. A và B không tự trở thành nền tảng chỉ vì có phần mềm hoặc nhiều người dùng.

**Bài 2.** Tỷ lệ là 4/6 ≈ **66,7%** trong nhóm đủ điều kiện và 4/8 = **50%** trên toàn kế hoạch. Báo cáo mẫu: “Cuối tháng, bốn trong sáu đội đủ điều kiện đã vận hành hành trình tiêu chuẩn ở môi trường thật, tương đương 66,7%; tính trên tám đội của kế hoạch là 50%. Một đội mới chạy thử, một đội đang chờ quyền và hai đội chưa có hành trình trong phạm vi hỗ trợ nên không được gọi là đã áp dụng. Giữ danh sách đội, lý do đủ/không đủ điều kiện, mốc vào vận hành và định nghĩa áp dụng cho kỳ sau; khi mẫu số thay đổi phải giải thích.” Tạo tài khoản chỉ là bước đầu, không chứng minh hành trình đã tạo giá trị.

**Bài 3.** Chênh lệch tổng lao động là 600 × (10 − 6) / 60 = **40 giờ/tháng**; sau trừ hỗ trợ mới còn **20 giờ/tháng**. Không cộng thêm 600 × (10% − 4%) × 15 / 60 = 9 giờ vì phần làm lại đã nằm trong số 10 và 6 phút. Báo cáo mẫu: “Kịch bản cùng phạm vi cho thấy 20 giờ năng lực ròng được giải phóng mỗi tháng sau hỗ trợ mới; chưa có căn cứ gọi là tiền mặt tiết kiệm. Thời gian lịch giảm hai ngày là lợi ích khác, không được cộng thành giờ công.” Trước khi quy nguyên nhân, kiểm tra cùng loại hồ sơ, chất lượng đầu vào và nhân sự; nếu chưa có đối chứng thích hợp thì chỉ báo thay đổi quan sát được.

**Bài 4.**

**Ứng dụng khách hàng** là sản phẩm số hướng ra bên ngoài. Người dùng trực tiếp là khách hàng; ngân sách có thể do khối kinh doanh hoặc vận hành sở hữu. Cần tìm hiểu khách hàng muốn biết điều gì về đơn hàng và vì sao họ phải liên hệ hỗ trợ. Có thể đo tỷ lệ khách hàng giải quyết được nhu cầu tra cứu, dùng tỷ lệ tìm được thông tin cần thiết làm tín hiệu và theo dõi yêu cầu bị bỏ sót làm chỉ số bảo vệ. Số lượt mở ứng dụng không đủ để chứng minh khách hàng được hỗ trợ tốt hơn.

**Công cụ nhân viên hỗ trợ** là sản phẩm số nội bộ. Khách hàng bên ngoài hưởng lợi gián tiếp; nhân viên hỗ trợ là người dùng trực tiếp. Cần quan sát cách phân loại, tìm thông tin và chuyển yêu cầu. Kết quả có thể là xử lý đúng và kịp thời; tín hiệu là hồ sơ có đủ dữ liệu để giải quyết; chỉ số bảo vệ là yêu cầu phải mở lại hoặc phân loại sai. Ra mắt cần đào tạo, phân quyền, phân công hàng đợi và chuẩn bị cách xử lý khi công cụ lỗi.

**Dịch vụ thông báo** có vai trò nền tảng và có thể là nền tảng nội bộ nếu chỉ phục vụ các đội trong doanh nghiệp. Cần hiểu hành trình tích hợp và các loại thông báo thực sự dùng chung. Có thể đo thời gian đưa một luồng thông báo hợp lệ vào sử dụng, dùng tỷ lệ tích hợp đi đến môi trường thật làm tín hiệu và theo dõi gửi sai đối tượng, chất lượng gửi hoặc chi phí phục vụ làm chỉ số bảo vệ. Cần có tài liệu, hỗ trợ tích hợp, giới hạn sử dụng và kế hoạch vận hành.

Người dùng trực tiếp dịch vụ thông báo là các đội tích hợp; người nhận thông báo hưởng lợi phía sau. Đề chưa xác định người quyết định ngân sách của công cụ hỗ trợ và dịch vụ thông báo, nên cần xác minh với khối nghiệp vụ và đơn vị sở hữu năng lực dùng chung, không tự coi đội sử dụng là bên cấp ngân sách.

Đề xuất bắt buộc áp dụng còn thiếu dữ kiện về độ phù hợp, khả năng đáp ứng các trường hợp sử dụng, độ tin cậy, công sức chuyển đổi, nguồn lực hỗ trợ, hợp đồng đang tồn tại và điều kiện ngừng giải pháp cũ. Tỷ lệ áp dụng 100% không phải mục tiêu đủ tốt nếu việc chuyển đổi làm giảm chất lượng dịch vụ hoặc tạo chi phí không tương xứng.

Vì vậy, **chưa chấp thuận chuyển đổi đồng loạt**; chọn nhóm thí điểm đủ điều kiện, xác minh hành trình thật, khả năng hỗ trợ và phương án quay lại trước. Ứng dụng khách hàng cũng cần hướng dẫn tra cứu, đầu mối hỗ trợ và phương án khi thông tin trạng thái không cập nhật; đây là phần ra mắt ngoài viết phần mềm.

</details>

## Câu hỏi tự kiểm tra

Trả lời ngắn trước khi mở đáp án; có thể dùng các câu này để rà một sáng kiến mới.

1. Vì sao phải hỏi người dùng muốn hoàn thành công việc gì và đang dùng giải pháp thay thế nào, thay vì bắt đầu bằng danh sách tính năng?
2. Ai trả chi phí, ai nhận lợi ích và ai chịu thêm công việc hoặc rủi ro? Vì sao không mặc định đây là cùng một người?
3. Giá trị nền tảng đến với người dùng cuối qua đội sử dụng khác như thế nào? Vì sao nền tảng vẫn có thể là sản phẩm số nội bộ?
4. Một trường hợp dùng riêng đã đủ để đầu tư nền tảng chưa? Cần bằng chứng gì về nhu cầu chung?
5. Điều gì chứng minh sử dụng có ý nghĩa ngoài đăng nhập và số lượng tính năng? Điều gì xảy ra nếu chỉ số tăng do bắt buộc sử dụng?
6. Điều gì phải sẵn sàng về quy trình, dữ liệu, con người và vận hành trước khi mở rộng? Một SLO đã tự tạo thành SLA chưa?
7. Bằng chứng nào sẽ khiến nhóm tiếp tục, điều chỉnh hoặc dừng đầu tư? Vì sao không chỉ dựa vào so sánh trước–sau?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Công việc và giải pháp thay thế xác định vấn đề, mức khó khăn và tiêu chuẩn tốt hơn. Bắt đầu từ tính năng dễ tối ưu một màn hình không giải quyết nút thắt; quan sát quy trình có thể chỉ ra rằng sửa bước phê duyệt hữu ích hơn viết thêm phần mềm.
2. Phải tách người tài trợ/ngân sách, người dùng trực tiếp, người hưởng lợi và bên chịu tải hoặc rủi ro. Chẳng hạn khối vận hành cấp tiền, nhân viên lập đề nghị dùng công cụ, mua hàng nhận hồ sơ và hỗ trợ chịu ngoại lệ; chỉ nghe người trả tiền sẽ bỏ sót chi phí thực tế.
3. Nền tảng cung cấp năng lực, tài liệu và vận hành cho đội tích hợp; đội đó xây hành trình đem kết quả đến người dùng cuối. “Số” nói về cách cung cấp, “nội bộ” nói về đối tượng và “nền tảng” nói về vai trò, nên một sản phẩm có thể đồng thời mang cả ba.
4. Chưa đủ. Cần thấy nhu cầu lặp lại ở nhiều đội, phần chung thực sự, sự sẵn sàng tích hợp và lợi ích lớn hơn chi phí dùng chung. Một thư viện của một ứng dụng chưa chứng minh có nhu cầu quản trị nền tảng độc lập.
5. Cần thấy hành trình thật đạt kết quả: hồ sơ hợp lệ được xử lý hoặc đội tích hợp vận hành luồng tiêu chuẩn. Đăng nhập bắt buộc chỉ chứng minh đổi kênh; phải xem thời gian toàn hành trình, làm lại và công việc ngoài luồng để phát hiện gánh nặng bị che.
6. Cần quy tắc và trách nhiệm rõ, dữ liệu/quyền đã kiểm tra, đào tạo, hỗ trợ, dự phòng và tiêu chí ngừng công cụ cũ. SLO chỉ là mục tiêu chất lượng đo được; SLA có thỏa thuận về nghĩa vụ và hệ quả nên không thể tự suy ra từ SLO.
7. Tiếp tục khi kết quả cải thiện và chỉ số bảo vệ đạt ngưỡng; điều chỉnh khi nút thắt hoặc giả thuyết sai; dừng nếu lợi ích không bù chi phí hay gây tác hại không chấp nhận được. Trước–sau có thể bị ảnh hưởng bởi khối lượng, nhân sự hoặc chính sách, nên cần phân đoạn và cách kiểm chứng thích hợp trước khi khẳng định nguyên nhân.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ ba trục phân loại và bằng chứng về vai trò nền tảng; không buộc các nhãn loại trừ nhau.
- [ ] Nêu người dùng, người hưởng lợi, người tài trợ và người chịu trách nhiệm vận hành, kể cả bên bị tăng tải.
- [ ] Mô tả một hành trình có điểm đầu, điểm cuối, công việc thật và giải pháp thay thế đang dùng.
- [ ] Chỉ ra phần dùng chung đã có bằng chứng và phần nghiệp vụ riêng chưa đưa vào nền tảng.
- [ ] Định nghĩa kết quả, tín hiệu dẫn đường, chỉ số bảo vệ, nguồn đo và cửa sổ thời gian.
- [ ] Báo rõ mẫu số đủ điều kiện; tách tài khoản thử, tích hợp thử và hành trình chạy ở môi trường thật.
- [ ] Kiểm tra thời gian thao tác có bao gồm làm lại không; trừ tải mới ở vai trò khác và không gọi năng lực là tiền mặt nếu chưa giảm khoản chi.
- [ ] Rà ngoại lệ, thiếu quyền, người phụ trách vắng mặt và hồ sơ còn mở; mỗi nhánh có người nhận trách nhiệm.
- [ ] Thử phân quyền, hỗ trợ, đào tạo, dự phòng và đối chiếu trùng trước khi mở rộng hoặc ngừng kênh cũ.
- [ ] Thống nhất ngưỡng tiếp tục/điều chỉnh/dừng trước thí điểm; báo giới hạn dữ liệu và yếu tố gây nhiễu cùng kết quả.

## Tổng kết

Quản trị sản phẩm tốt bắt đầu từ cơ chế tạo giá trị cụ thể. Với sản phẩm số, cần học nhanh nhưng giữ được chất lượng cung cấp. Với sản phẩm nội bộ, cần hiểu công việc và thay đổi của tổ chức. Với sản phẩm nền tảng, cần giúp bên khác tạo giá trị mà không tạo ra sự phụ thuộc quá tốn kém. Một sản phẩm có thể mang cả ba đặc điểm, và cách quản trị nên phản ánh đầy đủ sự kết hợp đó.

## Tài liệu tham khảo

1. [GOV.UK — Service Standard](https://www.gov.uk/service-manual/service-standard): Tra các nguyên tắc hiểu nhu cầu, giải quyết toàn bộ vấn đề, xác định thành công và vận hành dịch vụ tin cậy; dùng để rà cách quản trị sản phẩm số thay vì chỉ đếm tính năng.
2. [CNCF TAG App Delivery — Platforms White Paper](https://tag-app-delivery.cncf.io/whitepapers/platforms/): Tra cách quản trị nền tảng nội bộ như sản phẩm, trải nghiệm đội sử dụng, tự phục vụ và phạm vi năng lực chung; không suy rộng thành mọi mô hình nền tảng nhiều phía.
3. [Google SRE Book — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): Tra sự khác nhau giữa chỉ báo, mục tiêu và thỏa thuận mức dịch vụ để đặt kỳ vọng vận hành của sản phẩm và nền tảng.
