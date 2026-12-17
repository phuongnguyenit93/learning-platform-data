# Đợt xét tốt nghiệp và danh sách sinh viên được xét

> **Trọng tâm bài học:** Tổ chức đợt xét và danh sách hồ sơ từ tiếp nhận đến quyết định, phân biệt có tên được xét với đủ điều kiện và được công nhận tốt nghiệp. **Nguyên tắc cốt lõi:** Mỗi kết luận phải truy được chương trình áp dụng cho hồ sơ, phiên bản chính sách của cơ sở đào tạo, bằng chứng hợp lệ và phiên bản danh sách đã chốt; thay đổi nguồn phải được đánh giá lại có kiểm soát.

## Mục tiêu học tập

- Phân biệt phạm vi đợt, tiếp nhận hồ sơ, kết luận đủ điều kiện và quyết định công nhận tốt nghiệp.
- Thiết kế thông tin đợt xét với các mốc tiếp nhận, hoàn thành điều kiện, bổ sung và chốt dữ liệu riêng biệt.
- Kiểm chứng tín chỉ, cấu trúc chương trình và điểm tích lũy theo đúng chương trình của từng khóa, không nhân tín chỉ theo số lần học hoặc thi.
- Xử lý phúc khảo, công nhận tín chỉ và chuyển chương trình trước hoặc sau chốt bằng các phiên bản đánh giá có căn cứ.
- Xây dựng danh sách trình duyệt có giải thích, kiểm soát xét trùng giữa đợt và phân quyền truy cập hồ sơ.

## 1. Đợt xét tốt nghiệp giải quyết việc gì?

Xét tốt nghiệp không phải là chạy một truy vấn “đủ số tín chỉ” rồi xuất danh sách cấp bằng. Trong một cơ sở đào tạo, các kết quả học tập, quyết định công nhận tín chỉ, phúc khảo và nghĩa vụ liên quan có thể được cập nhật ở những thời điểm khác nhau. Đợt xét tốt nghiệp tạo ra một phạm vi và một mốc kiểm soát chung để các đơn vị cùng làm việc trên đúng hồ sơ.

Một **đợt xét tốt nghiệp** là tập hợp công việc được tổ chức theo kế hoạch của cơ sở đào tạo, có phạm vi áp dụng, thời hạn tiếp nhận, phiên bản chính sách, mốc chốt dữ liệu và thẩm quyền xem xét được xác định. Trong đợt đó, hệ thống xác lập sinh viên nào được đưa vào diện xem xét, thu thập bằng chứng, tính kết quả sơ bộ, tiếp nhận rà soát và trình người có thẩm quyền.

Cần tách bốn ý nghĩa:

| Khái niệm | Ý nghĩa nghiệp vụ | Không được suy ra |
|---|---|---|
| Trong phạm vi đợt | Chương trình, khóa, cơ sở, hình thức đào tạo và tình trạng hồ sơ phù hợp phạm vi đã cấu hình | Đã có hồ sơ được tiếp nhận |
| Có tên trong danh sách được xét | Hồ sơ của sinh viên được đưa vào một đợt để kiểm tra | Đã đủ điều kiện tốt nghiệp |
| Được kết luận đủ điều kiện | Đã vượt qua các điều kiện theo chính sách áp dụng và mức phê duyệt tương ứng | Đã có quyết định công nhận tốt nghiệp |
| Đã được công nhận tốt nghiệp | Có quyết định hợp lệ của cấp có thẩm quyền, với hiệu lực và đối tượng cụ thể | Đã nhận bằng hoặc hoàn tất lễ tốt nghiệp |

“Danh sách sinh viên được xét” nên được gọi rõ là **danh sách hồ sơ đưa vào xét** trong màn hình và tài liệu nếu cơ sở đào tạo đang dùng từ “được xét” cho nhiều ý nghĩa. Tránh một nhãn “Đạt” dùng chung cho cả máy kiểm tra, chuyên viên rà soát và quyết định chính thức.

> Mọi ngưỡng, thời hạn, cách tính và thẩm quyền trong bài đều phải được cấu hình theo cơ sở đào tạo cùng phiên bản chính sách cụ thể. Ví dụ An Bình dưới đây là dữ liệu học tập giả định, không phải quy định pháp luật hay quy định chung cho mọi trường.

## 2. Chốt đúng phạm vi trước khi lập danh sách

### 2.1. Phạm vi đợt không chỉ là một khóa tuyển sinh

Một đợt có thể phục vụ một hoặc nhiều khóa, chương trình hoặc trình độ. Không mặc định một khóa tương ứng duy nhất một chương trình: sinh viên chuyển ngành, chuyển cơ sở, bảo lưu hoặc học theo chương trình được chuyển tiếp có thể cần xác định lại chương trình áp dụng bằng quyết định có hiệu lực.

Hồ sơ cấu hình đợt tối thiểu cần có:

- Mã đợt, tên đợt, cơ sở đào tạo và đơn vị chủ trì.
- Trình độ, hình thức đào tạo, ngành/chương trình và cơ sở triển khai thuộc phạm vi.
- Khóa hoặc nhóm sinh viên được xem xét; quy tắc xử lý sinh viên học kéo dài và chuyển chương trình.
- Bộ chính sách xét tốt nghiệp, phiên bản, thời điểm hiệu lực và căn cứ phê duyệt.
- Quy tắc xác định chương trình áp dụng cho từng hồ sơ; không lấy chương trình mới nhất cho tất cả sinh viên.
- Cách tạo danh sách: hệ thống đề xuất, sinh viên nộp đề nghị, đơn vị đào tạo đề cử, hoặc kết hợp.
- Các mốc thời gian, trách nhiệm xác nhận dữ liệu, cấp duyệt và cách xử lý hồ sơ chưa hoàn tất.
- Phạm vi của quyết định đầu ra: xét một chương trình/văn bằng nào, không chỉ “xét một sinh viên”.

Khóa định danh hồ sơ nên gắn với **sinh viên + chương trình hoặc hồ sơ đào tạo được xét + đợt**, không chỉ với mã sinh viên. Một người có thể có nhiều hồ sơ đào tạo; đủ điều kiện ở chương trình thứ nhất không đồng nghĩa đủ điều kiện ở chương trình thứ hai.

### 2.2. Các mốc thời gian mang ý nghĩa khác nhau

| Mốc | Câu hỏi cần trả lời |
|---|---|
| Mở đợt | Khi nào cho phép nộp đề nghị hoặc đề cử? |
| Hạn tiếp nhận hồ sơ | Đề nghị đến lúc nào còn được tiếp nhận theo luồng thông thường? |
| Hạn hoàn thành điều kiện | Kết quả hoặc nghĩa vụ phải có hiệu lực chậm nhất lúc nào? |
| Hạn bổ sung bằng chứng | Văn bản xác nhận được tiếp nhận đến lúc nào? Có được bổ sung cho điều kiện đã hoàn thành trước hạn không? |
| Chốt dữ liệu | Phiên bản dữ liệu nào được dùng để tính danh sách trình duyệt? |
| Rà soát, phê duyệt | Ai xác nhận kết quả, khi nào không còn được sửa danh sách đang trình? |
| Ban hành quyết định | Quyết định nào chính thức xác lập kết quả, có hiệu lực từ ngày nào? |

Phân biệt **ngày có hiệu lực nghiệp vụ** và **ngày hệ thống ghi nhận**. Ví dụ một quyết định công nhận tín chỉ có hiệu lực trước hạn hoàn thành điều kiện nhưng nhập vào hệ thống sau mốc chốt. Không tự động loại hay tự động nhận: phải áp dụng quy tắc bổ sung muộn của đợt. Nếu được nhận, tạo lần đánh giá mới có căn cứ và lưu cả hai thời điểm.

Hệ thống không nên dùng thời gian hiện tại thay cho các mốc của đợt khi chạy lại. Cùng một ảnh chụp dữ liệu và bộ chính sách phải cho kết quả nhất quán; dữ liệu mới cần một lần đánh giá có định danh mới.

## 3. Điều kiện vào danh sách khác điều kiện tốt nghiệp

### 3.1. Quy tắc tiếp nhận hồ sơ

Cơ sở đào tạo cần quyết định sinh viên có được tự động đưa vào danh sách hay phải nộp đề nghị. Nếu phải nộp, việc hệ thống tìm thấy một hồ sơ có vẻ đủ điều kiện chỉ tạo **đề xuất**, không tự coi sinh viên đã nộp.

Một bộ quy tắc tiếp nhận có thể kiểm tra:

1. Hồ sơ đào tạo thuộc phạm vi đợt.
2. Tình trạng học vụ cho phép tiếp nhận theo chính sách áp dụng.
3. Có đề nghị hợp lệ nếu đợt yêu cầu đề nghị.
4. Chưa có quyết định công nhận tốt nghiệp còn hiệu lực cho chính hồ sơ đào tạo đó.
5. Không trùng hồ sơ trong cùng đợt.
6. Xử lý được quan hệ với đợt khác đang mở theo quy tắc cơ sở đào tạo.

Các điều kiện này không nhất thiết yêu cầu mọi điểm số đã hoàn tất. Nếu đợt cho phép đưa sinh viên dự kiến hoàn thành vào rà soát, sinh viên đang chờ một kết quả vẫn có thể nằm trong danh sách, với trạng thái chờ rõ ràng.

Không mặc định “còn nợ tín chỉ” là lý do xóa khỏi danh sách. Có thể cần giữ hồ sơ trong danh sách để thông báo lý do chưa đủ điều kiện và theo dõi bổ sung. Tương tự, sinh viên đã bị loại khỏi phạm vi tiếp nhận cần có lý do và dấu vết, không biến mất không giải thích.

### 3.2. Kết quả kiểm tra theo từng điều kiện

Một kết luận tổng hợp nên dẫn về các kết quả thành phần:

- Hoàn thành cấu trúc chương trình: học phần bắt buộc, nhóm tự chọn, điều kiện thay thế và tổng tín chỉ được tính.
- Kết quả học tập: điểm tích lũy, học phần hoặc hoạt động chưa hoàn tất theo chính sách.
- Chuẩn đầu ra hoặc yêu cầu bổ sung được cơ sở đào tạo quy định cho đối tượng đó.
- Tình trạng học vụ và các điều kiện khác có căn cứ áp dụng.
- Xác nhận nghĩa vụ hoặc hồ sơ hành chính nếu quy trình cơ sở đào tạo yêu cầu, tách khỏi kết luận học thuật.

Với mỗi điều kiện, nên có ít nhất:

| Kết quả | Cách hiểu |
|---|---|
| Thỏa mãn | Có bằng chứng hợp lệ tại thời điểm đánh giá |
| Không thỏa mãn | Có dữ liệu đủ để xác định điều kiện chưa đạt |
| Chờ xác minh/bổ sung | Thiếu bằng chứng, dữ liệu chưa chốt hoặc đang có quy trình có thể làm thay đổi kết quả |
| Không áp dụng | Có căn cứ xác định điều kiện không áp dụng cho hồ sơ này |

“Không có dữ liệu” không đồng nghĩa “điểm bằng 0”; “đang chờ phúc khảo” cũng không đồng nghĩa “đã đạt”. Có thể vừa lưu kết quả hiện tại là chưa đạt, vừa lưu một vướng mắc phúc khảo đang mở. Trạng thái tổng hợp phải thể hiện hồ sơ chưa được kết luận cuối cùng, thay vì che mất một trong hai thông tin.

Các bước tiếp nhận, đánh giá tự động, rà soát của đơn vị chuyên môn và phê duyệt phải có dấu xác nhận riêng. Không dùng quyền sửa dữ liệu làm quyền phê duyệt kết quả.

## 4. Dữ liệu học tập nào được dùng?

### 4.1. Phân biệt các đối tượng

| Đối tượng | Ví dụ | Vai trò khi xét tốt nghiệp |
|---|---|---|
| Học phần | CSDL, 4 tín chỉ, thuộc một cấu trúc chương trình | Xác định yêu cầu phải hoàn thành và cách quy đổi |
| Lớp học phần | CSDL-L02 mở trong HK2-2026-2027 | Xác định nơi tổ chức học, không tự chứng minh đã đạt |
| Kỳ học | HK2-2026-2027 | Xác định bối cảnh tổ chức và thời gian, không thay thế đợt xét |
| Lần đăng ký | R-26015 của sinh viên vào CSDL-L02 | Phân biệt học lần đầu, học lại, hủy hoặc rút đăng ký |
| Lần thi | E-26015-1, E-26015-2 | Cung cấp kết quả đánh giá theo quy tắc thi và tính điểm |
| Kết quả được công nhận | Kết quả học phần đã chốt hoặc quyết định công nhận tín chỉ | Là bằng chứng để phân bổ vào yêu cầu chương trình |

Một học phần có nhiều lớp học phần; một sinh viên có thể có nhiều lần đăng ký cùng học phần; một lần đăng ký có thể có nhiều lần thi. Không đếm số bản ghi lớp, đăng ký hoặc thi để suy ra số tín chỉ tích lũy.

Ví dụ học phần CSDL có 4 tín chỉ:

- R-24011 đã kết thúc với kết quả không đạt.
- R-26015 là lần học lại, có hai lần thi và kết quả học phần đã chốt là đạt.
- Nếu chương trình và chính sách cho phép tính lần học lại này, yêu cầu CSDL được đáp ứng một lần với 4 tín chỉ, không phải 8 tín chỉ và cũng không phải 12 tín chỉ theo số lần thi.
- Quy tắc chọn điểm đưa vào điểm trung bình tích lũy phải được xác định riêng. Không tự mặc định lấy điểm cao nhất, điểm cuối cùng hoặc trung bình các lần thi.

Danh sách chờ, giữ chỗ do tranh suất cuối, đăng ký bị hủy và lớp chưa hoàn thành không phải bằng chứng hoàn thành học phần. Một lỗi dữ liệu đăng ký hoặc trùng lịch có thể cần rà soát nguồn, nhưng không được tự ý biến thành một điều kiện loại tốt nghiệp mới nếu chính sách không quy định.

Điều kiện tiên quyết phải được hiểu theo chương trình áp dụng và chính sách tại nghiệp vụ liên quan. Đợt xét không nên kiểm tra lại mọi đăng ký lịch sử bằng quy định mới rồi hủy kết quả cũ. Nếu phát hiện vấn đề, chuyển đơn vị có thẩm quyền xác minh tính hợp lệ của bằng chứng; không để công cụ xét tốt nghiệp tự thu hồi điểm.

### 4.2. Công nhận tín chỉ và phúc khảo

**Công nhận tín chỉ** cần có quyết định, phạm vi, hiệu lực, ánh xạ vào học phần hoặc nhóm yêu cầu và cách xử lý điểm. Đề nghị đang chờ duyệt không được coi là tín chỉ đã công nhận. Một tín chỉ đã được dùng để đáp ứng một yêu cầu không tự động được dùng lần nữa cho nhóm khác; khả năng dùng chung phải được chính sách cho phép rõ ràng.

**Phúc khảo** cần gắn với đúng kết quả và lần thi có liên quan. Khi phúc khảo hoàn tất, hệ thống xác định kết quả học phần hoặc chỉ số tích lũy nào bị ảnh hưởng rồi đánh giá lại các hồ sơ liên quan. Không thay toàn bộ lịch sử thi bằng một con số mới.

Nếu phúc khảo hoặc công nhận tín chỉ hoàn tất sau mốc chốt:

1. Kiểm tra quyết định và thời điểm hiệu lực.
2. Kiểm tra quy tắc tiếp nhận bổ sung của đợt.
3. Xác định có được mở phiên bản đánh giá mới hay chuyển đợt sau.
4. Lưu kết quả cũ, kết quả mới và lý do thay đổi.
5. Nếu đã có quyết định công nhận tốt nghiệp, chuyển sang quy trình điều chỉnh quyết định có thẩm quyền; không âm thầm sửa danh sách đã ban hành.

## 5. Mô hình thông tin của đợt và danh sách

Một mô hình nghiệp vụ phù hợp có thể gồm:

| Thành phần | Thông tin cần giữ |
|---|---|
| Đợt xét | Phạm vi, mốc thời gian, chính sách áp dụng, đơn vị chủ trì, trạng thái |
| Hồ sơ đưa vào xét | Sinh viên, hồ sơ đào tạo, nguồn tiếp nhận, ngày tiếp nhận, lý do đưa vào/rút khỏi |
| Chương trình áp dụng | Mã và phiên bản, khóa, căn cứ chuyển đổi hoặc thay thế nếu có |
| Lần đánh giá | Mã lần chạy, mốc dữ liệu, phiên bản bộ quy tắc, người hoặc tiến trình thực hiện |
| Kết quả điều kiện | Điều kiện, kết quả, giá trị tính được, ngưỡng áp dụng, nguồn bằng chứng |
| Vướng mắc | Nội dung thiếu/chờ, đơn vị xử lý, hạn bổ sung, ảnh hưởng đến kết luận |
| Phiên bản danh sách | Các hồ sơ và kết quả đúng tại thời điểm đóng gói, người xác nhận, phiên bản trước |
| Phê duyệt/quyết định | Người có thẩm quyền, phạm vi, văn bản, thời điểm, hiệu lực và liên kết danh sách |

Một dòng báo cáo nên trả lời được: “Tại sao sinh viên này có tên, đang xét theo chương trình nào, bằng chứng nào đang dùng và ai đã xác nhận?”

Không chỉ lưu cờ đủ điều kiện. Ví dụ cờ đó không giải thích được tại sao hệ thống tính 116 tín chỉ trong khi sinh viên thấy 120 trên bảng điểm. Cần truy được bốn tín chỉ còn lại đang chờ công nhận, bị trùng phân bổ, chưa thuộc cấu trúc chương trình hay chưa có kết quả chốt.

### 5.1. Khóa trùng và xử lý nhiều đợt

Trong cùng một đợt, các nguồn nhập khác nhau phải hợp nhất theo đúng hồ sơ đào tạo, không tạo hai hồ sơ xét cho một đối tượng. Nộp lại cùng đề nghị không được tạo thêm dòng.

Giữa hai đợt đang mở, cơ sở đào tạo phải chọn quy tắc rõ ràng, chẳng hạn:

- Chỉ một đợt được giữ hồ sơ đang trình duyệt cho cùng chương trình.
- Cho phép cùng xuất hiện ở giai đoạn dự kiến nhưng phải giải quyết trước khi phê duyệt.
- Đợt bổ sung tiếp nhận hồ sơ được chuyển từ đợt trước, giữ liên kết và lý do.

Đây là các lựa chọn thiết kế, không phải quy tắc mặc định. Dù chọn cách nào, tại thời điểm ban hành phải ngăn công nhận trùng cho cùng hồ sơ đào tạo. Chỉ kiểm tra khi lập danh sách là chưa đủ vì hai đợt có thể được duyệt gần nhau.

## 6. Luồng xử lý từ tạo đợt đến danh sách trình duyệt

```mermaid
flowchart TD
    A["Thiết lập phạm vi, mốc và chính sách của đợt"] --> B["Đề xuất hoặc tiếp nhận hồ sơ"]
    B --> C{"Đúng phạm vi và không trùng hồ sơ?"}
    C -->|Không| D["Ghi lý do không tiếp nhận"]
    C -->|Có| E["Xác định chương trình áp dụng và bằng chứng"]
    E --> F["Đánh giá từng điều kiện và ghi vướng mắc"]
    F --> G["Rà soát, xác nhận hoặc bổ sung"]
    G --> H["Chốt phiên bản danh sách trình duyệt"]
    H --> I{"Có thay đổi nguồn cần xử lý?"}
    I -->|Có và được phép bổ sung| J["Tạo lần đánh giá và phiên bản mới"]
    J --> G
    I -->|Không| K["Phê duyệt và kiểm tra chống công nhận trùng"]
    K --> L["Ban hành quyết định gắn với hồ sơ đủ điều kiện"]
    L --> M["Kết thúc đợt, giữ lý do hồ sơ chưa được công nhận"]
```

Sơ đồ mô tả luồng nghiệp vụ của đợt, không ép mọi hồ sơ phải đi đến quyết định công nhận. Một hồ sơ chưa đủ điều kiện vẫn giữ trong phiên bản danh sách với lý do; chỉ tập con được phê duyệt mới đi vào quyết định. Bổ sung không được phép của đợt được ghi nhận để xử lý theo quy trình hoặc đợt sau, không đi theo nhánh cập nhật tự động.

### Bước 1: Thiết lập đợt

Đơn vị chủ trì xác lập phạm vi, thời hạn, phiên bản chính sách và trách nhiệm xác nhận dữ liệu. Khi mở đợt, các cấu hình này phải đủ để giải thích quy tắc tiếp nhận và đánh giá.

Nếu đổi phạm vi hoặc chính sách sau khi đã tiếp nhận hồ sơ, phải kiểm soát ảnh hưởng: hồ sơ nào thêm/bớt, kết luận nào thay đổi, ai phê duyệt thay đổi. Không thay cấu hình rồi giữ nguyên kết quả cũ như chưa có gì xảy ra.

### Bước 2: Tạo danh sách dự kiến và tiếp nhận

Hệ thống đề xuất từ hồ sơ đào tạo hoặc nhận đề nghị theo cách đã chọn. Mỗi hồ sơ ghi nguồn vào danh sách. Chuyên viên xử lý trường hợp ngoài tự động hóa như chuyển chương trình, học kéo dài hoặc hồ sơ có quyết định riêng.

Thêm thủ công không được bỏ qua phạm vi và căn cứ. Nếu có ngoại lệ được phê duyệt, phải lưu quyết định và đúng điều kiện được miễn hoặc thay thế, không dùng một nút “bỏ qua tất cả”.

### Bước 3: Đánh giá sơ bộ

Với từng hồ sơ:

1. Xác định chương trình áp dụng và bộ quy tắc đúng đối tượng.
2. Thu thập các bằng chứng hợp lệ đến mốc dữ liệu.
3. Chọn kết quả học phần và phân bổ tín chỉ theo cấu trúc chương trình.
4. Tính các chỉ số theo chính sách.
5. Ghi kết quả từng điều kiện cùng vướng mắc.
6. Tạo kết luận sơ bộ có thể giải thích.

Kết quả không xác định được do thiếu chương trình áp dụng phải là hồ sơ cần xử lý, không phải tự chọn phiên bản gần nhất.

### Bước 4: Rà soát và bổ sung

Đơn vị chuyên môn xác nhận các vướng mắc thuộc trách nhiệm của mình. Sinh viên có thể nhận thông báo phần còn thiếu nếu quy trình cho phép; không được xem hồ sơ chi tiết của người khác.

Một lần bổ sung phải dẫn đến đánh giá lại phần bị ảnh hưởng và cập nhật kết luận tổng hợp. Ví dụ nhận quyết định công nhận tín chỉ có thể thay đổi cả tổng tín chỉ, phân bổ nhóm và điểm tích lũy, không chỉ xóa một dòng cảnh báo.

### Bước 5: Chốt phiên bản và trình duyệt

Danh sách trình duyệt phải tham chiếu một phiên bản kết quả cụ thể. Nếu dữ liệu nền thay đổi sau đó, phiên bản đã trình không được tự đổi theo.

Cần chỉ rõ cơ chế: giữ danh sách đã chốt và xử lý ở đợt sau, hoặc rút về để lập phiên bản mới theo thẩm quyền. Bản mới phải chỉ ra phần chênh lệch để người duyệt không phải đoán.

### Bước 6: Ghi nhận quyết định và kết thúc đợt

Quyết định cuối cùng liên kết với danh sách đã phê duyệt và từng hồ sơ được công nhận. Những hồ sơ chưa được công nhận vẫn giữ kết luận và lý do trong đợt cũ. Chuyển đợt sau tạo liên kết tiếp nối, không xóa bằng chứng của đợt trước.

Kết thúc đợt không có nghĩa mọi sinh viên trong danh sách đều đã tốt nghiệp, cũng không đồng nghĩa mọi sinh viên đã nhận bằng.

## 7. Sản phẩm mẫu: đợt xét tại cơ sở đào tạo giả định An Bình

### 7.1. Bối cảnh và quy tắc giả định

Đợt AB-TN-2027-01 xét hồ sơ cử nhân CNTT, hình thức chính quy, cơ sở AB-CS1. Trong ví dụ này, phạm vi là khóa K23 và hồ sơ học kéo dài đã được đơn vị đào tạo xác nhận thuộc đợt.

- Sinh viên K23 đang xét theo chương trình CNTT-K23-v2, trừ khi có quyết định chuyển chương trình khác.
- Bộ quy tắc AB-TN-v1 áp dụng cho đợt yêu cầu hoàn thành đúng cấu trúc tối thiểu 120 tín chỉ và điểm trung bình tích lũy tối thiểu 2,00/4,00.
- Chỉ bằng chứng đã chốt hoặc quyết định công nhận đã có hiệu lực, được tiếp nhận hợp lệ, mới được tính.
- Đợt cho phép tiếp nhận hồ sơ dự kiến đủ điều kiện, kể cả đang chờ kết quả.
- Hạn tiếp nhận là ngày 10/07/2027; hạn hoàn thành điều kiện là ngày 15/07/2027; chốt dữ liệu là ngày 18/07/2027.
- Bằng chứng nhập sau chốt không tự cập nhật danh sách. Nếu chứng minh điều kiện đã có hiệu lực trước hạn và được cấp có thẩm quyền chấp nhận bổ sung, phải lập phiên bản đánh giá và danh sách mới.
- Các điều kiện khác được coi là đã xác nhận trong các dòng dưới đây, trừ điều kiện nêu cụ thể.

Các mốc và ngưỡng này chỉ dùng cho ví dụ An Bình.

### 7.2. Danh sách tại lần đánh giá đầu

| Hồ sơ | Dữ kiện đã xác minh | Có trong danh sách được xét? | Kết quả tại lần đánh giá |
|---|---|---|---|
| SV01 | Đúng phạm vi; 122 tín chỉ phân bổ hợp lệ, đủ các nhóm; điểm tích lũy 2,45 | Có | Sơ bộ đủ điều kiện, chưa phải quyết định tốt nghiệp |
| SV02 | Đúng phạm vi; 116 tín chỉ đã hoàn thành; đề nghị công nhận 4 tín chỉ đang chờ duyệt | Có | Chưa đáp ứng tín chỉ theo dữ liệu hiện tại, chờ xử lý công nhận |
| SV03 | Đúng phạm vi; đủ cấu trúc 120 tín chỉ; điểm tích lũy 1,96; một phúc khảo chưa có kết luận | Có | Chưa đạt ngưỡng điểm hiện tại, còn vướng mắc phúc khảo |
| SV04 | Có 124 tín chỉ trên tổng các dòng kết quả, nhưng sau loại phần phân bổ trùng chỉ có 118 tín chỉ đáp ứng chương trình | Có | Chưa đáp ứng chương trình; cần giải thích phần trùng, không dùng 124 để kết luận |
| SV05 | Đã có quyết định công nhận tốt nghiệp còn hiệu lực cho chính hồ sơ đào tạo đang đề nghị | Không tiếp nhận hồ sơ mới | Ghi nhận lý do chống xét trùng; không xóa lịch sử cũ |
| SV06 | Chuyển chương trình; chưa xác định được phiên bản áp dụng theo quyết định chuyển | Có, trong diện xác minh của đợt | Chờ xác minh chương trình, không tự dùng CNTT-K23-v2 |

SV06 được tiếp nhận theo quy tắc của ví dụ để đơn vị đào tạo xử lý hồ sơ chuyển chương trình. Một cơ sở đào tạo khác có thể yêu cầu hoàn tất xác minh này trước khi tiếp nhận; khi đó phải thể hiện thành quy tắc riêng.

### 7.3. Sự kiện sau khi chốt

Giả sử quyết định công nhận 4 tín chỉ của SV02 có hiệu lực ngày 14/07 nhưng được nhập ngày 19/07. Tại danh sách chốt ngày 18/07, hồ sơ vẫn chưa đủ bằng chứng được hệ thống tiếp nhận. Không được sửa dòng của SV02 trên bản đã chốt mà không để lại dấu vết.

Nếu thẩm quyền của đợt chấp nhận bổ sung:

1. Lưu quyết định, ngày hiệu lực 14/07 và ngày ghi nhận 19/07.
2. Đánh giá xem 4 tín chỉ đó thực sự đáp ứng phần còn thiếu, có trùng hay làm thay đổi điểm tích lũy không.
3. Tạo lần đánh giá mới.
4. Nếu toàn bộ điều kiện đều thỏa mãn, đổi kết luận sơ bộ của SV02 trong phiên bản danh sách mới.
5. Trình lại phần thay đổi theo quy trình An Bình.

Nếu công nhận có hiệu lực ngày 17/07, tức sau hạn hoàn thành điều kiện 15/07, không được nhận chỉ vì số tín chỉ đã đủ. Phải xử lý theo chính sách về hạn hoặc ngoại lệ có thẩm quyền; không tự lùi ngày hiệu lực.

SV03 cũng không được coi chắc chắn sẽ đạt sau phúc khảo. Chỉ kết quả phúc khảo chính thức và phép tính lại đúng quy tắc mới quyết định được tác động.

### 7.4. Đầu ra hoàn chỉnh từ đánh giá đến quyết định

Để khép kín tình huống, giả định An Bình chấp nhận bổ sung cho SV02 theo thẩm quyền. Quyết định có hiệu lực 14/07 được xác minh không trùng phân bổ, đáp ứng đúng 4 tín chỉ còn thiếu; điểm tích lũy tính lại là 2,20/4,00 và các điều kiện còn lại đã được xác nhận. SV03 chưa có kết luận phúc khảo, SV04 chưa bổ sung phần thiếu và SV06 chưa xác minh được chương trình. Đây là dữ kiện bổ sung của ví dụ, không phải suy đoán rằng hồ sơ đang chờ sẽ được duyệt.

**Gói danh sách trình duyệt mẫu:**

| Thành phần | Giá trị và căn cứ cần giữ |
|---|---|
| Phạm vi | AB-TN-2027-01; cơ sở AB-CS1; cử nhân CNTT chính quy; K23 và diện kéo dài được xác nhận |
| Chính sách | AB-TN-v1; chương trình CNTT-K23-v2 cho hồ sơ có căn cứ áp dụng; SV06 vẫn chờ xác minh |
| Bản gốc | DS-v1 chốt 18/07/2027; liên kết lần đánh giá DG-v1 và bằng chứng tương ứng |
| Bản thay thế để trình | DS-v2 liên kết DG-v2; giữ DS-v1 để đối chiếu, không dùng đồng thời hai bản làm căn cứ ban hành |
| Chênh lệch | SV02: 116 → 120 tín chỉ hợp lệ, điểm tích lũy 2,20; chuyển từ chưa đáp ứng sang sơ bộ đủ điều kiện sau xác minh |
| Căn cứ thay đổi | Quyết định công nhận có hiệu lực 14/07, ghi nhận 19/07; xác nhận cho phép bổ sung và kết quả phân bổ lại |
| Người xác nhận | Đơn vị quản lý tín chỉ xác nhận nguồn; đơn vị đào tạo xác nhận đánh giá; cấp có thẩm quyền duyệt DS-v2 |

**Kết quả xử lý từng hồ sơ khi kết thúc đợt trong kịch bản này:**

| Hồ sơ | Kết luận tại DS-v2 | Xử lý cuối đợt |
|---|---|---|
| SV01 | Đủ cấu trúc 122 tín chỉ, điểm 2,45; đủ các điều kiện đã xác nhận | Được phê duyệt, nằm trong quyết định mẫu AB-QD-2027-01 |
| SV02 | Đủ cấu trúc 120 tín chỉ sau bổ sung hợp lệ; điểm 2,20 | Được phê duyệt, nằm trong cùng quyết định mẫu, truy về DG-v2 |
| SV03 | Điểm hiện tại 1,96; phúc khảo chưa kết luận | Chưa được công nhận; giữ lý do, xử lý đợt sau nếu có căn cứ mới |
| SV04 | Chỉ 118 tín chỉ đáp ứng sau loại trùng phân bổ | Chưa được công nhận; thông báo yêu cầu còn thiếu, không dùng tổng thô 124 |
| SV05 | Không tiếp nhận hồ sơ mới vì đã có quyết định còn hiệu lực | Ghi nhận lý do không tiếp nhận; không tạo quyết định mới |
| SV06 | Chưa xác định chương trình áp dụng | Chưa kết luận đủ điều kiện; đơn vị đào tạo tiếp tục xác minh, không thay chương trình tự động |

Trước khi ban hành AB-QD-2027-01, cơ sở kiểm tra lại SV01 và SV02 chưa có quyết định còn hiệu lực cho cùng hồ sơ đào tạo ở đợt khác. Sau khi người có thẩm quyền ban hành, ghi số văn bản, hiệu lực và liên kết đúng hai hồ sơ thuộc DS-v2. Chỉ lúc này hai hồ sơ có trạng thái được công nhận; các dòng còn lại và DS-v1 vẫn tồn tại để truy vết. Chạy lại cùng yêu cầu ghi nhận quyết định không tạo thêm văn bản hoặc thêm lần công nhận. Việc trao bằng được xử lý ở quy trình riêng.

### 7.5. Vì sao chọn thiết kế này và cách nghiệm thu

1. **Tách tiếp nhận khỏi công nhận:** SV02 và SV06 có tên để rà soát nhưng chưa đạt ở lần đầu. Nếu dùng chung một cờ “Đạt”, người vận hành có thể xuất nhầm cả hai vào quyết định.
2. **Giữ hai thời điểm và chính sách:** hiệu lực 14/07 trả lời điều kiện đã hoàn thành trước hạn hay chưa; ghi nhận 19/07 cho biết vì sao DS-v1 chưa có bằng chứng. Cả hai đều cần để giải thích nhánh bổ sung muộn.
3. **Chốt danh sách bằng phiên bản:** DS-v2 cho người duyệt thấy chính xác chênh lệch của SV02 và không làm thay đổi nội dung đã xem ở DS-v1. Nếu quyết định công nhận có hiệu lực 17/07, nhánh bổ sung thông thường không đủ căn cứ vì đã qua hạn hoàn thành 15/07.
4. **Kiểm tra trùng tại điểm ban hành:** kiểm tra lúc tiếp nhận không ngăn được hai đợt cùng tiến hành. Kiểm tra lại và xử lý yêu cầu lặp bảo vệ tính duy nhất của công nhận cho cùng hồ sơ, không cấm người đó có văn bằng khác ở hồ sơ khác.

| Mã | Given: điều kiện đầu vào | When: sự kiện | Then: đầu ra nghiệm thu |
|---|---|---|---|
| AB-01 | SV02 đúng phạm vi, công nhận tín chỉ còn chờ | Tiếp nhận và đánh giá DG-v1 | Có trong danh sách; chỉ tính 116 tín chỉ và ghi vướng mắc, chưa kết luận đủ |
| AB-02 | DS-v1 đã chốt; bằng chứng SV02 hiệu lực 14/07, ghi nhận 19/07 và được cho phép bổ sung | Đánh giá lại phần bị ảnh hưởng | Tạo DG-v2, DS-v2 và chênh lệch; DS-v1 không đổi |
| AB-03 | Cùng dữ kiện nhưng quyết định hiệu lực 17/07 | Kiểm tra hạn hoàn thành | Không tự tính hợp lệ theo luồng thông thường; yêu cầu căn cứ ngoại lệ có thẩm quyền hoặc chuyển đợt sau |
| AB-04 | DS-v2 đã phê duyệt; SV01, SV02 không trùng quyết định | Ban hành quyết định mẫu | Chỉ hai hồ sơ được công nhận; các hồ sơ còn lại giữ lý do riêng |
| AB-05 | Một hồ sơ đã có quyết định còn hiệu lực ở đợt khác sau khi lập DS-v2 | Kiểm tra trước ban hành | Chặn công nhận trùng, báo người duyệt xử lý; không âm thầm xóa hồ sơ hoặc sửa văn bản đã duyệt |

## Lỗi thường gặp và cách sửa

### Lấy danh sách “sắp ra trường” làm danh sách đủ điều kiện

Danh sách dự kiến từ khóa hoặc số năm học chỉ là nguồn đề xuất. Sinh viên bảo lưu, chuyển chương trình, học kéo dài hoặc đã có quyết định tốt nghiệp cần được xử lý theo hồ sơ thực tế.

**Hệ quả:** đưa thẳng danh sách dự kiến vào quyết định có thể công nhận nhầm người chưa hoàn thành hoặc đã được công nhận ở hồ sơ đó.

**Cách sửa:** lưu nguồn đề xuất, kiểm tra phạm vi và tách trạng thái tiếp nhận khỏi kết luận.

### Chỉ kiểm tra tổng số tín chỉ

Sinh viên có thể đủ tổng nhưng thiếu học phần bắt buộc, vượt số tín chỉ được tính trong một nhóm hoặc dùng trùng tín chỉ công nhận.

**Hệ quả:** tổng thô 124 của SV04 che mất việc chỉ có 118 tín chỉ đáp ứng chương trình, dẫn đến kết luận đủ điều kiện sai.

**Cách sửa:** đối chiếu từng yêu cầu theo chương trình áp dụng trước khi tổng hợp; giải thích phần không được tính.

### Dùng bảng điểm “đang xem” để phê duyệt

Bảng điểm thay đổi theo kết quả nhập mới, trong khi danh sách trình duyệt cần giữ đúng bằng chứng tại thời điểm chốt.

**Hệ quả:** người ký xem một kết quả nhưng hệ thống ban hành theo kết quả khác; không còn tái lập được căn cứ đã duyệt.

**Cách sửa:** gắn danh sách với lần đánh giá và phiên bản bằng chứng. Chỉ cập nhật bằng phiên bản mới có kiểm soát.

### Nhập một trạng thái “nợ” cho mọi loại vướng mắc

“Nợ học phần”, “chờ kết quả”, “chưa xác minh chương trình” và “chưa có xác nhận nghĩa vụ” khác bản chất, người xử lý và cách gỡ.

**Hệ quả:** gộp chúng vào một cờ khiến hồ sơ bị chuyển sai đơn vị, hoặc bị loại khi thực ra chỉ thiếu xác nhận nguồn.

**Cách sửa:** phân loại vướng mắc và trách nhiệm. Tách tình trạng học thuật khỏi các bước xác nhận hành chính theo chính sách cơ sở đào tạo.

### Cho phép chuyên viên thay điểm ngay trên danh sách

Danh sách xét không phải nơi sửa nguồn điểm hoặc tự công nhận tín chỉ.

**Hệ quả:** sửa tại đây tạo hai kết quả không khớp giữa danh sách và hệ thống nguồn, vượt thẩm quyền và mất căn cứ công nhận.

**Cách sửa:** điều chỉnh qua quy trình nguồn có thẩm quyền; danh sách nhận sự kiện và đánh giá lại, lưu liên kết đến quyết định nguồn.

### Duyệt trùng qua hai đợt

Hai đợt có thể đều kiểm tra “chưa tốt nghiệp” trước khi một quyết định được ban hành.

**Hệ quả:** nếu không kiểm tra lại, cả hai đợt có thể tạo quyết định công nhận cho cùng hồ sơ đào tạo.

**Cách sửa:** kiểm soát quan hệ hồ sơ giữa các đợt và kiểm tra lại tại bước phê duyệt/ban hành. Một yêu cầu xử lý lặp không tạo quyết định thứ hai cho cùng đối tượng ngoài quy trình được phép.

## Checklist nghiệm thu

Các tiêu chí dưới đây cần được cụ thể hóa bằng cấu hình thật của cơ sở đào tạo:

- [ ] **Đúng phạm vi:** kiểm thử hồ sơ ngoài cơ sở, trình độ hoặc chương trình của đợt; hồ sơ không bị tự đưa vào danh sách và hệ thống trả lý do.
- [ ] **Đúng chương trình theo khóa:** kiểm thử cùng một học phần ở hai chương trình áp dụng khác nhau; hệ thống phân bổ theo đúng phiên bản, không dùng chương trình mới nhất cho cả hai.
- [ ] **Không trùng hồ sơ:** gửi lại cùng đề nghị hoặc nhập từ hai nguồn; chỉ tạo một hồ sơ trong đợt, vẫn truy được các nguồn.
- [ ] **Học lại và thi lại:** kiểm thử nhiều lần đăng ký, nhiều lần thi không làm nhân tín chỉ; điểm tích lũy tuân theo quy tắc chọn kết quả được cấu hình.
- [ ] **Chờ không phải đã đạt:** xác nhận tín chỉ đang xin công nhận, điểm chưa chốt và kết quả phúc khảo chưa ban hành không được tính như đã được xác nhận.
- [ ] **Không thiếu giả thành không đạt:** kiểm thử thiếu ánh xạ chương trình hoặc dữ liệu nguồn; hệ thống nêu rõ vướng mắc, không tự thay bằng 0 hay kết luận cuối cùng.
- [ ] **Phân bổ đúng:** đưa vào hồ sơ đủ tổng tín chỉ nhưng thiếu nhóm bắt buộc; hệ thống phát hiện thiếu và xử lý tín chỉ dùng trùng theo chính sách.
- [ ] **Kiểm soát mốc:** kiểm thử bằng chứng hiệu lực trước hạn nhưng nhập sau chốt chỉ được nhận qua luồng bổ sung được phép; bằng chứng sau hạn không tự hợp lệ.
- [ ] **Chốt có phiên bản:** thay dữ liệu nguồn; danh sách đã trình duyệt không đổi và hệ thống chỉ ra hồ sơ cần đánh giá lại.
- [ ] **Đúng thẩm quyền:** kiểm thử kết quả tự động không tự tạo quyết định; người chỉ có quyền sửa nguồn không phê duyệt được kết quả.
- [ ] **Chống trùng giữa đợt:** trước khi ban hành, kiểm tra quyết định hiện có và trạng thái xử lý liên quan ở đợt khác của cùng hồ sơ.
- [ ] **Truy vết và riêng tư:** kiểm thử người được phép truy được căn cứ; sinh viên chỉ xem hồ sơ mình và thông tin phù hợp, không thấy điểm hoặc nghĩa vụ chi tiết của người khác.

Chỉ số vận hành hữu ích gồm số hồ sơ tiếp nhận, số hồ sơ ngoài phạm vi, số chờ theo từng loại vướng mắc, số sơ bộ đủ điều kiện, số đã được phê duyệt và số có quyết định. Không gộp các con số này thành “số tốt nghiệp”.

## Bài thực hành

### Bài 1. Phân loại hồ sơ khi tiếp nhận

Đợt BT-TN-01 của cơ sở BT-CS1 chỉ nhận hồ sơ cử nhân CNTT chính quy K24, hạn nộp 10/06/2027. Quy tắc giả định cho phép tiếp nhận hồ sơ còn chờ kết quả để rà soát nhưng bắt buộc có đề nghị đúng hạn và chưa có quyết định công nhận còn hiệu lực cho chính hồ sơ đào tạo. Chưa xét ngưỡng tín chỉ ở bước này.

| Hồ sơ | Dữ kiện |
|---|---|
| H01 | Đúng phạm vi, nộp 09/06, đang chờ điểm một học phần, chưa có quyết định |
| H02 | CNTT K24 nhưng thuộc cơ sở BT-CS2, nộp 08/06, chưa có quyết định |
| H03 | Đúng phạm vi, nộp 09/06; hai nguồn gửi cùng mã hồ sơ đào tạo và cùng đề nghị |
| H04 | Đúng phạm vi, nộp 09/06, đã có quyết định công nhận còn hiệu lực cho hồ sơ đang đề nghị |

Lập bảng bốn dòng gồm quyết định tiếp nhận, số hồ sơ thực tế được tạo và lý do. Giải thích vì sao H01 không được gắn nhãn “đã tốt nghiệp” dù được tiếp nhận.

<details>
<summary>Đáp án Bài 1: bảng tiếp nhận và chống trùng</summary>

| Hồ sơ | Tiếp nhận | Số hồ sơ xét mới | Lý do |
|---|---|---:|---|
| H01 | Có | 1 | Đúng phạm vi, nộp đúng hạn; quy tắc cho phép rà soát khi chờ điểm |
| H02 | Không | 0 | Ngoài cơ sở của đợt, không có căn cứ ngoại lệ |
| H03 | Có, hợp nhất nguồn | 1 | Hai bản gửi cùng hồ sơ và đề nghị, không phải hai đối tượng xét |
| H04 | Không tạo hồ sơ xét mới | 0 | Đã có quyết định còn hiệu lực cho chính hồ sơ; lưu lý do thay vì xóa lịch sử |

H01 chỉ vượt cổng tiếp nhận. Điểm đang chờ chưa phải kết quả được công nhận; cần đánh giá điều kiện rồi phê duyệt và ban hành quyết định theo thẩm quyền. H03 phải giữ liên kết cả hai nguồn để giải thích việc hợp nhất, không tạo hai dòng rồi duyệt cả hai.

</details>

### Bài 2. Phân bổ kết quả học lại vào hồ sơ xét

Tiếp tục dùng đợt AB-TN-2027-01 và chính sách giả định tại mục 7. Hồ sơ SV07 thuộc CNTT-K23-v2, đã nộp đề nghị đúng hạn, chưa có quyết định tốt nghiệp và không có vướng mắc khác.

Dữ kiện tại lần chốt đầu:

- 116 tín chỉ khác đã được xác nhận, phân bổ hợp lệ và không bao gồm học phần CSDL.
- CSDL là học phần bắt buộc 4 tín chỉ.
- R-24011 là lần đăng ký CSDL trước đây, có hai lần thi và kết quả học phần đã chốt là không đạt.
- R-26015 là lần học lại CSDL, có kết quả học phần đã chốt là đạt trước hạn hoàn thành điều kiện. Điểm tích lũy sau khi áp dụng đúng quy tắc học lại là 2,10/4,00.
- Một đề nghị công nhận 4 tín chỉ khác đang chờ xử lý, nhưng đề nghị này cũng ánh xạ vào chính yêu cầu CSDL.
- Một lớp tự chọn 3 tín chỉ chỉ mới có SV07 trong danh sách chờ, chưa có đăng ký được xác nhận.
- Ngày 19/07, có yêu cầu của chuyên viên đổi SV07 sang chương trình CNTT-K24-v1 vì “đó là bản mới nhất”, nhưng không có quyết định chuyển chương trình.

Hãy trả lời:

1. SV07 có được tiếp nhận vào danh sách không?
2. Cần tính bao nhiêu tín chỉ đáp ứng chương trình từ các dữ kiện trên? Vì sao không cộng từng lần thi hoặc đề nghị công nhận?
3. Danh sách chờ tự chọn có ảnh hưởng gì đến tổng tín chỉ hoàn thành?
4. Có nên đổi chương trình theo yêu cầu ngày 19/07 không?
5. Với các giả định đã cho, kết luận sơ bộ và trạng thái quyết định chính thức khác nhau thế nào?
6. Nếu sau chốt xuất hiện quyết định điều chỉnh làm kết quả CSDL không còn đạt, cần làm gì trước khi tiếp tục trình duyệt?

<details>
<summary>Đáp án Bài 2: tiếp nhận, phân bổ và xử lý thay đổi</summary>

1. Có. SV07 đúng phạm vi, nộp đúng hạn và không có quyết định tốt nghiệp hiện hữu cho cùng hồ sơ.
2. 120 tín chỉ đáp ứng chương trình: 116 + 4 từ kết quả CSDL hợp lệ của lần học lại. Lần học không đạt và các lần thi không sinh thêm tín chỉ. Đề nghị công nhận chưa duyệt không được tính; nếu sau này được duyệt cho cùng yêu cầu, cũng không tự cộng thêm 4 tín chỉ.
3. Không cộng 3 tín chỉ. Danh sách chờ chưa phải đăng ký hợp lệ, càng chưa phải kết quả hoàn thành.
4. Không. Phải giữ chương trình áp dụng có căn cứ cho SV07; bản mới nhất không phải căn cứ chuyển chương trình.
5. Với dữ kiện và giả định của bài, SV07 sơ bộ đủ điều kiện theo bộ quy tắc ví dụ. Chưa được gọi là đã tốt nghiệp khi chưa có quyết định hợp lệ.
6. Xác minh quyết định điều chỉnh và hiệu lực, đánh dấu ảnh hưởng đến lần đánh giá, áp dụng luồng thay đổi sau chốt. Nếu được cập nhật, tạo lần đánh giá và phiên bản danh sách mới rồi trình lại theo thẩm quyền; không sửa âm thầm bản đã chốt hoặc tự thu hồi kết quả nguồn.

</details>

### Bài 3. Xử lý hai loại bổ sung sau chốt

Đợt BS-TN-02 dùng quy tắc giả định: hạn hoàn thành điều kiện 15/08/2027, chốt DS-v1 ngày 18/08; bằng chứng nhập sau chốt chỉ được xem xét nếu hiệu lực trước hoặc đúng hạn và cấp có thẩm quyền cho phép bổ sung. DS-v1 được lưu bất biến. Hai hồ sơ độc lập đều thiếu 4 tín chỉ đúng phần còn lại, đã đủ mọi điều kiện khác:

- H11 có quyết định công nhận 4 tín chỉ hiệu lực 14/08, ghi nhận 19/08; đã có chấp thuận bổ sung.
- H12 có quyết định công nhận 4 tín chỉ hiệu lực 17/08, ghi nhận 19/08; không có quyết định ngoại lệ về hạn.

Lập bảng xử lý cho từng hồ sơ gồm khả năng cập nhật trong đợt, bằng chứng phải giữ, phiên bản cần tạo và kết luận trước ban hành. Viết hai tiêu chí Given–When–Then cho hai nhánh; không tự lùi ngày hiệu lực.

<details>
<summary>Đáp án Bài 3: bổ sung được phép và bằng chứng quá hạn</summary>

| Hồ sơ | Xử lý | Đầu ra |
|---|---|---|
| H11 | Được đánh giá lại vì hiệu lực đúng hạn và đã được cho phép bổ sung | Giữ quyết định, hai thời điểm và chấp thuận; tạo DG-v2, DS-v2 liên kết DS-v1; sau xác minh phân bổ không trùng, kết luận sơ bộ đủ, trình lại trước ban hành |
| H12 | Không tự nhận theo luồng bổ sung thông thường | Giữ lý do hiệu lực sau hạn; tiếp tục trạng thái chưa đáp ứng trong đợt này hoặc chuyển đợt sau theo quy trình; không nâng thành đủ chỉ vì nhập cùng ngày với H11 |

- **H11:** Given DS-v1 đã chốt và quyết định hiệu lực 14/08 được cho phép bổ sung, When xác minh đủ 4 tín chỉ đúng cấu trúc và các điều kiện còn lại, Then tạo đánh giá/danh sách mới với chênh lệch, DS-v1 không đổi và chưa tự ban hành quyết định.
- **H12:** Given hạn 15/08 nhưng quyết định hiệu lực 17/08, không có ngoại lệ, When nhận bằng chứng 19/08, Then ghi nhận bằng chứng và lý do quá hạn, không kết luận đủ theo luồng thông thường.

Hai ngày ghi nhận giống nhau không làm hai hồ sơ tương đương: ngày hiệu lực trả lời điều kiện đã hoàn thành đúng hạn hay chưa. Bản DS-v2 chỉ có giá trị trình duyệt theo quy trình; không dùng cùng lúc DS-v1 và DS-v2 để ban hành hai quyết định.

</details>

### Bài 4. Thiết kế chống công nhận trùng giữa hai đợt

Hai đợt D1 và D2 cùng tiếp nhận hồ sơ đào tạo F21 của sinh viên S21 theo chính sách giả định cho phép xuất hiện ở giai đoạn dự kiến. DS-D1-v1 và DS-D2-v1 đều đã được rà soát đủ điều kiện. Lúc D1 kiểm tra ban hành chưa có quyết định; D1 sau đó ghi nhận quyết định QD-D1 có hiệu lực. D2 vẫn đang giữ ảnh dữ liệu trước đó. Một yêu cầu ghi nhận lại QD-D1 được gửi thêm lần nữa do người vận hành chưa thấy phản hồi.

Thiết kế luồng tại điểm ban hành để (a) D2 không công nhận trùng F21, (b) yêu cầu lặp không tạo quyết định mới, (c) lịch sử cả hai danh sách được giữ. Đưa ra các trường cần lưu và ba tiêu chí Given–When–Then. Không mở rộng việc chặn sang một hồ sơ đào tạo F22 độc lập của cùng S21.

<details>
<summary>Đáp án Bài 4: kiểm tra tại điểm ban hành và yêu cầu lặp</summary>

Luồng phải kiểm tra lại căn cứ công nhận còn hiệu lực cho **F21**, không chỉ đọc cờ trên ảnh DS-D2-v1. Việc xác nhận chưa trùng và ghi nhận quyết định phải có cơ chế bảo đảm không để hai yêu cầu cùng vượt kiểm tra rồi cùng công nhận. Nếu không hoàn tất được bước kiểm soát này thì chưa ban hành tiếp, chuyển xác minh trạng thái; không suy ra thất bại chỉ từ việc chưa nhận phản hồi.

Các thông tin cần giữ: mã hồ sơ đào tạo F21, mã đợt, phiên bản danh sách, quyết định và hiệu lực, thời điểm kiểm tra cuối, người/thẩm quyền xử lý, định danh yêu cầu ghi nhận, kết quả yêu cầu, lý do dừng D2 và liên kết QD-D1. Không xóa DS-D2-v1; ghi rõ hồ sơ không đi vào quyết định mới vì đã được công nhận ở D1. QD-D1 gửi lại cùng định danh yêu cầu phải trả kết quả đã ghi nhận, không sinh thêm quyết định.

1. **Đã công nhận ở đợt khác:** Given QD-D1 còn hiệu lực cho F21, When D2 kiểm tra trước ban hành, Then chặn công nhận trùng, báo lý do và giữ DS-D2-v1 để truy vết.
2. **Gửi lặp:** Given yêu cầu ghi nhận QD-D1 đã thành công, When nhận lại chính yêu cầu đó, Then trả về kết quả cũ và chỉ có một lần công nhận F21.
3. **Cùng người, khác hồ sơ:** Given S21 có F22 độc lập chưa có quyết định và đủ điều kiện riêng, When xét F22, Then đánh giá theo chính hồ sơ đó, không chặn chỉ vì S21 đã tốt nghiệp F21.

Đây là thiết kế nghiệp vụ cần bảo đảm; cách triển khai khóa hoặc ràng buộc lưu trữ thuộc thiết kế hệ thống, không thay thế việc xác minh phạm vi quyết định và thẩm quyền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một đợt xét phải lưu chính sách và chương trình áp dụng thay vì luôn dùng cấu hình mới nhất?
2. Khác biệt giữa “không thỏa mãn” và “chờ xác minh” là gì khi không tìm thấy chương trình áp dụng?
3. Tại sao danh sách đã chốt cần liên kết một lần đánh giá cụ thể, không chỉ giữ mã sinh viên?
4. Vì sao quyền sửa dữ liệu điểm không nên tự bao gồm quyền phê duyệt tốt nghiệp?
5. Kết thúc đợt có đồng nghĩa mọi hồ sơ trong đợt đã được công nhận hoặc đã nhận bằng không?
6. Có cần giữ hồ sơ không được tiếp nhận và lý do, hay xóa để danh sách chỉ còn hồ sơ đạt?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra</summary>

1. **Giữ đúng căn cứ theo đối tượng và thời điểm.** Cấu hình mới có thể không áp dụng cho khóa hoặc hồ sơ đang xét; đổi ngầm làm kết quả không tái lập được. Thay đổi hợp lệ cần căn cứ và lần đánh giá mới.
2. **Chưa xác định căn cứ không phải bằng chứng đã không đạt.** Thiếu chương trình áp dụng khiến hệ thống chưa biết bộ yêu cầu cần kiểm tra; phải chuyển xác minh, không tự gán điểm 0 hoặc lấy chương trình gần nhất.
3. **Lần đánh giá giữ mốc dữ liệu, quy tắc và kết quả thành phần.** Chỉ có mã sinh viên không chỉ ra kết quả nào người duyệt đã xem, nhất là khi phúc khảo hoặc công nhận tín chỉ thay đổi sau chốt.
4. **Đó là hai trách nhiệm khác nhau.** Quyền sửa nguồn bảo đảm dữ liệu đúng; phê duyệt xác nhận đủ căn cứ theo thẩm quyền. Gộp hai quyền dễ cho phép người sửa tự hợp thức hóa kết luận của mình mà thiếu kiểm soát.
5. **Không.** Đợt có thể khép lại với hồ sơ chưa đủ, chờ hoặc ngoài phạm vi; quyết định chỉ công nhận tập con đủ căn cứ. Việc cấp/trao bằng còn là quy trình riêng, không được suy từ việc đóng đợt.
6. **Giữ lý do và dấu vết tiếp nhận phù hợp quyền truy cập.** Nếu xóa, cơ sở không giải thích được đề nghị đã đi đâu hoặc vì sao không xét. Tuy nhiên không công khai toàn bộ điểm và nghĩa vụ của người bị loại cho người khác.

</details>

## 11. Điểm cần nhớ

Đợt xét tốt nghiệp là một phạm vi xử lý có thời hạn, chính sách và thẩm quyền. Danh sách sinh viên được xét là danh sách **hồ sơ cần xem xét**, không phải mặc nhiên là danh sách đã tốt nghiệp.

Một kết luận đáng tin cậy phải gắn với đúng hồ sơ đào tạo, chương trình áp dụng cho khóa, bằng chứng hợp lệ, mốc dữ liệu và phiên bản chính sách. Khi điểm, phúc khảo hoặc công nhận tín chỉ thay đổi, điều cần quản lý không chỉ là một cờ kết quả mà còn là phiên bản danh sách và căn cứ phê duyệt.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 56/2026/TT-BGDĐT, Ban hành Quy chế đào tạo trình độ đại học.** Tra cứu quy chế đào tạo và phần xét, công nhận tốt nghiệp khi xác định căn cứ cho đợt; kiểm tra phạm vi, hiệu lực và điều khoản áp dụng với khóa cụ thể trước khi chuyển thành quy tắc hệ thống. [Văn bản trên Cổng Thông tin điện tử Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **Bộ Giáo dục và Đào tạo — Thông tư 10/2026/TT-BGDĐT, Ban hành Quy chế văn bằng, chứng chỉ của hệ thống giáo dục quốc dân.** Tra cứu quy trình và trách nhiệm quản lý văn bằng ở đầu ra sau công nhận; dùng để phân biệt quyết định tốt nghiệp với việc quản lý, cấp văn bằng, không lấy thao tác trao bằng thay cổng đánh giá điều kiện. [Văn bản trên Cổng Thông tin điện tử Chính phủ](https://vanban.chinhphu.vn/?docid=217140&pageid=27160).
3. **European Commission — ECTS Users' Guide 2015.** Tra cứu tích lũy, công nhận tín chỉ và tài liệu kết quả học tập để đối chiếu cách giữ bằng chứng hoàn thành chương trình; đây là tài liệu tham khảo của EHEA, không phải căn cứ áp dụng ngưỡng ECTS thay cho quy chế Việt Nam. [Trang tài liệu chính thức](https://education.ec.europa.eu/document/ects-users-guide-2015).

Các nguồn pháp quy cần được đối chiếu cùng văn bản sửa đổi, chuyển tiếp và quy chế chính thức của cơ sở đào tạo cho đúng hồ sơ. Ngưỡng 120 tín chỉ, 2,00/4,00 và các hạn của An Bình trong bài vẫn chỉ là giả định để luyện phân tích, không phải kết luận pháp lý rút ra từ danh sách nguồn.
