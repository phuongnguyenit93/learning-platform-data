# Chấm nhiều vòng và thống nhất điểm chính thức

> **Trọng tâm bài học:** Phân tích cách các lượt chấm độc lập của cùng bài làm trở thành một điểm thành phần chính thức có thể truy vết. **Nguyên tắc cốt lõi:** Chỉ thống nhất khi đủ bằng chứng hợp lệ, áp dụng đúng phiên bản quy định của cơ sở đào tạo và tách rõ đề xuất, phân xử, phê duyệt với công bố.

## Mục tiêu học tập

Chấm nhiều vòng giúp kiểm soát độ lệch giữa người chấm trước khi cơ sở đào tạo công nhận kết quả. Bài toán nghiệp vụ không dừng ở việc lấy trung bình hai con số: cần biết hai điểm thuộc cùng bài làm hay không, từng lượt chấm đã hợp lệ chưa, trường hợp nào phải phân xử và ai có quyền phê duyệt điểm cuối cùng.

Sau bài này, người học có thể:

- Phân biệt vòng chấm với lần thi và lần đăng ký học phần.
- Mô tả luồng chấm độc lập, so sánh, thống nhất, phân xử và phê duyệt.
- Đặc tả cách chọn kết quả chính thức có thể truy lại bằng chứng và phiên bản quy định.
- Xử lý thiếu điểm, chênh lệch, sửa điểm và cập nhật đồng thời mà không làm mất lịch sử.
- Xác định ảnh hưởng của điểm được sửa tới kết quả học phần và các nghiệp vụ học vụ liên quan.

## 1. Phạm vi

Bài thuộc miền **BUSINESS_DOMAIN_EDUCATION**, tập trung vào quản lý điểm trong chuỗi đào tạo từ nhập học, chương trình áp dụng đến học phần, thi và xét kết quả. Không trình bày lại các kỹ thuật BA cơ bản. Các ngưỡng và công thức bên dưới là **quy định giả định để học**, không phải quy chế chung của các cơ sở đào tạo.

## 2. Xác định đúng đơn vị được chấm

### 2.1. Các khái niệm không được dùng thay nhau

| Khái niệm | Ý nghĩa trong quản lý đào tạo | Ví dụ |
|---|---|---|
| Học phần | Đơn vị kiến thức thuộc chương trình, có mã và số tín chỉ | CT101, Cơ sở lập trình, 3 tín chỉ |
| Lớp học phần | Một đợt tổ chức giảng dạy học phần trong kỳ học | CT101-01, học kỳ 1 năm học 2026–2027 |
| Kỳ học | Khoảng tổ chức đào tạo, có lịch và hạn xử lý riêng | HK1-2026 |
| Lần đăng ký | Việc một sinh viên đăng ký học phần trong một đợt cụ thể | DK-0007-01 |
| Lần thi | Một cơ hội dự thi của lần đăng ký, nếu quy định cho phép | LT-0007-01 |
| Bài làm | Minh chứng được đánh giá trong lần thi hoặc hoạt động đánh giá | Bài tự luận mã phách P-014 |
| Vòng chấm | Một bước đánh giá hoặc xử lý chênh lệch của cùng bài làm | Vòng 1, vòng 2, phân xử |
| Lượt chấm | Một hồ sơ do người chấm tạo trong một vòng | LC-014-V1 của giảng viên A |

Hai vòng chấm bài P-014 vẫn thuộc **một lần thi**. Chúng không được ghi thành hai lần thi để rồi chọn lần có điểm cao hơn.

Ngược lại, thi lại là một lần thi khác khi được cơ sở đào tạo cho phép. Học lại thường phát sinh lần đăng ký khác. Công nhận tín chỉ là một quyết định học vụ riêng dựa trên nguồn kết quả được chấp nhận; không được giả lập nó thành một lượt chấm nội bộ.

### 2.2. Điểm bài thi chưa phải điểm học phần

Luồng dữ liệu thường là:

```text
Điểm theo tiêu chí của từng lượt chấm
    → Điểm tổng của lượt chấm
    → Kết quả thống nhất cho bài thi/thành phần đánh giá
    → Điểm thành phần được phê duyệt
    → Điểm học phần theo cơ cấu trọng số
    → Kết quả đạt, tích lũy và điều kiện học vụ
```

Một sinh viên có điểm thi được thống nhất là 7,5 không đồng nghĩa điểm học phần là 7,5. Học phần có thể còn điểm quá trình, yêu cầu tham dự hoặc điều kiện thành phần tối thiểu theo chính sách áp dụng.

Mỗi kết quả cần truy được ít nhất: sinh viên, chương trình áp dụng cho khóa, lần đăng ký, lớp học phần, kỳ học, hoạt động đánh giá, lần thi, bài làm và phiên bản quy tắc chấm.

## 3. Bộ quy định giả định dùng xuyên suốt

Để tránh câu hỏi kiểu “thông thường các trường làm thế nào”, bài sử dụng một cơ sở đào tạo giả định với quy tắc được định danh rõ ràng.

| Thuộc tính | Dữ kiện của tình huống |
|---|---|
| Cơ sở đào tạo | Cơ sở A, mã EDU-A |
| Chương trình áp dụng | CT-CNTT-K2026, phiên bản 1, cho khóa tuyển sinh 2026 |
| Quy định chấm | QCD-2026.1, áp dụng cho đợt thi được cấu hình bên dưới |
| Phạm vi | CT101-01, HK1-2026, thi kết thúc học phần lần đầu |
| Hoạt động đánh giá | Bài tự luận cuối kỳ, thang điểm 0 đến 10 |
| Hướng dẫn chấm | RUB-CT101-2026.1, cố định trước khi phân công |
| Hai vòng đầu | Hai người khác nhau chấm độc lập toàn bộ bài |
| Điều kiện hợp lệ | Đủ điểm từng tiêu chí, trong giới hạn, tổng khớp, đã nộp khóa |
| Ngưỡng phân xử | Chênh lệch tuyệt đối của hai tổng điểm **lớn hơn 1,0** |
| Khi chênh lệch không quá 1,0 | Điểm đề xuất là trung bình cộng hai tổng điểm hợp lệ |
| Khi chênh lệch lớn hơn 1,0 | Người phân xử ra kết luận theo tiêu chí và lập lý do; không tự động lấy trung bình ba điểm |
| Làm tròn | Tổng mỗi lượt chấm có một chữ số thập phân; kết quả trung bình được giữ nguyên để truy vết rồi làm tròn half-up một chữ số khi xác lập điểm thành phần chính thức |
| Phê duyệt | Người có thẩm quyền phê duyệt hồ sơ thống nhất; không tự phê duyệt bài mình đã chấm |
| Công bố | Chỉ công bố kết quả đã phê duyệt; được công bố từng phần nếu ghi rõ các bài còn chờ |

“Half-up” trong tình huống này nghĩa là làm tròn đến mức gần nhất và chữ số 5 ở vị trí tiếp theo được làm tròn lên. Ví dụ 7,45 thành 7,5. Đây là lựa chọn của QCD-2026.1, không được tự suy từ cách hiển thị mặc định của phần mềm.

Các tiêu chí của RUB-CT101-2026.1:

| Tiêu chí | Điểm tối đa |
|---|---:|
| T1. Hiểu yêu cầu và mô hình hóa | 2,0 |
| T2. Giải pháp và lập luận chính | 5,0 |
| T3. Kiểm tra và giải thích kết quả | 3,0 |
| **Tổng** | **10,0** |

Điểm tiêu chí là số không âm có tối đa một chữ số thập phân, không vượt mức tối đa. Không có tiêu chí cộng thưởng ngoài thang trong tình huống này.

Chương trình và quy định chấm là hai tham chiếu liên quan nhưng không thay thế nhau. Chương trình xác định học phần và cách kết quả được sử dụng cho khóa; quy định chấm xác định cách xử lý bài thi trong đợt thi. Khi có nhiều văn bản cùng áp dụng, hồ sơ phải chỉ rõ thứ tự ưu tiên đã được cơ sở đào tạo phê duyệt. Không tự chọn văn bản mới nhất theo ngày tải lên.

## 4. Các vai trò và ranh giới trách nhiệm

| Vai trò | Công việc chính | Ranh giới cần giữ |
|---|---|---|
| Bộ phận khảo thí/điều phối | Lập danh sách bài, mã phách, phân công, theo dõi tiến độ | Không tự thay điểm để hoàn tất danh sách |
| Người chấm vòng 1 | Chấm và khóa kết quả theo rubric | Không nhìn điểm vòng 2 khi còn chấm độc lập |
| Người chấm vòng 2 | Chấm độc lập cùng bài và rubric | Không dùng bản sao của điểm vòng 1 làm đầu vào |
| Người phân xử | Xem hồ sơ chênh lệch, đối chiếu bài làm, quyết định có giải trình | Không mặc nhiên lấy điểm cao nhất hoặc trung bình ba điểm |
| Người phê duyệt | Kiểm tra điều kiện, thẩm quyền, bằng chứng và chấp thuận kết quả | Không phê duyệt khi thiếu lượt chấm bắt buộc |
| Cán bộ quản lý đào tạo | Tiếp nhận điểm chính thức vào kết quả học phần, đánh giá ảnh hưởng học vụ | Không sửa điểm bài thi ngay trên bảng tổng hợp để né quy trình |
| Sinh viên | Xem điểm đã công bố và thực hiện quyền đề nghị/phúc khảo theo quy định | Không được xem nhận xét nội bộ hoặc danh tính người chấm nếu chính sách không cho phép |

Tình huống EDU-A yêu cầu người phân xử không phải hai người chấm ban đầu. Người phê duyệt cũng không tham gia chấm bài mình phê duyệt. Với cơ sở khác, cơ cấu có thể khác; yêu cầu phân tách nhiệm vụ cần được xác nhận trong phiên bản chính sách tương ứng.

Mã phách giúp hạn chế thiên lệch nhưng không tự bảo đảm độc lập. Cần kiểm soát cả quyền xem bài, danh sách liên kết mã phách với sinh viên, điểm của vòng khác và lịch sử xuất dữ liệu. Việc mở phách chỉ được thực hiện ở bước và bởi vai trò được phép.

## 5. Quy trình từ phân công đến điểm chính thức

```mermaid
flowchart TD
    A["Chốt bài làm, phân công và phiên bản quy định"] --> B["Chấm độc lập vòng 1 và vòng 2"]
    B --> C{"Đủ hai lượt hợp lệ đã khóa?"}
    C -->|Chưa đủ| D["Chờ bổ sung hoặc xử lý lượt không hợp lệ"]
    D --> B
    C -->|Đủ| E{"Có cờ tạm giữ?"}
    E -->|Có| F["Xác minh và lưu quyết định xử lý"]
    F --> C
    E -->|Không| G{"Chênh lệch lớn hơn 1,0?"}
    G -->|Không| H["Lập đề xuất trung bình chưa làm tròn"]
    G -->|Có| I["Phân xử theo tiêu chí và lập lý do"]
    H --> J["Kiểm tra căn cứ hiện hành và thẩm quyền"]
    I --> J
    J --> K{"Được phê duyệt?"}
    K -->|Chưa| L["Giữ chờ hoặc trả hồ sơ có lý do"]
    L --> J
    K -->|Được| M["Xác lập điểm thành phần chính thức"]
    M --> N["Công bố theo quyền và ghi nhận vào học vụ"]
```

Sơ đồ dùng riêng QCD-2026.1. Nhánh trả hồ sơ không cho phép sửa điểm đã khóa tại chỗ: nếu căn cứ bị thay thế thì phải đối chiếu lại, tạo đề xuất mới trước khi quay về kiểm tra phê duyệt. Xác minh cờ tạm giữ phải kết thúc bằng quyết định xử lý, không chỉ bỏ cờ để đi tiếp.

### 5.1. Chuẩn bị đợt chấm

Trước khi có điểm, điều phối phải chốt:

1. Danh sách bài làm hợp lệ, gắn đúng lần thi và lần đăng ký.
2. Phiên bản đề, rubric, thang điểm và phương thức chấm.
3. Người chấm đủ điều kiện, không trùng vai trò bị cấm.
4. Cơ chế chấm độc lập, cách khóa kết quả và xử lý chênh lệch.
5. Hạn hoàn tất, người tiếp nhận ngoại lệ và điều kiện công bố.

Buổi chấm thử để thống nhất cách hiểu rubric có thể dùng bài mẫu theo quy định của cơ sở. Phải phân biệt điểm chấm thử với điểm thật. Nếu thay rubric sau chấm thử, cần chốt phiên bản mới trước khi sử dụng; không trộn các lượt chấm theo hai rubric rồi tính trung bình.

Nếu phát hiện lỗi rubric khi đã chấm thật, người có thẩm quyền cần xác định phạm vi bài bị ảnh hưởng, quyết định cách xử lý và lưu bằng chứng. Người chấm không được tự đổi đáp án cho một vài bài mình phụ trách.

### 5.2. Chấm độc lập và nộp khóa

Ở mỗi vòng, người chấm ghi điểm từng tiêu chí, nhận xét cần thiết và tổng điểm. Bản nháp có thể sửa nhưng chưa được dùng làm đầu vào thống nhất.

Khi nộp khóa, hệ thống kiểm tra:

- Bài đúng phân công, người chấm có quyền và còn trong phạm vi được phép.
- Đủ tiêu chí bắt buộc, tổng khớp với điểm chi tiết.
- Không có điểm vượt thang hoặc giá trị chưa xác định.
- Rubric và chính sách đúng phiên bản được phân công.
- Bài không đang bị đình chỉ xử lý hoặc có quyết định hủy kết quả chấm.

Điểm **0** là một giá trị đánh giá có ý nghĩa. Ô trống là chưa có kết quả. Không biến ô trống thành 0 khi tính tổng hoặc tạo danh sách thiếu điểm.

Sau nộp khóa, lượt chấm không được sửa tại chỗ. Nếu được phép mở lại trước phê duyệt, phải có lý do, người cho phép và phiên bản thay thế. Kết quả thống nhất dựa trên phiên bản cũ phải bị đánh dấu không còn phù hợp để phê duyệt.

### 5.3. Đối chiếu hai vòng

Chỉ đối chiếu khi cả hai lượt chấm bắt buộc đều hợp lệ và đã khóa:

```text
s1 = tổng điểm hợp lệ của vòng 1
s2 = tổng điểm hợp lệ của vòng 2
d  = |s1 - s2|

Nếu d ≤ 1,0:
    đề xuất = (s1 + s2) / 2
Nếu d > 1,0:
    chuyển hồ sơ sang phân xử
```

Ở ngưỡng đúng 1,0, QCD-2026.1 cho phép tính trung bình. Nếu đặc tả chỉ viết “chênh khoảng một điểm thì xem lại”, mỗi bên có thể hiểu khác nhau và tạo kết quả không nhất quán.

So sánh tổng điểm không phát hiện được mọi bất đồng chuyên môn. Hai người có thể cùng cho 7,0 nhưng phân bổ khác nhau giữa các tiêu chí. Trong tình huống này, chênh lệch tổng là điều kiện tự động; khi có cờ nghi ngờ sai rubric hoặc bằng chứng không hợp lệ, hồ sơ phải tạm giữ để xác minh dù tổng bằng nhau. Nếu cơ sở muốn thêm ngưỡng theo tiêu chí, phải khai báo điều kiện đó trong quy định, không để người vận hành tự quyết sau khi nhìn điểm.

### 5.4. Phân xử và lập hồ sơ thống nhất

Người phân xử cần được xem đúng bài làm, hai kết quả đã khóa, rubric và lý do chuyển. Hồ sơ kết luận gồm:

- Những tiêu chí có bất đồng và nhận định dựa trên bài làm.
- Điểm từng tiêu chí theo kết luận.
- Tổng điểm được đề nghị, đúng thang và khớp chi tiết.
- Người kết luận, thời điểm, phạm vi thẩm quyền.
- Các lượt chấm và phiên bản được dùng làm căn cứ.

Kết luận phân xử có thể bằng một trong hai điểm ban đầu hoặc khác cả hai nếu rubric và chính sách cho phép. Điểm đó phải có căn cứ, không phải một con số thỏa hiệp để mọi người dễ đồng ý.

Nếu chưa đủ bằng chứng, hồ sơ giữ trạng thái chờ làm rõ. Hạn công bố không cho phép tự chọn điểm thấp hơn, cao hơn hoặc điểm của người có chức danh cao hơn.

Một số cơ sở quy định họp thống nhất trước rồi mới chấm lần ba; cơ sở khác dùng trung bình hai trong ba điểm theo điều kiện riêng. Đó là các chính sách khác nhau. Khi khảo sát nghiệp vụ, phải xác định mô hình nào thực sự áp dụng, không ghép chúng thành một quy trình chung.

### 5.5. Phê duyệt, công bố và ghi nhận vào học vụ

Trước phê duyệt, kiểm tra toàn bộ căn cứ còn hiệu lực:

1. Đúng hai lượt chấm bắt buộc hoặc có kết luận phân xử hợp lệ.
2. Không còn cờ tạm giữ chưa được giải quyết.
3. Công thức, làm tròn, rubric và phiên bản chính sách đúng phạm vi.
4. Người phê duyệt đủ thẩm quyền và không vi phạm phân tách nhiệm vụ.
5. Bản đề xuất chưa bị thay thế bởi dữ liệu mới.

Phê duyệt xác lập điểm thành phần chính thức. Công bố là bước cho sinh viên thấy kết quả. Hai sự kiện này khác nhau: điểm đã phê duyệt có thể đang chờ thời điểm công bố; điểm đang chấm không được gắn nhãn chính thức chỉ vì đã hiển thị trong màn hình nhập điểm.

Theo QCD-2026.1, có thể công bố các bài đã hoàn tất. Bảng theo dõi phải tách số bài đã công bố, đã phê duyệt chưa công bố và còn chờ xử lý. Không gọi cả lớp “hoàn tất” khi vẫn còn bài phân xử.

## 6. Trạng thái và dữ liệu cần lưu

### 6.1. Ba vòng đời riêng

| Đối tượng | Trạng thái minh họa | Ý nghĩa |
|---|---|---|
| Lượt chấm | Đã phân công → Đang chấm → Đã nộp khóa | Tiến độ của một người chấm |
| Hồ sơ thống nhất | Chờ đủ vòng → Đủ điều kiện đối chiếu → Có đề xuất hoặc Chờ phân xử → Chờ phê duyệt → Đã phê duyệt | Tiến độ hình thành kết quả |
| Kết quả công bố | Chưa công bố → Đã công bố → Được thay thế bằng phiên bản mới | Vòng đời thông tin sinh viên được xem |

Các trạng thái như “bị tạm giữ” hoặc “lượt chấm bị vô hiệu” cần lý do và quyết định liên quan. Không nên nén mọi tình huống vào một cột “đã nhập điểm”.

Sau phân xử vẫn phải phê duyệt. “Có kết luận phân xử” chưa đủ để tự công bố nếu quy định yêu cầu phê duyệt độc lập.

### 6.2. Hồ sơ tối thiểu

| Nhóm dữ liệu | Nội dung cần truy vết |
|---|---|
| Định danh đào tạo | Cơ sở, khóa, chương trình và phiên bản áp dụng, học phần, lớp học phần, kỳ học |
| Định danh đánh giá | Lần đăng ký, hoạt động đánh giá, lần thi, bài làm, mã phách |
| Căn cứ chấm | Phiên bản đề, rubric, chính sách, thang điểm |
| Lượt chấm | Vòng, người chấm, điểm tiêu chí, tổng, trạng thái, phiên bản, thời điểm khóa |
| Hồ sơ thống nhất | Chênh lệch, nhánh quyết định, công thức hoặc kết luận phân xử, lý do |
| Phê duyệt | Điểm trước làm tròn, điểm chính thức, quy tắc làm tròn, người duyệt, thời điểm |
| Công bố và sửa đổi | Phiên bản công bố, nguồn quyết định sửa, kết quả bị thay thế, ảnh hưởng xử lý tiếp |

Kết quả thống nhất cần tham chiếu **đúng phiên bản** các lượt chấm. Chỉ lưu mã bài và con số cuối sẽ không giải thích được vì sao điểm thay đổi.

Mỗi phạm vi “lần đăng ký + hoạt động đánh giá + lần thi + bài làm” chỉ có một phiên bản kết quả chính thức hiện hành. Các phiên bản trước vẫn được giữ để truy vết, nhưng không cùng được tính vào điểm học phần.

## 7. Ví dụ hoàn chỉnh

### 7.1. Hồ sơ P-014: đủ điều kiện lấy trung bình

Sinh viên SV-0007 thuộc CT-CNTT-K2026 phiên bản 1, đăng ký DK-0007-01 tại lớp CT101-01, dự thi LT-0007-01. Hai lượt chấm P-014 theo RUB-CT101-2026.1:

| Tiêu chí | Vòng 1 | Vòng 2 |
|---|---:|---:|
| T1, tối đa 2,0 | 1,5 | 1,5 |
| T2, tối đa 5,0 | 3,5 | 4,0 |
| T3, tối đa 3,0 | 2,2 | 2,2 |
| **Tổng** | **7,2** | **7,7** |

Hai lượt đều đã khóa và hợp lệ:

- Chênh lệch: `|7,2 − 7,7| = 0,5`.
- Vì `0,5 ≤ 1,0`, không cần phân xử theo điều kiện tự động.
- Trung bình chưa làm tròn: `(7,2 + 7,7) / 2 = 7,45`.
- Điểm thi chính thức sau phê duyệt: **7,5**, theo half-up một chữ số.

Giả sử cấu phần điểm học phần của đúng chương trình và lớp này là 40% quá trình, 60% thi; điểm quá trình đã phê duyệt là 8,0. QCD-2026.1 quy định công thức học phần dùng **điểm thành phần chính thức**, nên:

```text
Điểm học phần trước làm tròn = 8,0 × 40% + 7,5 × 60% = 7,7
```

Không được tự dùng 7,45 thay cho 7,5 ở bước này. Nếu một chính sách khác yêu cầu giữ độ chính xác đến điểm học phần, mô hình và công thức phải ghi rõ lựa chọn khác đó. Cần phân biệt việc làm tròn được quy định ở hai cấp với việc vô tình làm tròn nhiều lần trong cùng một phép tính.

Việc điểm học phần 7,7 có đạt hay được tích lũy còn phụ thuộc các điều kiện của chương trình áp dụng. Bài này không giả định mọi học phần chỉ cần tổng vượt một ngưỡng là đạt.

### 7.2. Hồ sơ P-027: bắt buộc phân xử

| Nội dung | Giá trị |
|---|---:|
| Tổng vòng 1 | 6,0 |
| Tổng vòng 2 | 7,5 |
| Chênh lệch | 1,5 |
| Trạng thái sau đối chiếu | Chờ phân xử |

Vì 1,5 lớn hơn 1,0, hệ thống không đề nghị 6,75 rồi làm tròn để kết thúc.

Người phân xử kiểm tra bài, xác định một phần lập luận T2 được tính khác nhau và kết luận:

| Tiêu chí | Điểm kết luận |
|---|---:|
| T1 | 1,5 |
| T2 | 3,3 |
| T3 | 2,0 |
| **Tổng** | **6,8** |

Hồ sơ ghi rõ căn cứ cho T2 và được chuyển phê duyệt. Nếu được duyệt, điểm chính thức là **6,8**.

Không tính `(6,0 + 7,5 + 6,8) / 3`. QCD-2026.1 dùng kết luận phân xử, không dùng trung bình ba lượt.

### 7.3. Sản phẩm đầu-cuối: hồ sơ và tiêu chí nghiệm thu P-014

Để cụ thể hóa hai lượt đã khóa ở mục 7.1, đặt mã hồ sơ lượt chấm là LC-014-V1 phiên bản 1 và LC-014-V2 phiên bản 1; người chấm lần lượt là GV-A, GV-B. Giả định người duyệt có thẩm quyền là CB-D, không tham gia chấm bài này. Đây là các định danh bổ sung cho ví dụ EDU-A, không phải dữ liệu của cơ sở thật.

Hồ sơ đầu ra sau khi hoàn tất quy trình:

| Thành phần hồ sơ | Giá trị nghiệm thu của P-014 |
|---|---|
| Phạm vi đào tạo | EDU-A; CT-CNTT-K2026 phiên bản 1; CT101; CT101-01; HK1-2026 |
| Phạm vi kết quả | SV-0007; DK-0007-01; LT-0007-01; bài tự luận cuối kỳ; P-014 |
| Căn cứ | QCD-2026.1; RUB-CT101-2026.1; LC-014-V1 phiên bản 1 và LC-014-V2 phiên bản 1 |
| Tình trạng đầu vào | Hai người khác nhau; đủ điểm chi tiết; tổng 7,2 và 7,7; đã khóa; không còn cờ tạm giữ |
| Hồ sơ thống nhất TN-014 phiên bản 1 | Chênh lệch 0,5; nhánh trung bình; đề xuất chưa làm tròn 7,45; không có hồ sơ phân xử |
| Phê duyệt PD-014 phiên bản 1 | CB-D xác nhận đúng căn cứ hiện hành và phê duyệt; half-up một chữ số; điểm thi chính thức 7,5 |
| Kết quả công bố KQ-014 phiên bản 1 | Tham chiếu PD-014 phiên bản 1; đã công bố phần được phép; là phiên bản hiện hành cho đúng phạm vi kết quả |
| Ghi nhận học vụ | Dùng điểm quá trình chính thức 8,0 và điểm thi chính thức 7,5; điểm học phần 7,7; chưa tự suy ra tích lũy hay tốt nghiệp |
| Dấu vết kiểm toán | Lưu người thực hiện, thời điểm thực tế, căn cứ và phiên bản ở các bước khóa, đề xuất, duyệt, công bố và ghi nhận học vụ |

Các tiêu chí Given–When–Then dùng để nghiệm thu trọn luồng:

| Mã | Given — Điều kiện | When — Hành động | Then — Kết quả quan sát được |
|---|---|---|---|
| AC-01 | Đúng phạm vi EDU-A và hai phân công độc lập theo rubric đã chốt | Hai người nộp khóa lần lượt với điểm chi tiết tại mục 7.1 | Lưu hai lượt riêng; khi mới có một lượt khóa thì TN-014 chưa được tạo từ một cặp thiếu |
| AC-02 | Cả hai lượt đã khóa, hợp lệ, không có cờ tạm giữ | Đối chiếu cặp phiên bản 1 và 1 | Tạo TN-014 phiên bản 1 ghi d = 0,5, đề xuất 7,45 và đầy đủ tham chiếu; chưa gắn điểm này là chính thức |
| AC-03 | TN-014 còn là đề xuất hiện hành; CB-D đủ quyền và độc lập | CB-D phê duyệt | Tạo PD-014 với điểm thành phần 7,5, giữ số 7,45 và quy tắc làm tròn để truy vết; chưa tự suy rằng sinh viên đã xem được |
| AC-04 | PD-014 đã được phê duyệt và đủ điều kiện công bố | Bộ phận có quyền công bố | KQ-014 phiên bản 1 được đánh dấu đã công bố; sinh viên chỉ xem dữ liệu được phép, không tự nhận quyền đọc các nhận xét nội bộ |
| AC-05 | Điểm quá trình 8,0 và điểm thi 7,5 đều là kết quả chính thức hiện hành | Ghi nhận theo cơ cấu 40% và 60% của đúng lớp/chương trình | Kết quả học phần là 7,7, có liên kết nguồn; không cộng 7,45 thêm lần nữa hoặc coi hai lượt chấm là hai lần thi |
| AC-06 | TN-014 được lập từ cặp phiên bản 1 và 1 nhưng vòng 2 đã được thay hợp lệ bằng phiên bản 2 | Người duyệt gửi lệnh duyệt TN-014 phiên bản 1 từ màn hình cũ | Từ chối duyệt với lý do căn cứ đã đổi; đối chiếu phiên bản mới và trình đề xuất thay thế, không tạo điểm chính thức từ hồ sơ cũ |

Nhánh ngoại lệ chuyên môn được kiểm chứng riêng bằng P-027: d = 1,5 chuyển phân xử, kết luận 6,8 phải được duyệt rồi mới công bố và ghi nhận. Không sao chép nhánh trung bình của P-014 sang P-027 chỉ vì cả hai đều có đủ hai lượt chấm.

### 7.4. Vì sao chọn thiết kế này?

1. **Khóa phạm vi đến bài làm và lần thi:** cùng học phần hoặc cùng sinh viên chưa đủ để ghép hai lượt. Liên kết đến DK-0007-01 và LT-0007-01 ngăn lấy điểm của lần học lại hoặc thi lại làm căn cứ thay thế.
2. **Tách đề xuất khỏi quyết định chính thức và công bố:** phép tính đúng không chứng minh người duyệt đủ quyền hay căn cứ còn hiện hành. Tách ba bước giúp chặn AC-06 và công bố từng phần mà không gắn nhãn hoàn tất cho bài còn chờ.
3. **Giữ số chưa làm tròn cùng phiên bản quy tắc:** 7,45 giải thích được điểm thành phần 7,5; công thức học phần sử dụng đúng 7,5 theo chính sách đã chọn. Nhờ vậy có thể kiểm tra lại mà không phải suy luận từ con số hiển thị.
4. **Giữ liên kết thay thế thay vì ghi đè:** khi có sửa điểm hoặc phúc khảo, kết quả mới chỉ thay thế đúng kết quả được duyệt. Các kết quả học vụ phụ thuộc phải được rà soát riêng, không tự can thiệp suất học hay danh sách chờ.

## 8. Bảng quyết định và các trường hợp biên

| Tình huống | Hành vi theo QCD-2026.1 |
|---|---|
| Chỉ vòng 1 đã khóa | Chờ vòng 2, chưa có điểm đề xuất |
| Vòng 2 còn nháp | Chưa dùng để đối chiếu |
| Cả hai hợp lệ, chênh lệch 0 | Lấy trung bình nếu không có cờ tạm giữ |
| Cả hai hợp lệ, chênh lệch đúng 1,0 | Lấy trung bình |
| Cả hai hợp lệ, chênh lệch 1,1 | Chuyển phân xử |
| Một tiêu chí bỏ trống | Lượt chấm chưa hợp lệ, không coi là 0 |
| Điểm tiêu chí vượt trần dù tổng dưới 10 | Từ chối nộp khóa, yêu cầu sửa đúng rubric |
| Hai vòng cùng một người chấm | Không đạt điều kiện độc lập, phải xử lý phân công |
| Hai vòng dùng hai phiên bản rubric | Không tính trung bình; tạm giữ và xin quyết định xử lý phạm vi ảnh hưởng |
| Có kết luận phân xử nhưng chưa duyệt | Chưa là kết quả chính thức |
| Hai tổng bằng nhau nhưng có dấu hiệu dùng sai bài làm | Tạm giữ xác minh, không tự động công bố |
| Một lượt đã khóa được thay bằng phiên bản mới | Đánh dấu đề xuất cũ không còn phù hợp; đối chiếu lại trước duyệt |

### 8.1. Bài thất lạc, vắng thi và vi phạm

Không có bài làm do vắng thi khác với bài đã nộp nhưng thất lạc. Một trường hợp thuộc xác nhận tình trạng dự thi, trường hợp kia thuộc xử lý sự cố và bằng chứng. Cả hai đều không được giải quyết bằng cách thêm một lượt chấm giả có điểm 0.

Nếu có quyết định kỷ luật hoặc hủy kết quả, hồ sơ cần giữ căn cứ, thẩm quyền và phạm vi áp dụng. Người chấm không tự biến nghi ngờ thành điểm phạt. Chỉ sau quyết định được phép áp dụng mới chuyển kết quả theo chính sách tương ứng.

### 8.2. Người chấm không thể hoàn tất

Đổi người chấm cần ghi lý do và phân công thay thế. Nếu đã có một lượt chấm hợp lệ, việc giữ hay vô hiệu lượt đó phải theo quy định. Không âm thầm đổi tên người chấm trên hồ sơ cũ hoặc giữ đồng thời hai “vòng 2 hiện hành”.

Trường hợp không bố trí đủ người trước hạn cần được báo là tồn đọng. Giải pháp quản lý có thể là gia hạn hoặc chỉ công bố phần đã hoàn tất, nếu chính sách cho phép; không giảm số vòng bắt buộc chỉ để đạt chỉ tiêu tiến độ.

### 8.3. Cập nhật và phê duyệt đồng thời

Giả sử người duyệt đang xem đề xuất D17, tạo từ vòng 1 phiên bản 2 và vòng 2 phiên bản 1. Trước lúc duyệt, vòng 2 được mở lại có phép và nộp phiên bản 2, sinh đề xuất D18.

Lệnh duyệt D17 phải bị từ chối vì căn cứ đã cũ. Người duyệt cần xem D18. Không áp dụng cách “người lưu sau thắng” cho điểm chính thức.

Tương tự, thao tác nộp hoặc duyệt được gửi lặp do mất kết nối chỉ nên tạo một sự kiện nghiệp vụ tương ứng. Phải ngăn hai kết quả chính thức hiện hành hoặc hai thông báo công bố cho cùng một phiên bản.

## 9. Sửa điểm, phúc khảo và ảnh hưởng đến học vụ

### 9.1. Trước và sau công bố

Trước phê duyệt, có thể sửa thông qua mở lại có kiểm soát hoặc tạo phiên bản thay thế tùy quy định. Sau công bố, điểm cũ là một sự kiện đã được sử dụng; không được xóa sạch để làm như chưa từng tồn tại.

Một sửa đổi sau công bố cần có:

1. Nguồn yêu cầu: phát hiện nhập sai, quyết định kiểm tra lại hoặc hồ sơ phúc khảo hợp lệ.
2. Phạm vi: bài nào, lần thi nào, thành phần nào bị ảnh hưởng.
3. Căn cứ và quy trình xử lý theo phiên bản chính sách thích hợp.
4. Kết quả đề nghị, phê duyệt và lý do thay đổi hoặc giữ nguyên.
5. Phiên bản chính thức mới liên kết với kết quả bị thay thế.
6. Bằng chứng đồng bộ và thông báo theo quyền được phép.

Phúc khảo không đương nhiên là một lần thi mới, cũng không đơn giản là vòng 3 của quy trình ban đầu. Đó là hồ sơ xem xét lại có điều kiện tiếp nhận, người xử lý và thẩm quyền riêng. Nó có thể tạo kết quả thay thế cho **cùng lần thi** theo quyết định được duyệt.

Không mặc định điểm sau phúc khảo chỉ tăng. Quyền tăng, giảm hoặc giữ nguyên, cùng nguyên tắc xử lý chênh lệch, phải được xác nhận theo quy định phúc khảo của cơ sở và phiên bản áp dụng.

### 9.2. Học lại, thi lại và chương trình theo khóa

Một sinh viên học CT101 lần đầu trong DK-0007-01 rồi học lại ở DK-0007-02 có hai hồ sơ đăng ký khác nhau. Các vòng chấm của DK-0007-02 không bổ sung vào DK-0007-01. Việc lấy điểm lần đầu, lần sau hay kết quả nào để xét tích lũy là quy tắc chọn kết quả học phần, không phải quy tắc thống nhất người chấm.

Khi điểm chính thức thay đổi, cần xác định những kết quả phụ thuộc:

| Nghiệp vụ | Nội dung cần kiểm tra |
|---|---|
| Điểm học phần | Tính lại đúng thành phần bị thay thế, không cộng cả điểm cũ và mới |
| Điều kiện tiên quyết | Đánh giá theo chương trình áp dụng cho khóa và chính sách tại thời điểm xử lý |
| Học lại/thi lại | Kiểm tra kết quả mới có làm thay đổi điều kiện hoặc yêu cầu đăng ký tiếp không |
| Công nhận tín chỉ | Phân biệt điểm thi nội bộ với quyết định công nhận; không ghi đè nguồn công nhận bằng một lượt chấm |
| Xét học vụ và tốt nghiệp | Xác định đợt xét, quyết định đã ban hành và thẩm quyền xử lý lại |
| Đăng ký lớp, suất học và danh sách chờ | Nếu thay đổi điều kiện được học, chuyển sang quy trình xử lý đăng ký có kiểm soát |

Điểm được sửa không tự cho phép hủy một đăng ký đã xác nhận, chiếm suất cuối của người khác, vượt danh sách chờ hoặc bỏ qua kiểm tra trùng lịch. Các tác động đó phải được giải quyết trong đúng nghiệp vụ đăng ký và xếp lịch, với chương trình theo khóa cùng chính sách tương ứng. Quy trình chấm chỉ cung cấp kết quả chính thức và dấu vết thay đổi làm căn cứ.

## Checklist nghiệm thu / rà soát

Trước khi đóng một đợt chấm, cần đối soát số bài dự kiến, số bài thực nhận, số bài chờ chấm, chờ phân xử, chờ duyệt, đã công bố và các bài có quyết định loại khỏi quy trình. Mỗi bài phải thuộc một trạng thái tổng hợp rõ ràng; không để bài “biến mất” vì chưa có dòng điểm.

Đánh dấu từng tiêu chí khi đã có bằng chứng nghiệm thu tương ứng:

- [ ] Kiểm tra quyền xem trước đối chiếu: người chấm chưa thấy điểm vòng kia và hai phân công không vi phạm điều kiện độc lập của QCD-2026.1.
- [ ] Thử ghép lượt thuộc lần thi hoặc lần đăng ký khác và xác nhận hồ sơ bị từ chối, dù cùng sinh viên và học phần.
- [ ] Thử nộp tổng khi thiếu tiêu chí bắt buộc hoặc tiêu chí vượt trần; xác nhận lượt chấm chưa được khóa hợp lệ.
- [ ] Kiểm chứng d = 1,0 đi vào nhánh trung bình, d = 1,1 đi vào nhánh phân xử, theo đúng QCD-2026.1 đã gắn với EDU-A.
- [ ] Kiểm chứng P-027 dùng kết luận phân xử 6,8 sau duyệt, không dùng trung bình ba điểm.
- [ ] Đối chiếu P-014: lưu 7,45 làm căn cứ, 7,5 là điểm thành phần chính thức và 7,7 là điểm học phần với trọng số đã nêu.
- [ ] Thử người đã chấm tự duyệt cùng bài và xác nhận không được phép theo phân tách nhiệm vụ của EDU-A.
- [ ] Thay hợp lệ một phiên bản lượt chấm rồi thử duyệt đề xuất cũ; xác nhận bị chặn và yêu cầu xem đề xuất mới.
- [ ] Kiểm tra sửa điểm sau công bố: còn đủ căn cứ cũ, quyết định mới và liên kết kết quả bị thay thế; không còn hai phiên bản cùng hiện hành.
- [ ] Đối chiếu bảng điểm, kết quả học phần và thông tin công bố: cùng tham chiếu phiên bản chính thức hiện hành; yêu cầu lặp không tạo kết quả trùng.
- [ ] Thử tài khoản sinh viên và xác nhận chỉ đọc được dữ liệu được phép công bố, không lấy được điểm nháp qua nhật ký hoặc xuất dữ liệu.
- [ ] Đối soát tổng bài thực nhận với các nhóm trạng thái tổng hợp không trùng nhau, gồm cả tồn đọng và bài bị loại có quyết định; không đóng cả lớp khi vẫn còn bài chưa xử lý.

Đây là những điều kiện để thiết kế tình huống kiểm thử nghiệp vụ. Việc rà soát chuyên môn rubric, độ tin cậy của người chấm hoặc tính hợp lệ học thuật của một đáp án cần quy trình chuyên môn riêng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghi vòng 1 và vòng 2 thành hai lần thi rồi lấy điểm cao hơn | Nhầm bước đánh giá với cơ hội dự thi; làm sai lịch sử và quy tắc học lại | Giữ hai lượt gắn cùng bài làm, lần thi và lần đăng ký; chọn nhánh thống nhất theo QCD-2026.1, không theo quy tắc chọn lần thi |
| Tự đổi ô T3 trống thành 0 để có tổng | Nhầm thiếu đánh giá với đánh giá bằng 0; lượt thiếu bằng chứng vẫn được đưa vào đối chiếu | Chặn nộp khóa khi thiếu tiêu chí; chỉ cho điểm 0 khi người chấm thực sự đánh giá tiêu chí đó và lưu đủ căn cứ |
| Với d = 1,0 vẫn chuyển phân xử, hoặc với d = 1,1 lại lấy trung bình | Đặc tả ngưỡng không rõ toán tử; các bài gần ngưỡng bị xử lý không nhất quán | Ghi rõ `d > 1,0` mới phân xử và nghiệm thu riêng hai giá trị biên; không làm tròn d trước khi so sánh |
| Trung bình cả điểm vòng 1, vòng 2 và kết luận phân xử | Coi phân xử là một phiếu chấm ngang hàng dù chính sách không quy định; tạo điểm không có căn cứ | Với P-027 dùng 6,8 sau duyệt, không dùng `(6,0 + 7,5 + 6,8) / 3`; cơ sở khác phải cấu hình đúng chính sách của mình |
| Người duyệt xác nhận đề xuất cũ sau khi một lượt đã thay phiên bản | Chỉ kiểm tra quyền, không kiểm tra phiên bản căn cứ; điểm chính thức dựa trên dữ liệu hết hiệu lực | Ràng buộc lệnh duyệt với phiên bản đề xuất và cặp lượt chấm; từ chối dữ liệu cũ, đối chiếu và trình lại đề xuất mới |
| Sửa trực tiếp điểm đã công bố hoặc mặc định phúc khảo chỉ tăng | Bỏ qua thẩm quyền, căn cứ và phạm vi phúc khảo; mất dấu vết thay đổi quyền lợi học tập | Mở hồ sơ sửa đổi/phúc khảo theo chính sách áp dụng, giữ kết quả cũ, duyệt kết quả thay thế và đánh giá ảnh hưởng học vụ |
| Nhận điểm thi 7,5 rồi gán ngay điểm học phần 7,5 hoặc tự cấp suất lớp tiếp theo | Bỏ qua trọng số, chương trình theo khóa và quy trình đăng ký; có thể sai điều kiện tiên quyết hoặc vượt danh sách chờ | Tính đúng điểm học phần từ thành phần chính thức; chuyển kết quả cho quy trình kiểm tra tiên quyết, trùng lịch và cấp suất có kiểm soát, không cấp suất ngay từ luồng chấm |

## Bài thực hành

Dùng đúng QCD-2026.1 và RUB-CT101-2026.1 ở trên. Mỗi ca dưới đây là một bài độc lập, không cộng điểm giữa các ca. Trừ khi nêu khác, hai lượt đã khóa, đúng rubric, đủ tiêu chí, không có cờ tạm giữ.

1. **Biên ngưỡng:** Bài A có tổng vòng 1 là 6,5, vòng 2 là 7,5. Lập một dòng kết quả gồm chênh lệch, nhánh xử lý, điểm đề xuất và điểm thành phần chính thức dự kiến sau phê duyệt; phân biệt tình trạng trước và sau duyệt.
2. **Tính toán và truy vết:** Bài B có tổng 7,6 và 8,4. Tính chênh lệch, trung bình và điểm chính thức sau duyệt; liệt kê ít nhất ba nhóm tham chiếu phải đi kèm con số cuối để có thể kiểm tra lại.
3. **Phân xử:** Bài C có tổng 5,9 và 7,0. Viết quyết định nhánh, nêu vì sao có hoặc không được lấy trung bình rồi công bố. Nếu kết luận phân xử hợp lệ là 6,4, hãy ghi kết quả sau duyệt và phép tính không được dùng.
4. **Thiếu bằng chứng:** Bài D có vòng 1 là 8,0; vòng 2 ghi T1 = 1,5, T2 = 4,0, T3 để trống, tổng nhập là 5,5. Xuất một biên bản kiểm tra ngắn: lỗi đầu vào, trạng thái hồ sơ và hành động được phép để tiếp tục; không tự thêm điểm T3.
5. **Sửa điểm sau công bố:** Bài E đã công bố điểm 7,0. Một người chấm báo nhập sai thành 8,0 và yêu cầu sửa trực tiếp bảng tổng hợp. Đề xuất luồng xử lý có thẩm quyền, bộ dữ liệu phải giữ và đầu ra khi yêu cầu được chấp thuận; nêu điều chưa thể kết luận chỉ từ lời báo.
6. **Cách ly lần đăng ký:** Bài F thuộc DK-0010-02, lần đăng ký học lại. Điều phối muốn lấy lượt vòng 1 của DK-0010-01 để đủ hai vòng cho F. Viết một tiêu chí Given–When–Then chặn thao tác này và xác định bước nào mới quyết định kết quả dùng để tích lũy.
7. **Thiết kế kiểm soát đồng thời:** Hồ sơ G đang chờ duyệt D17. Một lượt chấm được thay hợp lệ và tạo D18. Người duyệt xác nhận D17 từ màn hình cũ. Viết tiêu chí chấp nhận cho lệnh này và cho thao tác gửi lại lệnh duyệt D18 sau khi D18 đã được duyệt thành công; đầu ra không được có hai kết quả chính thức hiện hành.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án 7 bài thực hành</summary>

1. Chênh lệch đúng 1,0 nên dùng trung bình: `(6,5 + 7,5) / 2 = 7,0`. Trước duyệt, 7,0 chỉ là điểm đề xuất; sau khi đủ điều kiện và được phê duyệt, điểm chính thức là **7,0**. Công bố vẫn là bước riêng, không tự xảy ra chỉ vì đã tính xong.
2. Chênh lệch `0,8`; trung bình `8,0`; điểm chính thức **8,0**. Vẫn cần phê duyệt, không tự coi phép tính là công bố. Giữ các tham chiếu phạm vi bài làm/lần thi/lần đăng ký, các lượt chấm kèm phiên bản, rubric/chính sách áp dụng và quyết định phê duyệt; chúng cho phép chứng minh con số thuộc đúng bài và được tạo đúng quy tắc.
3. Chênh lệch `1,1`, bắt buộc phân xử. Không lấy trung bình 6,45 để công bố. Nếu kết luận 6,4 được duyệt, điểm chính thức **6,4**, không trung bình thêm với hai vòng đầu.
4. Chưa đủ điều kiện. T3 trống là thiếu đánh giá, không phải 0. Tổng nhập 5,5 không khắc phục được thiếu tiêu chí. Lượt vòng 2 chưa được khóa hợp lệ; hồ sơ thống nhất ở trạng thái chờ đủ vòng. Yêu cầu người chấm bổ sung đánh giá T3 rồi kiểm tra lại tổng, không tự cho T3 bằng 0 để bỏ qua bước này.
5. Giữ lượt chấm đã khóa, hồ sơ thống nhất, phê duyệt và phiên bản 7,0 đã công bố. Tiếp nhận yêu cầu, kiểm tra căn cứ, xử lý sửa đổi theo thẩm quyền, đánh giá lại kết quả bị ảnh hưởng, phê duyệt và công bố phiên bản thay thế nếu được chấp thuận. Nếu kết quả được xác minh và được duyệt thực sự là 8,0 thì phiên bản mới mang 8,0, liên kết thay thế bản 7,0 và chuyển yêu cầu đánh giá lại các kết quả học vụ phụ thuộc. Lời báo của một người chấm chưa đủ để kết luận điểm đúng là 8,0 hoặc để thay điểm chính thức.
6. Không. Hai lần đăng ký là hai phạm vi khác nhau; cần chấm đúng bài của DK-0010-02. Tiêu chí: **Given** F thuộc DK-0010-02 và lượt được chọn thuộc DK-0010-01, **When** điều phối ghép lượt vào hồ sơ F, **Then** từ chối vì sai phạm vi, F vẫn chờ đủ lượt hợp lệ. Chọn kết quả nào để tích lũy là bước khác theo chương trình áp dụng cho khóa và chính sách học lại, không phải lấy ghép lượt chấm.
7. **Given** D18 đã thay D17, **When** gửi lệnh duyệt D17, **Then** từ chối vì căn cứ đã đổi và yêu cầu xem D18. **Given** D18 đã được duyệt thành công, **When** gửi lại đúng yêu cầu đó, **Then** trả kết quả đã ghi nhận hoặc thông báo đã xử lý, không tạo thêm quyết định/kết quả hiện hành. Cả hai kiểm tra đều cần thiết: một kiểm tra phiên bản, một ngăn xử lý lặp; chỉ kiểm tra quyền người duyệt là chưa đủ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai vòng chấm của cùng bài làm không được biểu diễn thành hai lần thi?
2. Điểm đã phê duyệt nhưng chưa công bố khác điểm đang chấm ở điểm nào? Sinh viên có mặc nhiên được xem điểm đã phê duyệt không?
3. Khi hai người cùng cho tổng 7,0 nhưng có dấu hiệu sai rubric, vì sao không được tự động coi hồ sơ đã an toàn để công bố?
4. Có bản quy định mới tải lên hệ thống. Có thể dùng ngay cho mọi khóa và mọi đợt thi không? Cần xác nhận những tham chiếu nào?
5. Phúc khảo có bắt buộc sinh một lần thi mới và chỉ được làm tăng điểm không? Cần hỏi cơ sở đào tạo điều gì?
6. Một quyết định công nhận tín chỉ có thay thế được lượt chấm vòng 2 còn thiếu không? Khi điểm được sửa, vì sao không thể tự cấp ngay suất cuối ở lớp học phần tiếp theo?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Vòng chấm là bước đánh giá cùng minh chứng, còn lần thi là một cơ hội dự thi của lần đăng ký. Tách thành hai lần thi sẽ làm sai số lần dự thi và có thể kích hoạt nhầm quy tắc chọn điểm, dù sinh viên chỉ nộp một bài.
2. Điểm đã phê duyệt đã được người có thẩm quyền công nhận dựa trên căn cứ hợp lệ; điểm đang chấm chưa có giá trị chính thức. Công bố là quyền và thời điểm riêng, nên sinh viên chưa mặc nhiên xem được kết quả chỉ vì nội bộ đã phê duyệt.
3. Chênh lệch tổng chỉ là một điều kiện tự động của QCD-2026.1, không chứng minh bài làm và rubric đều đúng. Cờ nghi ngờ phải được xác minh, xử lý có quyết định rồi mới xét đủ điều kiện duyệt và công bố.
4. Không. Cần xác nhận cơ sở EDU-A, phạm vi hiệu lực của chính sách, đợt thi/lớp/học phần, chương trình và phiên bản áp dụng cho khóa, cùng thứ tự ưu tiên hoặc điều khoản chuyển tiếp đã được duyệt. Ngày tải lên không chứng minh một văn bản có hiệu lực với hồ sơ đang xử lý.
5. Không mặc định cả hai điều đó. Phúc khảo có thể xem xét và thay thế kết quả của cùng lần thi. Cần xác nhận điều kiện, hạn tiếp nhận, thẩm quyền, cách chấm xem xét lại và quyền tăng/giảm/giữ nguyên theo chính sách phúc khảo của đúng cơ sở, phiên bản áp dụng.
6. Không. Công nhận tín chỉ là quyết định học vụ có nguồn minh chứng và quy tắc riêng, không phải lượt đánh giá nội bộ của một người chấm. Điểm sửa chỉ cung cấp căn cứ đánh giá lại điều kiện; quy trình đăng ký vẫn phải kiểm tra chương trình theo khóa, tiên quyết, trùng lịch, thứ tự danh sách chờ và tranh suất theo chính sách, không lấy thay đổi điểm để chiếm suất của người khác.

</details>

## Kết luận

Đặc tả chấm nhiều vòng phải trả lời được bốn câu hỏi: **đang chấm đúng bài nào, các lượt chấm nào hợp lệ, quy tắc nào tạo ra kết luận, ai đã công nhận kết luận đó**.

Điểm chính thức là kết quả của một quy trình có căn cứ, thẩm quyền và lịch sử. Giữ riêng vòng chấm, lần thi, lần đăng ký và kết quả học phần giúp cơ sở đào tạo xử lý chênh lệch, phúc khảo và học lại mà không trộn dữ liệu hoặc làm sai quyền lợi học tập.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu khung đánh giá kết quả học tập và trách nhiệm ban hành quy định đào tạo của cơ sở; kiểm tra văn bản sửa đổi, hiệu lực và quy định nội bộ trước khi áp dụng. Cổng chính thức: [Bộ GDĐT](https://moet.gov.vn/).
2. **Quality Assurance Agency for Higher Education — UK Quality Code, Advice and Guidance: Assessment.** Tra cứu cách tổ chức đánh giá công bằng, nhất quán và cơ chế điều tiết/kiểm soát chất lượng đánh giá; dùng để xây câu hỏi khảo sát về chấm độc lập và thống nhất kết quả, không suy ra công thức chấm bắt buộc tại Việt Nam. Nguồn chính thức: [QAA](https://www.qaa.ac.uk/).
3. **European Association for Quality Assurance in Higher Education — Standards and Guidelines for Quality Assurance in the European Higher Education Area (ESG 2015), Phần 1, tiêu chuẩn 1.3.** Tra cứu yêu cầu về tiêu chí, quy trình đánh giá và quyền khiếu nại kết quả trong bảo đảm chất lượng; dùng để kiểm tra tính minh bạch của quy trình chấm và xem xét lại. Nguồn chính thức: [ENQA](https://www.enqa.eu/).

Các nguồn trên là căn cứ tra cứu khung và nguyên tắc đánh giá. Ngưỡng 1,0, công thức trung bình, kết luận phân xử và làm tròn half-up trong bài là dữ liệu giả định của **EDU-A / QCD-2026.1**, không phải trích dẫn quy tắc bắt buộc từ ba nguồn này.

