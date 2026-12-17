# Học phần tiên quyết và mức kết quả phải đạt

> **Trọng tâm bài học:** Xác định sinh viên có đáp ứng từng nhánh tiên quyết bằng kết quả học phần hợp lệ, đúng mức yêu cầu của chương trình áp dụng cho khóa hay không. **Nguyên tắc cốt lõi:** Mọi kết luận phải truy được cơ sở đào tạo, phiên bản chính sách, thời điểm và bằng chứng; đáp ứng tiên quyết không đồng nghĩa được cấp chỗ trong lớp học phần.

## Mục tiêu học tập

Một điều kiện tiên quyết trả lời câu hỏi: **người học đã có kết quả học tập nào, ở mức nào, được cơ sở đào tạo chấp nhận để học học phần tiếp theo?** Điều kiện này thuộc nghiệp vụ học vụ, không chỉ là liên kết giữa hai mã học phần.

Sau bài này, người học có thể:

- Phân biệt “đã học”, “đã dự thi”, “đã tích lũy tín chỉ” và “đạt mức kết quả tiên quyết”.
- Xác định điều kiện theo đúng chương trình áp dụng cho khóa và hồ sơ cá nhân.
- Mô tả điều kiện kết hợp, ngưỡng kết quả, thời điểm kiểm tra và nguồn bằng chứng.
- Xử lý học lại, nhiều lần thi, phúc khảo, công nhận tín chỉ và ngoại lệ mà không làm mất lịch sử.
- Giải thích vì sao một sinh viên đủ điều kiện tiên quyết nhưng vẫn chưa đăng ký được lớp học phần.

Bài tập trung vào phân tích nghiệp vụ giáo dục và đào tạo trong chuỗi xây dựng chương trình, mở lớp, đăng ký học phần, quản lý điểm và xét tiến độ. Không trình bày lại phương pháp BA cơ bản. Mọi ngưỡng điểm và quy tắc quyết định cụ thể dưới đây đều thuộc **cơ sở đào tạo giả định và phiên bản chính sách được nêu**, không phải quy định áp dụng chung cho các trường.

## Phân biệt các đối tượng trước khi viết điều kiện

| Đối tượng | Ý nghĩa trong bài toán tiên quyết | Nhầm lẫn cần tránh |
|---|---|---|
| Học phần | Đơn vị học thuật có mã, tên, số tín chỉ và yêu cầu kiến thức | Có mã trong danh mục không đồng nghĩa đang có lớp mở |
| Phiên bản học phần | Mô tả học thuật có hiệu lực trong một phạm vi xác định | Cùng mã nhưng nội dung, số tín chỉ hoặc chuẩn đầu ra có thể đã thay đổi |
| Chương trình áp dụng | Bộ yêu cầu học tập được gán cho khóa và, nếu có, quyết định chuyển đổi của từng sinh viên | Không lấy chương trình mới nhất để kiểm tra mọi khóa |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, gắn với kỳ học, lịch, giảng viên và sức chứa | Tiên quyết thường tham chiếu học phần, không phải mã lớp đã học |
| Kỳ học | Khoảng tổ chức hoạt động học vụ | “Học kỳ trước” không tự chứng minh sinh viên đã đạt học phần |
| Lần đăng ký | Một lần sinh viên đăng ký học một lớp học phần | Đăng ký học lại tạo một lần đăng ký khác; không sửa đè lần cũ |
| Lần thi | Một lần dự thi hoặc đánh giá thuộc phạm vi tổ chức được quy định | Thi lại có thể vẫn thuộc cùng lần đăng ký; không tự thành lần học mới |
| Kết quả học phần | Kết quả tổng kết có trạng thái, phiên bản và căn cứ tính | Không lấy điểm của một lần thi thay cho kết quả học phần |
| Công nhận tín chỉ | Quyết định chấp nhận kết quả hoặc năng lực từ nguồn khác theo phạm vi được duyệt | Có tín chỉ được công nhận chưa chắc có điểm để so với ngưỡng C |
| Kết luận tiên quyết | Kết quả đánh giá một điều kiện cho một sinh viên tại một thời điểm | Không đồng nhất với trạng thái giữ chỗ hoặc đăng ký thành công |

Một chuỗi dữ liệu có thể là:

```text
Sinh viên
  ├─ Lần đăng ký CS101 số 1
  │    └─ Lần thi 1 → kết quả học phần D đã chính thức
  └─ Lần đăng ký CS101 số 2: học lại
       ├─ Lần thi 1
       └─ Lần thi 2 → kết quả học phần C đã chính thức

Kết luận dùng cho tiên quyết:
chọn kết quả học phần được chính sách cho phép,
không chọn trực tiếp điểm cao nhất trong các lần thi.
```

Sơ đồ chỉ minh họa quan hệ. Việc được thi lại, cách tính điểm tổng kết và việc chọn kết quả nào phải do chính sách của cơ sở đào tạo xác định.

## Đặt điều kiện trong đúng bối cảnh học vụ

### Hồ sơ chính sách phải đủ cụ thể

Một yêu cầu như “CS201 yêu cầu CS101 đạt C” còn thiếu ít nhất:

- CS201 thuộc phiên bản chương trình nào, dành cho khóa nào?
- C là điểm chữ theo thang nào? Có được quy đổi từ thang khác không?
- C phải là kết quả tổng kết chính thức hay được chấp nhận tạm thời?
- Nếu học lại, dùng kết quả cao nhất, lần gần nhất hay kết quả đã được cơ sở đào tạo chốt?
- Tín chỉ được công nhận có đáp ứng điều kiện này không?
- Kiểm tra khi nộp đăng ký, khi chuyển khỏi danh sách chờ hay khi chốt danh sách lớp?
- Nếu điểm thay đổi sau phúc khảo, xử lý lần đăng ký kế tiếp ra sao?

Một quy tắc có thể cần phối hợp nhiều căn cứ: chương trình đào tạo, chính sách học vụ, thang điểm, quyết định tương đương học phần và quyết định cá nhân. Không ép tất cả vào một trường văn bản “tiên quyết”.

### Bộ dữ kiện giả định dùng xuyên suốt bài

Các ví dụ dưới đây sử dụng **Cơ sở đào tạo An Minh, mã AM**, với bộ căn cứ sau:

| Căn cứ | Giá trị giả định |
|---|---|
| Chương trình áp dụng | CNTT-K2027-v1, dành cho khóa K2027 |
| Chính sách học vụ | HV-AM-2027.1 |
| Thang điểm | TD-AM-4-v1 |
| Phiên bản điều kiện tiên quyết | TQ-AM-CNTT-2027-v1 |
| Kỳ đăng ký đích | HK1 năm học 2028–2029 |
| Học phần đích | CS201 – Cấu trúc dữ liệu, 3 tín chỉ |
| Điều kiện | CS101 đạt tối thiểu C và ít nhất một trong M101, M102 đạt tối thiểu D |

Thang điểm giả định phục vụ ví dụ:

| Điểm chữ chính thức | Giá trị thứ bậc theo TD-AM-4-v1 | Tích lũy học phần |
|---|---:|---|
| A | 4 | Có |
| B | 3 | Có |
| C | 2 | Có |
| D | 1 | Có |
| F | 0 | Không |

HV-AM-2027.1 quy định trong các ví dụ:

1. Điều kiện tiên quyết sử dụng kết quả tổng kết học phần đã được công bố chính thức.
2. D là mức tích lũy thông thường của các học phần được nêu, nhưng CS101 phải đạt từ C để học CS201.
3. Với nhiều lần đăng ký hợp lệ, sử dụng kết quả tốt nhất trong các kết quả được chính sách cho phép. Trong mỗi lần đăng ký, chỉ dùng phiên bản kết quả đang có hiệu lực, không dùng phiên bản đã bị thay thế.
4. Bản công nhận chỉ ghi “đạt/tích lũy” có thể đáp ứng yêu cầu mức D nếu quyết định cho phép dùng cho tiên quyết, nhưng không tự đáp ứng yêu cầu từ C.
5. Khi nộp đăng ký có thể có kết luận chờ kết quả; trước khi xác nhận đăng ký chính thức phải kiểm tra lại bằng kết quả có hiệu lực tại thời điểm xác nhận.
6. Phúc khảo đang chờ không tự thay đổi kết quả chính thức hiện tại.
7. Thay đổi điểm sau khi đăng ký chính thức phải tạo hồ sơ rà soát ảnh hưởng; không tự xóa sinh viên khỏi lớp.

Các quy tắc này là **giả định học tập**. Nếu phân tích cho cơ sở đào tạo thực tế, phải thay bằng văn bản đã được đơn vị có thẩm quyền xác nhận, gồm phạm vi áp dụng và quy định chuyển tiếp.

### Chọn chương trình cho đúng người học

Trước khi đánh giá CS201, cần xác định sinh viên thực sự đang chịu chương trình nào:

```text
Cơ sở đào tạo + ngành/chương trình + khóa
  → chương trình được gán cho sinh viên
  → quyết định chuyển chương trình hoặc chuyển tiếp, nếu có
  → phiên bản điều kiện áp dụng cho học phần đích
```

Ví dụ, cùng học CS201 trong một lớp, sinh viên K2027 và sinh viên K2026 học lại có thể chịu điều kiện khác nhau. Mã lớp học phần chung không làm mất sự khác biệt đó.

Sinh viên chuyển ngành cũng không tự động áp dụng toàn bộ quy tắc của khóa đang học chung. Cần đọc kết quả gán chương trình, các học phần được chuyển đổi và phần yêu cầu còn thiếu theo quyết định cá nhân. Không suy chương trình chỉ từ năm nhập học hoặc kỳ hiện tại.

## Phân biệt loại quan hệ học vụ

| Quan hệ | Câu hỏi cần trả lời | Ví dụ giả định |
|---|---|---|
| Tiên quyết theo kết quả | Phải đạt kết quả nào trước khi được xác nhận học phần đích? | CS101 đạt từ C trước CS201 |
| Học trước | Chính sách yêu cầu đã học đến giai đoạn nào, có cần đạt không? | Đã hoàn thành việc học M101, nhưng văn bản cần nói rõ xử lý điểm F |
| Song hành | Hai học phần được hoặc phải học đồng thời trong điều kiện nào? | Học lý thuyết cùng thực hành trong một kỳ |
| Điều kiện tích lũy | Đã tích lũy đủ số tín chỉ thuộc phạm vi nào? | Đủ tín chỉ khối cơ sở trước thực tập |
| Điều kiện đối tượng | Người học có thuộc nhóm được phép đăng ký không? | Chỉ dành cho chương trình chất lượng cao |
| Miễn điều kiện cá nhân | Có quyết định cho phép không phải đáp ứng một điều kiện cụ thể không? | Quyết định ngoại lệ cho một sinh viên, một kỳ |

Không dùng nhãn “học trước” như một cách viết tắt của “đạt tiên quyết”. Hai đơn vị có thể dùng thuật ngữ này khác nhau; phân tích phải làm rõ sự kiện và mức kết quả mà đơn vị đó yêu cầu.

Điều kiện tích lũy cũng khác điều kiện tiên quyết theo từng học phần. Sinh viên đủ 60 tín chỉ vẫn có thể thiếu CS101 ở mức C. Ngược lại, đạt CS101 không chứng minh đã đủ tổng số tín chỉ để thực tập.

## Mô tả điều kiện có thể kiểm chứng

### Cấu trúc một điều kiện nguyên tử

Một điều kiện nguyên tử cần xác định:

| Thành phần | Ví dụ cho CS101 |
|---|---|
| Học phần hoặc nhóm học phần được chấp nhận | CS101 theo chương trình CNTT-K2027-v1 |
| Tiêu chí | Kết quả tổng kết đạt tối thiểu C |
| Thang so sánh | TD-AM-4-v1 |
| Nguồn bằng chứng | Kết quả học phần chính thức, hoặc quyết định công nhận có nội dung phù hợp |
| Cách chọn kết quả | Kết quả tốt nhất hợp lệ theo HV-AM-2027.1 |
| Thời điểm | Có hiệu lực tại thời điểm kiểm tra chính thức |
| Phạm vi | Cơ sở AM, chương trình và đối tượng đã xác định |
| Ngoại lệ | Chỉ chấp nhận quyết định còn hiệu lực, đúng học phần đích và đúng người |

Điều kiện được hiển thị ngắn cho sinh viên, nhưng khi giải thích kết quả phải truy được đầy đủ các thành phần trên.

### Kết hợp AND, OR và số lượng tối thiểu

Điều kiện CS201 trong ví dụ:

```text
CS101 đạt từ C
AND
(
  M101 đạt từ D
  OR
  M102 đạt từ D
)
```

Có thể diễn đạt bằng tiếng Việt: “Đạt CS101 từ C trở lên; đồng thời đạt ít nhất một trong hai học phần M101 hoặc M102 từ D trở lên.”

Đặt dấu ngoặc rõ ràng. Hai cách sau cho kết quả khác nhau:

```text
A AND (B OR C)
(A AND B) OR C
```

Trong cách thứ hai, chỉ cần C cũng có thể đủ, dù chưa có A. Đây là lỗi nghiệp vụ nghiêm trọng nếu A là nền tảng bắt buộc.

Với điều kiện “đạt ít nhất hai học phần trong nhóm” hoặc “tích lũy ít nhất sáu tín chỉ trong nhóm”, phải bổ sung:

- Đếm theo học phần riêng biệt hay theo kết quả riêng biệt?
- Một học phần học lại hai lần có được tính hai lần không?
- Hai mã tương đương có cùng đại diện cho một yêu cầu không?
- Tín chỉ tính theo chương trình đang áp dụng hay số tín chỉ trên kết quả gốc?
- Kết quả được công nhận có thuộc nhóm được phép không?

Không cộng tín chỉ hoặc đếm học phần hai lần chỉ vì có nhiều lần đăng ký, nhiều lần thi hoặc nhiều mã trong một nhóm tương đương. Quy tắc quy đổi và cách chống tính trùng phải được cơ sở đào tạo xác định.

### Tách mức “đạt” và mức kết quả cao hơn

Trong HV-AM-2027.1:

- CS101 đạt D: được tích lũy CS101.
- CS101 đạt D: chưa đủ điều kiện tiên quyết của CS201.
- CS101 đạt C, B hoặc A: đáp ứng điều kiện mức kết quả của nhánh CS101.
- Đã đăng ký CS101 nhưng chưa có kết quả chính thức: chưa đủ bằng chứng để xác nhận nhánh CS101.

Một màn hình chỉ ghi “CS101: đã hoàn thành” sẽ không đủ để quyết định nếu “hoàn thành” gộp cả đã học, đã thi và đã đạt.

Không so sánh điểm chữ theo thứ tự ký tự. Không dùng một bảng chuyển đổi ngầm cho mọi thang điểm. Nếu tiếp nhận điểm từ cơ sở khác, phải có căn cứ công nhận hoặc quy đổi hợp lệ; điểm 7 ở nguồn ngoài không tự thành C tại AM.

### Điều kiện khác điểm tổng kết không được nhập nhằng

Nếu một học phần yêu cầu đồng thời:

```text
Kết quả tổng kết đạt từ C
AND
Điểm thành phần thực hành đạt ngưỡng riêng
```

thì đây là hai tiêu chí, với nguồn dữ liệu và trạng thái công bố tương ứng. Không coi “tổng kết C” là bằng chứng thực hành đã đạt nếu chính sách không bảo đảm điều đó.

Tương tự, ngưỡng chuyên cần, thời hạn chứng chỉ hoặc thời gian tối đa từ lúc học chỉ được đưa vào điều kiện khi có căn cứ áp dụng cụ thể. Không tự bổ sung các rào cản này vì thấy “hợp lý về học thuật”.

## Chọn đúng kết quả làm bằng chứng

### Điểm thi không phải kết quả học phần

Một lần đăng ký có thể có điểm quá trình, điểm thực hành, nhiều lần thi và kết quả phúc khảo. Nghiệp vụ tính điểm tạo ra **kết quả tổng kết của lần đăng ký** theo quy tắc riêng.

Nghiệp vụ tiên quyết nên sử dụng kết quả đã được chốt đúng thẩm quyền, thay vì tự tính lại từ điểm thành phần. Nếu không:

- Có thể dùng nhầm một lần thi không được phép thay thế.
- Có thể bỏ qua điều kiện bắt buộc của thành phần thực hành.
- Có thể dùng điểm đang nhập, chưa được công bố.
- Có thể áp dụng sai cách làm tròn hoặc sai thang điểm.

Nếu ngưỡng được diễn đạt bằng điểm số, hồ sơ chính sách phải xác định so sánh trước hay sau làm tròn và độ chính xác sử dụng. Bài này không đưa ra quy tắc làm tròn chung.

### Hai tầng lựa chọn khi học lại

Với quy tắc giả định “kết quả tốt nhất hợp lệ”, phải thực hiện theo thứ tự:

1. Trong mỗi lần đăng ký, xác định phiên bản kết quả tổng kết chính thức đang có hiệu lực.
2. Loại các kết quả không được chính sách cho phép dùng, chẳng hạn đã bị thu hồi.
3. So sánh các kết quả còn lại theo cùng thang điểm hoặc căn cứ quy đổi đã duyệt.
4. Chọn kết quả được chính sách chỉ định; ghi nhận lần đăng ký và phiên bản kết quả làm bằng chứng.

Không chọn điểm cao nhất từ mọi dòng lịch sử. Một điểm B cũ đã bị sửa thành D sau phúc khảo hoặc rà soát không còn là một kết quả B hợp lệ để đem so với lần học lại.

Ví dụ của Khánh tại AM:

| Lần đăng ký | Dữ kiện thi | Kết quả tổng kết chính thức có hiệu lực |
|---|---|---|
| REG-CS101-01 | Có một lần thi | D |
| REG-CS101-02 | Có hai lần thi được phép | C |

Theo HV-AM-2027.1, nhánh CS101 của Khánh đạt mức C. Hai lần thi trong REG-CS101-02 không tạo ra hai lần đăng ký và không được cộng thành hai lượt tích lũy CS101. Kết quả C trong bảng đã được cung cấp như một dữ kiện chính thức, không suy ra bằng cách lấy điểm cao nhất của hai lần thi.

Nếu một cơ sở dùng “lần gần nhất hợp lệ” thay cho “kết quả tốt nhất”, kết luận có thể khác. Phân tích cần làm rõ quy tắc trước khi xây bộ kiểm thử.

### Trạng thái kết quả cần đủ nghĩa

| Tình trạng bằng chứng | Cách xem xét |
|---|---|
| Kết quả chính thức, đang có hiệu lực | Có thể dùng nếu đúng phạm vi chính sách |
| Điểm tạm tính hoặc chờ duyệt | Không coi là kết quả chính thức |
| Chưa hoàn tất đánh giá | Cần kết luận chờ dữ liệu nếu chưa xác định được mức đạt |
| Phiên bản đã bị thay thế | Chỉ dùng để giải thích lịch sử, không dùng như điểm hiện hành |
| Kết quả đã thu hồi | Không dùng làm bằng chứng hợp lệ hiện tại |
| Khiếu nại hoặc phúc khảo đang xử lý | Giữ nguyên kết quả chính thức hiện có theo HV-AM-2027.1 |
| Dữ liệu chuyển đổi không đủ thông tin | Cần xác minh; không mặc định đạt hay không đạt học lực |

“Mất dữ liệu” khác “đã có kết quả F”. Một hệ thống có thể đều chưa cho đăng ký trong hai trường hợp, nhưng lý do và cách giải quyết phải khác.

### Công nhận tín chỉ và tương đương học phần

Một quyết định công nhận cần chỉ rõ:

- Người học và kết quả nguồn.
- Học phần hoặc nhóm yêu cầu được đáp ứng trong chương trình đích.
- Số tín chỉ được công nhận và cách tính vào chương trình.
- Có được dùng để đáp ứng tiên quyết hay chỉ ghi nhận tích lũy.
- Có mức kết quả được công nhận tương đương hay chỉ ghi đạt.
- Ngày hiệu lực, thẩm quyền và tình trạng còn hiệu lực.

Ví dụ, Vy được công nhận 3 tín chỉ cho CS101 với kết luận “đạt, được dùng cho tiên quyết ở mức tích lũy”, không có mức tương đương C. Theo HV-AM-2027.1, Vy chưa đáp ứng ngưỡng C của CS201. Không gán C, không lấy điểm trung bình chung để bù.

Nếu một quyết định khác xác nhận rõ mức năng lực tương đương C cho CS101 và cho phép dùng với CS201, bằng chứng đó có thể đáp ứng điều kiện trong phạm vi được duyệt.

Cũng cần phân biệt:

- **Tương đương học phần**: quy tắc được duyệt về khả năng thay thế giữa các học phần trong một phạm vi.
- **Công nhận cá nhân**: quyết định áp dụng cho hồ sơ một người học.
- **Miễn tiên quyết**: cho phép bỏ qua điều kiện nhất định, không tự tạo kết quả CS101 hoặc tín chỉ CS101.

Không suy tương đương chỉ vì tên gần giống hoặc cùng số tín chỉ. Quy tắc thay thế một chiều không tự trở thành quan hệ hai chiều hoặc quan hệ bắc cầu.

## Kết luận tiên quyết phải có trạng thái và lý do

### Ba kết luận nghiệp vụ cơ bản

Trong ví dụ này, mỗi điều kiện có thể có:

| Kết luận | Nghĩa | Ví dụ |
|---|---|---|
| Đáp ứng | Có đủ bằng chứng hợp lệ chứng minh điều kiện đúng | CS101 có C chính thức |
| Không đáp ứng | Đã xác định điều kiện không đạt theo căn cứ hiện hành | CS101 chỉ có D; không có bằng chứng thay thế được chấp nhận |
| Chưa thể kết luận | Dữ liệu hoặc xác minh còn thiếu, chưa chứng minh đúng hoặc sai | Kết quả tổng kết chưa được công bố |

Ở thời điểm bắt buộc xác nhận chính thức, cả “không đáp ứng” và “chưa thể kết luận” đều chưa cho phép xác nhận đăng ký theo HV-AM-2027.1. Tuy nhiên, không được gộp hai nhãn thành một thông báo “trượt tiên quyết”.

Nếu bản công nhận đã xác định chỉ có mức đạt, còn điều kiện yêu cầu C, đây là không đáp ứng theo chính sách ví dụ. Nếu nội dung quyết định đang thiếu trang hoặc chưa xác định được phạm vi, đây là chưa thể kết luận, cần xác minh hồ sơ.

### Kết hợp trạng thái theo biểu thức

Với AND:

- Có một nhánh không đáp ứng thì toàn bộ điều kiện không đáp ứng.
- Tất cả nhánh đáp ứng thì toàn bộ đáp ứng.
- Các trường hợp còn lại chưa thể kết luận.

Với OR:

- Có một nhánh đáp ứng thì nhóm OR đáp ứng.
- Tất cả nhánh không đáp ứng thì nhóm OR không đáp ứng.
- Các trường hợp còn lại chưa thể kết luận.

Ví dụ:

```text
CS101 = Đáp ứng
M101  = Chưa thể kết luận
M102  = Đáp ứng

CS101 AND (M101 OR M102) = Đáp ứng
```

Không cần chặn sinh viên chỉ vì M101 đang thiếu điểm khi M102 đã đủ để đáp ứng nhánh lựa chọn. Tuy nhiên, vẫn lưu nhận định từng nhánh để giải thích kết quả.

### Lưu căn cứ kết luận

Một bản đánh giá nên truy được:

```text
Sinh viên: SV-K2027-015
Học phần đích: CS201
Chương trình áp dụng: CNTT-K2027-v1
Bộ điều kiện: TQ-AM-CNTT-2027-v1
Chính sách học vụ: HV-AM-2027.1
Thang điểm: TD-AM-4-v1
Mốc đánh giá: lúc xác nhận đăng ký

Nhánh 1:
  CS101 tối thiểu C
  bằng chứng: kết quả C của REG-CS101-02, phiên bản đang hiệu lực
  kết luận: đáp ứng

Nhánh 2:
  M101 tối thiểu D OR M102 tối thiểu D
  bằng chứng: M101 đạt D chính thức
  kết luận: đáp ứng

Kết luận tiên quyết: đáp ứng
```

Không ghi duy nhất một cờ đúng/sai rồi bỏ thông tin nguồn. Khi có phúc khảo, sinh viên cần biết điều kiện nào thay đổi và vì sao kết luận trước khác kết luận hiện tại.

## Đánh giá ở thời điểm nào trong quy trình đăng ký?

### Các mốc có ý nghĩa khác nhau

| Mốc | Mục đích |
|---|---|
| Tra cứu danh mục, lập kế hoạch học | Giúp sinh viên biết yêu cầu; kết luận chỉ mang tính dự kiến |
| Gửi yêu cầu đăng ký | Kiểm tra sớm và chỉ rõ điều kiện còn thiếu |
| Xếp danh sách chờ | Ghi trạng thái theo chính sách; chưa tạo quyền học chính thức |
| Được gọi từ danh sách chờ | Kiểm tra lại vì kết quả hoặc hồ sơ có thể đã thay đổi |
| Xác nhận đăng ký chính thức | Kiểm tra theo dữ liệu và chính sách áp dụng tại mốc có hiệu lực |
| Điểm hoặc quyết định công nhận thay đổi sau đó | Rà soát ảnh hưởng theo quy trình học vụ |

AM cho phép lưu yêu cầu “chờ kết quả” trước khi xác nhận chính thức. Điều đó không có nghĩa mọi cơ sở đều phải cho phép đăng ký có điều kiện hoặc cho tham gia danh sách chờ khi chưa đủ tiên quyết.

Phải quy định cả thời hạn bổ sung kết quả và điều xảy ra khi hết hạn. Không để một yêu cầu chờ tồn tại vô thời hạn hoặc tự chuyển thành đăng ký chính thức vì đã qua ngày khai giảng.

### Tiên quyết không quyết định toàn bộ quyền đăng ký

Sinh viên đáp ứng tiên quyết vẫn có thể:

- Chọn lớp đã hết chỗ.
- Trùng lịch với lớp khác.
- Vượt tải học tập được phép.
- Không thuộc đối tượng hoặc đợt đăng ký.
- Đang chịu một hạn chế học vụ hoặc tài chính có căn cứ áp dụng.

Các kiểm tra này cần lý do riêng. Không thông báo “thiếu tiên quyết” cho một trường hợp thực tế bị chặn do hết chỗ hoặc trùng lịch.

Điều kiện tiên quyết thuộc học phần và chương trình. Kiểm tra lịch và sức chứa thuộc lớp học phần được chọn trong kỳ học cụ thể. Đây là lý do phải giữ riêng các khái niệm ngay từ đầu.

### Tranh suất cuối và danh sách chờ

Giả sử Nam và Lan đều đáp ứng tiên quyết CS201; lớp CS201-01 chỉ còn một suất.

- Cả hai có thể cùng nhận kết luận “đáp ứng tiên quyết”.
- Chỉ một yêu cầu được xác nhận nếu chỉ còn một suất thực tế.
- Yêu cầu còn lại được xử lý theo quy tắc hết chỗ hoặc danh sách chờ của AM.
- Kết luận tiên quyết không tự dành chỗ và không cho phép vượt sĩ số.

Khi chuyển Nam từ danh sách chờ sang đăng ký, cần đánh giá lại tiên quyết và các hạn chế khác. Trong thời gian chờ, điểm có thể bị sửa hoặc Nam có thể đã xác nhận một lớp khác trùng lịch.

Bằng chứng đánh giá tiên quyết và quyết định cấp suất phải liên kết được với cùng lần xử lý đăng ký. Nếu dữ liệu tiên quyết thay đổi giữa lúc kiểm tra và lúc xác nhận, cần kiểm tra lại hoặc đưa yêu cầu vào trạng thái chờ xử lý theo chính sách; không tái sử dụng vô điều kiện một kết quả cũ.

### Sơ đồ đánh giá trước xác nhận

```mermaid
flowchart TD
    A["Nhận yêu cầu đăng ký CS201-01"] --> B["Xác định chương trình của sinh viên và phiên bản chính sách"]
    B --> C["Chọn kết quả chính thức đang hiệu lực hoặc quyết định công nhận hợp lệ"]
    C --> D["Đánh giá CS101 từ C và nhóm M101 hoặc M102 từ D"]
    D --> E{"Kết luận tiên quyết?"}
    E -->|Không đáp ứng| F["Ghi nhánh thiếu và căn cứ; chưa xác nhận"]
    E -->|Chưa thể kết luận| G["Chờ công bố hoặc xác minh; theo dõi hạn xử lý"]
    E -->|Đáp ứng| H["Kiểm tra trùng lịch và các hạn chế đăng ký khác"]
    H --> I{"Các điều kiện khác hợp lệ?"}
    I -->|Không| J["Ghi lý do riêng; không đổi kết luận tiên quyết"]
    I -->|Có| K{"Còn suất tại lúc cấp chỗ?"}
    K -->|Có| L["Xác nhận một lần đăng ký; lưu bằng chứng cùng quyết định cấp suất"]
    K -->|Không| M["Xử lý hết chỗ hoặc danh sách chờ theo chính sách"]
    M -->|Được gọi lại| B
    G -->|Có dữ liệu mới trong hạn| B
```

Sơ đồ mô tả trình tự nghiệp vụ, không quy định mọi cơ sở phải dùng danh sách chờ. Khi dữ liệu điểm hoặc chính sách thay đổi trước khi cấp chỗ, quay lại đánh giá bằng căn cứ có hiệu lực; hết hạn chờ phải xử lý theo quy định của AM đã được xác định cho đợt đăng ký.

## Những tình huống làm thay đổi kết luận

### Phúc khảo

Hai trường hợp khác nhau:

**Đang phúc khảo:** Thảo có F chính thức ở CS101 và đã nộp đơn phúc khảo. Theo HV-AM-2027.1, F vẫn là căn cứ hiện tại, nên nhánh CS101 không đáp ứng. Hồ sơ có cờ đang phúc khảo để theo dõi, không tự nâng thành C dự kiến.

**Đã có kết quả phúc khảo chính thức:** Khi quyết định mới thay thế F bằng C có hiệu lực, đánh giá lại các yêu cầu đăng ký đang chờ. Lưu liên kết giữa kết quả cũ, kết quả mới và các quyết định liên quan.

Nếu kết quả thay đổi theo hướng giảm, không giữ lại điểm cũ như một lựa chọn “tốt nhất” trong cùng lần đăng ký. Quy tắc tốt nhất giữa các lần đăng ký không làm phiên bản điểm đã bị thay thế sống lại.

### Điểm bị sửa sau khi đã vào lớp kế tiếp

Tùng từng được xác nhận CS201 dựa trên CS101 đạt C. Sau đó, kết quả CS101 được điều chỉnh chính thức thành F.

Theo chính sách ví dụ:

1. Đánh dấu những lần đăng ký phụ thuộc cần rà soát.
2. Ghi nhận lý do và bằng chứng thay đổi.
3. Chuyển đến đơn vị có thẩm quyền quyết định cách xử lý.
4. Thông báo cho sinh viên theo quyết định được duyệt.
5. Giữ nguyên lịch sử đánh giá tại thời điểm đăng ký.

Không tự xóa đăng ký CS201, xóa điểm của học phần kế tiếp hoặc tự hoàn học phí. Những hành động đó liên quan tổ chức giảng dạy, quyền lợi người học và nghĩa vụ tài chính; cần căn cứ riêng.

### Thay đổi chương trình hoặc quy tắc tiên quyết

Nếu CS201 trong phiên bản chương trình mới yêu cầu CS101 từ B, không tự áp ngưỡng B cho K2027 đang theo CNTT-K2027-v1.

Cần xác định:

- Khóa và đối tượng nào bắt đầu dùng ngưỡng mới?
- Những yêu cầu đã xác nhận có được giữ nguyên không?
- Sinh viên bảo lưu, học lại hoặc chuyển ngành áp dụng quy tắc nào?
- Có quyết định chuyển tiếp theo từng nhóm hay từng sinh viên không?
- Kết luận cũ được tái đánh giá theo sự kiện nào?

Mỗi lần đánh giá phải lưu phiên bản áp dụng, thay vì chỉ tham chiếu đến một quy tắc “hiện hành” luôn bị ghi đè.

### Miễn điều kiện có giới hạn

Quyết định cho một sinh viên học CS201 ở HK1 năm học 2028–2029 khi chưa đạt CS101 từ C không có nghĩa:

- Sinh viên đã tích lũy CS101.
- Sinh viên được miễn CS101 khi xét tốt nghiệp.
- Sinh viên được miễn điều kiện của mọi học phần tiếp theo.
- Quyết định tiếp tục có hiệu lực ở mọi kỳ học sau.

Hồ sơ miễn cần phạm vi, người phê duyệt, lý do, thời hạn và nghĩa vụ kèm theo nếu có. Khi giải thích đăng ký, nên thể hiện “được phép theo quyết định ngoại lệ” thay vì làm giả kết luận “đã đạt CS101”.

## Kiểm soát chất lượng danh mục tiên quyết

### Tránh vòng phụ thuộc không thể hoàn thành

Nếu cùng một chương trình quy định:

```text
A phải đạt trước B
B phải đạt trước A
```

thì người học mới không có đường hoàn thành thông thường, trừ khi có lộ trình thay thế được xác định rõ. Cần phát hiện khi ban hành danh mục, không đợi sinh viên đăng ký mới thấy bế tắc.

Không tự bỏ một cạnh của quan hệ hoặc chuyển thành song hành để giải quyết. Đơn vị học thuật cần xác nhận quy tắc đúng, lộ trình chuyển đổi hoặc phạm vi ngoại lệ.

Vòng lặp trong biểu thức có nhánh OR cần phân tích kỹ hơn: một đường thay thế hợp lệ có thể làm chương trình vẫn có lộ trình hoàn thành. Không kết luận mọi vòng tham chiếu đều gây bế tắc mà bỏ qua ý nghĩa điều kiện.

### Kiểm tra tham chiếu và phiên bản

Danh mục cần phát hiện:

- Học phần tiên quyết không tồn tại trong phạm vi được tham chiếu.
- Học phần ngừng đào tạo nhưng không có phương án cho các khóa còn học.
- Ngưỡng điểm không tồn tại trong thang áp dụng.
- Quy tắc tương đương hết hiệu lực hoặc không bao phủ khóa đang xét.
- Điều kiện ghi ở mô tả khác với điều kiện dùng để quyết định đăng ký.
- Quyết định cá nhân đang bị áp như quy tắc chung.

Một học phần đã ngừng mở vẫn có thể xuất hiện trong kết quả lịch sử hợp lệ. Không xóa nó khỏi khả năng đối chiếu chỉ vì không còn trong danh mục mở lớp hiện tại.

### Giữ hai mốc thời gian để giải thích lịch sử

Cần phân biệt:

- **Thời điểm hiệu lực học vụ:** kết quả hoặc quyết định áp dụng từ khi nào.
- **Thời điểm hệ thống biết và ghi nhận:** thông tin được tiếp nhận lúc nào.

Ví dụ, quyết định sửa điểm có thể có hiệu lực từ một mốc trước ngày được nhập vào hệ thống. Khi giải thích vì sao đã cho đăng ký tại thời điểm cũ, cần biết thông tin nào đã sẵn có lúc đó. Khi đánh giá hiện tại, cần dùng kết quả có hiệu lực theo quy định và xử lý ảnh hưởng hồi tố nếu có.

Giữ lịch sử không có nghĩa tiếp tục sử dụng một điểm đã bị thay thế. Mục đích là tái hiện căn cứ của từng quyết định và hỗ trợ xử lý học vụ đúng thẩm quyền.

## Sản phẩm mẫu: hồ sơ xác nhận và rà soát một lần đăng ký

### Bối cảnh và đầu vào

Khánh thuộc K2027, đang áp dụng CNTT-K2027-v1 và toàn bộ căn cứ ở phần “Đặt điều kiện trong đúng bối cảnh học vụ”. Trong HK1 năm học 2028–2029, Khánh gửi yêu cầu REQ-KHANH-CS201-01 vào lớp CS201-01. Lớp có sức chứa 30, đã xác nhận 29 sinh viên; Khánh không trùng lịch, thuộc đợt đăng ký, không có hạn chế khác. Tại mốc T1 trước xác nhận, dữ liệu chính thức đang hiệu lực là:

| Bằng chứng | Lần đăng ký / phiên bản | Kết quả và phạm vi |
|---|---|---|
| KQ-KHANH-101-01-v1 | REG-CS101-01 | CS101: D, hợp lệ nhưng thấp hơn C |
| KQ-KHANH-101-02-v1 | REG-CS101-02 | CS101: C; hai lần thi thuộc cùng lần đăng ký đã được tổng kết chính thức |
| KQ-KHANH-102-01-v1 | REG-M102-01 | M102: D, hợp lệ với CNTT-K2027-v1 |

Không có kết quả M101, công nhận thay thế hay miễn cá nhân. Các mã bằng chứng là dữ liệu giả định riêng của hồ sơ mẫu này. Sau xác nhận, ở mốc T2, một quyết định sửa điểm hợp lệ thay C của REG-CS101-02 bằng D; mọi dữ kiện khác không đổi.

### Bộ quyết định và sản phẩm đầu ra

| Mốc / điều kiện | Tiên quyết | Quyết định và sản phẩm phải lưu |
|---|---|---|
| T1: CS101 dùng C; M102 dùng D | Đáp ứng tại đúng hai ngưỡng dưới | Lưu đánh giá DG-KHANH-01 cùng các mã bằng chứng được chọn |
| T1: các hạn chế khác đều qua, còn một suất | Giữ nguyên đáp ứng | Cấp suất và xác nhận REG-KHANH-CS201-01; sĩ số thành 30, không tạo bản đăng ký thứ hai khi nhận lại cùng yêu cầu |
| T1: nếu một yêu cầu khác đã chiếm suất trước khi cấp chỗ | Vẫn đáp ứng nếu căn cứ không đổi | Không xác nhận vượt 30; ghi hết chỗ hoặc chờ theo chính sách đã công bố, không ghi thiếu tiên quyết |
| T2: CS101 lần 2 được thay chính thức bằng D, lần 1 cũng D | Không đáp ứng ở đánh giá mới | Lưu DG-KHANH-02 và hồ sơ rà soát RS-KHANH-01; giữ lịch sử DG-KHANH-01, không tự hủy REG-KHANH-CS201-01 |

Hồ sơ tại T1 hoàn chỉnh ở mức yêu cầu nghiệp vụ:

```text
Đánh giá: DG-KHANH-01; yêu cầu: REQ-KHANH-CS201-01
Cơ sở / người học: AM / Khánh, K2027
Chương trình: CNTT-K2027-v1
Chính sách / thang điểm: HV-AM-2027.1 / TD-AM-4-v1
Bộ điều kiện: TQ-AM-CNTT-2027-v1
Đích: CS201; lớp CS201-01; HK1 năm học 2028–2029
Mốc: T1, ngay trước cấp suất
CS101 từ C: đáp ứng; dùng KQ-KHANH-101-02-v1 = C
CS101 lần 1: KQ-KHANH-101-01-v1 = D, không được chọn
M101 từ D: chưa có bằng chứng
M102 từ D: đáp ứng; dùng KQ-KHANH-102-01-v1 = D
Nhóm M101 OR M102: đáp ứng
Kết luận tiên quyết: đáp ứng
Lịch / đối tượng / hạn chế khác: hợp lệ theo dữ kiện đầu vào
Cấp suất: còn một suất tại lúc cấp, sĩ số sau xác nhận = 30/30
Quyết định đăng ký: xác nhận REG-KHANH-CS201-01
Liên kết lưu: yêu cầu, đánh giá, bằng chứng, quyết định cấp suất, lần đăng ký
```

Ở T2, bổ sung KQ-KHANH-101-02-v2 = D thay v1, DG-KHANH-02 = không đáp ứng và RS-KHANH-01 = chờ đơn vị có thẩm quyền xử lý. Hồ sơ rà soát ghi quyết định sửa điểm, hiệu lực, thời điểm ghi nhận, đăng ký bị ảnh hưởng và đơn vị xử lý. Chưa có quyết định xử lý học vụ thì chưa suy ra hủy lớp, hủy điểm CS201 hay hoàn học phí.

Các tiêu chí nghiệm thu đi kèm:

1. **Given** bộ căn cứ T1 và dữ kiện trong bảng, **When** đánh giá tiên quyết, **Then** chọn C ở lần học lại và D của M102, không yêu cầu M101 cũng phải đạt.
2. **Given** kết luận đáp ứng và một suất thực tế, **When** xác nhận, **Then** có đúng một REG-KHANH-CS201-01 gắn với DG-KHANH-01 và sĩ số không vượt 30.
3. **Given** suất vừa được người khác nhận, **When** xử lý yêu cầu của Khánh, **Then** chưa xác nhận và nêu lý do hết chỗ riêng, không đổi điểm hoặc ngưỡng tiên quyết để giải thích.
4. **Given** v2 đã thay v1 ở T2, **When** đánh giá lại, **Then** không dùng C cũ; tạo hồ sơ rà soát có liên kết đến quyết định ban đầu thay vì xóa lịch sử.

### Vì sao chọn thiết kế này?

- **Hai tầng chọn bằng chứng:** chốt phiên bản hiện hành trong mỗi lần đăng ký rồi mới so sánh giữa các lần học; vì vậy điểm C bị thay ở T2 không thể sống lại dưới nhãn “kết quả tốt nhất”.
- **Hai kết luận tách biệt:** điều kiện học thuật dùng học phần và chương trình, còn cấp chỗ dùng lớp và kỳ; cách tách này giải thích đúng tranh suất cuối và trùng lịch.
- **Lịch sử quyết định có căn cứ:** DG-KHANH-01 tái hiện điều đã biết tại T1, DG-KHANH-02 phản ánh căn cứ mới tại T2; hồ sơ rà soát là đầu ra xử lý quyền lợi, không phải hành động tự động xóa đăng ký.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| CS101 có D nên cho học CS201 vì đã tích lũy | Gộp mức đạt tín chỉ với ngưỡng C của học phần đích | Sai: “đạt là đủ” → Đúng: so kết quả theo TD-AM-4-v1 với ngưỡng riêng; D vẫn không đáp ứng CS201 |
| Dùng điểm một lần thi cao để cho qua | Bỏ qua kết quả tổng kết và trạng thái công bố | Chỉ nhận kết quả tổng kết chính thức có hiệu lực; nếu chưa có, nêu chờ bằng chứng thay vì tự tính lại |
| Chọn B cũ trong cùng lần đăng ký dù đã sửa thành D | Quét mọi dòng lịch sử rồi lấy cao nhất; dùng bằng chứng hết hiệu lực | Chọn phiên bản hiệu lực trước, sau đó mới chọn kết quả giữa các lần đăng ký hợp lệ; lưu mã phiên bản được dùng |
| Viết CS101 AND M101 OR M102 không có nhóm | Có thể diễn giải thành chỉ cần M102, bỏ mất nền tảng CS101 | Chốt CS101 AND (M101 OR M102) và kiểm thử CS101 = D, M102 = A phải không đáp ứng |
| Công nhận tín chỉ CS101 rồi tự gán C | Suy điểm từ tín chỉ làm vượt phạm vi quyết định cá nhân | Đọc quyền dùng cho tiên quyết và mức được công nhận; chỉ ghi đạt thì không đủ C theo HV-AM-2027.1 |
| Dùng ngưỡng của chương trình mới cho toàn bộ lớp CS201-01 | Gộp chương trình sinh viên với lớp học phần chung | Gán đúng chương trình của từng người, kiểm tra quyết định chuyển tiếp, rồi lưu phiên bản quy tắc trên từng đánh giá |
| Báo thiếu tiên quyết khi lớp hết chỗ hoặc lịch bị trùng | Dùng một lý do lỗi chung làm sinh viên học lại không cần thiết | Giữ kết luận tiên quyết riêng; trả lý do sức chứa/lịch và kiểm tra lại khi gọi từ danh sách chờ |

## Bài thực hành

Các bài độc lập, không cộng dồn diễn biến giữa các bài; đều dùng cơ sở AM và bộ căn cứ ở phần “Đặt điều kiện trong đúng bối cảnh học vụ” nếu không nêu bổ sung riêng.

### Bài 1. Phân loại bằng chứng ở tám hồ sơ

Dùng đúng bộ căn cứ của AM ở phần “Đặt điều kiện trong đúng bối cảnh học vụ”. CS201 yêu cầu:

```text
CS101 từ C
AND
(M101 từ D OR M102 từ D)
```

Tại mốc xác nhận đăng ký, có các hồ sơ độc lập sau. Trừ những trạng thái được nêu khác, mọi kết quả đều là tổng kết chính thức đang có hiệu lực, đúng chương trình. Không có miễn điều kiện cá nhân và không có kết quả hợp lệ nào khác ngoài bảng.

| Sinh viên | CS101 | M101/M102 | Thông tin thêm |
|---|---|---|---|
| Lan | C | M101: D | Lớp còn chỗ |
| Minh | D | M101: B | Điểm một lần thi CS101 cao, nhưng tổng kết chính thức vẫn là D |
| Hà | B tạm tính, chưa công bố chính thức | M101: C | Không có kết quả CS101 chính thức trước đó |
| Khánh | Lần đăng ký 1: D; lần đăng ký 2: C | M102: D | Cả hai lần đăng ký hợp lệ |
| Vy | Công nhận CS101 ở mức đạt, được dùng cho tiên quyết mức tích lũy; không có mức tương đương C | M101: C | Quyết định công nhận đã đầy đủ, không chờ xác minh |
| Nam | A | M102: D | Lớp hết chỗ; đang ở danh sách chờ hợp lệ |
| Thảo | F chính thức | M101: B | Đang phúc khảo CS101, chưa có quyết định mới |
| Quân | Trong cùng một lần đăng ký: B cũ đã bị thay thế bằng D chính thức | M102: C | Không có lần đăng ký CS101 khác |

Yêu cầu:

1. Xác định kết luận tiên quyết: đáp ứng, không đáp ứng hay chưa thể kết luận.
2. Chỉ rõ nhánh và bằng chứng quyết định.
3. Phân biệt kết luận tiên quyết với khả năng xác nhận vào lớp.
4. Nêu sự kiện nào có thể làm thay đổi kết luận của Hà, Vy hoặc Thảo.

Hãy tự giải trước khi đọc phần đối chiếu.

### Bài 2. Ngưỡng biên và trạng thái của nhóm OR

Ba hồ sơ độc lập có dữ kiện như sau; điểm chữ đều là kết quả tổng kết chính thức hợp lệ, “chờ” là chưa có kết quả chính thức và không có kết quả khác thay thế:

| Hồ sơ | CS101 | M101 | M102 |
|---|---|---|---|
| X | D | A | D |
| Y | C | F | D |
| Z | C | Chờ công bố | F |

Đầu ra: lập bảng trạng thái CS101, M101, M102, nhóm OR và toàn bộ tiên quyết cho X/Y/Z; giải thích vì sao A ở M101 không bù được CS101 = D. Đề xuất một ca tại đúng ngưỡng đủ và một ca chỉ cách ngưỡng CS101 một bậc để phát hiện cách nhóm sai biểu thức.

### Bài 3. Học lại và phúc khảo theo hai mốc

Huy có REG-HUY-101-01 = D. Ở lần đăng ký học lại REG-HUY-101-02, có hai lần thi; kết quả tổng kết v1 = B đã chính thức. M101 = C chính thức, M102 = F; không có công nhận hay miễn cá nhân. Tại S1 Huy đang xin học CS201. Tại S2, quyết định phúc khảo hợp lệ thay v1 bằng v2 = D; không có kết quả khác. Xét riêng hai nhánh: (a) yêu cầu CS201 vẫn đang chờ; (b) CS201 đã được xác nhận trước S2. Các mốc S1/S2 chỉ thuộc bài này.

Đầu ra: bảng kết luận tại S1/S2 kèm mã lần đăng ký và phiên bản được chọn; cách xử lý hai nhánh yêu cầu CS201 sau S2; nêu dữ liệu phải giữ để giải thích quyết định cũ. Không tự suy điểm tổng kết từ hai lần thi.

### Bài 4. Thiết kế quyết định từ danh sách chờ

Trong HK1 năm học 2028–2029, CS201-01 có sức chứa 30 và đã có 29 đăng ký xác nhận. Hai sinh viên K2027 là Bình và Chi đều có CS101 = C, M102 = D chính thức, không có bằng chứng thay thế. Cả hai thuộc đợt đăng ký và không có hạn chế khác. Quy tắc cấp chỗ bổ sung riêng cho bài này: xét theo thứ tự yêu cầu hợp lệ được tiếp nhận; người hết chỗ được vào danh sách chờ theo thứ tự đó. Bình đến trước Chi; hai yêu cầu được xử lý sát nhau. Sau khi Bình được cấp chỗ, Chi chờ. Trước lúc được gọi lại khi một sinh viên khác hủy đăng ký, Chi xác nhận một lớp có lịch trùng CS201-01; dữ kiện điểm không đổi. Bình gửi lại cùng mã yêu cầu sau khi đã được xác nhận.

Đầu ra: bảng quyết định ở ba thời điểm (cấp suất đầu, nhận lại cùng yêu cầu của Bình, gọi Chi từ danh sách chờ), tách tiên quyết/lịch/sức chứa; viết ba tiêu chí Given–When–Then ngăn vượt sĩ số, tạo trùng lần đăng ký và dùng lại kết luận cũ để bỏ qua trùng lịch. Chỉ đề xuất những trường bằng chứng cần lưu, không cần thiết kế giải pháp kỹ thuật.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1. Đối chiếu tám hồ sơ

| Sinh viên | Kết luận tiên quyết | Căn cứ và hệ quả |
|---|---|---|
| Lan | Đáp ứng | CS101 đạt C và M101 đạt D; còn phải qua các kiểm tra đăng ký khác |
| Minh | Không đáp ứng | CS101 chỉ đạt D; điểm một lần thi không thay thế tổng kết chính thức |
| Hà | Chưa thể kết luận | B tạm tính chưa phải bằng chứng chính thức; chưa được xác nhận theo chính sách ví dụ |
| Khánh | Đáp ứng | Chính sách chọn kết quả tốt nhất hợp lệ: CS101 dùng C ở lần đăng ký 2; M102 đạt D |
| Vy | Không đáp ứng | Công nhận mức đạt không đáp ứng ngưỡng C theo HV-AM-2027.1 |
| Nam | Đáp ứng | A và D đáp ứng biểu thức, nhưng không có suất nên chưa được xác nhận vào lớp |
| Thảo | Không đáp ứng | F chính thức vẫn có hiệu lực; đơn phúc khảo không tự tạo kết quả C |
| Quân | Không đáp ứng | Chỉ D là phiên bản hiệu lực trong lần đăng ký đó; B cũ không còn được chọn |

Các sự kiện có thể làm thay đổi:

- **Hà:** công bố chính thức một kết quả hợp lệ. Nếu từ C trở lên thì nhánh CS101 đáp ứng; nếu D hoặc F thì không đáp ứng.
- **Vy:** có kết quả học CS101 đủ mức C, hoặc quyết định công nhận bổ sung hợp lệ xác nhận mức tương đương cần thiết. Không sửa điểm công nhận bằng tay để cho qua.
- **Thảo:** có quyết định phúc khảo mới có hiệu lực. Nếu thay F bằng C trở lên thì nhánh CS101 có thể đáp ứng; nếu F được giữ nguyên thì kết luận không đổi.

Với Nam, sự kiện có suất trống chỉ thay đổi khả năng bố trí chỗ, không tự làm kết luận tiên quyết tốt hơn. Khi được gọi từ danh sách chờ, vẫn phải kiểm tra lại các điều kiện tại thời điểm xác nhận.

### Bài 2. Kết quả theo từng nhánh

| Hồ sơ | CS101 | M101 | M102 | Nhóm OR | Toàn bộ |
|---|---|---|---|---|---|
| X | Không đáp ứng | Đáp ứng | Đáp ứng | Đáp ứng | Không đáp ứng |
| Y | Đáp ứng | Không đáp ứng | Đáp ứng | Đáp ứng | Đáp ứng |
| Z | Đáp ứng | Chưa thể kết luận | Không đáp ứng | Chưa thể kết luận | Chưa thể kết luận |

CS101 là nhánh AND bắt buộc nên M101 = A không bù được CS101 = D. Ca biên đủ: CS101 = C, M101 = F, M102 = D; cả hai ngưỡng đều vừa đạt. Ca ngay dưới ngưỡng: đổi duy nhất CS101 thành D, toàn bộ phải không đáp ứng dù M102 vẫn đạt D. Nếu kết luận vẫn đủ, có khả năng đã viết thành (CS101 AND M101) OR M102. Hồ sơ Z phải chờ công bố M101 vì nhánh M102 đã biết không đạt, chưa có nhánh OR nào chứng minh đủ.

### Bài 3. Không hồi sinh phiên bản đã bị thay thế

| Mốc | Kết quả CS101 được dùng | Kết luận | Vì sao |
|---|---|---|---|
| S1 | REG-HUY-101-02/v1 = B | Đáp ứng | B tốt hơn D ở lần 1, M101 = C đã đạt nhánh OR |
| S2 | Một kết quả D hiện hành: REG-HUY-101-01 hoặc REG-HUY-101-02/v2 | Không đáp ứng | Hai lần đều chỉ còn D, thấp hơn C; v1 = B hết hiệu lực |

Khi hai kết quả cùng mức D, không ảnh hưởng kết luận; hồ sơ đánh giá phải ghi rõ bằng chứng thực tế đã dùng, không cần bịa quy tắc chọn khi bằng điểm. Nhánh (a) chưa xác nhận CS201 vì hiện không đáp ứng; thông báo CS101 thiếu mức C. Nhánh (b) mở hồ sơ rà soát ảnh hưởng, giữ đăng ký đã xác nhận cho đến quyết định học vụ đúng thẩm quyền. Giữ đánh giá S1, chương trình, phiên bản chính sách, v1/v2 cùng quan hệ thay thế, quyết định phúc khảo, mốc hiệu lực và thời điểm ghi nhận. Nhờ đó giải thích được quyết định cũ mà không tiếp tục dùng B như bằng chứng hiện tại.

### Bài 4. Tách điều kiện học thuật khỏi cấp chỗ

| Thời điểm | Tiên quyết | Lịch / sức chứa | Quyết định |
|---|---|---|---|
| Cấp suất đầu | Bình và Chi đều đáp ứng | Đều không trùng lịch; chỉ một suất | Bình đến trước nên được xác nhận, sĩ số 30/30; Chi vào chờ, không ghi thiếu tiên quyết |
| Nhận lại mã yêu cầu của Bình | Không tạo quyết định học thuật mới chỉ vì gửi lại | Bình đã có đăng ký xác nhận | Trả lại kết quả đã xác nhận, không thêm lần đăng ký hoặc tăng sĩ số |
| Gọi Chi khi một người khác hủy | Đánh giá lại vẫn đáp ứng vì điểm không đổi | Có một suất nhưng Chi đã trùng lịch | Không xác nhận Chi; ghi lý do trùng lịch, không tự xóa lớp đã đăng ký của Chi |

Ba tiêu chí: (1) **Given** còn một suất và Bình đến trước, **When** xử lý hai yêu cầu, **Then** chỉ Bình được xác nhận và sĩ số tối đa 30. (2) **Given** mã yêu cầu Bình đã có kết quả, **When** nhận lại chính mã đó, **Then** tham chiếu cùng một lần đăng ký, sĩ số không đổi. (3) **Given** Chi ở danh sách chờ có kết luận đủ trước đó, **When** gọi lại sau khi có lớp trùng lịch, **Then** kiểm tra hiện trạng và không xác nhận chỉ dựa vào đánh giá cũ. Bằng chứng gồm mã yêu cầu, thứ tự tiếp nhận, đánh giá với phiên bản chính sách/điểm, kết quả kiểm tra lịch hiện hành, quyết định cấp suất hoặc chờ, mã lần đăng ký đã tạo. Đề chưa quy định giữ hay bỏ vị trí chờ của người trùng lịch, nên ghi thiếu quyết định này để AM chốt, không tự đặt thêm chính sách.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng lớp CS201-01 nhưng sinh viên hai khóa có thể chịu điều kiện tiên quyết khác nhau?
2. “Đã dự thi”, “đã tích lũy CS101” và “CS101 đạt tối thiểu C” khác nhau thế nào?
3. Nếu một nhánh của OR đã đáp ứng, nhánh còn lại chưa có điểm có bắt buộc làm toàn bộ OR chờ không? Vì sao?
4. Khi nào hồ sơ công nhận tín chỉ là “không đáp ứng” và khi nào là “chưa thể kết luận” đối với ngưỡng C?
5. Tại sao một quyết định miễn tiên quyết CS201 không tự miễn CS101 khi xét tốt nghiệp?
6. Vì sao phải lưu cả thời điểm hiệu lực học vụ và thời điểm ghi nhận khi điểm bị sửa?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Điều kiện được lấy từ chương trình áp dụng cho từng sinh viên và quyết định chuyển tiếp, không từ lớp chung. Khác khóa có thể khác phiên bản; phải truy gán chương trình và căn cứ cá nhân để kết luận.
2. Dự thi chỉ là một sự kiện đánh giá; tích lũy là kết quả đạt theo quy chế; mức C là ngưỡng riêng của điều kiện. Ở AM, D được tích lũy nhưng chưa đạt ngưỡng C của CS201, nên không thể dùng ba nhãn thay nhau.
3. Không. Một nhánh hợp lệ đáp ứng đã đủ chứng minh nhóm OR đúng; vẫn ghi trạng thái nhánh thiếu để giải thích, nhưng không biến OR thành AND bằng cách đòi cả hai có điểm.
4. Nếu quyết định đầy đủ xác định chỉ đạt/tích lũy, không có mức C, kết luận không đáp ứng theo HV-AM-2027.1. Nếu thiếu trang hoặc chưa rõ phạm vi/quyền dùng cho tiên quyết thì chưa thể kết luận và cần xác minh, không tự suy điểm.
5. Miễn là quyền ngoại lệ có phạm vi cho người, học phần đích và kỳ xác định, không tạo kết quả hoặc tín chỉ CS101. Xét tốt nghiệp phải theo chương trình và quyết định công nhận/miễn tương ứng của chính yêu cầu đó.
6. Một quyết định có thể có hiệu lực trước khi được nhập. Hai mốc giúp tách điều đã biết khi cho đăng ký khỏi căn cứ hiện tại, phục vụ rà soát hồi tố mà không sửa mất lịch sử hoặc dùng tiếp điểm đã bị thay thế.

</details>

## Các ca kiểm chứng cần có khi phân tích

| Ca kiểm chứng | Kết quả mong đợi theo bộ căn cứ ví dụ |
|---|---|
| CS101 đúng mức C, M101 đúng mức D | Đáp ứng tại biên dưới |
| CS101 mức D, M101 mức A | Không đáp ứng; kết quả cao ở nhánh khác không bù được CS101 |
| CS101 mức B, M101 chưa có điểm, M102 mức D | Đáp ứng nhờ nhánh OR |
| CS101 mức B, cả M101 và M102 đều F | Không đáp ứng |
| CS101 mức B, M101 đang chờ công bố, M102 mức F | Chưa thể kết luận |
| Học lại có hai kết quả hợp lệ D và C | Chọn C theo chính sách tốt nhất, không cộng tín chỉ hai lần |
| B đã bị thay thế bằng D trong cùng lần đăng ký | D là bằng chứng hiện hành |
| Công nhận tín chỉ chỉ ở mức đạt cho CS101 | Không đủ ngưỡng C |
| Quyết định tương đương chỉ áp dụng cho K2026 | Không tự dùng cho K2027 |
| Hai sinh viên đều đủ tiên quyết, còn một suất | Không xác nhận vượt sức chứa; tách lý do hết chỗ |
| Đủ tiên quyết nhưng trùng lịch lớp đã đăng ký | Không gán lỗi tiên quyết cho lỗi trùng lịch |
| Được gọi từ danh sách chờ sau khi điểm bị sửa | Đánh giá lại trước khi xác nhận |
| Chương trình mới nâng ngưỡng lên B | Không tự thay ngưỡng C của CNTT-K2027-v1 |
| Điểm thay đổi sau xác nhận đăng ký | Tạo rà soát ảnh hưởng, không tự hủy đăng ký |
| Miễn tiên quyết CS201 cho một kỳ | Không tự tạo tín chỉ CS101 hoặc miễn khi xét tốt nghiệp |

Khi kiểm chứng thực tế, phải thay các kết quả mong đợi bằng quy tắc của đúng cơ sở đào tạo và phiên bản chính sách. Nếu chưa xác định được căn cứ, ghi nhận là thiếu quyết định nghiệp vụ, không chọn một cách xử lý tiện cho hệ thống rồi coi đó là quy chế.

## Checklist nghiệm thu / rà soát

Trước khi coi một điều kiện tiên quyết đã đủ rõ, hãy kiểm tra:

- [ ] Đã xác định học phần đích, chương trình áp dụng cho khóa và trường hợp chuyển đổi cá nhân.
- [ ] Đã nêu chính sách, phiên bản thang điểm, thời gian và phạm vi hiệu lực.
- [ ] Đã phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi.
- [ ] Đã xác định kết quả tổng kết hay điểm thành phần được dùng.
- [ ] Đã mô tả ngưỡng đạt, cách so sánh và quy tắc làm tròn nếu cần.
- [ ] Đã ghi rõ AND, OR, nhóm thay thế và cách chống tính trùng.
- [ ] Đã xác định cách chọn kết quả khi học lại và khi điểm được thay thế.
- [ ] Đã phân biệt công nhận tín chỉ, tương đương học phần và miễn tiên quyết.
- [ ] Đã xác định thời điểm kiểm tra, xử lý chờ kết quả và kiểm tra lại từ danh sách chờ.
- [ ] Đã tách tiên quyết khỏi sức chứa, trùng lịch, học phí và các hạn chế đăng ký khác.
- [ ] Đã có luồng phúc khảo và rà soát ảnh hưởng sau thay đổi điểm.
- [ ] Đã giữ bằng chứng đủ để giải thích kết luận cũ và kết luận hiện tại.

## Kết luận

Một điều kiện tiên quyết đầy đủ phải gắn **học phần cần đạt, mức kết quả, chương trình của người học, bằng chứng hợp lệ, phiên bản chính sách và thời điểm đánh giá**.

“Đã tích lũy” có thể chưa đủ cho ngưỡng C; một lần thi tốt chưa chắc tạo kết quả học phần đạt; được công nhận tín chỉ chưa chắc được công nhận mức điểm; đủ tiên quyết chưa chắc có chỗ trong lớp. Giữ các ranh giới này rõ ràng giúp kết luận đăng ký, xử lý học lại, phúc khảo và xét tiến độ nhất quán với căn cứ học vụ của cơ sở đào tạo.

## Tài liệu tham khảo

1. [Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT: Quy chế đào tạo trình độ đại học](https://vanban.chinhphu.vn/?docid=203159&pageid=27160).
   Tra cứu khung quy chế đào tạo, tổ chức đăng ký học, đánh giá kết quả và công nhận tín chỉ; khi áp dụng thực tế cần đối chiếu văn bản liên quan, phiên bản có hiệu lực và quy chế của cơ sở đào tạo cho đúng khóa.
2. [European Commission, ECTS Users’ Guide 2015](https://education.ec.europa.eu/document/ects-users-guide-2015).
   Tra cứu các phần Course Catalogue, công nhận/chuyển tín chỉ và thông tin kết quả học tập để phân biệt tín chỉ với mức kết quả được chấp nhận; không suy thành bảng quy đổi điểm bắt buộc cho AM.
3. [MIT Course Catalog, Registration](https://catalog.mit.edu/mit/procedures/registration/).
   Tra cứu cách một cơ sở cụ thể trình bày prerequisites và corequisites trong quy trình đăng ký; dùng để so sánh ranh giới tiên quyết và song hành, không lấy chính sách MIT thay cho HV-AM-2027.1.

Các nguồn là căn cứ tra cứu và đối chiếu. CNTT-K2027-v1, HV-AM-2027.1, TD-AM-4-v1 và mọi hồ sơ AM trong bài là giả định học tập, không phải quy định được trích từ các nguồn trên.
