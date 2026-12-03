# Compliance mapping

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích compliance mapping và vai trò của hoạt động này trong quản trị, rủi ro và tuân thủ (GRC).
- Phân biệt nghĩa vụ tuân thủ, yêu cầu kiểm soát, kiểm soát nội bộ, bằng chứng và kết luận tuân thủ.
- Chuyển yêu cầu từ pháp luật, quy định, hợp đồng, chính sách và khuôn khổ tiêu chuẩn thành các yêu cầu có thể quản lý.
- Xây dựng danh mục nghĩa vụ và ma trận ánh xạ nhiều chiều giữa yêu cầu, mục tiêu kiểm soát, kiểm soát và bằng chứng.
- Đánh giá mức độ bao phủ, khoảng trống, tính tương đương và giới hạn của crosswalk.
- Xác định chủ sở hữu, phạm vi áp dụng, tần suất và bằng chứng cần thiết cho từng kiểm soát.
- Sử dụng công cụ GRC và tự động hóa để duy trì mapping, theo dõi thay đổi và hỗ trợ báo cáo.
- Thiết lập quy trình rà soát, phê duyệt và quản lý phiên bản để bảo đảm mapping có thể kiểm chứng.

## 1. Compliance mapping là gì?

**Compliance mapping** (ánh xạ tuân thủ) là quá trình liên kết các nghĩa vụ và yêu cầu tuân thủ với mục tiêu kiểm soát, chính sách, quy trình, biện pháp kiểm soát, chủ sở hữu và bằng chứng mà tổ chức sử dụng để đáp ứng các yêu cầu đó. Mapping giúp tổ chức biết một yêu cầu đến từ đâu, áp dụng cho hoạt động nào, được đáp ứng bằng kiểm soát nào, ai chịu trách nhiệm và cần bằng chứng gì để chứng minh.

Một tổ chức thường phải đáp ứng nhiều nguồn yêu cầu: pháp luật, quy định của cơ quan quản lý, điều khoản hợp đồng, cam kết với khách hàng, chính sách nội bộ, tiêu chuẩn ngành và khuôn khổ quản trị. Các nguồn này có thể sử dụng thuật ngữ khác nhau nhưng cùng yêu cầu một kết quả kiểm soát, chẳng hạn giới hạn quyền truy cập, bảo vệ dữ liệu, quản lý thay đổi hoặc lưu giữ nhật ký. Nếu quản lý từng nguồn riêng rẽ, tổ chức dễ tạo nhiều kiểm soát trùng lặp, yêu cầu bằng chứng lặp lại và bỏ sót những nghĩa vụ chỉ xuất hiện trong một nguồn.

Compliance mapping tạo mối liên hệ có thể truy vết giữa các nguồn yêu cầu và hoạt động thực tế. Ví dụ, một yêu cầu trong hợp đồng khách hàng quy định phải rà soát quyền truy cập định kỳ; chính sách IAM quy định chủ sở hữu hệ thống phải xác nhận quyền; quy trình access review mô tả cách thực hiện; hệ thống IAM lưu kết quả rà soát và ticket thu hồi quyền. Mapping liên kết các phần này để người quản trị và kiểm toán viên có thể kiểm tra yêu cầu đã được chuyển thành kiểm soát và bằng chứng như thế nào.

Mapping không tự chứng minh tổ chức tuân thủ. Một yêu cầu được liên kết với một kiểm soát trong bảng tính vẫn có thể chưa được triển khai, không bao phủ đúng phạm vi hoặc không hoạt động hiệu quả. Kết luận tuân thủ cần dựa trên phạm vi áp dụng, thiết kế kiểm soát, bằng chứng vận hành và đánh giá phù hợp.

## 2. Vì sao cần compliance mapping?

Khi số lượng nghĩa vụ tăng, tổ chức cần một cách nhìn thống nhất để điều phối trách nhiệm và nguồn lực. Mapping giúp:

- **Tạo khả năng truy vết:** từ nguồn nghĩa vụ đến kiểm soát, chủ sở hữu, bằng chứng và kết quả đánh giá.
- **Giảm trùng lặp:** nhận diện các yêu cầu khác nhau có thể được hỗ trợ bởi cùng một kiểm soát.
- **Phát hiện khoảng trống:** tìm yêu cầu chưa có kiểm soát, kiểm soát chưa có chủ sở hữu hoặc chưa có bằng chứng.
- **Ưu tiên xử lý:** tập trung vào nghĩa vụ có tác động cao, thời hạn gần hoặc khoảng trống nghiêm trọng.
- **Hỗ trợ kiểm toán:** cung cấp cấu trúc để truy xuất hồ sơ và giải thích cách tổ chức đáp ứng yêu cầu.
- **Tăng hiệu quả báo cáo:** tổng hợp tình trạng theo luật, hợp đồng, khuôn khổ, đơn vị hoặc chủ sở hữu.
- **Hỗ trợ thay đổi:** đánh giá tác động khi có luật mới, hợp đồng mới, thay đổi dịch vụ hoặc cập nhật tiêu chuẩn.
- **Tăng hiệu quả tự động hóa:** tái sử dụng dữ liệu kiểm soát và bằng chứng cho nhiều hoạt động giám sát.
- **Làm rõ trách nhiệm:** xác định ai diễn giải nghĩa vụ, ai thiết kế kiểm soát, ai vận hành và ai xác nhận.

Nếu thiếu mapping, mỗi cuộc kiểm toán có thể yêu cầu cùng một bằng chứng theo cách khác nhau; các đơn vị có thể hiểu cùng một yêu cầu theo nhiều cách; và lãnh đạo khó biết một thay đổi pháp lý ảnh hưởng đến hệ thống, quy trình hoặc kiểm soát nào.

## 3. Các khái niệm nền tảng

### 3.1. Nguồn yêu cầu (authority/source)

Nguồn yêu cầu là tài liệu hoặc căn cứ tạo ra nghĩa vụ mà tổ chức cần xem xét. Nguồn có thể là luật, nghị định, thông tư, quyết định, quy định ngành, hợp đồng, phụ lục bảo mật, chính sách nội bộ hoặc khuôn khổ tiêu chuẩn được tổ chức cam kết áp dụng.

Mỗi nguồn cần có thông tin định danh, phiên bản, ngày hiệu lực, phạm vi, chủ sở hữu và cách xác định tính áp dụng. Không nên chỉ ghi tên tài liệu mà không lưu điều khoản, mục hoặc đoạn cụ thể tạo ra yêu cầu.

### 3.2. Nghĩa vụ (obligation)

Nghĩa vụ mô tả điều tổ chức phải làm, phải tránh, phải duy trì hoặc phải chứng minh. Ví dụ: giới hạn quyền truy cập dữ liệu, thông báo sự cố trong thời hạn áp dụng, lưu hồ sơ trong khoảng thời gian xác định hoặc đánh giá nhà cung cấp trước khi sử dụng.

Một điều khoản nguồn có thể chứa nhiều nghĩa vụ. Ngược lại, một nghĩa vụ có thể được diễn đạt ở nhiều nguồn khác nhau.

### 3.3. Yêu cầu kiểm soát (control requirement)

Yêu cầu kiểm soát diễn giải nghĩa vụ thành kết quả bảo vệ hoặc hoạt động cần có. Ví dụ, từ yêu cầu “chỉ người được phép mới được truy cập dữ liệu”, tổ chức có thể xác định yêu cầu kiểm soát về phê duyệt quyền, phân quyền theo vai trò, rà soát quyền định kỳ và thu hồi quyền khi không còn nhu cầu.

### 3.4. Mục tiêu kiểm soát (control objective)

Mục tiêu kiểm soát mô tả kết quả mà tổ chức muốn đạt được, chẳng hạn chỉ cấp quyền theo nhu cầu công việc và duy trì khả năng truy vết mọi thay đổi quyền. Mục tiêu giúp liên kết nhiều yêu cầu có cùng kết quả cần đạt.

### 3.5. Kiểm soát (control)

Kiểm soát là chính sách, quy trình, cấu hình kỹ thuật hoặc hoạt động quản trị được thiết kế để thay đổi khả năng xảy ra hoặc tác động của rủi ro, đồng thời hỗ trợ đáp ứng yêu cầu. Kiểm soát cần có mục đích, phạm vi, chủ sở hữu, người thực hiện, tần suất và tiêu chí hiệu lực.

### 3.6. Bằng chứng (evidence)

Bằng chứng là thông tin có thể kiểm tra để xác nhận kiểm soát đã được thiết kế, triển khai hoặc vận hành. Ví dụ: phê duyệt quyền, báo cáo access review, log hệ thống, biên bản diễn tập, hồ sơ đánh giá nhà cung cấp hoặc kết quả kiểm tra cấu hình.

### 3.7. Mapping và assurance

Mapping mô tả mối liên hệ giữa yêu cầu và kiểm soát. Assurance là hoạt động đánh giá mức độ tin cậy rằng kiểm soát được thiết kế và vận hành hiệu quả. Mapping hỗ trợ assurance bằng cách chỉ ra cần kiểm tra điều gì và bằng chứng nằm ở đâu, nhưng không thay thế việc kiểm tra.

## 4. Phân biệt compliance mapping với các hoạt động liên quan

| Hoạt động | Trọng tâm | Quan hệ với compliance mapping |
|---|---|---|
| Legal/regulatory inventory | Nhận diện nguồn luật và nghĩa vụ áp dụng | Cung cấp đầu vào cho mapping |
| Regulatory interpretation | Diễn giải yêu cầu và xác định phạm vi áp dụng | Là cơ sở để tạo nghĩa vụ chính xác |
| Control framework | Tổ chức mục tiêu và kiểm soát theo chủ đề | Cung cấp cấu trúc kiểm soát để ánh xạ |
| Control assessment | Đánh giá thiết kế và vận hành kiểm soát | Kiểm tra kiểm soát được mapping có hiệu lực không |
| Gap assessment | Xác định yêu cầu hoặc kiểm soát chưa được đáp ứng | Sử dụng mapping để tìm khoảng trống |
| Audit | Đánh giá độc lập theo phạm vi và tiêu chí xác định | Dùng mapping để truy vết và chọn mẫu |
| Certification/attestation | Đưa ra kết luận theo một chương trình hoặc tiêu chí cụ thể | Mapping hỗ trợ chuẩn bị nhưng không bảo đảm đạt chứng nhận |
| Policy management | Xây dựng và duy trì chính sách nội bộ | Chuyển nghĩa vụ thành quy định nội bộ |
| Risk assessment | Đánh giá khả năng và tác động của kịch bản rủi ro | Ưu tiên xử lý khoảng trống mapping theo rủi ro |

## 5. Phạm vi và nguyên tắc mapping

### 5.1. Xác định phạm vi tổ chức

Trước khi ánh xạ, cần xác định pháp nhân, đơn vị, địa điểm, dịch vụ, hệ thống, dữ liệu và quy trình thuộc phạm vi. Một yêu cầu có thể áp dụng cho toàn tổ chức hoặc chỉ cho một hoạt động cụ thể. Nếu phạm vi không rõ, kết quả mapping có thể phóng đại hoặc bỏ sót nghĩa vụ.

### 5.2. Xác định phạm vi nghĩa vụ

Không phải mọi điều khoản trong một văn bản đều áp dụng cho mọi tổ chức. Cần xác định điều kiện áp dụng, đối tượng, hoạt động, ngưỡng, loại dữ liệu, vai trò pháp lý và thời điểm hiệu lực. Với điểm chưa rõ, cần ghi nhận giả định và chuyển cho người có chuyên môn pháp lý/tuân thủ xác nhận.

### 5.3. Giữ nguyên nguồn gốc

Mapping phải lưu tham chiếu đến điều khoản hoặc đoạn nguồn. Khi diễn giải thành nghĩa vụ nội bộ, cần giữ mối liên hệ với văn bản gốc để người rà soát có thể kiểm tra ngữ cảnh và cách hiểu.

### 5.4. Phân biệt yêu cầu bắt buộc và thông lệ

Yêu cầu pháp lý, nghĩa vụ hợp đồng, cam kết chứng nhận và thông lệ tốt không có cùng tính chất. Cần ghi rõ loại nguồn và mức độ ràng buộc. Không nên trình bày một khuyến nghị của khuôn khổ tự nguyện như nghĩa vụ pháp luật.

### 5.5. Mapping dựa trên kết quả, không chỉ từ khóa

Hai điều khoản có cùng từ “access” chưa chắc yêu cầu cùng một kiểm soát. Cần so sánh mục đích, đối tượng, phạm vi, tần suất, điều kiện và bằng chứng. Tìm kiếm từ khóa chỉ giúp phát hiện ứng viên; người có chuyên môn phải xác nhận mối liên hệ.

### 5.6. Nhiều chiều và có thể truy vết

Một nghĩa vụ có thể liên kết với nhiều kiểm soát; một kiểm soát có thể hỗ trợ nhiều nghĩa vụ. Mapping cần biểu diễn được quan hệ nhiều-nhiều và lý do của từng liên kết.

### 5.7. Không suy diễn tuân thủ từ số lượng liên kết

Một yêu cầu có thể được liên kết với một kiểm soát nhưng kiểm soát không đủ phạm vi hoặc không hoạt động. Chất lượng mapping phụ thuộc vào mức độ phù hợp và bằng chứng, không phụ thuộc số dòng trong ma trận.

## 6. Các loại nguồn cần ánh xạ

Tổ chức cần xác định các nhóm nguồn liên quan đến hoạt động của mình. Danh mục dưới đây mang tính tham khảo:

| Nhóm nguồn | Ví dụ | Thông tin cần quản lý |
|---|---|---|
| Pháp luật | Luật, nghị định, thông tư và văn bản hướng dẫn | Điều khoản, ngày hiệu lực, đối tượng và điều kiện áp dụng |
| Quy định ngành | Quy định của cơ quan quản lý hoặc yêu cầu chuyên ngành | Phạm vi ngành, giấy phép, thời hạn và cơ chế giám sát |
| Hợp đồng | Hợp đồng khách hàng, DPA, SLA, NDA và phụ lục bảo mật | Điều khoản, bên chịu trách nhiệm, thời hạn và chế tài |
| Chính sách nội bộ | Chính sách an toàn thông tin, dữ liệu, IAM và liên tục kinh doanh | Chủ sở hữu, phiên bản, phạm vi và ngày phê duyệt |
| Tiêu chuẩn | Tiêu chuẩn kỹ thuật hoặc quản lý được tổ chức lựa chọn | Phiên bản, phạm vi chứng nhận hoặc tuyên bố áp dụng |
| Khuôn khổ | Framework quản trị, rủi ro, an ninh hoặc quyền riêng tư | Control ID, mục tiêu, hướng dẫn áp dụng |
| Cam kết khách hàng | Bảng hỏi bảo mật, cam kết dịch vụ hoặc yêu cầu kiểm soát | Khách hàng, dịch vụ, thời hạn và bằng chứng |
| Yêu cầu nội bộ khác | Quyết định lãnh đạo, quy tắc tập đoàn, yêu cầu kiểm toán | Cấp phê duyệt, hiệu lực và đơn vị áp dụng |

Một nguồn có thể có nhiều phiên bản. Cần xác định phiên bản đang áp dụng, phiên bản sắp có hiệu lực và phiên bản đã hết hiệu lực nhưng vẫn cần lưu để giải thích quyết định trong quá khứ.

## 7. Chuẩn hóa yêu cầu trước khi mapping

Các nguồn thường dùng ngôn ngữ khác nhau. Trước khi liên kết với kiểm soát, cần chuyển điều khoản thành yêu cầu rõ ràng, không làm mất nghĩa vụ gốc.

### 7.1. Tách điều khoản thành nghĩa vụ nguyên tử

Một điều khoản có thể chứa nhiều hành động. Ví dụ, một yêu cầu có thể đồng thời quy định giới hạn quyền, ghi nhật ký, rà soát định kỳ và thu hồi quyền. Nếu lưu thành một dòng duy nhất, tổ chức khó xác định phần nào đã được đáp ứng.

Nên tách thành các nghĩa vụ nhỏ có thể đánh giá riêng, nhưng giữ liên kết với điều khoản gốc. Mỗi nghĩa vụ cần có một chủ thể, hành động, đối tượng và điều kiện đủ rõ để kiểm tra.

### 7.2. Cấu trúc diễn giải nghĩa vụ

Có thể dùng mẫu:

**[Chủ thể chịu trách nhiệm] phải [hành động hoặc kết quả] đối với [đối tượng/phạm vi] trong [điều kiện/tần suất/thời hạn], và lưu [bằng chứng] khi [điều kiện kích hoạt].**

Ví dụ minh họa:

“Chủ sở hữu hệ thống phải rà soát quyền truy cập của người dùng có quyền nhạy cảm theo chu kỳ đã phê duyệt, thu hồi quyền không còn phù hợp và lưu kết quả rà soát cùng bằng chứng xử lý.”

Đây là cách diễn giải kiểm soát nội bộ để quản lý; khi áp dụng vào một văn bản cụ thể, cần giữ đúng nội dung và điều kiện trong nguồn gốc.

### 7.3. Ghi nhận mức độ chắc chắn

Khi diễn giải chưa rõ, đánh dấu trạng thái như “cần xác nhận pháp lý”, “đang chờ chủ sở hữu nghiệp vụ” hoặc “đã được phê duyệt”. Không biến một giả định thành nghĩa vụ đã xác định.

### 7.4. Lưu cả văn bản nguồn và diễn giải

Nên lưu trích dẫn điều khoản, bản diễn giải, người diễn giải, ngày diễn giải, người phê duyệt và ghi chú về ngữ cảnh. Không chỉ lưu câu diễn giải rút gọn vì có thể làm mất điều kiện hoặc ngoại lệ của văn bản gốc.

## 8. Mô hình dữ liệu cho compliance mapping

Một mô hình mapping cần đủ thông tin để quản lý nguồn, nghĩa vụ, kiểm soát, bằng chứng và kết quả đánh giá. Không nhất thiết phải dùng công cụ GRC chuyên dụng; có thể bắt đầu bằng kho dữ liệu có cấu trúc, miễn là định danh và quan hệ được quản lý rõ.

### 8.1. Các thực thể chính

| Thực thể | Thuộc tính gợi ý |
|---|---|
| Authority/Source | Mã nguồn, tên, loại nguồn, cơ quan/bên ban hành, phiên bản, ngày hiệu lực, trạng thái |
| Source Clause | Mã điều khoản, tham chiếu chương/mục, văn bản gốc, vị trí, điều kiện áp dụng |
| Obligation | Mã nghĩa vụ, nội dung chuẩn hóa, chủ thể, hành động, phạm vi, thời hạn, mức ràng buộc |
| Control Objective | Mã mục tiêu, kết quả mong muốn, chủ đề, rủi ro cần xử lý |
| Control | Mã kiểm soát, mô tả, loại, phạm vi, chủ sở hữu, người thực hiện, tần suất |
| Mapping Relationship | Mã nghĩa vụ, mã kiểm soát, kiểu quan hệ, mức độ bao phủ, lý do, người xác nhận |
| Evidence | Mã bằng chứng, nguồn, kỳ, thời điểm, người cung cấp, vị trí lưu, trạng thái |
| Assessment | Phạm vi đánh giá, tiêu chí, kết quả thiết kế/vận hành, phát hiện, người đánh giá |
| Gap/Issue | Mã khoảng trống, yêu cầu liên quan, mức độ, nguyên nhân, hành động, thời hạn |
| Exception | Mã ngoại lệ, lý do, phạm vi, kiểm soát bù đắp, người phê duyệt, ngày hết hạn |
| Owner | Vai trò hoặc đơn vị chịu trách nhiệm cho từng thực thể |

### 8.2. Quan hệ nhiều-nhiều

Một nghĩa vụ có thể được đáp ứng bởi nhiều kiểm soát, chẳng hạn quản lý quyền truy cập cần cả phê duyệt, xác thực, rà soát và giám sát. Một kiểm soát rà soát quyền có thể đồng thời hỗ trợ nhiều nghĩa vụ từ luật, hợp đồng và chính sách.

Do đó, không nên thiết kế mô hình chỉ cho phép một điều khoản tương ứng với một kiểm soát. Cần có thực thể mapping riêng để lưu quan hệ và đặc tính của từng liên kết.

### 8.3. Ví dụ cấu trúc dữ liệu

~~~yaml
obligation:
  id: OBL-IAM-004
  source_id: SRC-CONTRACT-021
  clause_ref: "Appendix B, section 4.2"
  statement: "Rà soát quyền truy cập nhạy cảm theo chu kỳ đã thỏa thuận"
  scope:
    service: "Customer platform"
    identities: "Privileged and sensitive access"
  owner_role: "System owner"
  applicability: "Applicable"
  interpretation_status: "Approved"

control:
  id: CTRL-IAM-012
  objective: "Đảm bảo quyền nhạy cảm còn phù hợp với nhu cầu công việc"
  description: "Chủ sở hữu hệ thống thực hiện access review và theo dõi thu hồi"
  owner_role: "Application owner"
  frequency: "Quarterly"

mapping:
  obligation_id: OBL-IAM-004
  control_id: CTRL-IAM-012
  relationship: "Supports"
  coverage: "Partial"
  rationale: "Kiểm soát bao phủ rà soát; cần liên kết thêm bằng chứng xử lý quyền"
  reviewed_by: "GRC control owner"
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc. Tổ chức cần thiết kế trường phù hợp với quy trình, công cụ và quy tắc quản trị dữ liệu nội bộ.

## 9. Quy trình compliance mapping

### Bước 1: Xác định phạm vi và mục tiêu

Xác định pháp nhân, dịch vụ, đơn vị, dữ liệu, hệ thống, khách hàng và nguồn yêu cầu cần quản lý. Làm rõ mục tiêu mapping: quản lý nghĩa vụ, chuẩn bị kiểm toán, đánh giá khoảng trống, hỗ trợ chứng nhận hay theo dõi thay đổi.

### Bước 2: Thu thập và đăng ký nguồn

Thu thập văn bản, hợp đồng, chính sách, tiêu chuẩn và cam kết. Ghi nhận phiên bản, ngày hiệu lực, chủ sở hữu và nơi lưu bản có thẩm quyền.

### Bước 3: Xác định tính áp dụng

Đánh giá điều kiện áp dụng theo pháp nhân, ngành, dịch vụ, loại dữ liệu, khách hàng và địa điểm. Ghi lý do cho cả kết luận áp dụng và không áp dụng.

### Bước 4: Trích xuất và chuẩn hóa nghĩa vụ

Tách điều khoản thành các nghĩa vụ có thể quản lý. Giữ tham chiếu nguồn, điều kiện, ngoại lệ, thời hạn và người xác nhận cách diễn giải.

### Bước 5: Xây dựng hoặc chuẩn hóa danh mục kiểm soát

Xác định mục tiêu kiểm soát, mã kiểm soát, mô tả, chủ sở hữu, tần suất, phạm vi và bằng chứng mong đợi. Tái sử dụng kiểm soát hiện có khi phù hợp; tránh tạo kiểm soát trùng chỉ vì nguồn yêu cầu có cách diễn đạt khác nhau.

### Bước 6: Thực hiện mapping

Liên kết nghĩa vụ với mục tiêu và kiểm soát. Ghi kiểu quan hệ, mức độ bao phủ, lý do, giả định và người xác nhận. Với liên kết một phần, xác định phần chưa được kiểm soát.

### Bước 7: Xác định bằng chứng

Gắn bằng chứng với kiểm soát, kỳ đánh giá và phạm vi. Xác định nguồn dữ liệu, người cung cấp, cách kiểm tra, thời gian lưu giữ và quyền truy cập.

### Bước 8: Đánh giá thiết kế và vận hành

Kiểm tra kiểm soát có đủ để đáp ứng nghĩa vụ không, có được triển khai đúng phạm vi không và có hoạt động trong kỳ không. Ghi nhận phát hiện và giới hạn.

### Bước 9: Xử lý khoảng trống

Đánh giá tác động, ưu tiên, nguyên nhân và biện pháp xử lý. Giao chủ sở hữu, thời hạn, tiêu chí hoàn tất và người xác nhận.

### Bước 10: Phê duyệt và công bố mapping

Người có thẩm quyền xác nhận phạm vi, cách diễn giải, mapping và ngoại lệ. Công bố phiên bản được phê duyệt cho các nhóm cần sử dụng.

### Bước 11: Theo dõi thay đổi

Giám sát nguồn mới, sửa đổi, ngày hiệu lực, thay đổi dịch vụ, hợp đồng, hệ thống và kiểm soát. Đánh giá tác động và cập nhật mapping theo quy trình quản lý thay đổi.

~~~mermaid
flowchart TD
    A[Xác định phạm vi và mục tiêu] --> B[Đăng ký nguồn yêu cầu]
    B --> C[Đánh giá tính áp dụng]
    C --> D[Trích xuất và chuẩn hóa nghĩa vụ]
    D --> E[Chuẩn hóa danh mục kiểm soát]
    E --> F[Mapping nghĩa vụ với kiểm soát]
    F --> G[Liên kết bằng chứng]
    G --> H[Đánh giá thiết kế và vận hành]
    H --> I{Có khoảng trống?}
    I -->|Có| J[Ưu tiên và xử lý khoảng trống]
    I -->|Không| K[Phê duyệt mapping]
    J --> K
    K --> L[Theo dõi thay đổi và rà soát]
    L --> C
~~~

## 10. Thiết kế control catalog dùng chung

Control catalog là danh mục kiểm soát chuẩn hóa được tổ chức sử dụng để quản lý và tái sử dụng qua nhiều nguồn yêu cầu. Danh mục này là nền tảng của mapping.

### 10.1. Cấu trúc một kiểm soát

Mỗi kiểm soát nên có:

- Mã định danh ổn định.
- Tên và mục tiêu kiểm soát.
- Mô tả hoạt động cần thực hiện.
- Rủi ro hoặc mục tiêu bảo vệ liên quan.
- Loại kiểm soát: phòng ngừa, phát hiện hoặc khắc phục.
- Phương thức: thủ công, tự động hoặc kết hợp.
- Phạm vi: pháp nhân, dịch vụ, hệ thống, dữ liệu và địa điểm.
- Chủ sở hữu và người vận hành.
- Tần suất hoặc điều kiện kích hoạt.
- Đầu vào, đầu ra và bằng chứng mong đợi.
- Tiêu chí đánh giá thiết kế và vận hành.
- Phiên bản, ngày hiệu lực và lịch sử thay đổi.

### 10.2. Viết mô tả kiểm soát có thể kiểm tra

Mô tả quá chung như “tổ chức bảo vệ dữ liệu” không đủ để đánh giá. Một kiểm soát tốt cần nêu ai làm gì, với phạm vi nào, khi nào, theo tiêu chí nào và lưu bằng chứng gì.

Ví dụ:

“Chủ sở hữu ứng dụng rà soát danh sách người dùng có quyền truy cập dữ liệu khách hàng theo chu kỳ được phê duyệt; xác nhận từng quyền còn phù hợp; giao xử lý quyền không còn cần thiết; và lưu kết quả cùng bằng chứng thu hồi.”

Mô tả này giúp xác định người thực hiện, đối tượng, tần suất, tiêu chí và đầu ra. Tổ chức vẫn cần xác định chu kỳ cụ thể theo rủi ro và nghĩa vụ áp dụng.

### 10.3. Phân biệt chính sách, quy trình và kiểm soát

Chính sách đưa ra nguyên tắc và yêu cầu cấp cao. Quy trình mô tả trình tự công việc. Kiểm soát là hoạt động cụ thể nhằm đạt kết quả hoặc giảm rủi ro. Một chính sách có thể được hỗ trợ bởi nhiều quy trình và kiểm soát; không nên mapping một chính sách chung chung như thể nó tự chứng minh mọi hoạt động đã được thực hiện.

### 10.4. Kiểm soát chung và kiểm soát đặc thù

Kiểm soát chung có thể hỗ trợ nhiều hệ thống hoặc đơn vị, chẳng hạn quản lý danh tính tập trung. Kiểm soát đặc thù chỉ áp dụng cho một dịch vụ hoặc nghĩa vụ cụ thể, chẳng hạn đối soát giao dịch theo hợp đồng khách hàng. Cần ghi rõ phạm vi và giới hạn của từng kiểm soát để tránh áp dụng quá rộng.

## 11. Mapping nhiều khuôn khổ (crosswalk)

Crosswalk là bảng hoặc mô hình liên kết các yêu cầu giữa nhiều khuôn khổ, tiêu chuẩn, chính sách hoặc nguồn nghĩa vụ. Mục tiêu là tìm phần tương đồng và khác biệt để tái sử dụng kiểm soát mà vẫn giữ được các yêu cầu riêng.

### 11.1. Vì sao cần crosswalk?

Một kiểm soát IAM có thể hỗ trợ yêu cầu trong chính sách nội bộ, hợp đồng khách hàng và một số khuôn khổ an toàn thông tin. Nếu mỗi nguồn được triển khai thành một kiểm soát riêng, tổ chức có thể lặp lại hoạt động và bằng chứng. Crosswalk giúp xác định kiểm soát dùng chung và phần bổ sung còn thiếu.

### 11.2. Các mức quan hệ

Có thể phân loại quan hệ mapping như sau:

- **Equivalent:** hai yêu cầu có mục tiêu và phạm vi tương đương trong bối cảnh đã đánh giá.
- **Supports:** một kiểm soát hỗ trợ đáp ứng một phần hoặc toàn bộ mục tiêu của yêu cầu.
- **Partial:** chỉ một phần yêu cầu được bao phủ.
- **Related:** có liên quan về chủ đề nhưng chưa đủ căn cứ để coi là đáp ứng.
- **Not mapped:** chưa xác định được kiểm soát phù hợp.
- **Not applicable:** yêu cầu được xác định không áp dụng, có lý do và người phê duyệt.

Không nên gán “Equivalent” chỉ vì hai điều khoản có từ ngữ giống nhau. Cần so sánh mục đích, phạm vi, điều kiện, tần suất, trách nhiệm và bằng chứng.

### 11.3. Ví dụ crosswalk

| Nghĩa vụ A | Nghĩa vụ B | Kiểm soát chung | Nhận xét |
|---|---|---|---|
| Phê duyệt trước khi cấp quyền nhạy cảm | Chỉ người có thẩm quyền được truy cập dữ liệu | Workflow phê duyệt quyền | Có thể dùng chung nếu bao phủ đúng hệ thống và vai trò |
| Rà soát quyền định kỳ | Xác nhận quyền còn phù hợp với nhiệm vụ | Access review | Cần đối chiếu tần suất và phạm vi của từng nguồn |
| Ghi nhận hoạt động quản trị | Bảo đảm khả năng truy vết thay đổi | Audit logging | Cần xác minh loại sự kiện, bảo vệ log và thời hạn lưu |
| Đánh giá nhà cung cấp | Kiểm soát rủi ro bên xử lý dữ liệu | Third-party assessment | Có thể cần thêm yêu cầu về dữ liệu, địa điểm và subprocessor |
| Kiểm thử khả năng phục hồi | Duy trì dịch vụ theo cam kết | Recovery exercise | Cần so sánh phạm vi, tần suất và tiêu chí thành công |

Đây là ví dụ minh họa về cách tổ chức tư duy crosswalk. Không đại diện cho kết luận rằng hai điều khoản cụ thể của một tiêu chuẩn hay luật là tương đương.

### 11.4. Một kiểm soát dùng chung không có nghĩa mọi yêu cầu giống nhau

Các yêu cầu có thể cùng liên quan đến access review nhưng khác về đối tượng, chu kỳ, người phê duyệt, hệ thống và bằng chứng. Control catalog có thể tái sử dụng một hoạt động nền, nhưng mapping cần ghi rõ phần bổ sung cần thiết cho từng nghĩa vụ.

### 11.5. Quản lý khác biệt

Khi một nguồn yêu cầu cao hơn kiểm soát hiện tại, cần ghi nhận phần chênh lệch và bổ sung kiểm soát hoặc điều chỉnh phạm vi. Không nên hạ yêu cầu xuống mức thấp nhất chỉ để có một kiểm soát chung.

## 12. Đánh giá mức độ bao phủ và khoảng trống

Sau mapping, tổ chức cần đánh giá liệu các kiểm soát liên kết có thực sự đáp ứng nghĩa vụ hay không.

### 12.1. Các trạng thái bao phủ tham khảo

| Trạng thái | Ý nghĩa |
|---|---|
| Fully covered | Có kiểm soát phù hợp, đúng phạm vi và có bằng chứng hỗ trợ |
| Partially covered | Kiểm soát chỉ đáp ứng một phần hoặc thiếu điều kiện quan trọng |
| Design gap | Chưa có thiết kế kiểm soát phù hợp |
| Implementation gap | Kiểm soát đã thiết kế nhưng chưa triển khai đầy đủ |
| Operating gap | Kiểm soát đã triển khai nhưng không hoạt động nhất quán hoặc không có bằng chứng |
| Evidence gap | Có hoạt động nhưng bằng chứng chưa đủ để xác minh |
| Not applicable | Không áp dụng theo căn cứ và phê duyệt được lưu |
| Under review | Đang xác minh cách diễn giải hoặc phạm vi |

### 12.2. Phân biệt khoảng trống thiết kế và vận hành

Design gap xảy ra khi tổ chức chưa thiết kế kiểm soát cần thiết. Implementation gap xảy ra khi kiểm soát được mô tả nhưng chưa được triển khai ở toàn bộ phạm vi. Operating gap xảy ra khi kiểm soát không được thực hiện hoặc thực hiện không đúng tần suất. Evidence gap xảy ra khi không thể chứng minh hoạt động đã diễn ra.

Các loại khoảng trống cần hành động khác nhau. Một chính sách mới có thể giải quyết một phần design gap nhưng không tự xử lý operating gap nếu người thực hiện chưa có công cụ hoặc quy trình.

### 12.3. Đánh giá rủi ro của khoảng trống

Ưu tiên dựa trên mức độ nghĩa vụ, tác động nếu không đáp ứng, khả năng xảy ra, thời hạn, số lượng đối tượng bị ảnh hưởng, mức phơi lộ và khả năng phát hiện. Cần xem xét cả nghĩa vụ bắt buộc và cam kết hợp đồng.

### 12.4. Kế hoạch khắc phục

Mỗi khoảng trống cần có:

- Mô tả và nguồn yêu cầu liên quan.
- Nguyên nhân gốc hoặc giả thuyết.
- Rủi ro và tác động.
- Biện pháp xử lý.
- Chủ sở hữu và người phê duyệt.
- Thời hạn, mốc trung gian và nguồn lực.
- Kiểm soát bù đắp trong thời gian chờ.
- Tiêu chí hoàn tất và bằng chứng xác minh.

## 13. Bằng chứng và khả năng truy xuất

Bằng chứng là thành phần thiết yếu của mapping vì nó hỗ trợ đánh giá xem kiểm soát có hoạt động. Một liên kết từ nghĩa vụ đến kiểm soát mà không có bằng chứng hoặc phương pháp xác minh chỉ cho biết ý định.

### 13.1. Các loại bằng chứng

- Chính sách, tiêu chuẩn và quy trình đã phê duyệt.
- Danh sách quyền, cấu hình và báo cáo hệ thống.
- Ticket yêu cầu, phê duyệt và thay đổi.
- Nhật ký hoạt động và cảnh báo.
- Biên bản họp, rà soát và quyết định.
- Kết quả kiểm thử, diễn tập và đánh giá độc lập.
- Hồ sơ đào tạo và xác nhận nhận thức.
- Báo cáo nhà cung cấp, chứng nhận và assurance report.
- Bằng chứng khắc phục và xác nhận đóng phát hiện.

### 13.2. Thuộc tính của bằng chứng tốt

Bằng chứng cần:

- Liên quan trực tiếp đến yêu cầu và kiểm soát.
- Bao phủ đúng phạm vi, hệ thống, pháp nhân và kỳ đánh giá.
- Có nguồn gốc, thời điểm và người cung cấp.
- Có tính toàn vẹn và được bảo vệ khỏi sửa đổi trái phép.
- Đủ chi tiết để người độc lập kiểm tra.
- Được lưu giữ theo chính sách và nghĩa vụ áp dụng.
- Không chứa dữ liệu nhạy cảm vượt quá mức cần thiết.

### 13.3. Bằng chứng thiết kế và bằng chứng vận hành

Chính sách được phê duyệt là bằng chứng về thiết kế hoặc cam kết quản trị. Báo cáo access review đã hoàn tất, danh sách quyền được xác nhận và ticket thu hồi là bằng chứng vận hành. Cần phân biệt hai loại này để không kết luận kiểm soát hoạt động chỉ từ việc có tài liệu chính sách.

### 13.4. Tái sử dụng bằng chứng

Một báo cáo có thể hỗ trợ nhiều yêu cầu, nhưng cần xác nhận phạm vi, kỳ và tiêu chí của từng yêu cầu. Ví dụ, báo cáo kiểm thử khôi phục có thể hỗ trợ một số nghĩa vụ liên tục, nhưng không chứng minh mọi dịch vụ đều được kiểm thử nếu phạm vi báo cáo chỉ bao phủ một hệ thống.

### 13.5. Quản lý quyền truy cập bằng chứng

Kho bằng chứng có thể chứa thông tin cấu hình, dữ liệu cá nhân, báo cáo lỗ hổng hoặc tài liệu hợp đồng. Cần phân loại, giới hạn quyền, lưu vết truy cập và quy định thời hạn. Không nên gửi toàn bộ hồ sơ cho mọi người chỉ vì họ tham gia một cuộc kiểm toán.

## 14. Tự động hóa compliance mapping trong GRC

Nền tảng GRC có thể lưu nguồn yêu cầu, nghĩa vụ, kiểm soát, chủ sở hữu, đánh giá, phát hiện và bằng chứng trong một mô hình thống nhất. Tự động hóa giúp giảm thao tác lặp lại và cải thiện khả năng theo dõi, nhưng cần được thiết kế quanh quy trình và dữ liệu có chất lượng.

### 14.1. Các chức năng có thể tự động hóa

- Đăng ký nguồn và nhắc ngày hiệu lực hoặc ngày rà soát.
- Nhập danh sách điều khoản từ tài liệu có cấu trúc.
- Gợi ý phân loại nghĩa vụ theo chủ đề.
- Gợi ý mapping giữa điều khoản và kiểm soát dựa trên nội dung.
- Phát hiện điều khoản chưa có mapping hoặc kiểm soát chưa có chủ sở hữu.
- Tạo nhiệm vụ đánh giá và nhắc thời hạn.
- Thu thập bằng chứng định kỳ từ hệ thống tích hợp.
- Theo dõi ngoại lệ, phát hiện và kế hoạch khắc phục.
- Tạo báo cáo theo khuôn khổ, đơn vị, chủ sở hữu hoặc trạng thái.
- Lưu lịch sử thay đổi và hỗ trợ truy xuất khi kiểm toán.

### 14.2. Workflow mẫu

~~~mermaid
flowchart TD
    A[Đăng ký nguồn mới hoặc phiên bản mới] --> B[Trích xuất điều khoản]
    B --> C[Gợi ý nghĩa vụ và chủ đề]
    C --> D[Chuyên gia xác nhận diễn giải]
    D --> E[Đề xuất mapping với control catalog]
    E --> F[Chủ sở hữu kiểm tra phạm vi và bao phủ]
    F --> G[Liên kết bằng chứng và đánh giá]
    G --> H[Phê duyệt mapping]
    H --> I[Theo dõi thay đổi và hạn xử lý]
    I --> J[Báo cáo và kiểm toán]
~~~

### 14.3. Human-in-the-loop

Tự động hóa có thể trích xuất, so sánh và đề xuất, nhưng các quyết định về cách hiểu pháp lý, tính áp dụng, mức tương đương và kết luận tuân thủ cần người có thẩm quyền xác nhận. Công cụ không nên tự kết luận một nghĩa vụ không áp dụng chỉ vì không tìm thấy từ khóa hoặc tự đánh dấu “compliant” khi có một liên kết mapping.

### 14.4. Kiểm soát chất lượng tự động hóa

Cần kiểm tra độ chính xác trích xuất, tỷ lệ mapping đúng, tỷ lệ gợi ý sai, điều khoản bị bỏ sót, phiên bản nguồn và khả năng truy xuất kết quả. Các gợi ý tự động phải có trạng thái, người xác nhận và lịch sử thay đổi.

## 15. Tích hợp dữ liệu với các hệ thống khác

GRC thường cần dữ liệu từ nhiều hệ thống. Tích hợp giúp mapping phản ánh trạng thái thực tế thay vì chỉ lưu thông tin tĩnh.

| Nguồn dữ liệu | Dữ liệu có thể sử dụng | Mục đích |
|---|---|---|
| IAM/IGA | Danh tính, quyền, access review và yêu cầu cấp quyền | Bằng chứng kiểm soát truy cập |
| ITSM | Ticket, thay đổi, sự cố và phê duyệt | Truy vết hoạt động và khắc phục |
| CMDB/Asset inventory | Hệ thống, chủ sở hữu, quan hệ phụ thuộc | Xác định phạm vi kiểm soát |
| SIEM/Logging | Sự kiện, cảnh báo và hoạt động quản trị | Bằng chứng giám sát |
| Vulnerability management | Lỗ hổng, mức độ, trạng thái vá | Đánh giá kiểm soát kỹ thuật |
| HRIS | Đơn vị, vị trí, trạng thái nhân sự | Hỗ trợ JML và phân công trách nhiệm |
| Procurement/Vendor management | Hợp đồng, nhà cung cấp, đánh giá và gia hạn | Mapping nghĩa vụ bên thứ ba |
| DLP/Data governance | Nhãn dữ liệu, luồng chia sẻ và phát hiện | Bằng chứng xử lý dữ liệu |
| Backup/DR tools | Kết quả sao lưu, phục hồi và diễn tập | Bằng chứng liên tục và phục hồi |
| Document management | Chính sách, thủ tục, phê duyệt và bằng chứng | Quản lý phiên bản và hồ sơ |

Khi tích hợp, cần xác định nguồn dữ liệu có thẩm quyền, định danh dùng chung, tần suất đồng bộ, xử lý lỗi và trách nhiệm sửa dữ liệu. Không nên lấy một bản ghi cũ hoặc thiếu phạm vi làm bằng chứng hiện hành.

## 16. Theo dõi thay đổi pháp lý và thay đổi khuôn khổ

Nguồn yêu cầu có thể được sửa đổi, thay thế, bổ sung hoặc hết hiệu lực. Tổ chức cần quy trình theo dõi thay đổi để xác định tác động đến nghĩa vụ và kiểm soát.

### 16.1. Các sự kiện kích hoạt

- Văn bản mới được ban hành hoặc có ngày hiệu lực mới.
- Điều khoản hiện tại được sửa đổi, thay thế hoặc bãi bỏ.
- Hợp đồng mới hoặc phụ lục mới được ký.
- Khách hàng thay đổi yêu cầu bảo mật.
- Tiêu chuẩn hoặc khuôn khổ được cập nhật phiên bản.
- Tổ chức mở dịch vụ, pháp nhân, thị trường hoặc địa điểm mới.
- Thay đổi loại dữ liệu, mục đích xử lý hoặc nhà cung cấp.
- Phát hiện kiểm toán hoặc sự cố cho thấy cách diễn giải hiện tại không phù hợp.

### 16.2. Phân tích tác động thay đổi

Khi nguồn thay đổi, xác định điều khoản bị ảnh hưởng, nghĩa vụ mới hoặc đã sửa, kiểm soát liên quan, hệ thống và đơn vị chịu tác động, bằng chứng cần cập nhật, thời hạn đáp ứng và nguồn lực cần thiết.

### 16.3. Quản lý thời gian hiệu lực

Nên lưu ngày ban hành, ngày công bố, ngày hiệu lực, ngày chuyển tiếp và ngày hết hiệu lực nếu có. Trạng thái “đã ban hành” không nhất thiết đồng nghĩa nghĩa vụ có hiệu lực ngay. Cần theo dõi cả giai đoạn chuyển tiếp và yêu cầu chuẩn bị trước.

### 16.4. Lưu lịch sử mapping

Khi mapping thay đổi, cần giữ phiên bản trước, người thay đổi, lý do, căn cứ và ngày hiệu lực. Điều này giúp giải thích kết luận của kỳ kiểm toán trước và xác định tổ chức đã áp dụng yêu cầu nào tại thời điểm cụ thể.

## 17. Quản lý tính áp dụng và ngoại lệ

Một yêu cầu có thể không áp dụng cho một pháp nhân, dịch vụ hoặc hoạt động cụ thể. Kết luận này cần có căn cứ, không nên dùng như cách loại bỏ một khoảng trống khó xử lý.

### 17.1. Kết luận không áp dụng

Hồ sơ không áp dụng nên ghi:

- Nguồn và điều khoản.
- Phạm vi đã xem xét.
- Điều kiện áp dụng trong nguồn.
- Lý do điều kiện không được đáp ứng.
- Bằng chứng hỗ trợ.
- Người diễn giải và người phê duyệt.
- Ngày rà soát lại hoặc sự kiện làm thay đổi kết luận.

### 17.2. Ngoại lệ kiểm soát

Nếu nghĩa vụ áp dụng nhưng tổ chức chưa đáp ứng đầy đủ, đây thường là khoảng trống hoặc ngoại lệ cần quản lý, không phải “not applicable”. Cần ghi rõ rủi ro, biện pháp bù đắp, thời hạn, người phê duyệt và kế hoạch khắc phục.

### 17.3. Không áp dụng và chấp nhận rủi ro là hai quyết định khác nhau

“Không áp dụng” nghĩa là nghĩa vụ không thuộc phạm vi theo căn cứ đã xác định. “Chấp nhận rủi ro” nghĩa là tổ chức nhận biết rủi ro hoặc khoảng trống nhưng quyết định tiếp tục trong điều kiện và thẩm quyền cụ thể. Hai trạng thái không được dùng thay thế nhau.

## 18. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Ban lãnh đạo/ủy ban rủi ro | Phê duyệt khẩu vị, chính sách, ngoại lệ trọng yếu và nguồn lực |
| Legal/Compliance | Diễn giải nguồn pháp lý, xác định tính áp dụng và theo dõi thay đổi |
| GRC program owner | Quản lý phương pháp, mô hình dữ liệu, quy trình và báo cáo mapping |
| Control owner | Thiết kế, duy trì và xác nhận kiểm soát thuộc phạm vi |
| Control operator | Thực hiện hoạt động kiểm soát và cung cấp bằng chứng |
| Business/service owner | Xác định phạm vi nghiệp vụ, dữ liệu và tác động |
| Information security | Xây dựng yêu cầu bảo mật, đánh giá rủi ro và hỗ trợ kiểm soát |
| Privacy/Data Protection | Đánh giá nghĩa vụ và kiểm soát liên quan dữ liệu cá nhân |
| IT/System owner | Duy trì cấu hình, hệ thống, tích hợp và bằng chứng kỹ thuật |
| Procurement/Vendor management | Quản lý nghĩa vụ hợp đồng và kiểm soát nhà cung cấp |
| Internal audit | Đánh giá độc lập mapping, kiểm soát và bằng chứng |

Người diễn giải nghĩa vụ cần có năng lực phù hợp. Chủ sở hữu kiểm soát chịu trách nhiệm về hoạt động kiểm soát. Kiểm toán nội bộ cần giữ tính độc lập, không trở thành người vận hành hoặc phê duyệt thay cho chủ sở hữu.

## 19. Chỉ số theo dõi hiệu lực compliance mapping

Chỉ số cần phản ánh chất lượng và trạng thái thực tế, không chỉ số lượng dòng đã ánh xạ.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ nguồn yêu cầu đã đăng ký | Mức bao phủ danh mục nguồn | Cần xác định mẫu số và phạm vi nguồn |
| Tỷ lệ nghĩa vụ đã được xác nhận tính áp dụng | Mức độ hoàn tất diễn giải | Phân biệt đang rà soát với không áp dụng |
| Tỷ lệ nghĩa vụ có mapping được phê duyệt | Mức độ truy vết yêu cầu đến kiểm soát | Mapping phải có lý do và chủ sở hữu |
| Tỷ lệ nghĩa vụ được đánh giá đầy đủ | Mức độ kiểm tra thiết kế và vận hành | Không chỉ tính số mapping |
| Số khoảng trống theo mức độ | Quy mô rủi ro tuân thủ | Phân loại design, implementation, operating và evidence gap |
| Tỷ lệ hành động khắc phục đúng hạn | Hiệu quả xử lý khoảng trống | Theo dõi cả tiêu chí xác minh đóng |
| Tỷ lệ bằng chứng còn hiệu lực | Khả năng cung cấp bằng chứng phù hợp kỳ | Kiểm tra phạm vi, thời điểm và tính toàn vẹn |
| Số mapping quá hạn rà soát | Chất lượng duy trì | Ưu tiên nguồn có thay đổi hoặc tác động cao |
| Thời gian phân tích thay đổi nguồn | Tốc độ phản ứng với yêu cầu mới | So sánh với thời hạn hiệu lực |
| Tỷ lệ gợi ý tự động được xác nhận đúng | Chất lượng hỗ trợ tự động hóa | Phân tích cả trường hợp bỏ sót |
| Số kết luận không áp dụng bị thay đổi | Chất lượng diễn giải | Phân tích nguyên nhân và phạm vi ảnh hưởng |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, kỳ đo, chủ sở hữu và ngưỡng hành động. Tỷ lệ mapping cao không đồng nghĩa tuân thủ cao nếu kiểm soát không hiệu quả hoặc bằng chứng không đủ.

## 20. Hồ sơ và bằng chứng cần lưu

Một chương trình mapping có thể kiểm toán cần lưu:

- Danh mục nguồn yêu cầu và phiên bản có thẩm quyền.
- Bản sao hoặc tham chiếu đến điều khoản gốc.
- Đánh giá tính áp dụng và lý do.
- Nghĩa vụ đã chuẩn hóa và lịch sử diễn giải.
- Control catalog và phiên bản kiểm soát.
- Ma trận mapping cùng lý do, mức độ bao phủ và người xác nhận.
- Bằng chứng thiết kế và vận hành của kiểm soát.
- Kết quả đánh giá, phát hiện và khoảng trống.
- Kế hoạch khắc phục, ngoại lệ và quyết định chấp nhận rủi ro.
- Báo cáo thay đổi nguồn và phân tích tác động.
- Lịch sử phê duyệt, thay đổi và rà soát.
- Nhật ký tự động hóa, nguồn tích hợp và trạng thái đồng bộ.

Hồ sơ cần được phân loại và bảo vệ phù hợp. Bản đồ mapping có thể chứa thông tin về điểm yếu, hệ thống và nghĩa vụ hợp đồng; quyền truy cập cần giới hạn theo nhiệm vụ. Cần bảo đảm người kiểm tra có thể truy xuất nguồn và tái thực hiện đánh giá trong phạm vi cần thiết.

## 21. Ví dụ thực tế: mapping yêu cầu quản lý quyền truy cập

Một doanh nghiệp cung cấp nền tảng dịch vụ trực tuyến có ba nguồn yêu cầu: chính sách IAM nội bộ, điều khoản bảo mật trong hợp đồng khách hàng và một khuôn khổ kiểm soát mà doanh nghiệp tự nguyện áp dụng. Cả ba nguồn đều đề cập đến quản lý quyền truy cập, nhưng phạm vi và cách diễn đạt khác nhau.

### 21.1. Xác định nghĩa vụ

Nhóm GRC trích xuất các yêu cầu liên quan:

- Quyền phải được cấp theo nhu cầu công việc và được phê duyệt.
- Quyền nhạy cảm cần được rà soát định kỳ.
- Quyền không còn cần thiết phải được thu hồi.
- Hoạt động quản trị và thay đổi quyền cần được ghi nhận.
- Truy cập của bên thứ ba cần được giới hạn theo phạm vi và thời hạn.

Các nghĩa vụ này cần được liên kết về đúng điều khoản nguồn; danh sách trên chỉ mô tả các yêu cầu minh họa.

### 21.2. Xây dựng kiểm soát dùng chung

Tổ chức xác định các kiểm soát:

| Mã | Kiểm soát | Chủ sở hữu | Bằng chứng |
|---|---|---|---|
| CTRL-IAM-01 | Yêu cầu cấp quyền phải có mục đích và phê duyệt phù hợp | System owner | Ticket và lịch sử phê duyệt |
| CTRL-IAM-02 | Quyền được gán theo vai trò và đặc quyền tối thiểu | IAM owner | Ma trận vai trò và báo cáo quyền hiệu lực |
| CTRL-IAM-03 | Quyền nhạy cảm được rà soát theo chu kỳ | Application owner | Access review và hành động thu hồi |
| CTRL-IAM-04 | Quyền không còn phù hợp được thu hồi | IAM operations | Ticket thu hồi và log hệ thống |
| CTRL-IAM-05 | Hoạt động quản trị được ghi nhận và bảo vệ | Security operations | Log tập trung và kết quả kiểm tra |
| CTRL-IAM-06 | Quyền bên thứ ba có thời hạn và phạm vi rõ | Vendor/service owner | Phê duyệt, tài khoản, thời hạn và log truy cập |

### 21.3. Thực hiện mapping

Một yêu cầu về phê duyệt quyền có thể liên kết với CTRL-IAM-01 và CTRL-IAM-02. Yêu cầu rà soát quyền liên kết với CTRL-IAM-03 và có thể cần CTRL-IAM-04 để chứng minh hành động sau rà soát. Yêu cầu ghi nhận hoạt động liên kết với CTRL-IAM-05. Quyền bên thứ ba cần CTRL-IAM-06 cùng các kiểm soát về xác thực và giám sát.

### 21.4. Đánh giá khoảng trống

Trong kỳ đánh giá, tổ chức có ticket phê duyệt và báo cáo quyền nhưng không có bằng chứng thu hồi đối với một số quyền không còn cần thiết. Mapping cho thấy yêu cầu có kiểm soát liên quan, nhưng trạng thái vận hành chưa đầy đủ. Đây là khoảng trống cần hành động, không thể đánh dấu đáp ứng chỉ vì có mã kiểm soát trong ma trận.

### 21.5. Kế hoạch xử lý

- Xác định số quyền chưa được thu hồi và hệ thống bị ảnh hưởng.
- Ưu tiên quyền đặc quyền hoặc quyền truy cập dữ liệu nhạy cảm.
- Giao IAM operations xử lý và application owner xác minh.
- Lưu ticket, log thu hồi và kết quả rà soát.
- Điều chỉnh workflow để các phát hiện access review tự tạo nhiệm vụ khắc phục.
- Kiểm tra lại trong kỳ tiếp theo và cập nhật trạng thái mapping.

Ví dụ cho thấy compliance mapping kết nối yêu cầu, kiểm soát, bằng chứng và hành động. Giá trị của mapping nằm ở khả năng truy vết và phát hiện phần chưa đáp ứng, không nằm ở việc tạo ra một bảng liên kết dài.

## 22. Những sai lầm thường gặp

- **Chỉ mapping theo từ khóa:** liên kết các điều khoản có từ ngữ giống nhau nhưng khác mục tiêu hoặc phạm vi.
- **Không lưu tham chiếu nguồn:** không thể truy ngược đến điều khoản và ngữ cảnh ban đầu.
- **Gộp nhiều nghĩa vụ vào một dòng:** khó đánh giá phần nào đã được đáp ứng.
- **Nhầm khuyến nghị với nghĩa vụ bắt buộc:** báo cáo sai tính chất ràng buộc.
- **Coi một kiểm soát đáp ứng mọi yêu cầu:** bỏ qua khác biệt về tần suất, phạm vi và bằng chứng.
- **Đánh dấu compliant khi chỉ có mapping:** không kiểm tra thiết kế và vận hành.
- **Dùng chính sách làm bằng chứng duy nhất:** không chứng minh hoạt động kiểm soát thực tế.
- **Không phân biệt design gap và operating gap:** chọn biện pháp khắc phục không đúng nguyên nhân.
- **Không ghi lý do not applicable:** tạo đường tắt để loại bỏ yêu cầu khó đáp ứng.
- **Không quản lý phiên bản:** mapping vẫn trỏ đến điều khoản đã sửa hoặc hết hiệu lực.
- **Không có chủ sở hữu:** nghĩa vụ và kiểm soát tồn tại trên hệ thống nhưng không ai duy trì.
- **Tự động hóa kết luận pháp lý:** công cụ gợi ý được coi như quyết định có thẩm quyền.
- **Bỏ qua phạm vi dịch vụ và pháp nhân:** kết luận áp dụng sai đối tượng.
- **Tái sử dụng bằng chứng không đúng kỳ:** bằng chứng cũ hoặc ngoài phạm vi được dùng để kết luận hiện tại.
- **Chạy theo tỷ lệ bao phủ:** tối ưu số lượng mapping thay vì chất lượng và hiệu lực.
- **Không theo dõi hành động:** phát hiện được ghi nhận nhưng không có người xử lý và thời hạn.

## 23. Bài tập tự kiểm tra

**Tình huống:** Một doanh nghiệp cung cấp dịch vụ lưu trữ và xử lý dữ liệu cho khách hàng doanh nghiệp. Doanh nghiệp cần quản lý các nguồn yêu cầu gồm chính sách an toàn thông tin nội bộ, hợp đồng dịch vụ với khách hàng, phụ lục xử lý dữ liệu và một khuôn khổ kiểm soát được lựa chọn để hỗ trợ đánh giá độc lập. Các nguồn đều có yêu cầu liên quan đến quản lý truy cập, ghi nhật ký, xử lý sự cố, sao lưu và quản lý nhà cung cấp. Hiện tại, mỗi bộ phận duy trì một bảng tính riêng; tên kiểm soát không thống nhất, một số điều khoản chưa có chủ sở hữu, bằng chứng được lưu ở nhiều kho và không rõ phiên bản nào đang được sử dụng.

Hãy thực hiện các yêu cầu sau:

1. Xác định phạm vi mapping và các loại nguồn cần đăng ký.
2. Đề xuất cấu trúc dữ liệu để quản lý nguồn, điều khoản, nghĩa vụ, kiểm soát, mapping, bằng chứng và khoảng trống.
3. Chọn một nhóm yêu cầu về quản lý truy cập, tách thành nghĩa vụ nguyên tử và mô tả cách giữ liên kết với điều khoản gốc.
4. Thiết kế control catalog dùng chung và nêu cách xử lý khi một kiểm soát chỉ bao phủ một phần yêu cầu.
5. Đề xuất các trạng thái bao phủ và cách phân biệt design gap, implementation gap, operating gap và evidence gap.
6. Xác định vai trò chịu trách nhiệm diễn giải nghĩa vụ, xác nhận mapping, vận hành kiểm soát và đánh giá độc lập.
7. Đề xuất workflow tự động hóa để phát hiện nguồn mới, nhắc rà soát và thu thập bằng chứng.
8. Nêu các chỉ số và hồ sơ cần có để chứng minh mapping được duy trì.

Một phương án phù hợp cần xây danh mục nguồn có phiên bản và ngày hiệu lực; chuẩn hóa điều khoản thành nghĩa vụ có thể kiểm tra; dùng mã kiểm soát ổn định; lưu quan hệ nhiều-nhiều và lý do mapping; liên kết bằng chứng theo kỳ và phạm vi; phân loại khoảng trống theo nguyên nhân; và giao chủ sở hữu cùng thời hạn. Tự động hóa có thể phát hiện thay đổi, đề xuất liên kết và nhắc nhiệm vụ, nhưng người có chuyên môn phải xác nhận tính áp dụng, diễn giải và kết luận. Báo cáo cần thể hiện rõ yêu cầu chưa được đánh giá, mapping một phần, bằng chứng thiếu và hành động khắc phục còn mở.

## Kết luận

Compliance mapping tạo mối liên hệ có thể truy vết giữa nguồn yêu cầu, nghĩa vụ, mục tiêu kiểm soát, kiểm soát, chủ sở hữu, bằng chứng và kết quả đánh giá. Một chương trình hiệu quả cần xác định đúng phạm vi và tính áp dụng, chuẩn hóa nghĩa vụ, xây dựng control catalog có thể tái sử dụng, quản lý crosswalk nhiều-nhiều và phân biệt rõ mức độ bao phủ với kết luận tuân thủ. Tự động hóa GRC giúp theo dõi nguồn, gợi ý mapping, thu thập bằng chứng và quản lý hành động, nhưng cần người có thẩm quyền xác nhận các diễn giải và quyết định quan trọng. Khi mapping được rà soát theo phiên bản, thay đổi và bằng chứng thực tế, tổ chức có thể quản lý nghĩa vụ nhất quán, phát hiện khoảng trống sớm và hỗ trợ kiểm toán có căn cứ.
