# Định danh lần thi gắn với lần học của sinh viên

> **Trọng tâm bài học:** Gắn mỗi lần thi với đúng lần học, thành phần đánh giá và cơ hội được cấp để phân biệt thi lại, học lại, đổi lịch và phúc khảo. **Nguyên tắc cốt lõi:** Giữ danh tính lần thi ổn định, còn quyền dự thi và cách tính cơ hội phải có căn cứ từ chương trình theo khóa và phiên bản chính sách của cơ sở đào tạo.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, yêu cầu đăng ký, lần học đã xác nhận và lần thi trong một chuỗi hồ sơ.
- Xác định liên kết bất biến và phạm vi đếm cơ hội thi mà không dùng lịch thi hoặc số thứ tự làm danh tính.
- Thiết kế hồ sơ truy vết từ lần học, quyền dự thi, phân công ca đến kết quả và phiên bản phúc khảo.
- Kiểm chứng việc cấp lần thi khi có danh sách chờ, yêu cầu lặp, tranh suất cuối và trùng lịch trên sinh viên.
- Xử lý hoãn thi, học lại và công nhận tín chỉ theo chương trình áp dụng cho khóa, chính sách có phiên bản và quyết định có thẩm quyền.

## 1. Vì sao “sinh viên + học phần + lần thi thứ n” chưa đủ?

Một sinh viên có thể học cùng một học phần ở nhiều kỳ, chuyển lớp học phần trong kỳ, dự thi bổ sung, được hoãn thi hoặc học lại. Nếu hệ thống chỉ ghi “SV027 thi CSDL lần 2”, người xử lý không biết đó là:

- Lần thi thứ hai trong lần học hiện tại.
- Lần đầu dự thi sau khi sinh viên đăng ký học lại.
- Một lịch thi thay thế vì ca thi cũ bị hủy.
- Lần chấm lại bài thi cũ sau phúc khảo.

Các cách hiểu này dẫn đến những quyết định khác nhau về điều kiện dự thi, điểm quá trình được sử dụng, phí, kết quả học phần và lịch sử học tập. Vì vậy, **mỗi lần thi phải có định danh riêng và trỏ đến đúng lần học của sinh viên**, không chỉ trỏ đến mã học phần.

Bài này tập trung vào ranh giới nghiệp vụ và khả năng truy vết đó trong quản lý đào tạo. Các tên cơ sở, mã và quy định ở ví dụ đều là giả định để phân tích, không phải quy định chung của các trường.

## 2. Tách đúng những đối tượng dễ bị gọi chung

| Đối tượng | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Học phần | Nội dung và đơn vị học tập nào? | CSDL201, Cơ sở dữ liệu, 3 tín chỉ |
| Phiên bản học phần | Đề cương, cấu trúc đánh giá nào? | CSDL201 phiên bản 2027.2 |
| Kỳ học | Hoạt động đào tạo thuộc khoảng tổ chức nào? | HK1 năm học 2028–2029 |
| Lớp học phần | Đợt mở dạy cụ thể nào của học phần? | CSDL201-2829-1-03 |
| Yêu cầu đăng ký | Sinh viên đã yêu cầu lấy suất nào? | REQ-721, có thể bị từ chối hoặc chờ |
| Lần đăng ký học đã được chấp nhận, gọi tắt là **lần học** | Sinh viên thực hiện học phần theo hồ sơ học tập cụ thể nào? | ENR-8101 |
| Đợt/ca thi | Hoạt động thi dùng chung được tổ chức lúc nào, ở đâu? | SESSION-990, có nhiều thí sinh |
| Lần thi của sinh viên | Sinh viên được xét dự thi và nhận kết quả nào trong lần học nào? | ATT-5101 thuộc ENR-8101 |
| Phân công dự thi | Lần thi đó đang được xếp vào ca, phòng, chỗ nào? | ATT-5101 vào SESSION-990, phòng A203 |
| Kết quả thi | Kết quả của lần thi nào, đang ở phiên bản nào? | RES-5101 phiên bản 2 sau phúc khảo |

Trong bài này, một **lần học** là hồ sơ đăng ký học phần đã được chấp nhận và được cơ sở đào tạo xác định là một đơn vị theo dõi việc học. Yêu cầu bấm đăng ký, yêu cầu bị từ chối, bản ghi danh sách chờ và lần gửi lại do lỗi mạng không tự động tạo thêm lần học.

Một lần học có thể có lịch sử đổi lớp học phần. Việc đổi lớp có giữ nguyên lần học hay đóng hồ sơ cũ rồi mở hồ sơ mới phải được quy định rõ. Không suy ra từ việc mã lớp thay đổi. Nếu nghiệp vụ coi là tiếp tục cùng lần học, phải giữ lịch sử lớp cũ và lớp mới thay vì tạo thêm một hồ sơ học lại.

Đợt thi có thể phục vụ sinh viên ở nhiều lớp, thậm chí nhiều khóa. Ca thi chung **không làm các lần học hoặc chương trình áp dụng của các thí sinh trở thành một**.

### Quan hệ cốt lõi

```mermaid
flowchart TD
    SV["Sinh viên SV027"] --> ENR1["Lần học ENR-8101"]
    SV --> ENR2["Lần học lại ENR-9201"]
    ENR1 --> HP["CSDL201 phiên bản 2027.2"]
    ENR1 --> CT["CT-CNTT-K27 phiên bản 1.2"]
    ENR1 --> LOP["Kỳ gốc và lịch sử lớp học phần"]
    ENR1 --> ATT1["ATT-5101: cuối kỳ, cơ hội 1"]
    ENR1 --> ATT2["ATT-5102: cuối kỳ, cơ hội 2"]
    ATT1 --> PC1["Lịch sử phân công ca và phòng"]
    ATT1 --> RES1["Kết quả và các phiên bản"]
    ATT2 --> PC2["Lịch sử phân công thi lại"]
    ATT2 --> RES2["Kết quả thi lại và phúc khảo"]
    ENR2 --> ATT3["ATT-6201: cơ hội 1 của ENR-9201"]
```

ATT-6201 không phải là “cơ hội 3” của ENR-8101. Có thể cần thống kê đây là lần dự thi thứ ba của sinh viên đối với học phần, nhưng đó là một cách tổng hợp báo cáo, không phải định danh nghiệp vụ.

## 3. Định danh kỹ thuật và số thứ tự nghiệp vụ

### 3.1. Mã lần thi phải ổn định

Mỗi lần thi cần một mã duy nhất, bất biến trong phạm vi quản lý, ví dụ ATT-5101. Mã đó không nên được tính trực tiếp từ tên, mã sinh viên, thời gian thi hay số phòng.

Các dữ kiện có thể thay đổi mà không làm mất danh tính lần thi:

- Ca thi được chuyển vì phòng không sử dụng được.
- Sinh viên được đổi hình thức dự thi theo một quyết định đã duyệt.
- Họ tên sinh viên được điều chỉnh trên hồ sơ.
- Kết quả được sửa sau phúc khảo.
- Lần thi được xác định không hợp lệ và cần giữ lại để kiểm tra.

Không xóa mã cũ rồi tạo mã mới chỉ để làm cho dữ liệu “trông đúng”. Khi nghiệp vụ thực sự phát sinh một lần thi khác, tạo bản ghi mới và chỉ rõ quan hệ thay thế, tiếp nối hoặc thi lại với bản ghi trước.

### 3.2. Không dùng số thứ tự làm khóa duy nhất

“Lần 1”, “lần 2” chỉ có nghĩa khi đã biết phạm vi đếm:

- Đếm trong **lần học nào**?
- Đếm cho **thành phần đánh giá nào**?
- Đếm cơ hội được cấp, lần đã tổ chức hay lần bị tính vào giới hạn?
- Lần hủy hoặc vắng có được tính không?

Ví dụ, thi giữa kỳ và thi cuối kỳ có thể đều là “lần 1”, nhưng không được ghi chung một chuỗi thứ tự nếu chính sách quản lý chúng độc lập.

Một mô hình rõ nghĩa tách ít nhất:

| Dữ kiện | Ý nghĩa |
|---|---|
| Mã lần thi | Định danh bất biến của hồ sơ lần thi |
| Mã lần học | Chủ sở hữu nghiệp vụ của lần thi |
| Thành phần đánh giá | Cuối kỳ, thực hành cuối kỳ hoặc thành phần được quản lý riêng |
| Mã cơ hội dự thi | Quyền dự thi cụ thể đã được cấp hoặc phê duyệt |
| Thứ tự cơ hội trong lần học | Nhãn phục vụ nghiệp vụ, theo phạm vi đếm đã công bố |
| Có tính vào giới hạn hay không | Kết luận theo chính sách và ngoại lệ được duyệt |
| Lần thi liên quan | Thi lại sau lần nào, hoặc thay thế lần nào |
| Mã ca thi hiện tại | Vị trí tổ chức, không phải danh tính lần thi |

Định danh cơ hội dự thi giúp phân biệt “một quyền được gửi xử lý nhiều lần” với “một quyền mới”. Hai yêu cầu tạo hồ sơ cùng nhắm vào một cơ hội không được sinh hai lần thi độc lập.

### 3.3. Các bất biến cần bảo vệ

1. Một lần thi thuộc đúng một lần học, và từ đó xác định đúng sinh viên.
2. Học phần, phiên bản đánh giá và sinh viên trên lần thi không được mâu thuẫn với lần học.
3. Không được chuyển lần thi sang lần học khác để hợp thức hóa kết quả.
4. Với một cơ hội dự thi và thành phần đánh giá, không tồn tại hai hồ sơ lần thi có hiệu lực đồng thời cho cùng lần học.
5. Một lần thi bị vô hiệu vẫn giữ được lịch sử, lý do, người quyết định và quan hệ với lần thay thế.
6. Kết quả, bài làm và yêu cầu phúc khảo luôn tham chiếu chính xác mã lần thi, không chỉ tham chiếu mã sinh viên và học phần.
7. Báo cáo cộng dồn qua nhiều lần học không được ghi đè hoặc đánh lại số thứ tự của hồ sơ gốc.

Nếu phát hiện gắn nhầm lần học, cần quy trình sửa sai có kiểm soát: khóa việc sử dụng kết quả sai, xác minh bằng chứng, lập điều chỉnh và giữ dấu vết trước/sau. Không sửa liên kết âm thầm khi điểm đã được sử dụng cho xét học vụ hoặc tốt nghiệp.

## 4. Chương trình theo khóa và chính sách là một phần của ngữ cảnh

Đúng mã sinh viên và học phần vẫn chưa đủ để xét quyền dự thi. Sinh viên cần được đặt trong bối cảnh chương trình áp dụng cho mình và phiên bản quy định có hiệu lực.

### 4.1. Tình huống giả định thống nhất

**Học viện Minh Lâm**, cơ sở đào tạo giả định, có dữ kiện:

| Nội dung | Giá trị dùng trong bài |
|---|---|
| Sinh viên | SV027, khóa tuyển sinh K27 |
| Chương trình áp dụng | CT-CNTT-K27 phiên bản 1.2 |
| Kỳ đang xét | HK1 năm học 2028–2029 |
| Học phần | CSDL201 phiên bản 2027.2, 3 tín chỉ |
| Tiên quyết của CSDL201 | Đã hoàn thành LT101 theo danh mục tương đương của CT-CNTT-K27 phiên bản 1.2 |
| Lần học đầu tiên của CSDL201 | ENR-8101, lớp CSDL201-2829-1-03 |
| Quy định học vụ áp dụng cho ví dụ | ML-HV-2028.1, do Học viện Minh Lâm ban hành giả định |
| Quy định đánh giá áp dụng | ML-DG-2028.1 và cấu trúc đánh giá của CSDL201 phiên bản 2027.2 |

Trong ví dụ, ML-HV-2028.1 và ML-DG-2028.1 được giả định quy định:

- Lần học đã xác nhận và không bị hủy là nền tảng để xét quyền dự thi.
- Điều kiện dự thi cuối kỳ được kiểm tra theo hồ sơ chuyên cần, đánh giá quá trình và quyết định học vụ của chính lần học đó.
- Mỗi lần học đủ điều kiện có một cơ hội thi cuối kỳ chính thức. Nếu chưa đạt và thỏa điều kiện thi lại của quy định, có thể được cấp một cơ hội thi lại.
- Vắng có lý do được duyệt trước khi sử dụng cơ hội có thể được chuyển lịch, không tiêu hao cơ hội; hồ sơ chưa chốt được giữ cùng mã lần thi và lưu lịch sử điều chỉnh.
- Nếu vắng không có lý do được chấp nhận sau hạn xử lý, cơ hội đó bị tính là đã sử dụng và kết quả được xử lý theo ML-DG-2028.1.
- Học lại mở lần học mới; việc giữ hay tính lại điểm quá trình phải được xét riêng theo quy định.
- Phúc khảo điều chỉnh kết quả của lần thi cũ, không tạo quyền thi mới.

Đây là bộ giả định của bài, không phải trích dẫn một quy chế thật. Không được mang giới hạn số lần thi, điều kiện chuyên cần, cách tính điểm vắng hoặc quyền bảo lưu ở ví dụ này áp dụng cho cơ sở khác.

### 4.2. Gắn quy định với từng quyết định

Không chỉ lưu một chuỗi “áp dụng quy chế hiện hành”. Cần biết:

- Cơ sở đào tạo ban hành và phiên bản chính sách.
- Khoảng hiệu lực và phạm vi: chương trình, khóa, loại hình đào tạo, kỳ hoặc học phần.
- Mốc chọn phiên bản: lúc xác nhận lần học, lúc cấp quyền thi hay lúc xét kết quả, tùy quy định chuyển tiếp.
- Điều khoản được sử dụng để quyết định đủ điều kiện, tính lần vắng, cấp thi lại hoặc giữ kết quả.
- Ngoại lệ đã duyệt, cơ quan/người có thẩm quyền và bằng chứng kèm theo.

Chương trình và chính sách không phải cùng một thứ. CT-CNTT-K27 phiên bản 1.2 cho biết yêu cầu đào tạo và học phần tương đương; ML-HV-2028.1 cho biết quy tắc học vụ trong phạm vi áp dụng. Cần giữ cả hai liên kết.

Nếu cơ sở ban hành ML-HV-2029.1 sau này, hồ sơ năm trước không tự động đổi theo bản mới. Chỉ đánh giá lại khi quy định chuyển tiếp hoặc quyết định hợp lệ yêu cầu, đồng thời ghi rõ căn cứ đánh giá lại.

## 5. Phân biệt thay lịch, thi lại, học lại và phúc khảo

| Tình huống | Có lần học mới? | Cách xử lý danh tính lần thi trong mô hình ví dụ |
|---|---:|---|
| Ca thi chuyển sang phòng khác | Không | Giữ mã lần thi; ghi thay đổi phân công |
| Cơ sở hủy lịch trước khi tổ chức và xếp lại cùng cơ hội | Không | Giữ mã lần thi nếu hồ sơ chưa chốt; lưu lịch cũ, lý do |
| Hoãn thi được duyệt, chưa sử dụng cơ hội | Không | Giữ mã lần thi theo ML-HV-2028.1; cập nhật lịch và căn cứ |
| Thi lại sau kết quả chưa đạt, được cấp quyền mới | Không | Tạo mã lần thi mới thuộc cùng lần học |
| Đăng ký học lại ở kỳ sau | Có | Tạo lần thi thuộc lần học mới; không nối tiếp cơ hội của lần học cũ |
| Phúc khảo bài đã thi | Không | Giữ mã lần thi; thêm yêu cầu phúc khảo và phiên bản kết quả |
| Công nhận tín chỉ từ cơ sở khác | Không mặc nhiên | Ghi hồ sơ công nhận, không tạo lần thi giả tại cơ sở tiếp nhận |
| Đăng ký chưa thành công hoặc còn trong danh sách chờ | Chưa có lần học đủ hiệu lực | Không cấp lần thi như sinh viên đã được nhận vào lớp |

Quy tắc “giữ mã” khi hoãn ở bảng là lựa chọn đã nêu của Học viện Minh Lâm. Có cơ sở quản lý bằng cách đóng lần thi cũ rồi tạo hồ sơ thay thế. Khi đó phải giữ quan hệ thay thế và dấu “không tính cơ hội” trên hồ sơ cũ theo đúng chính sách. Không được vừa để hai hồ sơ có hiệu lực, vừa coi chúng là cùng một cơ hội.

### Ví dụ chuỗi hồ sơ của SV027

1. ENR-8101 được xác nhận sau khi hoàn thành đăng ký lớp và kiểm tra tiên quyết.
2. ATT-5101 được tạo cho thi cuối kỳ, cơ hội 1 của ENR-8101.
3. Ca thi dự kiến bị hủy trước khi tổ chức. ATT-5101 được xếp lại ca, không đổi mã.
4. SV027 dự thi và nhận kết quả chưa đạt. Kết quả được chốt vào ATT-5101.
5. Sinh viên đủ điều kiện thi lại. ATT-5102 được tạo cho cơ hội 2 của ENR-8101, liên kết lý do với ATT-5101.
6. Sau thi lại, kết quả học phần vẫn chưa đạt theo quy tắc tổng hợp của ML-DG-2028.1.
7. Kỳ sau, sinh viên đăng ký học lại và có ENR-9201. ATT-6201 là cơ hội 1 trong ENR-9201.

Nếu sinh viên phúc khảo ATT-5102, yêu cầu phúc khảo vẫn trỏ tới ATT-5102 dù ENR-9201 đã được tạo. Nếu kết quả phúc khảo ảnh hưởng việc tiếp tục học lại, đơn vị đào tạo cần xử lý quan hệ phụ thuộc theo quy định, không tự chuyển điểm sang ATT-6201.

## 6. Hồ sơ tối thiểu để truy vết một lần thi

Một hồ sơ đủ dùng cho phân tích nghiệp vụ nên thể hiện các nhóm thông tin sau.

### 6.1. Chủ thể và lần học gốc

- Mã lần thi, mã lần học và mã sinh viên.
- Cơ sở đào tạo quản lý hồ sơ.
- Học phần và phiên bản đề cương/đánh giá.
- Chương trình áp dụng cho khóa của sinh viên.
- Kỳ học gốc và lịch sử lớp học phần của lần học.

Kỳ tổ chức thi có thể khác kỳ mở lớp khi có lịch thi bổ sung hoặc quyết định hoãn. Vì vậy cần phân biệt kỳ gốc của lần học với kỳ/đợt thực tế tổ chức thi; không sửa kỳ gốc để khớp lịch thi.

### 6.2. Quyền và căn cứ dự thi

- Thành phần đánh giá và loại cơ hội: chính thức, thi lại hoặc loại khác do cơ sở định nghĩa.
- Quyết định đủ điều kiện hoặc chưa đủ điều kiện.
- Thời điểm kiểm tra điều kiện và dữ liệu làm căn cứ.
- Phiên bản quy định và ngoại lệ được phê duyệt.
- Thứ tự trong lần học, cờ tính vào giới hạn và lý do.

Hồ sơ quyền dự thi không thay thế cho hồ sơ học phí. Nếu điều kiện tài chính ảnh hưởng dự thi tại cơ sở cụ thể, cần tham chiếu kết luận từ quy trình tài chính và đúng chính sách, không tự suy ra rằng cứ còn khoản nợ là bị cấm thi.

### 6.3. Tổ chức và thực hiện

- Ca thi, hình thức, địa điểm hoặc kênh thi.
- Lịch sử điều chỉnh và thông báo.
- Trạng thái điểm danh, sự cố, biên bản và quyết định xử lý.
- Tham chiếu bài làm, phiếu chấm hoặc bằng chứng thực hiện tương ứng.

Không đưa tên phòng hoặc thời điểm thi vào khóa lần thi. Khi đổi lịch, lịch sử cũ vẫn phải giải thích được vì sao có biên bản hoặc thông báo mang giờ cũ.

### 6.4. Kết quả và điều chỉnh

- Mã kết quả, điểm/trạng thái kết quả và phiên bản.
- Trạng thái công bố, chốt và điều chỉnh.
- Yêu cầu phúc khảo, kết luận và người phê duyệt.
- Quan hệ với kết quả tổng hợp của lần học.
- Nhật ký thay đổi: ai, lúc nào, thay đổi gì, vì sao.

Một điểm thi không nhất thiết bằng kết quả học phần. Cách kết hợp điểm quá trình, điểm cuối kỳ, điều kiện điểm thành phần và chọn kết quả giữa các lần thi thuộc chính sách đánh giá áp dụng. Không mặc định lấy điểm cao nhất hoặc điểm mới nhất.

## 7. Trạng thái hồ sơ không thay thế danh tính hồ sơ

Nên tách các chiều trạng thái thay vì dùng một trường “status” để mang mọi ý nghĩa.

| Chiều theo dõi | Ví dụ giá trị | Lý do tách |
|---|---|---|
| Hiệu lực hồ sơ | Có hiệu lực, bị vô hiệu | Một lần thi vô hiệu vẫn phải giữ lịch sử |
| Quyền dự thi | Chờ xét, đủ điều kiện, không đủ điều kiện | Có tên trong lịch chưa đồng nghĩa được quyền thi |
| Thực hiện | Chưa đến lịch, đã dự, vắng, gián đoạn | Vắng không đồng nghĩa tự động bị tính trượt |
| Xử lý kết quả | Chưa có, chờ xác minh, đã công bố, đã chốt | Bài đã thi có thể chưa có kết quả được sử dụng |
| Xử lý ngoại lệ | Không có, chờ duyệt, đã duyệt, bị từ chối | Một đơn hoãn đang chờ không phải quyết định hoãn |

Ví dụ, ATT-5101 có thể ở trạng thái “có hiệu lực, đủ điều kiện, vắng, chờ xác minh, đơn hoãn chờ duyệt”. Chưa thể dùng trạng thái đó để tự cấp cơ hội thi lại hoặc kết luận đã tiêu hao cơ hội.

Sau khi người có thẩm quyền duyệt lý do vắng theo ML-HV-2028.1, hệ thống mới điều chỉnh lịch hoặc cách tính cơ hội. Nếu bị từ chối và hết hạn xử lý, trạng thái kết quả và cờ tính cơ hội được cập nhật theo quyết định. Cả hai trường hợp đều không mất mã hồ sơ ban đầu.

Không nhất thiết mọi trường đều được sửa tự do. Khi kết quả đã chốt, thay đổi liên quan cần đi qua quyết định điều chỉnh, giữ phiên bản trước và kiểm tra nơi đã sử dụng kết quả.

## 8. Điều kiện phải kiểm tra khi cấp và xếp lần thi

### 8.1. Kiểm tra từ chương trình đến lần học

Với SV027, việc kiểm tra bắt đầu từ CT-CNTT-K27 phiên bản 1.2:

1. Xác nhận CSDL201 thuộc yêu cầu được phép đăng ký hoặc đã có quyết định thay thế hợp lệ.
2. Kiểm tra LT101 đã hoàn thành, hoặc đã được công nhận tương đương theo đúng chương trình.
3. Xác nhận đăng ký đã thành công và ENR-8101 đang có hiệu lực; yêu cầu trong danh sách chờ chưa đáp ứng bước này.
4. Xác định phiên bản đánh giá của CSDL201 và chính sách học vụ áp dụng.
5. Xét điều kiện dự thi từ dữ liệu của ENR-8101, không lấy điểm chuyên cần của lần học cũ.
6. Với thi lại, kiểm tra kết quả lần trước và quyền thi lại còn hiệu lực, đồng thời loại trừ hồ sơ trùng.

Khi cấp thi, cần kiểm tra trạng thái xác nhận của lần học và các quyết định điều chỉnh liên quan. Không tùy tiện áp dụng một phiên bản tiên quyết mới cho đăng ký cũ đã hợp lệ. Nếu hồ sơ nhập sai hoặc quyết định công nhận bị thu hồi, chuyển sang xử lý ngoại lệ có thẩm quyền và lưu tác động.

### 8.2. Phân biệt tranh suất lớp và tranh suất ca thi

**Tranh suất cuối của lớp:** hai sinh viên cùng gửi yêu cầu lấy một chỗ cuối. Chỉ sinh viên được xác nhận giữ chỗ và hoàn thành điều kiện mới có lần học có hiệu lực. Sinh viên còn lại ở danh sách chờ không được sinh lần thi chỉ vì đã gửi yêu cầu.

**Tranh suất cuối của ca thi:** hai lần thi đã có quyền cùng yêu cầu một chỗ trong ca. Chỉ một phân công được xác nhận. Lần thi còn lại vẫn là hồ sơ có quyền cần được xếp vào ca khác, không tự biến thành một lần thi mới.

Cần định nghĩa thao tác xác nhận là một quyết định không thể cấp trùng chỗ khi hai yêu cầu đến đồng thời. Gửi lại cùng một yêu cầu sau mất kết nối phải nhận lại kết quả đã xử lý, không tạo thêm lần học, lần thi hay chỗ ngồi.

### 8.3. Trùng lịch phải kiểm tra trên sinh viên

Hai lần thi có thể thuộc hai lần học khác nhau nhưng cùng một sinh viên. Kiểm tra lịch chỉ trong từng lớp sẽ bỏ sót xung đột.

Ví dụ, ATT-5101 của CSDL201 và ATT-7301 của MANG202 đều thuộc SV027, được xếp vào hai ca giao nhau. Cần phát hiện xung đột trên danh tính sinh viên, cả thời lượng và khoảng chuyển địa điểm nếu quy định có yêu cầu.

Cách xử lý phải dựa trên quy định xếp thi và ngoại lệ của cơ sở: chuyển ca, đổi lịch được duyệt hoặc phương án khác. Không giải quyết bằng cách gắn ATT-5101 sang một lần học khác hay tạo thêm ATT-5101B mà không đóng phân công cũ.

## 9. Những ngoại lệ làm lộ lỗi mô hình

### 9.1. Hoãn thi sang kỳ sau

Lần học vẫn là ENR-8101 của HK1. Lịch dự thi bổ sung có thể nằm ở HK2. Cần giữ cùng lần học gốc, quyền dự thi và quyết định hoãn; không tự tạo ENR mới để hệ thống xếp lịch thuận tiện.

Nếu chính sách yêu cầu tạo lần thi thay thế, bản ghi mới phải chỉ ra bản ghi cũ được thay thế và cách tính cơ hội. Trong bộ giả định của bài, hồ sơ chưa chốt tiếp tục giữ mã lần thi.

### 9.2. Học lại cùng mã học phần nhưng khác phiên bản

ENR-9201 có thể dùng đề cương mới nếu chương trình và quyết định chuyển tiếp cho phép. Không lấy cấu trúc đánh giá của ENR-8101 chỉ vì hai lần học cùng có mã CSDL201.

Cần lưu quan hệ tương đương hoặc thay thế giữa phiên bản học phần và yêu cầu chương trình. Kết quả cũ vẫn giữ phiên bản gốc.

### 9.3. Phúc khảo làm thay đổi kết luận đã dùng

Phúc khảo ATT-5102 không tạo lần thi thứ ba. Kết quả phiên bản mới thay thế hiệu lực kết quả cũ theo quyết định, nhưng kết quả cũ vẫn lưu.

Nếu kết quả trước đã dùng để cấp quyền thi lại, mở học lại, xét cảnh báo hoặc xét tốt nghiệp, cần xác định danh sách quyết định bị ảnh hưởng để xử lý. Không mặc định xóa tất cả hồ sơ phát sinh sau đó.

### 9.4. Công nhận tín chỉ

Sinh viên được công nhận CSDL201 từ một cơ sở khác. Hồ sơ cần có quyết định công nhận, bằng chứng kết quả nguồn, phạm vi tín chỉ được công nhận và ánh xạ vào CT-CNTT-K27 phiên bản 1.2.

Không dựng một lần thi tại Học viện Minh Lâm với điểm “nhập tay” để bảng điểm hoạt động. Cơ sở tiếp nhận có thể lưu kết quả nguồn, nhưng phải phân biệt rõ kết quả ngoại sinh với một lần thi do mình tổ chức.

Nếu tín chỉ được công nhận là LT101, nó có thể là căn cứ đáp ứng tiên quyết của CSDL201 sau khi được phê duyệt. Điều đó không tạo lần thi LT101 nội bộ.

### 9.5. Kỷ luật hoặc sự cố kỳ thi

Biên bản vi phạm, mất bài hoặc gián đoạn kỹ thuật không đồng nghĩa mọi trường hợp đều được thi lại. Cần ghi sự kiện, kết luận có thẩm quyền và hậu quả theo đúng phiên bản chính sách.

Có trường hợp kết quả bị hủy nhưng cơ hội vẫn bị tính; có trường hợp được cấp lần thay thế không tính cơ hội cũ. Phải mô hình hóa kết luận cụ thể, không hard-code “hủy = thêm một lần thi miễn phí”.

## 10. Bộ quy tắc chấp nhận có thể kiểm chứng

Các tiêu chí dưới đây kiểm tra chính định danh và liên kết, không thay thế toàn bộ quy trình thi.

| Mã | Dữ kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| ID-01 | Cấp cơ hội 1 cuối kỳ cho ENR-8101 lần đầu | Tạo đúng một mã lần thi, liên kết ENR-8101 và thành phần cuối kỳ |
| ID-02 | Gửi lại cùng yêu cầu cấp cơ hội sau mất kết nối | Trả về hồ sơ đã tạo; không tạo lần thi thứ hai |
| ID-03 | Hai cán bộ đồng thời cấp cùng cơ hội thi lại | Chỉ một hồ sơ có hiệu lực; yêu cầu còn lại nhận thông tin trùng đã được xử lý |
| ID-04 | Đổi ca trước khi ATT-5101 được tổ chức | Giữ mã lần thi; lưu phân công trước và sau, lý do, người duyệt |
| ID-05 | Tạo ATT-6201 cho ENR-9201 học lại | Không liên kết vào ENR-8101; thứ tự được tính trong ENR-9201 |
| ID-06 | Sinh viên chỉ nằm trong danh sách chờ lớp | Không cấp lần thi như một lần học đã được nhận |
| ID-07 | Đề nghị dùng chuyên cần của ENR-8101 cho ENR-9201 | Không tự chấp nhận; cần căn cứ bảo lưu/chuyển kết quả hợp lệ |
| ID-08 | Ghi kết luận phúc khảo ATT-5102 | Tăng phiên bản kết quả, giữ mã lần thi và lịch sử |
| ID-09 | Dùng quyết định công nhận LT101 để xét tiên quyết | Kiểm tra ánh xạ và hiệu lực với CT-CNTT-K27 phiên bản 1.2; không tạo lần thi LT101 giả |
| ID-10 | ATT-5101 trùng giờ với lần thi học phần khác của SV027 | Phát hiện trên sinh viên, dù hai lớp và hai lần học khác nhau |
| ID-11 | Có hai yêu cầu lấy chỗ cuối cùng trong ca thi | Chỉ một phân công thành công; không nhân bản lần thi của người còn lại |
| ID-12 | Chạy báo cáo sau khi quy định mới được ban hành | Hồ sơ cũ vẫn giải thích được quyết định theo phiên bản đã áp dụng và quy định chuyển tiếp |

Ngoài kết quả trả về, cần kiểm tra dấu vết nghiệp vụ: ai quyết định, hồ sơ nguồn nào, chính sách nào và các liên kết trước/sau có còn truy vết được hay không.

## Sản phẩm mẫu: sổ quyết định định danh lần thi

### Đầu vào và phạm vi

Dùng Học viện Minh Lâm và toàn bộ bối cảnh ở mục 4. Riêng kịch bản này, LT101 đã được xác nhận hoàn thành theo CT-CNTT-K27 phiên bản 1.2; ENR-8101 có hiệu lực và hồ sơ điều kiện cuối kỳ của chính lần học này đã được duyệt. Sau mỗi kết quả chưa đạt, đơn vị đào tạo đã kết luận quyền tiếp theo theo ML-HV-2028.1 và ML-DG-2028.1; không suy quyền đó chỉ từ nhãn “chưa đạt”.

Chuỗi đầu-cuối gồm cấp lần thi chính thức, hủy ca trước khi tổ chức, xếp lại, chốt kết quả, cấp thi lại và chuyển sang học lại sau khi vẫn chưa đạt. Ở lần học ENR-9201, giả định điều kiện dự thi cũng đã được kiểm tra riêng và cho phép cấp ATT-6201. Không dùng lại chuyên cần của ENR-8101.

### Sản phẩm đầu ra hoàn chỉnh

Sổ dưới đây là đầu ra nghiệp vụ cần bàn giao cho nhóm quản lý đào tạo và kiểm thử. OPP là mã cơ hội được cấp, RES là mã kết quả; các mã bổ sung chỉ là dữ liệu giả định của sản phẩm mẫu này.

| Bước | Quyết định có căn cứ | Hồ sơ sau xử lý | Dấu vết bắt buộc |
|---|---|---|---|
| 1 | Xác nhận quyền cuối kỳ của ENR-8101 | OPP-8101-CK1 có hiệu lực; tạo ATT-5101, cuối kỳ, thứ tự 1, thuộc ENR-8101 | SV027; CT-CNTT-K27 1.2; CSDL201 2027.2; minh chứng LT101; hồ sơ quá trình; ML-HV-2028.1, ML-DG-2028.1; người duyệt |
| 2 | Phân công ca ban đầu, sau đó hủy ca trước khi tổ chức | ATT-5101 vẫn tồn tại; phân công SESSION-990 hết hiệu lực; phân công SESSION-991 có hiệu lực | Lịch trước/sau, lý do hủy, người xác nhận; OPP-8101-CK1 chưa bị tính sử dụng |
| 3 | Tổ chức thi và chốt kết quả chưa đạt | RES-5101 phiên bản 1 gắn ATT-5101; cơ hội chính thức đã sử dụng | Bài làm, điểm danh, kết luận chấm và chốt; không sửa liên kết ENR-8101 |
| 4 | Duyệt đủ điều kiện thi lại | OPP-8101-CK2; tạo đúng một ATT-5102, cuối kỳ, thứ tự 2, thuộc ENR-8101 | Quan hệ thi lại sau ATT-5101, quyết định cấp quyền mới; gửi lại yêu cầu chỉ trả ATT-5102 |
| 5 | Thi lại và chốt kết luận học phần vẫn chưa đạt | RES-5102 phiên bản 1 gắn ATT-5102; kết luận tổng hợp của ENR-8101 là chưa đạt | Kết quả thi lại, dữ liệu quá trình và căn cứ tổng hợp ML-DG-2028.1; giữ RES-5101 |
| 6 | Xác nhận học lại kỳ sau và duyệt điều kiện dự thi riêng | ENR-9201 là lần học mới; OPP-9201-CK1 và ATT-6201 thuộc ENR-9201, thứ tự 1 | Kỳ gốc mới, lớp mới, phiên bản học phần được phép áp dụng; kết luận điều kiện của ENR-9201; giữ trọn lịch sử ENR-8101 |

Kiểm tra bàn giao: ATT-5101 và ATT-5102 cùng thuộc ENR-8101 nhưng khác cơ hội; ATT-6201 thuộc ENR-9201. Không có bản ghi “cơ hội 3 của ENR-8101”, không có lần thi mới do đổi ca, và kết quả tổng hợp không được chọn bằng quy tắc tự phát “lấy điểm cao nhất”.

### Vì sao chọn thiết kế này?

1. **Đặt lần học làm ranh giới:** điểm quá trình và điều kiện dự thi theo ENR ngăn ATT-6201 nhận nhầm dữ liệu cũ, kể cả hai lần học cùng mã CSDL201.
2. **Tách cơ hội khỏi phân công:** OPP xác định quyền đã cấp; SESSION chỉ xác định nơi tổ chức. Hủy ca không tự cấp quyền mới hoặc tiêu hao quyền chưa sử dụng.
3. **Tách danh tính khỏi phiên bản kết quả:** RES và lịch sử phúc khảo trỏ tới ATT ổn định, giúp truy lại cả kết luận đã dùng lẫn kết luận sau điều chỉnh.
4. **Lưu căn cứ tại từng quyết định:** phiên bản chương trình, chính sách, minh chứng và người duyệt cho phép giải thích hồ sơ cũ mà không áp quy chế mới ngược thời gian.

### Nhánh ngoại lệ và tiêu chí chấp nhận

- **Hai cán bộ cùng cấp cơ hội thi lại:** với cùng ENR-8101, thành phần cuối kỳ và OPP-8101-CK2, chỉ ATT-5102 có hiệu lực. Yêu cầu đến sau trả về hồ sơ này và kết quả đã xử lý, không tạo ATT thứ hai.
- **Ca thi còn một chỗ nhưng có hai yêu cầu:** chỉ một phân công được xác nhận sau kiểm tra quyền và trùng lịch trên sinh viên. Lần thi còn lại giữ nguyên ATT và quyền, ở trạng thái cần xếp ca khác; không nhân bản lần thi để giữ chỗ.
- **Phúc khảo ATT-5102 sau bước 6:** nếu quyết định điều chỉnh được duyệt, tạo RES-5102 phiên bản 2 và giữ phiên bản 1. Đầu ra xử lý là hồ sơ tác động tham chiếu ENR-8101, ENR-9201, ATT-6201 và các quyết định đã dùng kết quả cũ; việc tiếp tục hay hủy học lại chờ quyết định đúng thẩm quyền, không tự chuyển điểm hoặc xóa hồ sơ.

Nhánh phúc khảo kết thúc bước định danh bằng việc giữ ATT-5102, lưu kết quả mới và chuyển hồ sơ tác động có căn cứ. Kết luận học vụ cuối cùng chỉ cập nhật khi có đủ quy tắc tính lại và quyết định xử lý; “chờ xử lý tác động” phải được nhìn thấy, không báo hoàn tất xét học vụ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng “SV027 + CSDL201 + lần 2” làm khóa | Không xác định phạm vi đếm; trộn thi lại ENR-8101 với lần đầu của ENR-9201 | Sai: tra theo số 2 toàn học phần → Đúng: tra ATT, ENR, thành phần và OPP; số thứ tự chỉ là nhãn trong phạm vi đã định |
| Đổi ca thì xóa ATT cũ và tạo ATT mới | Gộp phân công với danh tính; mất dấu bài làm, lịch cũ hoặc tạo hai quyền cùng cơ hội | Giữ ATT-5101; kết thúc hiệu lực phân công cũ, ghi phân công mới và quyết định đổi lịch |
| Cấp lần thi cho người đang ở danh sách chờ | Coi yêu cầu đăng ký là lần học được chấp nhận; phát sinh quyền thi không có nền tảng | Chỉ cấp sau khi suất lớp được xác nhận và ENR có hiệu lực; yêu cầu thua tranh suất cuối vẫn chờ, không sinh ATT |
| Nhập kết quả thi lại vào lần học lại mới nhất | Tra theo sinh viên và học phần thay vì hồ sơ gốc; làm sai kết quả cả hai kỳ | Bắt buộc đối chiếu ATT-5102 → ENR-8101; sửa sai có nhật ký và kiểm tra các quyết định đã sử dụng điểm |
| Vắng hoặc hủy thi luôn được thêm một cơ hội miễn phí | Đồng nhất sự kiện với kết luận chính sách; có thể vượt quyền thi hoặc tính sai giới hạn | Ghi lý do, trạng thái chờ duyệt và quyết định; chỉ cập nhật cờ tính cơ hội theo ML-HV-2028.1, không mặc định “hủy = cấp mới” |
| Phúc khảo tạo ATT mới rồi chọn điểm cao hơn | Nhầm chấm lại với dự thi mới; tăng số cơ hội và bỏ qua cách tổng hợp học phần | Giữ ATT; tạo phiên bản RES theo kết luận phúc khảo, tính lại kết quả theo đúng chính sách và rà soát tác động |
| Công nhận tín chỉ bằng cách nhập một lần thi nội bộ giả | Muốn dùng chung bảng điểm nhưng che mất nguồn kết quả; không truy được quyết định công nhận | Lưu hồ sơ công nhận, nguồn, phạm vi và ánh xạ CT-CNTT-K27 1.2; dùng làm căn cứ tiên quyết khi hợp lệ, không tạo ATT giả |

## Bài thực hành

Các bài độc lập, không cộng dồn sự kiện thành chuỗi mới. Dùng bối cảnh Học viện Minh Lâm, CT-CNTT-K27 phiên bản 1.2 và hai chính sách giả định ở mục 4. Với mỗi bài, xác định: giữ hay tạo lần học; giữ, tạo hay không tạo lần thi; liên kết và bằng chứng phải lưu; điều gì chưa được tự suy ra về kết quả học phần hoặc quyền thi tiếp.

1. **Đổi lịch trước khi tổ chức, tình huống A.** Đầu vào: ENR-8101 đã xác nhận, ATT-5101 chưa thi; ca dự kiến bị hủy và thay bằng ca khác. Đầu ra: bảng trước/sau gồm mã ENR, ATT, phân công có hiệu lực, cờ sử dụng cơ hội và ba dấu vết điều chỉnh phải lưu.
2. **Cấp thi lại, tình huống B.** Đầu vào: ATT-5101 thuộc ENR-8101 đã chốt kết quả chưa đạt; đơn vị đào tạo đã duyệt sinh viên đủ điều kiện nhận cơ hội thi lại. Cùng yêu cầu cấp quyền bị gửi lại hai lần sau lỗi mạng. Đầu ra: hồ sơ ATT mới với phạm vi thứ tự, quan hệ trước/sau và tiêu chí xác nhận không tạo trùng.
3. **Danh sách chờ và tranh suất cuối, tình huống E.** Đầu vào: một sinh viên khác đang chờ lớp CSDL201; sinh viên này và một người nữa cùng yêu cầu suất cuối. Kết quả xác nhận suất thuộc người kia, còn sinh viên đang xét vẫn chờ. Tác vụ xếp thi chỉ tìm thấy yêu cầu đăng ký của người đang chờ. Đầu ra: quyết định cấp hay không cấp ENR/ATT cho người đang xét, căn cứ kiểm tra và điều kiện phải có trước khi xét lại.
4. **Học lại, tình huống C.** Đầu vào: SV027 đã thi lại ở ATT-5102 nhưng kết luận học phần vẫn chưa đạt; kỳ sau đăng ký học lại đã được xác nhận thành ENR-9201. Chưa có kết luận đủ điều kiện dự thi cho lần học mới. Đầu ra: sơ đồ liên kết ENR/ATT cũ và mới; chỉ ra thứ tự dự kiến của lần thi đầu trong ENR-9201 và ít nhất ba kiểm tra còn thiếu trước khi cấp.
5. **Công nhận tiên quyết, tình huống F.** Đầu vào: SV027 được công nhận LT101 từ cơ sở khác, đúng ánh xạ CT-CNTT-K27 phiên bản 1.2 và quyết định đã có hiệu lực. Sinh viên đề nghị tạo lần thi LT101 nội bộ để màn hình đăng ký CSDL201 nhận kết quả. Đầu ra: bảng “cần lưu / không tạo”, cách dùng bằng chứng này khi xét tiên quyết và những điều chưa thể kết luận về quyền thi CSDL201.
6. **Phúc khảo sau khi mở học lại, tình huống D.** Đầu vào: ENR-9201 đã tạo; phúc khảo ATT-5102 được chấp nhận và có kết quả điều chỉnh. Chưa có quyết định xử lý học lại hoặc kết luận tổng hợp mới. Đầu ra: bản ghi thay đổi kết quả với liên kết giữ nguyên, danh sách tối thiểu các hồ sơ/quyết định phải rà soát tác động, và ranh giới giữa thao tác được ghi nhận ngay với thao tác phải chờ thẩm quyền.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Bài 1, A:** Giữ ENR-8101, ATT-5101 và cơ hội cũ; phân công ca cũ hết hiệu lực, phân công ca mới có hiệu lực sau xác nhận. Vì ca bị hủy trước khi tổ chức và ATT chưa thi, không tính cơ hội là đã sử dụng chỉ vì đã từng có lịch. Lưu lịch cũ/mới, lý do hủy, người và thời điểm phê duyệt; kiểm tra xung đột lịch mới trên SV027. Không tự kết luận đạt học phần hoặc cấp thi lại từ sự kiện đổi ca.
2. **Bài 2, B:** Giữ ENR-8101; tạo ATT-5102 cho cơ hội thi lại, thành phần cuối kỳ, thứ tự 2 trong ENR-8101, liên kết ATT-5101 và quyết định cấp quyền. Hai lần gửi lại cùng yêu cầu phải trả cùng ATT-5102, chỉ một hồ sơ có hiệu lực cho cùng cơ hội. Thi lại là quyền mới đã duyệt nên cần ATT mới, nhưng chưa có kết quả thi lại thì chưa thể kết luận học phần hoặc quyền học tiếp.
3. **Bài 3, E:** Không có ENR được xác nhận và không cấp ATT cho sinh viên vẫn chờ; yêu cầu đăng ký không phải bằng chứng giữ suất. Lưu kết quả tranh suất, trạng thái chờ và dấu vết xác nhận người được nhận; không suy ra một lần học thành công từ việc tác vụ tìm thấy REQ. Chỉ xét lại sau khi sinh viên được nhận suất hợp lệ, đáp ứng chương trình/tiên quyết và có ENR có hiệu lực; sau đó vẫn cần kiểm tra điều kiện dự thi riêng.
4. **Bài 4, C:** Giữ ENR-8101 → ATT-5101, ATT-5102 như lịch sử; ENR-9201 là nhánh mới của SV027. Lần thi đầu dự kiến là ATT-6201, cơ hội 1 trong ENR-9201, nhưng chưa cấp khi thiếu kết luận điều kiện. Kiểm tra phiên bản học phần được phép theo chương trình/chuyển tiếp, hiệu lực ENR-9201 và dữ liệu chuyên cần/đánh giá quá trình cùng chính sách dự thi của lần học mới. Không tự dùng điểm quá trình cũ hoặc gắn ATT-5102 sang ENR-9201.
5. **Bài 5, F:** Lưu quyết định công nhận LT101, kết quả nguồn, cơ sở cấp, phạm vi tín chỉ và ánh xạ chương trình; không tạo ATT LT101 nội bộ. Quyết định hợp lệ này là bằng chứng đáp ứng tiên quyết CSDL201 theo CT-CNTT-K27 1.2, vì vậy màn hình đăng ký phải đọc hồ sơ công nhận thay vì đòi lần thi giả. Nó không chứng minh đã giữ được suất lớp, có ENR CSDL201 có hiệu lực hoặc đã đủ điều kiện dự thi CSDL201.
6. **Bài 6, D:** Giữ ATT-5102 → ENR-8101; ghi kết quả phiên bản mới, quyết định phúc khảo và phiên bản cũ. Rà soát kết quả tổng hợp ENR-8101, quyết định mở ENR-9201, quyền/phân công thi mới nếu đã có, và các quyết định cảnh báo hoặc tốt nghiệp nếu thực sự sử dụng kết quả cũ. Ghi nhận kết luận phúc khảo ngay khi được duyệt; việc tính lại học phần và tiếp tục/hủy học lại phải theo quy định và thẩm quyền. Không chuyển điểm sang ATT-6201, không xóa ENR-9201 tự động, vì điều chỉnh kết quả không đồng nghĩa tự có quyết định xử lý mọi quan hệ phụ thuộc.

Không đáp án nào cho phép tự chọn điểm cao nhất, tự xóa lần học mới hoặc tự cấp thêm quyền thi. Những quyết định đó cần quy tắc áp dụng và đầy đủ dữ liệu liên quan.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao học phần, lớp học phần, kỳ học và lần học không thể dùng thay thế cho nhau khi tra lần thi?
2. Một ca thi chung cho nhiều khóa có khiến các thí sinh dùng chung phiên bản chương trình và chính sách không? Vì sao?
3. Có thể dùng số “lần 1” làm khóa duy nhất nếu đã biết mã sinh viên và học phần không?
4. Một hồ sơ có tên trong ca thi nhưng quyền dự thi đang “chờ xét” có được coi là đủ điều kiện không?
5. Nếu hai ATT của cùng sinh viên thuộc hai ENR khác nhau, vì sao vẫn cần kiểm tra xung đột giữa chúng?
6. Khi ban hành quy chế mới, điều gì bảo đảm báo cáo vẫn giải thích được quyết định trên lần thi cũ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không thể thay thế:** học phần chỉ nội dung học; lớp học phần chỉ đợt mở dạy; kỳ học chỉ bối cảnh tổ chức; lần học chỉ hồ sơ sinh viên đã được nhận. Một sinh viên có thể học lại cùng học phần ở kỳ khác hoặc đổi lớp trong cùng lần học, nên ATT phải trỏ đến ENR xác định.
2. **Không:** ca thi là tài nguyên tổ chức chung, không hợp nhất hồ sơ đào tạo. Mỗi sinh viên vẫn chịu chương trình theo khóa và chính sách có phạm vi/hiệu lực riêng, nếu không sẽ xét sai quyền hoặc cách tính kết quả.
3. **Không:** có thể có nhiều lần học và nhiều thành phần đánh giá cùng mang thứ tự 1. Cần mã ATT ổn định và phạm vi ENR, thành phần, cơ hội; số thứ tự chỉ phục vụ đọc hiểu hoặc báo cáo.
4. **Không:** phân công và quyền dự thi là hai chiều trạng thái riêng. Có lịch chỉ chứng minh việc xếp tổ chức, còn quyền phải có kết luận đủ điều kiện theo căn cứ hợp lệ.
5. **Vì cùng một người không thể thực hiện hai lịch xung đột:** ranh giới ENR bảo vệ kết quả, không loại bỏ xung đột thời gian. Kiểm tra trên sinh viên còn phải xét khoảng chuyển địa điểm nếu chính sách yêu cầu.
6. **Lưu bản chính sách đã áp dụng cùng căn cứ quyết định:** cần cơ sở ban hành, phiên bản, phạm vi, mốc chọn hiệu lực, chương trình theo khóa, minh chứng và ngoại lệ. Không thay liên kết bằng chữ “hiện hành”; chỉ đánh giá lại khi có căn cứ chuyển tiếp hoặc quyết định hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi ATT trỏ đúng một ENR; sinh viên, học phần và phiên bản đánh giá không mâu thuẫn với ENR đó.
- [ ] Yêu cầu bị từ chối hoặc danh sách chờ không được dùng thay cho ENR đã xác nhận khi cấp quyền thi.
- [ ] Mã ATT không chứa phụ thuộc vào phòng/giờ thi; đổi ca giữ được lịch sử phân công và lý do.
- [ ] Cùng ENR, thành phần và cơ hội không có hai ATT có hiệu lực khi gửi lặp hoặc xử lý đồng thời.
- [ ] Tranh suất cuối chỉ xác nhận một suất; phân biệt suất lớp với suất ca thi và không nhân bản ATT của người chưa được xếp ca.
- [ ] Kiểm tra trùng lịch trên sinh viên qua các ENR, gồm thời lượng và khoảng di chuyển nếu được quy định.
- [ ] Hồ sơ chỉ rõ chương trình theo khóa, phiên bản học phần, cơ sở đào tạo và phiên bản chính sách tại từng quyết định.
- [ ] Thi lại giữ ENR nhưng có cơ hội/ATT mới; học lại có ENR riêng và đánh giá điều kiện riêng.
- [ ] Vắng, hủy hoặc hoãn có lý do và quyết định xử lý; cờ tính cơ hội không được suy tự động từ tên trạng thái.
- [ ] Phúc khảo giữ ATT, lưu đủ phiên bản kết quả và danh sách quyết định đã dùng kết quả cần rà soát tác động.
- [ ] Công nhận tín chỉ có nguồn, quyết định và ánh xạ chương trình; không tạo lần thi nội bộ giả.
- [ ] Kết quả tổng hợp học phần và xử lý quan hệ phụ thuộc có căn cứ, người có thẩm quyền, nhật ký trước/sau; không tự lấy điểm cao nhất hoặc xóa học lại.

## 12. Kết luận

Một lần thi được nhận diện đúng khi có thể trả lời đồng thời: **của sinh viên nào, thuộc lần học nào, cho thành phần đánh giá nào, sử dụng cơ hội nào và theo căn cứ nào**.

Giữ mã lần thi ổn định, tách nó khỏi lịch thi và phiên bản kết quả. Dùng lần học làm ranh giới để phân biệt thi lại với học lại. Dùng chương trình theo khóa và chính sách có phiên bản để giải thích các quyết định học vụ, thay vì để những nhãn “lần 1”, “lần 2” gánh toàn bộ ý nghĩa.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học** — Tra các nội dung về đánh giá kết quả học tập, học lại, công nhận kết quả và trách nhiệm cụ thể hóa quy chế của cơ sở đào tạo; kiểm tra bản áp dụng cùng quy định chuyển tiếp khi phân tích một trường thật. Cổng chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
2. **European Commission, ECTS Users’ Guide 2015** — Tra phần công nhận tín chỉ và hồ sơ kết quả học tập để đối chiếu cách giữ bằng chứng nguồn, ánh xạ chương trình và thông tin phục vụ công nhận. Cổng chính thức: [European Education Area](https://education.ec.europa.eu/).
3. **1EdTech Consortium, Edu-API specification** — Tra mô hình trao đổi dữ liệu người học, đăng ký và hoạt động đào tạo để đối chiếu ranh giới sinh viên, lớp mở và lần đăng ký khi thiết kế liên kết đến hồ sơ lần thi. Cổng tiêu chuẩn chính thức: [1EdTech](https://www.1edtech.org/).

Các tài liệu quốc tế dùng để đối chiếu mô hình và trao đổi dữ liệu, không quyết định quyền thi tại một cơ sở Việt Nam. Các mã ML-HV-2028.1, ML-DG-2028.1 và toàn bộ hồ sơ Minh Lâm là giả định của bài, không phải nội dung được trích từ các nguồn trên.

