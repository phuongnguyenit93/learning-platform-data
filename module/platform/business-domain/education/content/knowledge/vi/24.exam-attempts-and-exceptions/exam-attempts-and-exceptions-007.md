# Biên bản sự cố làm gián đoạn buổi thi

> **Trọng tâm bài học:** Lập biên bản nối được diễn biến đã xác minh với từng lần thi, thời gian bị ảnh hưởng và việc thực hiện quyết định học vụ. **Nguyên tắc cốt lõi:** Không biến sự cố kỹ thuật hoặc chữ ký xác nhận sự việc thành quyền tự động cộng giờ, hủy thi hay sửa điểm; mọi thay đổi phải có căn cứ chính sách đúng phiên bản và đúng thẩm quyền.

## Mục tiêu học tập

- Phân biệt buổi thi, lần thi, lần đăng ký và lớp học phần khi xác định phạm vi sự cố.
- Lập ma trận ảnh hưởng có bằng chứng và đối soát đủ người dự thi theo từng nhóm xử lý.
- Tính thời gian hữu hiệu, thời gian còn lại và giờ kết thúc sau gián đoạn, tránh bù trùng.
- Thiết kế biên bản tách sự kiện, nhận định và quyết định, gắn với chính sách có phiên bản của cơ sở.
- Kiểm chứng việc bảo toàn bài làm, liên kết lần thi thay thế, chuyển dữ liệu điểm và điều kiện đóng hồ sơ.

## 1. Mục đích và phạm vi

Một buổi thi có thể gián đoạn vì mất điện, lỗi đăng nhập, hỏng thiết bị, mất kết nối, đề thi không mở được hoặc một tình huống phải sơ tán. Câu hỏi nghiệp vụ không chỉ là “hệ thống đã hoạt động lại chưa”, mà còn là:

- Sinh viên nào thực sự mất thời gian làm bài?
- Bài làm đã lưu có còn đủ và đáng tin cậy không?
- Có thể tiếp tục cùng lần thi, cần tổ chức một lần thi thay thế, hay phải chờ xác minh?
- Ai được quyết định, dựa trên chính sách nào và cần lưu bằng chứng gì?

**Biên bản sự cố** ghi nhận sự kiện, phạm vi ảnh hưởng, biện pháp tức thời và căn cứ để xử lý. Nó không mặc nhiên là quyết định hủy thi, cộng giờ, cho thi lại hoặc sửa điểm. Một biên bản có thể kèm một quyết định hợp lệ, nhưng phải phân biệt rõ phần ghi nhận sự việc với phần quyết định.

Bài này tập trung vào nghiệp vụ đào tạo: bảo toàn bài làm, xác định đúng lần thi bị ảnh hưởng, bảo đảm công bằng và chuyển kết quả xử lý sang quản lý điểm. Không coi một mẫu biên bản là quy định chung cho mọi trường.

> Tất cả tên cơ sở, mã hồ sơ, thời gian và chính sách bên dưới là dữ liệu học tập giả định. Khi áp dụng thực tế, phải dùng quy chế của đúng cơ sở đào tạo, phiên bản có hiệu lực và thẩm quyền tương ứng.

## 2. Nhận diện đúng đối tượng trước khi lập biên bản

Những đối tượng sau có liên quan nhưng không thay thế nhau:

| Đối tượng | Ý nghĩa trong nghiệp vụ thi | Ví dụ giả định |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục đào tạo | CSDL201 – Cơ sở dữ liệu |
| Chương trình áp dụng cho khóa | Xác định học phần, điều kiện và cách công nhận kết quả đối với người học của khóa đó | CT-CNTT-K24, phiên bản 1.1 |
| Kỳ học | Giai đoạn tổ chức giảng dạy và đánh giá | HK1 năm học 2026–2027 |
| Lớp học phần | Một lần mở giảng dạy học phần trong kỳ | CSDL201-261-02 |
| Lần đăng ký học phần | Quan hệ của một sinh viên với lớp học phần đã đăng ký | DK-0248 của sinh viên SV-0248 |
| Buổi thi | Đợt tổ chức thi có lịch, địa điểm, đề và lực lượng coi thi | BT-CSDL201-01, gồm hai phòng |
| Lần thi | Một lần đánh giá cụ thể của một sinh viên, gắn với lần đăng ký và thành phần đánh giá | LT-0248-01, thi kết thúc học phần |
| Biên bản sự cố | Hồ sơ ghi nhận sự cố ảnh hưởng một hoặc nhiều buổi thi/lần thi | BB-2026-017 |

Một buổi thi có 60 sinh viên thường liên quan đến 60 lần thi riêng, không phải một “lần thi chung” của cả phòng. Ngược lại, một sự cố hạ tầng có thể ảnh hưởng nhiều buổi thi. Nếu dùng một biên bản sự cố chung, vẫn phải có danh sách tác động riêng cho từng buổi và từng lần thi.

Biên bản cần giữ mã đối tượng ổn định, không chỉ ghi “lớp Cơ sở dữ liệu sáng thứ Hai”. Một sinh viên học lại có thể đăng ký lớp khác, dùng chương trình áp dụng khác hoặc có nhiều lần thi trong cùng học phần. Tra cứu chỉ bằng mã học phần và mã sinh viên có thể chọn nhầm kết quả cũ.

## 3. Khung chính sách phải được chốt trước khi xử lý

### 3.1. Không dùng sự cố để tự tạo quy định

Trước khi quyết định, hồ sơ phải chỉ ra:

1. Cơ sở đào tạo và đơn vị tổ chức thi.
2. Quy chế/chính sách thi áp dụng, mã phiên bản và khoảng hiệu lực.
3. Đối tượng áp dụng: chương trình, khóa, hình thức đào tạo hoặc nhóm người học nếu có.
4. Thẩm quyền tạm dừng, tiếp tục, hủy kết quả hay tổ chức thi thay thế.
5. Quy tắc tính thời gian, tính số lần thi, xử lý điểm và thông báo quyền khiếu nại.
6. Căn cứ xác định phiên bản: theo ngày thi, ngày đăng ký hay điều khoản chuyển tiếp của chính sách.

Không tự động lấy phiên bản chính sách mới nhất tại ngày xử lý. Một quyết định ban hành sau buổi thi có thể phải dựa trên chính sách cũ hoặc quy định chuyển tiếp. Nếu thiếu căn cứ, ghi rõ “chờ xác định chính sách áp dụng” và chuyển cấp có thẩm quyền, không tự suy ra một quy tắc bất lợi cho sinh viên.

### 3.2. Chính sách giả định dùng xuyên suốt bài

Cơ sở đào tạo Minh Hải sử dụng **QT-THI 2026.2**, hiệu lực cho các buổi thi từ ngày 01/09/2026. Trong tình huống học tập này:

- Trưởng điểm thi được tạm dừng và cho tiếp tục khi điều kiện an toàn, bài làm và tính bảo mật đã được xác minh.
- Thời gian gián đoạn được xác nhận không tính vào thời gian làm bài. Hệ thống chỉ bù đúng khoảng được phê duyệt, không cộng trùng.
- Nếu bản nháp và việc tiếp tục làm bài được xác minh đầy đủ, sinh viên tiếp tục **cùng lần thi**.
- Nếu không thể xác minh tính toàn vẹn của bài làm, lần thi chuyển sang chờ quyết định; không tự chấm 0 và không tự đánh dấu vắng thi.
- Hội đồng thi có thẩm quyền hủy hiệu lực lần thi bị lỗi khách quan và cho một lần thi thay thế. Lần bị hủy theo quyết định này không tiêu hao quyền thi; lần thay thế có mã mới và liên kết về lần bị thay thế.
- Đề thay thế phải được duyệt tương đương về phạm vi và mức độ đánh giá. Thời lượng, cách tính điểm và quyền thi theo quyết định, không suy từ tên gọi “thi bù”.
- Việc đóng biên bản phải có bằng chứng đã thực hiện quyết định và đã chuyển đúng dữ liệu sang quản lý điểm.

Các nguyên tắc trên chỉ là chính sách giả định của Minh Hải, không phải khuyến nghị áp dụng đồng loạt cho mọi cơ sở.

## 4. Thông tin tối thiểu của một biên bản hữu ích

### 4.1. Định danh và bối cảnh

Biên bản cần có mã, phiên bản, thời điểm lập, người lập, đơn vị quản lý, trạng thái và liên kết đến biên bản trước nếu là hồ sơ bổ sung. Bối cảnh tối thiểu gồm:

- Mã buổi thi, học phần, lớp học phần, kỳ học, thành phần đánh giá.
- Hình thức thi, phòng thi hoặc nhóm thi trực tuyến.
- Giờ dự kiến bắt đầu, kết thúc và thời lượng làm bài.
- Danh sách lần thi đã được phân công vào buổi; danh sách thực tế có mặt.
- Chính sách thi áp dụng và chương trình của các nhóm khóa có liên quan.

Không cần chép toàn bộ chương trình đào tạo vào biên bản. Cần giữ tham chiếu đủ để xác định quyền thi, cấu trúc đánh giá và nơi kết quả sẽ được công nhận. Sự cố của buổi thi không tự làm thay đổi điều kiện tiên quyết hay tạo thêm lần đăng ký học phần.

### 4.2. Diễn biến theo thời gian

Mỗi mốc phải phân biệt **thời điểm sự kiện xảy ra** với **thời điểm được báo/được ghi nhận**. Ví dụ: mất kết nối lúc 09:25, giám thị nhận báo lúc 09:26 và tuyên bố tạm dừng lúc 09:27.

Các mốc thường cần:

| Mốc | Điều cần ghi |
|---|---|
| Bắt đầu làm bài | Giờ thực tế, nguồn xác nhận và chênh lệch với lịch nếu có |
| Phát hiện sự cố | Dấu hiệu quan sát được, ai báo, báo lúc nào |
| Phạm vi ban đầu | Phòng, nhóm, thiết bị hoặc danh sách lần thi nghi bị ảnh hưởng |
| Tạm dừng | Người ra lệnh, phạm vi tạm dừng và thời điểm có hiệu lực |
| Bảo toàn bài làm | Bài đã nộp, bản nháp, bài giấy và vật chứng được quản lý ra sao |
| Khắc phục | Hành động đã làm, người thực hiện và kết quả kiểm tra |
| Tiếp tục hoặc chấm dứt | Điều kiện, thẩm quyền, thời gian còn lại và thông báo đã phát |
| Bàn giao | Bài làm, dữ liệu, danh sách ngoại lệ và đầu mối tiếp nhận |

Phải ghi ngày, múi giờ và độ tin cậy của mốc thời gian khi cần. Nếu đồng hồ máy thi lệch với máy chủ, không âm thầm ghép các mốc thành một dòng thời gian “chính xác”. Ghi độ lệch đã xác minh hoặc đánh dấu khoảng thời gian chưa chắc chắn.

### 4.3. Ma trận ảnh hưởng theo từng lần thi

Mô tả “cả phòng bị lỗi” chưa đủ để sửa dữ liệu học vụ. Một phòng có thể có người đã nộp, người đang làm, người chưa đăng nhập và người chỉ bị ảnh hưởng vài phút.

| Nhóm thông tin | Nội dung cần có |
|---|---|
| Định danh | Mã sinh viên, mã lần đăng ký, mã lần thi và mã buổi thi |
| Hiện trạng | Có mặt, đã bắt đầu, đã nộp hay chưa; thời điểm gần nhất được xác nhận |
| Tác động | Mất quyền truy cập, mất bản nháp, không tải được đề, mất điện hoặc nguyên nhân khác |
| Thời gian | Khoảng gián đoạn được xác nhận; thời gian làm bài đã dùng và còn lại |
| Bài làm | Nguồn bản lưu, mức độ đầy đủ, mã bằng chứng và điểm chưa xác minh |
| Kết quả xử lý | Tiếp tục, chờ xác minh, bị hủy hiệu lực theo quyết định hoặc chuyển thi thay thế |
| Hệ quả | Có tính quyền thi không, có được chấm điểm không, liên kết lần thi thay thế nếu có |

Chưa biết phạm vi chính xác thì dùng “nghi bị ảnh hưởng/chờ xác minh”. Không biến danh sách nghi ngờ thành danh sách được cộng giờ hoặc được thi thay thế.

## 5. Tách sự kiện, nhận định và quyết định

Ba lớp thông tin cần xuất hiện rõ:

- **Sự kiện quan sát được:** “32/36 tài khoản phòng A đăng nhập lại thành công lúc 09:43; bốn tài khoản còn lại không khôi phục được bản nháp đã xác thực.”
- **Nhận định chuyên môn:** “Đơn vị kỹ thuật chưa đủ bằng chứng xác nhận tính toàn vẹn bản nháp của bốn tài khoản.”
- **Quyết định học vụ:** “Theo QĐ-THI-041, bốn lần thi bị hủy hiệu lực do sự cố khách quan và được thay thế bằng lần thi khác.”

Đơn vị kỹ thuật cung cấp bằng chứng và đánh giá khả năng khôi phục, không mặc nhiên được quyết định điểm hay quyền thi. Giám thị xác nhận diễn biến tại phòng, không tự đổi bản ghi một lần thi thành “vắng”.

Chưa xác định nguyên nhân gốc vẫn có thể hoàn thành phần ghi nhận sự cố và biện pháp bảo vệ quyền lợi tạm thời. Không được chờ tìm xong nguyên nhân kỹ thuật mới ghi nhận thời gian sinh viên bị gián đoạn.

## 6. Quy trình nghiệp vụ từ phát hiện đến đóng hồ sơ

```mermaid
flowchart TD
    A["Phát hiện gián đoạn"] --> B["Bảo đảm an toàn và bảo toàn bài làm"]
    B --> C["Lập biên bản và danh sách lần thi bị ảnh hưởng"]
    C --> D{"Đủ bằng chứng về bài làm và bảo mật?"}
    D -->|Có| E["Phê duyệt tiếp tục và thời gian còn lại"]
    E --> F["Tiếp tục cùng mã lần thi"]
    D -->|Chưa đủ| G["Chờ xác minh hoặc quyết định học vụ"]
    G --> H{"Đã có quyết định thay thế hợp lệ?"}
    H -->|Chưa| G
    H -->|Có| I["Giữ lịch sử lần cũ và xếp lịch lần thay thế"]
    F --> J["Đối soát bài làm và dữ liệu điểm"]
    I --> J
    J --> K["Thông báo và đóng hoặc chuyển việc còn mở có trách nhiệm"]
```

Sơ đồ được áp dụng riêng cho từng nhóm lần thi. Nhánh chờ quyết định không được tự đi tắt sang chấm 0; nhánh thay thế chỉ chuyển đến đối soát sau khi lần thi mới thực sự được tổ chức và xử lý kết quả.

### Bước 1. Ưu tiên an toàn và bảo toàn trạng thái

Thực hiện phương án an toàn của cơ sở nếu có nguy cơ đối với con người. Đồng thời, trong khả năng cho phép:

- Ghi thời gian và phạm vi tạm dừng.
- Không để thao tác khắc phục ghi đè bản nháp hoặc làm mất chứng cứ.
- Kiểm kê bài giấy, phiếu trả lời hoặc trạng thái bài thi điện tử.
- Thông báo ngắn gọn cho sinh viên: điều đang xảy ra, việc cần làm và ai sẽ cập nhật tiếp.

Không yêu cầu sinh viên tiếp tục làm trên giấy rồi tự nhập lại vào hệ thống nếu chưa có phương án chuyển đổi được phê duyệt. Đổi hình thức làm bài có thể thay đổi điều kiện đánh giá và cách xác nhận tác giả.

### Bước 2. Mở hồ sơ và lập danh sách tác động

Người được phân công tạo biên bản, liên kết buổi thi và lấy danh sách lần thi tương ứng. Đối chiếu danh sách phòng thi với điểm danh, trạng thái đăng nhập/nộp bài và báo cáo của giám thị.

Người vắng ngay từ đầu vẫn phải được phân loại theo chứng cứ. Sự cố xảy ra trong phòng không mặc nhiên biến tất cả người đã được xếp phòng, kể cả người không đến, thành người được thi thay thế.

### Bước 3. Xác minh khả năng tiếp tục

Không chỉ kiểm tra “máy đã lên”. Phải trả lời:

1. Người học truy cập đúng tài khoản và đúng lần thi chưa?
2. Bản làm bài có được bảo toàn đủ để tiếp tục không?
3. Thời gian còn lại có tính được và áp dụng được nhất quán không?
4. Nội dung đề, đáp án và điều kiện giám sát có còn được bảo mật không?
5. Phòng thi, thiết bị, nhân sự và hỗ trợ đặc thù có đáp ứng không?

Nếu đề đã bị lộ hoặc nhóm bị ảnh hưởng không còn điều kiện thi tương đương, hệ thống hoạt động trở lại không đủ để cho tiếp tục. Hồ sơ cần chuyển đến đúng thẩm quyền và giữ trạng thái chưa quyết định.

### Bước 4. Ban hành quyết định theo đúng phạm vi

Quyết định phải xác định rõ danh sách lần thi, không chỉ ghi “xử lý theo biên bản”. Nội dung gồm biện pháp, thời gian được công nhận, quy tắc điểm/quyền thi, người phê duyệt, căn cứ chính sách và cách thông báo.

Có thể có nhiều quyết định trong một sự cố: nhóm tiếp tục cùng lần thi; nhóm chờ khôi phục; nhóm cần lần thi thay thế. Quyết định mới phải cho biết có thay thế quyết định cũ hay chỉ bổ sung một nhóm.

### Bước 5. Thực hiện và đối soát

Đơn vị thi cập nhật trạng thái học vụ; đơn vị kỹ thuật thực hiện thay đổi được giao. Sau đó kiểm tra:

- Số lượng lần thi trong từng nhóm và toàn bộ danh sách ban đầu có khớp không?
- Có người được cộng giờ hai lần không?
- Có lần thi bị hủy nhưng vẫn lọt vào danh sách chấm điểm không?
- Có tạo trùng lần thi thay thế hoặc trùng quyền dự thi không?
- Sinh viên đã nhận đúng thông báo chưa?

Nếu phải tổ chức buổi mới, cần kiểm tra lịch với các buổi học và buổi thi khác, phòng, giám thị và nhu cầu hỗ trợ. Không xếp buổi thay thế xong rồi mới phát hiện một sinh viên trùng lịch bắt buộc.

### Bước 6. Đóng và lưu hồ sơ

Biên bản chỉ được đóng khi các biện pháp đã được thực hiện hoặc phần còn lại đã được chuyển sang hồ sơ theo dõi có người chịu trách nhiệm và thời hạn rõ ràng theo quy trình của cơ sở.

Trạng thái “sự cố kỹ thuật đã khắc phục” không đồng nghĩa “hồ sơ học vụ đã hoàn tất”. Bốn sinh viên chưa có lịch thi thay thế vẫn là công việc tồn đọng, dù các máy thi đã hoạt động bình thường.

## 7. Sản phẩm mẫu: biên bản gián đoạn tại một phòng thi

### 7.1. Dữ kiện

Tại Minh Hải, sinh viên khóa K24 học chương trình CT-CNTT-K24 phiên bản 1.1. Học phần CSDL201 được mở ở lớp CSDL201-261-02 trong HK1 năm học 2026–2027.

Buổi BT-CSDL201-01 ngày 20/11/2026, múi giờ UTC+07:00, có 60 sinh viên đủ điều kiện và có mặt. Mỗi người có một lần đăng ký và một lần thi kết thúc học phần riêng. Thời lượng 90 phút, từ 09:00 đến 10:30.

- Phòng A: 36 sinh viên.
- Phòng B: 24 sinh viên.
- Hai phòng dùng các mã đề đã được duyệt tương đương; không dùng chung mã đề đang làm.
- Áp dụng QT-THI 2026.2 đã nêu ở mục 3.

Lúc 09:25, lỗi thiết bị mạng làm toàn bộ phòng A ngừng truy cập. Phòng B không bị ảnh hưởng. Trưởng điểm thi tuyên bố tạm dừng phòng A lúc 09:27. Nhật ký hệ thống và xác nhận giám thị đủ căn cứ công nhận gián đoạn của phòng A bắt đầu từ 09:25.

Đến 09:43:

- 32 sinh viên phòng A khôi phục được đúng bài làm; tính toàn vẹn bản nháp được xác minh.
- Bốn sinh viên còn lại không khôi phục được bản nháp có thể xác thực; chưa có căn cứ để chấm bài hoặc cho tiếp tục.
- Với nhóm 32 người, bảo mật đề và điều kiện giám sát được xác nhận còn bảo đảm.

### 7.2. Ghi thời gian và trạng thái

Đối với nhóm 32 người tiếp tục:

- Thời gian đã làm: 09:25 − 09:00 = **25 phút**.
- Thời gian gián đoạn được công nhận: 09:43 − 09:25 = **18 phút**.
- Thời gian còn lại: 90 − 25 = **65 phút**.
- Tiếp tục lúc 09:43, giờ kết thúc mới: **10:48**.
- Tổng thời gian làm bài hữu hiệu: 25 + 65 = **90 phút**.

Hai phút từ 09:25 đến 09:27 không bị bỏ sót chỉ vì lệnh tạm dừng được phát sau thời điểm lỗi. Căn cứ ở đây là chính sách giả định và bằng chứng đã xác minh, không phải cứ sinh viên báo mất mạng là tự cộng giờ.

| Nhóm | Số người | Xử lý ngay tại buổi thi | Hệ quả đối với lần thi |
|---|---:|---|---|
| Phòng B không ảnh hưởng | 24 | Thi đến 10:30 theo lịch | Không thay đổi vì sự cố phòng A |
| Phòng A khôi phục hợp lệ | 32 | Tiếp tục 65 phút, kết thúc 10:48 | Giữ nguyên mã lần thi; không tạo lần thi mới |
| Phòng A chưa xác thực bài | 4 | Không tiếp tục; giữ hồ sơ chờ quyết định | Không tự cho điểm 0, không tự ghi vắng |

Tổng đối soát: **24 + 32 + 4 = 60**. Nhóm ảnh hưởng là **32 + 4 = 36**, không phải cả 60 người. Mười tám phút được công nhận cho nhóm tiếp tục không phải là “18 phút cộng cho mọi sinh viên”.

### 7.3. Quyết định cho nhóm bốn người

Lúc 11:30 cùng ngày, Hội đồng thi ban hành QĐ-THI-041 theo QT-THI 2026.2:

- Hủy hiệu lực bốn lần thi do sự cố khách quan, giữ nguyên bài làm và hồ sơ để truy vết.
- Không tính bốn lần bị hủy vào giới hạn quyền thi.
- Cho phép bốn lần thi thay thế với thời lượng đầy đủ 90 phút và đề tương đương đã duyệt.
- Không dùng bài làm bị hủy để chọn điểm cao hơn hoặc kết hợp với điểm lần thay thế.
- Giao đơn vị khảo thí tổ chức lịch mới sau khi kiểm tra trùng lịch; quyết định này chưa đồng nghĩa đã có lịch.

Với sinh viên SV-0248, chuỗi tham chiếu có thể là:

| Bản ghi | Trạng thái sau xử lý | Quan hệ |
|---|---|---|
| DK-0248 | Lần đăng ký học phần vẫn còn hiệu lực | Không tạo lần đăng ký mới chỉ vì sự cố thi |
| LT-0248-01 | Bị hủy hiệu lực theo QĐ-THI-041; không đưa vào chấm/công nhận điểm | Lần thi phát sinh trong buổi BT-CSDL201-01 |
| LT-0248-02 | Được phép tổ chức thay thế; chờ xếp lịch | Thay thế LT-0248-01, cùng lần đăng ký DK-0248 |

Mã lần thi mới là bằng chứng về một sự kiện đánh giá khác, không có nghĩa sinh viên đã học lại học phần. “Không tính quyền thi” cũng không có nghĩa xóa mất bản ghi lần thi đầu.

Việc bố trí nhóm bốn người vào một buổi khác không phải tranh suất cuối của lớp học phần hoặc chuyển sinh viên vào danh sách chờ đăng ký. Đó là bố trí năng lực tổ chức thi cho quyền thi đã được phê duyệt. Nếu phòng thi không đủ chỗ, đơn vị khảo thí phải xử lý lịch/năng lực, không tùy tiện loại quyền thi đã được công nhận.

### 7.4. Bộ đầu ra bàn giao và tiêu chí nghiệm thu

Biên bản **BB-2026-017 phiên bản 1** tại thời điểm sau 11:30 ngày 20/11/2026 gồm bộ đầu ra sau; các mã phụ lục và bằng chứng dưới đây cũng là giả định phục vụ học tập:

| Thành phần | Nội dung đã hoàn thành | Việc còn mở |
|---|---|---|
| Phần sự kiện | Minh Hải; QT-THI 2026.2; CT-CNTT-K24 1.1; BT-CSDL201-01; mốc 09:25, 09:27 và 09:43 kèm UTC+07:00 | Không đồng nhất thời điểm xảy ra và thời điểm phát lệnh |
| PL-01: 32 lần thi tiếp tục | Giữ mã lần thi; 25 phút đã làm, 65 phút còn lại; hết giờ 10:48; xác nhận điều kiện tiếp tục | Đối soát việc lưu/nộp đủ 32 bài |
| PL-02: 4 lần thi thay thế | Liệt kê từng mã lần cũ/mới và cùng lần đăng ký; tham chiếu QĐ-THI-041; lần cũ không tính điểm/quyền thi | Xếp lịch, thông báo và tổ chức đủ 4 quyền thi đã duyệt |
| Nhóm không ảnh hưởng | Đối soát 24 người phòng B; không thay giờ kết thúc 10:30 | Chuyển bài theo quy trình bình thường |
| Danh mục bằng chứng | BC-01 nhật ký truy cập; BC-02 xác nhận giám thị; BC-03 kiểm tra bản nháp/bảo mật; người quản lý và nơi lưu hạn chế truy cập | Bổ sung xác nhận thực hiện sau thi thay thế |
| Phiếu việc còn mở | Đơn vị khảo thí phụ trách lịch mới; hạn cập nhật kế hoạch giả định 23/11/2026, 17:00 UTC+07:00 | Hồ sơ đang theo dõi, chưa đánh dấu hoàn tất mọi nghĩa vụ |

Các tiêu chí nghiệm thu nghiệp vụ dùng trực tiếp cho bộ hồ sơ:

| Mã | Given — điều kiện | When — thao tác | Then — kết quả bắt buộc |
|---|---|---|---|
| AC-01 | 60 người có mặt; 36 người phòng A bị ảnh hưởng | Đối soát PL-01, PL-02 và phòng B | Đếm 32 + 4 + 24 = 60; không trùng mã lần thi giữa các nhóm |
| AC-02 | Một lần thi thuộc PL-01 có 25 phút hữu hiệu trước lỗi | Áp dụng phê duyệt tiếp tục từ 09:43 | Còn 65 phút, kết thúc 10:48; chỉ áp dụng một lần, giữ mã lần thi |
| AC-03 | Bốn bản nháp chưa xác thực, chưa có quyết định lúc trước 11:30 | Chuyển trạng thái sự cố | Giữ chờ quyết định; không phát sinh điểm 0, vắng thi hoặc quyền thay thế tự động |
| AC-04 | QĐ-THI-041 đã có hiệu lực cho PL-02 | Ghi nhận lần thi thay thế | Mỗi lần mới liên kết đúng một lần cũ và cùng lần đăng ký; lần cũ vẫn lưu nhưng không đưa vào chấm/công nhận điểm |
| AC-05 | Yêu cầu thực hiện lại cùng QĐ-THI-041 cho LT-0248-01 | Cán bộ thao tác lại sau lỗi phản hồi | Trả về LT-0248-02 đã có, không tạo lần thứ ba do gửi lặp |
| AC-06 | Lịch thay thế dự kiến trùng lịch bắt buộc của một người | Kiểm tra trước công bố | Chưa chốt lịch đó; giữ quyền thi và chuyển khảo thí bố trí phương án phù hợp, không đưa vào danh sách chờ học phần |

**Ba lựa chọn thiết kế và lý do:**

1. **Tách phụ lục theo nhóm nhưng định danh đến từng lần thi:** 32 người tiếp tục và bốn người thay thế có hệ quả khác nhau; cập nhật cả phòng bằng một trạng thái sẽ làm sai quyền thi hoặc điểm.
2. **Tách quyết định khỏi bằng chứng:** BC-03 có thể kết luận chưa đủ bản nháp, nhưng chỉ QĐ-THI-041 mới là căn cứ hủy/thay thế. Điều này ngăn đơn vị kỹ thuật vô tình quyết định học vụ.
3. **Giữ chuỗi lần cũ → lần mới và đối soát gửi lặp:** vừa truy vết lý do thay thế, vừa tránh sinh hai quyền thi hoặc nhận điểm từ bài đã hủy khi dữ liệu được chuyển lại.

### 7.5. Khép kín kịch bản sau thực hiện

Để minh họa hết vòng đời hồ sơ, bổ sung các dữ kiện giả định tiếp theo: ngày 23/11, khảo thí xác nhận phòng C đủ bốn chỗ, đề tương đương đã duyệt và không trùng lịch bắt buộc; buổi thay thế **BT-CSDL201-02** diễn ra ngày 27/11/2026 từ 14:00 đến 15:30, UTC+07:00. Cả bốn người nhận thông báo, có mặt, hoàn thành bốn lần thi thay thế đúng 90 phút; hồ sơ lưu xác nhận giám thị và bàn giao đủ bốn bài hợp lệ.

Sau chấm, đơn vị điểm xác nhận đã nhận đúng bốn kết quả của lần thay thế và loại bốn lần cũ khỏi tập công nhận điểm. PL-01 đối soát đủ 32 bài tiếp tục, phòng B đủ 24 bài bình thường. Kết quả cuối có **60 lần thi hợp lệ để xử lý điểm = 32 + 24 + 4**, đồng thời vẫn giữ lịch sử **4 lần thi bị hủy**; không cộng 64 thành số lần hợp lệ.

Đầu ra đóng hồ sơ là phụ lục thực hiện QĐ-THI-041, xác nhận chuyển điểm, bằng chứng thông báo và xác nhận người có thẩm quyền đóng BB-2026-017 khi không còn việc mở. Nếu thiếu xác nhận nhận điểm của một người, hồ sơ phải tiếp tục theo dõi hoặc chuyển việc có trách nhiệm theo quy trình, không dùng trạng thái “đã thi xong” thay cho bằng chứng hoàn tất. Đây là nhánh ngoại lệ chặn đóng hồ sơ, không phải lý do hủy quyền thi của người đó.

## 8. Mẫu cấu trúc biên bản và phụ lục

Dưới đây là cấu trúc gợi ý, không thay thế biểu mẫu bắt buộc của một cơ sở.

### A. Phần nhận diện

- Mã biên bản, phiên bản, trạng thái, ngày lập.
- Cơ sở đào tạo, đơn vị tổ chức, người lập, người xác nhận.
- Buổi thi, ngày giờ, địa điểm, học phần, kỳ học, lớp học phần.
- Chính sách thi áp dụng; tham chiếu chương trình/khóa khi liên quan.
- Số lượng được xếp thi, có mặt, bị ảnh hưởng và chưa xác minh.

### B. Phần sự việc

- Mô tả triệu chứng, tách khỏi nguyên nhân chưa được xác nhận.
- Diễn biến với thời điểm xảy ra và thời điểm ghi nhận.
- Phạm vi tạm dừng và các nhóm không bị ảnh hưởng.
- Tình trạng bài làm, điều kiện giám sát, mức độ bảo mật đề.
- Biện pháp tức thời và người ra lệnh.

### C. Phụ lục theo lần thi

- Danh sách mã sinh viên, lần đăng ký, lần thi, buổi thi.
- Khoảng thời gian bị ảnh hưởng và căn cứ xác nhận.
- Trạng thái bài làm trước/sau sự cố.
- Biện pháp đề xuất, quyết định áp dụng và trạng thái thực hiện.
- Các điểm chưa thống nhất hoặc ý kiến bảo lưu.

### D. Phần căn cứ, xác nhận và quyết định

- Danh mục bằng chứng, nơi lưu và người quản lý.
- Ý kiến giám thị, đơn vị kỹ thuật và người học nếu có.
- Người xác nhận theo biểu mẫu của cơ sở; thời điểm ký.
- Quyết định xử lý hoặc mã hồ sơ chuyển phê duyệt riêng.
- Đầu mối thông báo, tiếp nhận phản ánh, thời hạn theo chính sách.

### E. Phần hoàn tất

- Đối soát giờ thi, trạng thái lần thi và dữ liệu điểm.
- Danh sách công việc còn mở, người phụ trách, hạn xử lý.
- Bằng chứng thông báo và thực hiện.
- Người cho đóng hồ sơ, thời điểm đóng, thời hạn lưu theo chính sách.

Đoạn ghi nhận mẫu cho tình huống trên:

> Phòng A mất truy cập từ 09:25 ngày 20/11/2026, UTC+07:00, theo nhật ký được đối chiếu với xác nhận của giám thị. Lệnh tạm dừng phát lúc 09:27. Trong 36 lần thi bị ảnh hưởng, 32 lần thi được xác minh đủ điều kiện tiếp tục từ 09:43 với 65 phút còn lại; bốn lần thi tại phụ lục PL-02 chuyển chờ quyết định. Phòng B gồm 24 lần thi không bị ảnh hưởng. Việc xử lý nhóm bốn lần thi căn cứ QĐ-THI-041, không suy từ ghi nhận này.

## 9. Bằng chứng, ký xác nhận và quyền truy cập

### 9.1. Đủ để kiểm chứng, không thu thập tràn lan

Bằng chứng có thể gồm biên bản giám thị, điểm danh, lịch sử truy cập/nộp bài, bản lưu bài làm, thông báo lỗi, nhật ký thiết bị và báo cáo khắc phục.

Mỗi bằng chứng nên có mã, nguồn, thời điểm thu thập, phạm vi, người thu thập và nơi lưu được kiểm soát. Khi cần chứng minh bản lưu không bị thay đổi, sử dụng cơ chế kiểm chứng phù hợp của cơ sở; một ảnh chụp lỗi đơn lẻ không chứng minh toàn bộ bài làm đã mất.

Không đưa đáp án, toàn bộ nội dung bài thi, thông tin hỗ trợ sức khỏe hoặc dữ liệu cá nhân không cần thiết vào bản thông báo cho cả lớp. Có thể dùng phụ lục hạn chế truy cập để phục vụ người có thẩm quyền xử lý.

### 9.2. Chữ ký xác nhận không có một ý nghĩa duy nhất

Chữ ký của giám thị có thể xác nhận diễn biến; chữ ký của cán bộ kỹ thuật xác nhận phần kiểm tra; chữ ký của người phê duyệt thể hiện quyết định theo thẩm quyền. Không gom các vai trò thành “đã ký nên tất cả đã đồng ý”.

Nếu quy trình yêu cầu sinh viên xác nhận, phải nói rõ họ xác nhận sự việc, đã nhận thông báo hay đồng ý với biện pháp. Không tự suy rằng xác nhận đã nhận thông báo là từ bỏ quyền phản ánh. Trường hợp chưa ký hoặc không đồng ý phải được ghi nhận và xử lý theo chính sách, không tự xóa khỏi nhóm bị ảnh hưởng.

### 9.3. Bổ sung sau khi đã ký

Khi phát hiện sai mốc thời gian hoặc sót sinh viên:

- Giữ bản đã ký và lịch sử sửa đổi.
- Lập phụ lục/bản bổ sung có lý do, người lập và xác nhận theo quy trình.
- Chỉ rõ dòng hoặc lần thi nào được điều chỉnh.
- Đánh giá tác động tới quyết định, giờ thi, điểm và thông báo đã gửi.
- Nếu cần thay đổi quyết định, xin phê duyệt riêng; không chỉ sửa một ô trong phụ lục.

## 10. Ngoại lệ thường gặp và cách phân định

| Ngoại lệ | Cách phân tích nghiệp vụ |
|---|---|
| Một người mất mạng, cả phòng bình thường | Xác minh từng lần thi, điều kiện thiết bị và chính sách thi trực tuyến; không tự coi là sự cố toàn buổi |
| Bài đã tự nộp khi hệ thống hết giờ cũ | Giữ bản đã nộp và lịch sử thao tác; việc mở lại phải có thẩm quyền, không âm thầm trả bài về trạng thái đang làm |
| Khôi phục được một phần câu trả lời | Không tự kết luận đủ để tiếp tục hoặc tự chấm phần còn lại; cần quyết định theo tiêu chí toàn vẹn bài làm |
| Nhiều lần gián đoạn chồng lấn | Tính tổng độ dài các khoảng đã xác nhận sau khi hợp nhất phần trùng, không cộng lặp theo số phiếu báo lỗi |
| Đề có khả năng bị lộ trong lúc dừng | Xem xét tính công bằng và bảo mật trước khi cho tiếp tục; không chỉ bù thời gian |
| Người học cần hỗ trợ đặc thù | Giữ điều kiện hỗ trợ đã được phê duyệt; phân biệt thời gian hỗ trợ với thời gian bù sự cố để không tính trùng |
| Phản ánh đến sau buổi thi | Tiếp nhận theo thời hạn/chứng cứ của chính sách; bổ sung hồ sơ, không sửa lùi thời điểm ghi nhận |
| Hệ thống quản lý điểm đã nhận điểm 0 | Khóa việc công nhận sai theo thẩm quyền và lập điều chỉnh có dấu vết; không chỉ sửa biên bản rồi coi dữ liệu đã đồng bộ |
| Có phản ánh về điểm sau lần thi thay thế | Phúc khảo xử lý kết quả chấm của lần thi hợp lệ; hồ sơ sự cố vẫn là hồ sơ riêng, có liên kết khi cần |
| Sinh viên học lại hoặc được công nhận tín chỉ | Xác định đúng lần đăng ký và quyền thi còn hiệu lực; sự cố không tự chuyển sang lần học cũ hay tự tạo quyền thi cho học phần đã được miễn |

Một sự cố có thể đồng thời phát sinh nghi vấn vi phạm quy chế. Khi đó cần giữ liên kết giữa các hồ sơ nhưng không đồng nhất “máy bị lỗi” với “sinh viên gian lận”. Chỉ xử lý hành vi vi phạm khi có căn cứ và đúng quy trình của cơ sở.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cộng 18 phút cho toàn bộ 60 người vì cùng buổi thi | Dùng buổi thi thay cho danh sách lần thi; 24 người phòng B được lợi ngoài phạm vi ảnh hưởng | Sai: cập nhật cả buổi → Đúng: duyệt PL-01 theo từng mã lần thi; PL-02 chờ/thay thế và phòng B giữ nguyên |
| Lấy 09:27 làm lúc bắt đầu mất quyền làm bài dù bằng chứng xác nhận 09:25 | Nhầm thời điểm phát lệnh với thời điểm sự kiện; nhóm tiếp tục mất hai phút hợp lệ | Ghi riêng hai mốc và căn cứ; với QT-THI 2026.2 của tình huống, công nhận từ 09:25, không tự suy cho ca khác |
| Ghi 0 hoặc vắng thi khi chưa khôi phục được bản nháp | Dùng trạng thái kỹ thuật làm kết luận học vụ; kết quả sai có thể đi vào xét đạt học phần | Giữ chờ quyết định, chặn tự công nhận điểm sai theo thẩm quyền; chỉ cập nhật kết quả sau quyết định có phạm vi rõ |
| Tạo lần đăng ký học phần mới khi phê duyệt thi thay thế | Nhầm thi thay thế với học lại, làm sai lịch sử học phí và chương trình áp dụng | Giữ DK-0248; tạo LT-0248-02 liên kết LT-0248-01 theo quyết định, không nhân bản đăng ký |
| Xóa bài bị hủy hoặc ghi đè biên bản đã ký | Muốn dữ liệu “sạch” nhưng làm mất chứng cứ cho phản ánh/phúc khảo và không biết ai đã sửa | Giữ bản gốc và lần thi cũ ở trạng thái không công nhận điểm; lập phụ lục có lý do, mã quyết định và lịch sử thay đổi |
| Đóng hồ sơ ngay sau khi đội kỹ thuật báo mạng đã ổn | Bỏ sót thi thay thế, thông báo hoặc chuyển điểm; nghĩa vụ học vụ chưa hoàn thành | Đối soát từng việc với người phụ trách và bằng chứng thực hiện; tiếp tục mở hoặc chuyển việc theo quy trình trước khi đóng |

## Bài thực hành

Bốn tình huống dưới đây **độc lập**, cùng tại Minh Hải, áp dụng QT-THI 2026.2 và CT-CNTT-K24 phiên bản 1.1 cho khóa K24; các quyền dự thi nêu trong đề đã được xác minh theo chương trình này. Không cộng dồn số người, thời gian hoặc quyết định giữa các bài. Tất cả mốc giờ dùng UTC+07:00.

### Bài 1. Phân nhóm và ghi giờ

Buổi TH-01 có 22 người được xếp thi, 20 người có mặt và hai người vắng ngay từ đầu. Bài thi dài 60 phút, bắt đầu 14:00; năm người mất quyền làm bài từ 14:10 đến 14:18 đã được xác nhận, 15 người còn lại không bị ảnh hưởng. Năm bản nháp được xác thực và người có thẩm quyền duyệt tiếp tục lúc 14:18.

**Đầu ra:** Bảng ba nhóm đối soát đủ 22 người, nêu ai thuộc phạm vi sự cố; tính giờ kết thúc của nhóm năm người và nhóm không ảnh hưởng; viết hai câu ghi nhận không biến người vắng thành người được thay thế.

### Bài 2. Hợp nhất báo cáo chồng lấn

Một lần thi TH-02 dài 75 phút, bắt đầu 08:00. Hai báo cáo của giám thị và kỹ thuật cùng nói về thời gian người học không thể làm bài: báo cáo thứ nhất 08:15–08:25, báo cáo thứ hai 08:22–08:30. Các mốc đã được đối chiếu; đây là một khoảng gián đoạn liên tục, không phải hai đợt tách rời. Từ 08:30 bản nháp/bảo mật đã được xác nhận, có phê duyệt tiếp tục và không còn lỗi.

**Đầu ra:** Khoảng gián đoạn hợp nhất, số phút được bù, thời gian còn lại tại 08:30, giờ kết thúc; chỉ ra số phút bù sai nếu cộng độ dài hai báo cáo.

### Bài 3. Thi thay thế của người học lại

SV-0301 có lần học cũ DK-0301-CU đã kết thúc; lần học lại đang hiệu lực là DK-0301-MOI với lần thi LT-0301-MOI-01. Sự cố chỉ ảnh hưởng lần thi mới này. QĐ-THI-052 phê duyệt hủy hiệu lực LT-0301-MOI-01, không tiêu hao quyền thi và cho đúng một lần thay thế. Cán bộ nhận cùng quyết định hai lần vì thông báo được gửi lặp; chưa có lịch thay thế.

**Đầu ra:** Bảng đối tượng được đổi/không được đổi, đặt một mã lần thi thay thế và chỉ rõ các liên kết. Viết ba điều kiện nghiệm thu ngăn tạo trùng quyền thi, dùng điểm bài bị hủy hoặc tự đưa sinh viên vào danh sách chờ lớp học phần.

### Bài 4. Bổ sung sau ký và chặn đóng hồ sơ sai

BB-TH-04 phiên bản 1 đã ký ghi nhận tám lần thi bị ảnh hưởng. Hôm sau, nhật ký và giám thị xác nhận thêm hai lần thi có cùng sự cố nhưng bị bỏ sót; hai lần này đã bị hệ thống điểm tự chuyển thành 0. Chưa có quyết định học vụ cho hai lần bổ sung. Kỹ thuật báo đã khắc phục và đề nghị đóng hồ sơ. Thông báo chung đang đính kèm cả bản nháp bài làm cùng thông tin hỗ trợ cá nhân.

**Đầu ra:** Kế hoạch xử lý gồm hồ sơ cần giữ/bổ sung, trạng thái của hai lần thi, biện pháp với dữ liệu điểm và phạm vi thông báo. Viết bốn tiêu chí Given–When–Then để nghiệm thu, trong đó có ít nhất một tiêu chí chặn đóng hồ sơ khi còn nghĩa vụ chưa xử lý.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Ba nhóm: năm người bị ảnh hưởng và tiếp tục, 15 người có mặt không ảnh hưởng, hai người vắng trước sự cố; 5 + 15 + 2 = 22. Nhóm năm người đã làm 10 phút, còn 50 phút, kết thúc 15:08; nhóm 15 người kết thúc 15:00. Có thể ghi: “Năm lần thi được xác nhận mất quyền làm bài từ 14:10 đến 14:18 và được tiếp tục cùng mã với 50 phút còn lại. Hai người vắng trước sự cố không được đưa vào nhóm bù giờ hoặc thay thế từ sự cố này.” Phân loại theo chứng cứ tránh mở rộng quyền không có căn cứ.

**Bài 2.** Hợp nhất thành [08:15, 08:30), dài 15 phút. Tại 08:30 đã làm hữu hiệu 15 phút, còn 75 − 15 = 60 phút; kết thúc 09:30, cũng bằng giờ gốc 09:15 cộng 15 phút. Cộng 10 + 8 = 18 phút là sai, bù thừa ba phút vì đếm hai lần đoạn 08:22–08:25. Phụ lục giữ cả nguồn báo cáo nhưng quyết định chỉ công nhận khoảng hợp nhất một lần.

**Bài 3.** Không đổi DK-0301-CU và kết quả cũ; không tạo đăng ký thứ ba. Giữ DK-0301-MOI đang hiệu lực; LT-0301-MOI-01 bị hủy hiệu lực, giữ bằng chứng và không được công nhận điểm/quyền thi theo QĐ-THI-052. Tạo LT-0301-MOI-02 thay thế LT-0301-MOI-01, cùng DK-0301-MOI, trạng thái được phép tổ chức nhưng chờ lịch. Ba tiêu chí: (1) khi nhận lại cùng quyết định cho cùng lần cũ, trả về LT-0301-MOI-02 sẵn có, tổng số lần thay thế vẫn là một; (2) khi lập tập kết quả hợp lệ, loại điểm LT-0301-MOI-01 mà không xóa lịch sử; (3) khi chưa đủ năng lực tổ chức thi, giữ quyền đã duyệt và giao khảo thí xếp lịch, không sinh đăng ký/danh sách chờ học phần. Lý do là quyết định thay thế một sự kiện đánh giá, không mở một lần học mới.

**Bài 4.** Giữ BB-TH-04 phiên bản 1, lập phụ lục bổ sung hai mã lần thi kèm bằng chứng và xác nhận theo quy trình; danh sách sau xác minh có 10 lần thi duy nhất, không sửa lùi ngày lập. Hai lần bổ sung chờ quyết định; đề nghị người có thẩm quyền ngăn công nhận hai điểm 0 sai và xử lý điều chỉnh có dấu vết, không tự cho điểm khác hoặc quyền thi mới. Thu hồi/điều chỉnh quyền truy cập bản thông báo chứa dữ liệu không cần thiết theo thẩm quyền; bản chung chỉ nêu phạm vi, hướng xử lý, đầu mối và quyền phản ánh, bằng chứng chi tiết đưa vào phụ lục giới hạn người xem. Bốn tiêu chí mẫu:

| Given | When | Then |
|---|---|---|
| Bản 1 đã ký và có bằng chứng hai lần bị bỏ sót | Bổ sung phạm vi sự cố | Giữ bản gốc, tạo phụ lục có thời điểm thực và đối soát 8 + 2 = 10 mã duy nhất |
| Hai lần bổ sung chưa có quyết định | Đồng bộ sang quản lý điểm | Không tự công nhận 0 hay tự cho thay thế; lưu việc ngăn/điều chỉnh dữ liệu sai theo thẩm quyền |
| Thông báo chung chứa bài làm và dữ liệu hỗ trợ cá nhân | Rà soát chia sẻ | Bản chung bỏ dữ liệu nhạy cảm; phụ lục chỉ đúng người được phép xem và lưu dấu vết xử lý |
| Hai nghĩa vụ học vụ vẫn chưa được giải quyết hoặc chuyển theo dõi hợp lệ | Đội kỹ thuật đề nghị đóng | Không đánh dấu hoàn tất mọi nghĩa vụ chỉ vì mạng đã ổn; gán đầu mối, hạn và căn cứ hoàn tất/chuyển việc |

Không kết luận hai người được bù giờ, hủy thi hay thay thế chỉ từ bằng chứng bị bỏ sót; đó còn là bước quyết định của đúng thẩm quyền.

</details>

## Câu hỏi tự kiểm tra

Sử dụng đúng tình huống Minh Hải ở mục 7 và QT-THI 2026.2:

1. Lập ba nhóm xử lý và tính tổng số người bị ảnh hưởng.
2. Xác định thời gian còn lại và giờ kết thúc của nhóm 32 người. Vì sao không tính gián đoạn từ 09:27?
3. Với SV-0248 thuộc nhóm bốn người, trước 11:30 có được ghi điểm 0 hoặc tạo lần đăng ký học phần mới không?
4. Sau QĐ-THI-041, xác định quan hệ giữa LT-0248-01, LT-0248-02 và DK-0248.
5. Hồ sơ kỹ thuật báo “đã khắc phục”, nhưng bốn người chưa có lịch thay thế. Biên bản đã đủ điều kiện đóng hoàn tất chưa?
6. Chỉ ra thông tin có thể thông báo cho cả nhóm thi và thông tin cần giữ trong phụ lục có giới hạn truy cập.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Có 24 người không bị ảnh hưởng, 32 người tiếp tục và bốn người chờ quyết định; 36 người bị ảnh hưởng, tổng cộng 60.
2. Còn 65 phút, kết thúc 10:48. Thời điểm 09:25 đã được xác minh là lúc mất quyền làm bài; 09:27 chỉ là lúc phát lệnh. Cách công nhận này dựa trên chính sách giả định.
3. Không. Giữ trạng thái chờ quyết định; sự cố chưa tạo căn cứ cho điểm 0, vắng thi hoặc lần đăng ký mới.
4. LT-0248-01 bị hủy hiệu lực nhưng giữ lịch sử; LT-0248-02 thay thế nó theo quyết định, cả hai cùng gắn DK-0248. Không cộng hay chọn điểm giữa bài bị hủy và bài thay thế.
5. Chưa đủ để tuyên bố hoàn tất mọi nghĩa vụ học vụ. Phải tiếp tục theo dõi hoặc chuyển phần còn mở sang hồ sơ có trách nhiệm và thời hạn rõ ràng theo quy trình.
6. Có thể thông báo phạm vi sự cố, biện pháp, lịch/đầu mối cập nhật và quyền phản ánh phù hợp. Bài làm, chi tiết xác thực, thông tin cá nhân và bằng chứng nhạy cảm chỉ chia sẻ cho đúng người có quyền.

</details>

## Checklist nghiệm thu

- [ ] Ghi đúng cơ sở, chính sách và phiên bản áp dụng, có căn cứ chọn phiên bản cho ngày thi/nhóm người học.
- [ ] Từng dòng phụ lục phân biệt được buổi thi, lần thi, lần đăng ký và lớp học phần bằng mã định danh.
- [ ] Đối soát danh sách bị ảnh hưởng với người thực tế dự thi; các nhóm không trùng và tổng số khớp danh sách ban đầu.
- [ ] Ghi riêng thời điểm xảy ra sự cố và thời điểm phát lệnh tạm dừng, có nguồn xác nhận.
- [ ] Tính lại thời gian hữu hiệu và giờ kết thúc; đã hợp nhất khoảng chồng lấn và không cộng giờ lặp.
- [ ] Có xác nhận bài làm, bảo mật đề và điều kiện giám sát trước khi cho tiếp tục.
- [ ] Phần sự kiện, nhận định, đề xuất và quyết định tách biệt, mỗi thay đổi có căn cứ và đúng thẩm quyền.
- [ ] Lần thi bị hủy bị loại khỏi chấm/công nhận điểm đúng quyết định nhưng vẫn giữ lịch sử và bằng chứng.
- [ ] Mỗi lần thay thế liên kết đúng lần cũ và cùng lần đăng ký; nhận lại cùng quyết định không sinh trùng.
- [ ] Lịch mới đã kiểm tra trùng lịch, phòng, nhân sự và điều kiện hỗ trợ; thiếu chỗ không tự xóa quyền đã duyệt.
- [ ] Đã lưu phản ánh và bằng chứng thông báo; bản chung không chứa bài làm hoặc dữ liệu cá nhân không cần thiết.
- [ ] Đối soát việc thực hiện và chuyển điểm; việc còn mở có đầu mối, hạn và căn cứ chuyển theo dõi trước khi đóng hồ sơ.

**Bất biến quan trọng:** một lần thi bị gián đoạn chưa có quyết định cuối cùng không được tự suy thành đã trượt, đã vắng, đã tiêu hao quyền thi hoặc đã được phép thi thay thế.

## Kết luận

Biên bản sự cố tốt phải nối được **sự kiện đã xác minh → lần thi cụ thể → chính sách có phiên bản → quyết định đúng thẩm quyền → dữ liệu học vụ sau xử lý**. Khôi phục kỹ thuật là một phần của công việc; bảo đảm không mất bài, không mất quyền thi và không ghi sai kết quả mới là mục tiêu nghiệp vụ cuối cùng.

## Tài liệu tham khảo

Các nguồn dưới đây dùng đối chiếu khung quản lý đào tạo và thực hành tổ chức thi; không phải căn cứ xác nhận QT-THI 2026.2 giả định. Khi áp dụng, chọn đúng ấn bản đang điều chỉnh kỳ thi và quy định nội bộ có hiệu lực của cơ sở; hướng dẫn của tổ chức khảo thí nước ngoài không tự áp dụng cho trường tại Việt Nam.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu phần đánh giá kết quả học tập và trách nhiệm quy định cụ thể của cơ sở để xác định điểm nối giữa xử lý sự cố thi và công nhận kết quả. Cổng văn bản chính thức: [Bộ GDĐT](https://moet.gov.vn/); cần đối chiếu văn bản sửa đổi/áp dụng cho khóa tương ứng.
2. **Cambridge International — Cambridge Handbook, phần Exam day và Emergencies.** Tra cứu cách ghi nhận gián đoạn, bảo đảm giám sát/bảo mật và báo cáo sự việc trong hệ thống kỳ thi của Cambridge; dùng so sánh các trường dữ liệu biên bản, không chép quyền xử lý sang Minh Hải. Trang chính thức: [Cambridge International](https://www.cambridgeinternational.org/).
3. **Joint Council for Qualifications — Instructions for conducting examinations, phần Emergencies.** Tra cứu hướng dẫn tổ chức thi khi có gián đoạn/sơ tán và việc ghi nhận sự việc, thời gian, hành động đã thực hiện theo ấn bản áp dụng. Trang chính thức: [JCQ](https://www.jcq.org.uk/).
