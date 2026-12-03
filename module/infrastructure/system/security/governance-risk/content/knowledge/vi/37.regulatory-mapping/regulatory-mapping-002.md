# Requirement và control

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích requirement (yêu cầu) và control (biện pháp kiểm soát) trong hoạt động mapping quy định.
- Phân biệt nghĩa vụ phải đáp ứng với phương tiện tổ chức lựa chọn để đáp ứng nghĩa vụ đó.
- Chuyển một điều khoản từ luật, quy định, tiêu chuẩn hoặc hợp đồng thành yêu cầu có thể kiểm tra.
- Liên kết requirement với mục tiêu, control, chủ sở hữu, bằng chứng và phạm vi áp dụng.
- Đánh giá mức độ bao phủ, khoảng trống và hiệu lực của control khi đối chiếu yêu cầu.
- Duy trì bản đồ requirement–control khi văn bản, hệ thống hoặc hoạt động của tổ chức thay đổi.

## 1. Requirement và control trong regulatory mapping

Trong quản trị rủi ro an toàn thông tin, **requirement (yêu cầu)** là điều kiện, nghĩa vụ hoặc kết quả mà tổ chức phải hoặc đã cam kết đạt được theo một nguồn có thẩm quyền. Nguồn đó có thể là luật, văn bản quy phạm, quy định của cơ quan quản lý, giấy phép, tiêu chuẩn được áp dụng, hợp đồng, cam kết với khách hàng hoặc chính sách nội bộ.

**Control (biện pháp kiểm soát)** là chính sách, quy trình, cơ chế kỹ thuật, hoạt động quản lý hoặc biện pháp vật lý được thiết kế và vận hành để duy trì trạng thái mong muốn, giảm khả năng xảy ra sự kiện hoặc hạn chế tác động. Control là cách tổ chức thực hiện và chứng minh việc đáp ứng requirement.

Hai khái niệm liên quan nhưng không đồng nhất:

- Requirement mô tả điều cần đạt hoặc nghĩa vụ phải tuân thủ.
- Control mô tả cách tổ chức đáp ứng, duy trì và kiểm chứng điều đó.
- Evidence (bằng chứng) cho thấy control đã được thiết kế, triển khai và vận hành trong phạm vi, thời gian liên quan.

Ví dụ, một yêu cầu có thể quy định tổ chức phải bảo vệ dữ liệu cá nhân khỏi truy cập trái phép. Tổ chức có thể dùng phân quyền theo vai trò, xác thực đa yếu tố, rà soát quyền định kỳ, giám sát truy cập và quy trình xử lý vi phạm. Nhật ký xác thực, hồ sơ phê duyệt quyền và biên bản rà soát là bằng chứng cho các control tương ứng.

Việc có control trên tài liệu chưa chứng minh requirement đã được đáp ứng. Control có thể không bao phủ toàn bộ hệ thống, không vận hành đúng hoặc không xử lý được kết quả mà requirement yêu cầu. Ngược lại, một control có thể hỗ trợ nhiều requirement khác nhau.

## 2. Phân biệt nguồn yêu cầu, requirement, control và evidence

Khi lập bản đồ quy định, cần giữ rõ bốn lớp thông tin:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Nguồn (source) | Yêu cầu đến từ văn bản hoặc cam kết nào? | Điều khoản trong luật, quy định ngành, tiêu chuẩn hoặc hợp đồng. |
| Requirement | Tổ chức cần làm gì hoặc đạt kết quả nào? | Chỉ người được ủy quyền mới được truy cập hồ sơ khách hàng. |
| Control | Tổ chức thực hiện yêu cầu bằng cơ chế nào? | Phân quyền theo vai trò, MFA, rà soát quyền và thu hồi quyền. |
| Evidence | Có gì chứng minh control được thực hiện và đạt mục tiêu? | Ma trận quyền, yêu cầu cấp quyền, nhật ký xác thực và hồ sơ rà soát. |

Không nên ghi nguyên tên văn bản vào cột requirement rồi coi đó là bản đồ hoàn chỉnh. Người đọc cần biết điều khoản nào áp dụng, yêu cầu cụ thể là gì, ai chịu trách nhiệm và bằng chứng nào chứng minh việc đáp ứng.

Tương tự, không nên ghi một tên công cụ vào cột control mà không giải thích chức năng. Ví dụ, “hệ thống SIEM” chỉ là tên công nghệ; control cần mô tả hoạt động như thu thập nhật ký từ các hệ thống trọng yếu, phát hiện hành vi bất thường, phân công người xử lý cảnh báo và lưu hồ sơ xử lý.

## 3. Xác định nguồn và tính chất của requirement

Các yêu cầu có thể đến từ nhiều nguồn với mức ràng buộc khác nhau. Trước khi đưa vào bản đồ, cần xác định nguồn, phạm vi, phiên bản và cơ sở áp dụng.

| Nhóm nguồn | Đặc điểm cần xem xét | Ví dụ |
|---|---|---|
| Luật và văn bản quy phạm | Nghĩa vụ pháp lý, phạm vi đối tượng, thời điểm hiệu lực, điều khoản chuyển tiếp và cơ quan có thẩm quyền. | Quy định về bảo vệ dữ liệu, an toàn thông tin hoặc lưu trữ hồ sơ. |
| Quy định/công văn/hướng dẫn của cơ quan quản lý | Phạm vi áp dụng, tính bắt buộc theo văn bản gốc và quan hệ với quy định cấp cao hơn. | Yêu cầu chuyên ngành đối với tổ chức thuộc phạm vi quản lý. |
| Tiêu chuẩn và khung thực hành | Điều khoản áp dụng, phiên bản, phạm vi chứng nhận hoặc cam kết tự nguyện. | Tiêu chuẩn hệ thống quản lý an toàn thông tin hoặc khung kiểm soát. |
| Hợp đồng và cam kết dịch vụ | Nghĩa vụ đã thỏa thuận, đối tượng hưởng quyền, thời hạn và cơ chế xử lý vi phạm. | Cam kết thông báo sự cố, thời gian lưu dữ liệu hoặc yêu cầu kiểm toán nhà cung cấp. |
| Chính sách nội bộ | Quy tắc do tổ chức phê duyệt và áp dụng cho nhân viên, đơn vị hoặc hệ thống. | Chính sách phân loại dữ liệu, quản lý truy cập và ứng phó sự cố. |
| Yêu cầu từ khách hàng/đối tác | Điều kiện tham gia, cung cấp dịch vụ hoặc xử lý thông tin theo thỏa thuận. | Yêu cầu mã hóa dữ liệu khi truyền và cung cấp báo cáo kiểm soát định kỳ. |

Không phải mọi hướng dẫn hoặc tài liệu tham khảo đều là nghĩa vụ pháp lý. Một tiêu chuẩn có thể là tự nguyện cho đến khi được luật, giấy phép, hợp đồng hoặc cam kết của tổ chức dẫn chiếu và làm phát sinh nghĩa vụ áp dụng. Bản đồ cần ghi rõ cơ sở và tính chất của từng nguồn để tránh đánh đồng luật với thông lệ tốt.

### Thông tin tối thiểu về nguồn

Với mỗi nguồn, nên lưu:

- Tên đầy đủ và cơ quan/tổ chức ban hành hoặc bên ký kết.
- Mã hiệu, số văn bản, phiên bản hoặc đường dẫn đến bản chính thức.
- Ngày ban hành, ngày hiệu lực, ngày hết hiệu lực nếu có.
- Phạm vi lãnh thổ, ngành, loại hình tổ chức và đối tượng chịu tác động.
- Điều khoản, phụ lục hoặc mục được sử dụng.
- Người phụ trách theo dõi và ngày rà soát gần nhất.
- Tình trạng: đang áp dụng, sắp có hiệu lực, được sửa đổi, hết hiệu lực hoặc đang xác minh.

Luôn đối chiếu với nguồn chính thức và văn bản sửa đổi, bổ sung. Một bản tóm tắt hoặc bản sao cũ có thể không phản ánh nghĩa vụ hiện hành.

## 4. Chuyển điều khoản thành requirement có thể kiểm tra

Văn bản nguồn thường chứa nhiều nghĩa vụ trong một điều khoản. Một điều khoản có thể yêu cầu tổ chức xác định trách nhiệm, triển khai biện pháp, lưu hồ sơ và báo cáo trong thời hạn nhất định. Nếu giữ nguyên cả đoạn dài trong một dòng, việc giao trách nhiệm và đánh giá mức đáp ứng sẽ khó khăn.

Có thể phân rã điều khoản theo các bước:

1. Đọc điều khoản trong ngữ cảnh đầy đủ, bao gồm định nghĩa, điều kiện, ngoại lệ và điều khoản liên quan.
2. Xác định chủ thể chịu nghĩa vụ: tổ chức, người quản lý, bên xử lý, nhà cung cấp hoặc vai trò cụ thể.
3. Xác định hành động hoặc kết quả được yêu cầu: phải thiết lập, bảo vệ, thông báo, lưu giữ, kiểm tra hay cung cấp thông tin.
4. Xác định đối tượng và phạm vi: loại dữ liệu, hệ thống, hoạt động, cá nhân, giao dịch hoặc bên thứ ba.
5. Xác định điều kiện kích hoạt và thời hạn: khi nào nghĩa vụ phát sinh, tần suất và mốc hoàn thành.
6. Ghi lại ngoại lệ, ngưỡng, điều kiện hoặc cách thức được văn bản cho phép.
7. Viết thành một câu requirement rõ, có thể liên kết với control và bằng chứng.

Ví dụ minh họa, không trích dẫn một điều luật cụ thể:

**Câu chữ nguồn giả định:** “Đơn vị phải rà soát quyền truy cập vào dữ liệu nhạy cảm định kỳ và thu hồi quyền không còn cần thiết.”

Có thể phân rã thành:

| Thành phần | Nội dung |
|---|---|
| Chủ thể | Đơn vị quản lý hệ thống/dữ liệu. |
| Hành động | Rà soát quyền truy cập và thu hồi quyền không còn cần thiết. |
| Đối tượng | Tài khoản có quyền truy cập dữ liệu nhạy cảm. |
| Tần suất | Định kỳ; tần suất cụ thể cần lấy từ nguồn áp dụng hoặc quy định nội bộ phù hợp. |
| Kết quả cần đạt | Quyền truy cập còn phù hợp với nhiệm vụ và được phê duyệt. |
| Requirement chuẩn hóa | Tổ chức phải rà soát định kỳ quyền truy cập vào dữ liệu nhạy cảm, xác nhận tính cần thiết và thu hồi kịp thời quyền không còn phù hợp. |

Không tự thêm thời hạn hoặc tần suất vào requirement nếu nguồn không quy định. Nếu tổ chức chọn tiêu chuẩn nội bộ chặt hơn để đáp ứng nghĩa vụ, hãy ghi riêng đó là control hoặc tiêu chí nội bộ.

### Dùng động từ có thể kiểm chứng

Requirement nên sử dụng động từ rõ như xác định, phê duyệt, hạn chế, bảo vệ, giám sát, lưu giữ, kiểm tra, thông báo, khôi phục hoặc rà soát. Tránh diễn đạt chung chung như “đảm bảo an toàn tốt” nếu không nêu được trạng thái cần đạt.

Một requirement có thể được mô tả theo mẫu:

> [Chủ thể] phải [hành động/kết quả] đối với [đối tượng/phạm vi] khi [điều kiện], trong [thời hạn/tần suất nếu nguồn quy định], và lưu [hồ sơ/bằng chứng nếu có yêu cầu].

Mẫu này hỗ trợ chuẩn hóa, nhưng không thay thế việc đọc và diễn giải văn bản đầy đủ. Cần giữ liên kết đến điều khoản gốc để người rà soát có thể kiểm tra ý nghĩa và ngữ cảnh.

## 5. Xác định phạm vi áp dụng và tính liên quan

Một requirement chỉ áp dụng khi tổ chức, hoạt động, dữ liệu hoặc quan hệ liên quan thuộc phạm vi của nguồn. Không nên đưa tất cả điều khoản của mọi văn bản vào danh sách nghĩa vụ mà không kiểm tra khả năng áp dụng.

Các câu hỏi cần xem xét:

- Tổ chức có thuộc nhóm đối tượng được quy định không?
- Hoạt động hoặc dịch vụ nào nằm trong phạm vi?
- Có điều kiện về quy mô, ngành, loại dữ liệu, vai trò hoặc lãnh thổ không?
- Tổ chức là bên kiểm soát dữ liệu, bên xử lý, nhà cung cấp hay bên nhận dữ liệu trong quan hệ cụ thể nào?
- Requirement áp dụng cho toàn tổ chức hay chỉ một đơn vị/hệ thống?
- Có điều khoản chuyển tiếp, miễn trừ, ngoại lệ hoặc ngưỡng áp dụng không?
- Có hợp đồng hoặc cam kết làm requirement áp dụng rộng hơn phạm vi luật định không?

Nên dùng trạng thái áp dụng rõ ràng, chẳng hạn “áp dụng”, “không áp dụng có căn cứ”, “áp dụng có điều kiện” hoặc “cần xác minh”. Mỗi kết luận không áp dụng cần có lý do, người xác nhận và bằng chứng. Không nên để một ô trống khiến người dùng không biết điều khoản đã được xem xét hay bị bỏ sót.

Nếu có nghi vấn về diễn giải pháp lý, cần chuyển người có chuyên môn pháp chế/tuân thủ xem xét. Nhóm kỹ thuật có thể cung cấp kiến trúc, luồng dữ liệu và cách vận hành nhưng không nên tự kết luận phạm vi pháp lý dựa trên tên hệ thống hoặc giả định.

## 6. Từ requirement đến mục tiêu và control

Sau khi chuẩn hóa requirement và xác định phạm vi, cần hiểu kết quả mà yêu cầu muốn đạt được. Từ đó mới lựa chọn control phù hợp.

Ví dụ với yêu cầu hạn chế truy cập trái phép:

| Lớp | Nội dung minh họa |
|---|---|
| Requirement | Chỉ người được ủy quyền mới được truy cập dữ liệu nhạy cảm. |
| Mục tiêu kiểm soát | Quyền truy cập được cấp đúng nhu cầu, được xác thực và duy trì trong thời gian cần thiết. |
| Control quản trị | Chính sách kiểm soát truy cập, phân loại dữ liệu, quy định phê duyệt quyền và rà soát định kỳ. |
| Control quy trình | Quy trình yêu cầu, phê duyệt, cấp, thay đổi và thu hồi quyền. |
| Control kỹ thuật | IAM, MFA, phân quyền theo vai trò, quản lý tài khoản đặc quyền và ghi nhật ký. |
| Evidence | Ma trận quyền, phiếu yêu cầu, phê duyệt, báo cáo rà soát, nhật ký xác thực và hồ sơ thu hồi. |

Control có thể được chia thành:

- **Quản trị:** chính sách, phân công trách nhiệm, phê duyệt, quản lý nhà cung cấp và giám sát.
- **Quy trình:** các bước thực hiện, kiểm tra, đối chiếu, phê duyệt và xử lý ngoại lệ.
- **Kỹ thuật:** cấu hình hệ thống, xác thực, mã hóa, ghi nhật ký, sao lưu và phát hiện.
- **Vật lý:** kiểm soát ra vào, bảo vệ khu vực, thiết bị và môi trường.

Một requirement có thể cần nhiều control phối hợp. Một control cũng có thể hỗ trợ nhiều requirement. Mối quan hệ thường là nhiều–nhiều; không nên ép mỗi requirement chỉ có một control nếu mục tiêu cần nhiều lớp bảo vệ.

## 7. Thiết kế ma trận requirement–control

Ma trận (mapping matrix) là công cụ liên kết nguồn, requirement, control, chủ sở hữu và bằng chứng. Một cấu trúc tham khảo:

| Trường | Ý nghĩa |
|---|---|
| Source ID | Mã nguồn quy định/tiêu chuẩn/hợp đồng. |
| Source reference | Điều khoản, mục, phụ lục hoặc trang của nguồn. |
| Version/effective date | Phiên bản và ngày hiệu lực. |
| Requirement ID | Mã duy nhất cho requirement đã chuẩn hóa. |
| Requirement statement | Nội dung nghĩa vụ có thể kiểm tra. |
| Applicability | Áp dụng, không áp dụng có căn cứ, có điều kiện hoặc cần xác minh. |
| Scope | Đơn vị, hệ thống, dữ liệu, quy trình hoặc địa điểm liên quan. |
| Control ID | Mã kiểm soát liên kết. |
| Control description | Mô tả mục tiêu và hoạt động thực tế của control. |
| Control owner | Người/bộ phận chịu trách nhiệm thiết kế và vận hành. |
| Evidence reference | Hồ sơ, báo cáo, nhật ký, cấu hình hoặc kết quả kiểm tra. |
| Compliance status | Trạng thái đáp ứng theo tiêu chí đã định nghĩa. |
| Gap/action | Khoảng trống, hành động, người phụ trách và thời hạn. |
| Review metadata | Người rà soát, ngày cập nhật và phiên bản mapping. |

Ví dụ rút gọn:

| Requirement ID | Requirement | Control liên quan | Evidence | Trạng thái minh họa |
|---|---|---|---|---|
| REQ-ACC-01 | Quyền truy cập dữ liệu nhạy cảm phải được phê duyệt theo thẩm quyền. | CTL-IAM-01: Quy trình yêu cầu và phê duyệt quyền. | Phiếu yêu cầu, danh sách người phê duyệt, nhật ký cấp quyền. | Đáp ứng một phần: một số hệ thống chưa lưu đủ phê duyệt. |
| REQ-ACC-02 | Quyền không còn cần thiết phải được thu hồi kịp thời. | CTL-IAM-02: Quy trình thu hồi quyền khi nghỉ việc/chuyển vai trò. | Dữ liệu nhân sự, nhật ký khóa tài khoản, báo cáo ngoại lệ. | Cần xác minh: chưa có báo cáo cho tài khoản nhà thầu. |
| REQ-LOG-01 | Hoạt động truy cập quan trọng phải được ghi nhận và có thể rà soát. | CTL-LOG-01: Thu thập và giám sát nhật ký. | Cấu hình nguồn log, báo cáo giám sát, hồ sơ xử lý cảnh báo. | Đáp ứng: theo mẫu kiểm tra đã thực hiện. |

Trạng thái trong bảng chỉ là ví dụ. Khi áp dụng thực tế, cần xác định tiêu chí “đáp ứng”, “đáp ứng một phần”, “không đáp ứng” và “chưa đánh giá”. Không nên kết luận đáp ứng chỉ vì có một tài liệu mang tên tương tự requirement.

## 8. Đánh giá mức độ bao phủ và hiệu lực

Mapping cho biết control nào liên quan đến requirement; bước đánh giá cần xác định control có thực sự đáp ứng yêu cầu hay không.

### Bao phủ (coverage)

Kiểm tra control có bao phủ đúng:

- Tất cả hệ thống, ứng dụng và môi trường trong phạm vi.
- Các nhóm người dùng, tài khoản đặc quyền, tài khoản dịch vụ và nhà thầu.
- Loại dữ liệu, luồng xử lý, bản sao và nơi lưu trữ liên quan.
- Đơn vị, địa điểm và nhà cung cấp có tham gia hoạt động.
- Toàn bộ kỳ đánh giá hoặc tần suất mà requirement yêu cầu.

Ví dụ, chính sách MFA có thể bao phủ tài khoản nhân viên nhưng bỏ sót tài khoản dịch vụ và giao diện quản trị đám mây. Requirement về kiểm soát truy cập có thể chưa được đáp ứng đầy đủ dù chính sách đã được ban hành.

### Thiết kế và triển khai

Đánh giá control có phù hợp với mục tiêu, có trách nhiệm và tần suất rõ ràng, đã được cấu hình và đưa vào vận hành chưa. Cần phân biệt một quy trình được mô tả trong tài liệu với một quy trình đã được thực hiện.

### Hiệu lực vận hành

Kiểm tra control có hoạt động ổn định trong kỳ, có xử lý ngoại lệ và có bằng chứng phù hợp không. Có thể sử dụng lấy mẫu hồ sơ, kiểm tra cấu hình, quan sát, phỏng vấn, thử nghiệm hoặc đối chiếu dữ liệu.

Ví dụ, requirement yêu cầu rà soát quyền định kỳ. Control có thể là quy trình rà soát mỗi quý. Để xác nhận hiệu lực, cần kiểm tra lịch rà soát, danh sách quyền được xem xét, người xác nhận, các quyết định thu hồi và bằng chứng thu hồi thực tế. Một biên bản họp chung không đủ chứng minh mọi quyền đã được rà soát.

### Trạng thái đáp ứng

Có thể định nghĩa trạng thái như sau:

| Trạng thái | Tiêu chí tham khảo |
|---|---|
| Đáp ứng | Requirement áp dụng; control phù hợp, bao phủ phạm vi và có bằng chứng hiệu lực trong kỳ. |
| Đáp ứng một phần | Có control nhưng còn khoảng trống về phạm vi, thiết kế, triển khai, vận hành hoặc bằng chứng. |
| Không đáp ứng | Chưa có control phù hợp hoặc bằng chứng cho thấy yêu cầu không được thực hiện. |
| Chưa đánh giá | Chưa đủ thông tin để kết luận; phải có người phụ trách và thời hạn xác minh. |
| Không áp dụng | Có căn cứ cho thấy requirement không thuộc phạm vi; cần ghi lý do và người xác nhận. |

Trạng thái cần gắn với thời điểm và phạm vi đánh giá. Một requirement có thể đáp ứng ở hệ thống này nhưng chỉ đáp ứng một phần ở hệ thống khác.

## 9. Phân tích khoảng trống và kế hoạch khắc phục

Khi requirement chưa được đáp ứng đầy đủ, cần xác định chính xác khoảng trống. Có thể phân loại:

- **Thiếu control:** chưa có biện pháp để đáp ứng mục tiêu.
- **Thiết kế chưa phù hợp:** control có nhưng không xử lý đủ nghĩa vụ hoặc kịch bản.
- **Thiếu phạm vi:** control không bao phủ một số hệ thống, dữ liệu, người dùng hoặc nhà cung cấp.
- **Thiếu triển khai:** control được phê duyệt nhưng chưa được cấu hình hoặc áp dụng.
- **Thiếu hiệu lực vận hành:** control không thực hiện đúng tần suất, không xử lý ngoại lệ hoặc thất bại trong kiểm tra.
- **Thiếu bằng chứng:** có thể hoạt động nhưng không có hồ sơ đủ tin cậy để chứng minh.
- **Sai lệch diễn giải/phạm vi:** requirement được phân rã hoặc xác định áp dụng chưa chính xác.

Không nên gom tất cả các trường hợp vào một trạng thái “không tuân thủ” mà không phân tích nguyên nhân. Cách phân loại giúp lựa chọn hành động phù hợp.

Kế hoạch khắc phục nên có:

1. Requirement và control liên quan.
2. Mô tả khoảng trống, phạm vi và bằng chứng.
3. Nguyên nhân gốc hoặc giả thuyết cần xác minh.
4. Hành động cụ thể và kết quả mong đợi.
5. Người chịu trách nhiệm, nguồn lực và phụ thuộc.
6. Mức ưu tiên dựa trên rủi ro, nghĩa vụ và thời hạn.
7. Ngày hoàn thành và mốc trung gian.
8. Tiêu chí nghiệm thu và cách kiểm chứng hiệu lực.
9. Biện pháp tạm thời nếu có nguy cơ trong thời gian chờ.

Một khoảng trống bằng chứng có thể cần cải thiện lưu trữ hoặc truy xuất hồ sơ; một khoảng trống thiết kế có thể cần thay đổi control; một vi phạm nghĩa vụ có thời hạn cần được chuyển cấp ngay theo quy trình. Không phải mọi khoảng trống đều có thể xử lý bằng cách viết thêm chính sách.

## 10. Ví dụ tổng hợp: requirement về xử lý sự cố

Giả sử một nguồn yêu cầu áp dụng cho tổ chức quy định đơn vị phải có quy trình xử lý sự cố an toàn thông tin, phân công trách nhiệm, ghi nhận sự kiện và thông báo cho bên liên quan trong điều kiện hoặc thời hạn được quy định. Đây là ví dụ khái quát, không đại diện cho câu chữ của một văn bản cụ thể.

### Phân rã requirement

| Thành phần | Nội dung |
|---|---|
| Chủ thể | Tổ chức và các vai trò được giao xử lý sự cố. |
| Nghĩa vụ | Thiết lập, duy trì và thực hiện quy trình xử lý sự cố. |
| Phạm vi | Sự cố liên quan đến hệ thống, dữ liệu hoặc dịch vụ thuộc phạm vi. |
| Trách nhiệm | Đầu mối tiếp nhận, phân loại, xử lý, phê duyệt thông báo và phối hợp. |
| Hồ sơ | Thông tin sự cố, dòng thời gian, quyết định và hành động xử lý. |
| Điều kiện/thời hạn | Lấy từ điều khoản áp dụng và hợp đồng liên quan; cần xác minh riêng cho từng nguồn. |

### Mapping sang control

| Control ID | Control | Evidence |
|---|---|---|
| CTL-IR-01 | Quy trình phân loại và tiếp nhận sự cố, có đầu mối trực và cơ chế chuyển cấp. | Quy trình, lịch trực, ticket và hồ sơ phân loại. |
| CTL-IR-02 | Quy trình điều tra, cô lập, khắc phục và phục hồi. | Nhật ký điều tra, quyết định cô lập, biên bản xử lý và kết quả phục hồi. |
| CTL-IR-03 | Quy trình đánh giá nghĩa vụ thông báo và phê duyệt nội dung thông báo. | Ma trận nghĩa vụ, hồ sơ đánh giá, phê duyệt và bản ghi thông báo. |
| CTL-IR-04 | Diễn tập và đánh giá sau sự cố để cải thiện quy trình. | Kế hoạch diễn tập, kết quả, bài học và hành động cải tiến. |

### Đánh giá đáp ứng

Tổ chức có thể đã ban hành quy trình và tổ chức diễn tập, nhưng chưa xác định rõ ai đánh giá nghĩa vụ thông báo khi sự cố liên quan đến nhà cung cấp. Khi đó, requirement có thể chỉ đáp ứng một phần. Cần làm rõ phạm vi sự cố, trách nhiệm giữa tổ chức và nhà cung cấp, điều khoản hợp đồng, thời hạn và bằng chứng về quyết định thông báo.

Không nên kết luận “đáp ứng” chỉ vì có một kế hoạch ứng phó sự cố. Cần kiểm tra quy trình có bao phủ nghĩa vụ liên quan, được thực hiện trong kỳ và có thể chứng minh qua hồ sơ hay không.

## 11. Quản lý quan hệ nhiều–nhiều và tránh trùng lặp

Một control có thể hỗ trợ nhiều requirement. Ví dụ, quy trình quản lý truy cập có thể hỗ trợ yêu cầu bảo vệ dữ liệu, bảo đảm trách nhiệm giải trình và hạn chế truy cập trái phép. Ngược lại, một requirement về bảo vệ dữ liệu có thể cần nhiều control: phân quyền, mã hóa, giám sát, quản lý khóa và ứng phó sự cố.

Vì vậy, nên tách danh mục requirement khỏi danh mục control rồi liên kết bằng mã định danh. Cách làm này giúp:

- Cập nhật một control mà không phải sao chép mô tả ở nhiều dòng.
- Xác định các requirement phụ thuộc vào một control chung.
- Phát hiện control không có requirement hoặc mục tiêu rủi ro rõ ràng.
- Phân tích tác động khi một control thất bại hoặc thay đổi.
- Tạo báo cáo theo nguồn, điều khoản, đơn vị, hệ thống hoặc chủ sở hữu.

Không nên coi một control được liên kết với nhiều requirement là bằng chứng tất cả đều được đáp ứng. Mỗi liên kết cần được đánh giá theo mục tiêu, phạm vi và tiêu chí riêng. Một control có thể đủ cho requirement này nhưng chỉ hỗ trợ một phần requirement khác.

### Kiểm soát ánh xạ

Khi tạo liên kết, ghi rõ quan hệ là:

- **Đáp ứng trực tiếp:** control xử lý trực tiếp mục tiêu của requirement.
- **Hỗ trợ:** control góp phần đáp ứng nhưng cần control khác để hoàn chỉnh.
- **Phụ thuộc:** requirement cần một control hoặc điều kiện khác hoạt động trước.
- **Không liên quan:** không có mối liên hệ đủ căn cứ; không nên tạo liên kết chỉ để tăng số lượng mapping.

## 12. Quản lý thay đổi của nguồn và bản đồ quy định

Requirement và control có thể thay đổi khi văn bản được sửa đổi, tiêu chuẩn có phiên bản mới, hợp đồng gia hạn hoặc tổ chức thay đổi dịch vụ. Bản đồ cần có quy trình duy trì thay vì chỉ lập một lần trước kiểm toán.

Các sự kiện cần rà soát:

- Nguồn mới được ban hành, sửa đổi, thay thế hoặc hết hiệu lực.
- Cơ quan quản lý ban hành hướng dẫn hoặc yêu cầu mới.
- Hợp đồng, thỏa thuận xử lý dữ liệu hoặc cam kết dịch vụ thay đổi.
- Tổ chức tham gia ngành, thị trường hoặc hoạt động mới làm thay đổi phạm vi áp dụng.
- Hệ thống, dữ liệu, quy trình hoặc nhà cung cấp thay đổi.
- Kiểm toán, sự cố hoặc thay đổi kiểm soát cho thấy mapping cũ không còn chính xác.
- Có thay đổi về cơ cấu, trách nhiệm hoặc chủ sở hữu requirement/control.

Quy trình cập nhật nên gồm:

1. Theo dõi nguồn chính thức và tiếp nhận thông báo thay đổi.
2. Ghi nhận phiên bản, ngày ban hành và ngày hiệu lực.
3. Phân tích điều khoản mới hoặc điều khoản bị thay đổi.
4. Xác định requirement bị thêm, sửa, bỏ hoặc thay đổi phạm vi.
5. Đánh giá lại tính áp dụng đối với tổ chức và các đơn vị.
6. Xác định control, bằng chứng và hồ sơ cần cập nhật.
7. Giao hành động, người phụ trách và thời hạn.
8. Rà soát độc lập, phê duyệt phiên bản mapping và lưu lịch sử.

Không ghi đè lịch sử theo cách làm mất khả năng truy vết. Cần biết tại thời điểm kiểm toán, tổ chức đã sử dụng phiên bản nguồn và bản đồ nào.

## 13. Vai trò và trách nhiệm trong regulatory mapping

Mapping là hoạt động liên chức năng. Một mô hình tham khảo:

| Vai trò | Trách nhiệm |
|---|---|
| Pháp chế/tuân thủ | Xác định nguồn, diễn giải nghĩa vụ, phạm vi áp dụng và các thay đổi pháp lý. |
| Quản trị rủi ro/an toàn thông tin | Chuẩn hóa requirement liên quan đến an toàn thông tin, điều phối mapping và đánh giá khoảng trống. |
| Chủ sở hữu quy trình/dịch vụ | Xác nhận hoạt động thực tế, phạm vi và control thuộc trách nhiệm đơn vị. |
| Chủ sở hữu control | Thiết kế, vận hành, cung cấp bằng chứng và xử lý thiếu sót. |
| Kiến trúc/kỹ thuật/vận hành | Cung cấp thông tin hệ thống, cấu hình, luồng dữ liệu và bằng chứng kỹ thuật. |
| Quản lý nhà cung cấp | Xác định nghĩa vụ bên thứ ba, phạm vi dịch vụ, điều khoản và bằng chứng liên quan. |
| Lãnh đạo có thẩm quyền | Phê duyệt chính sách, nguồn lực, mức ưu tiên và quyết định xử lý rủi ro theo thẩm quyền. |
| Kiểm toán nội bộ/đánh giá độc lập | Đánh giá độc lập tính đầy đủ, độ tin cậy và hiệu lực của mapping/control theo phạm vi được giao. |

Người diễn giải nguồn và người vận hành control cần trao đổi thường xuyên. Pháp chế có thể xác định nghĩa vụ nhưng cần bộ phận kỹ thuật giải thích khả năng áp dụng vào hệ thống; kỹ thuật có thể mô tả control nhưng cần pháp chế xác nhận cách hiểu nghĩa vụ khi có vấn đề pháp lý.

## 14. Chỉ số theo dõi chất lượng mapping

Chỉ số giúp nhận biết bản đồ có được duy trì và có phản ánh đúng tình trạng đáp ứng hay không. Một số chỉ số tham khảo:

| Chỉ số | Cách hiểu | Lưu ý |
|---|---|---|
| Tỷ lệ requirement đã được xác định tính áp dụng | Số requirement có trạng thái áp dụng rõ / tổng requirement cần xem xét. | Không tính trạng thái “cần xác minh” như đã kết luận. |
| Tỷ lệ requirement có control liên kết | Số requirement áp dụng có ít nhất một control liên quan / tổng requirement áp dụng. | Liên kết chưa chứng minh control hiệu quả. |
| Tỷ lệ mapping có bằng chứng cập nhật | Số liên kết có evidence đúng kỳ và có thể truy xuất / tổng liên kết cần bằng chứng. | Cần xác định kỳ kiểm tra phù hợp. |
| Tỷ lệ khoảng trống quá hạn | Số hành động khắc phục quá hạn / tổng hành động còn mở. | Phân loại theo mức độ rủi ro và nghĩa vụ. |
| Thời gian cập nhật sau thay đổi nguồn | Thời gian từ khi phát hiện thay đổi đến khi hoàn tất phân tích tác động. | Cần đặt SLA phù hợp với ngày hiệu lực và mức tác động. |
| Tỷ lệ requirement có chủ sở hữu | Số requirement có người chịu trách nhiệm / tổng requirement áp dụng. | Người sở hữu cần có quyền tiếp cận và năng lực thực hiện. |

Chỉ số phải có định nghĩa, nguồn dữ liệu, tần suất, chủ sở hữu và ngưỡng cảnh báo. Không nên dùng tỷ lệ mapping cao làm bằng chứng duy nhất về tuân thủ. Một bản đồ có 100% requirement được liên kết vẫn có thể chứa control không hiệu lực hoặc bằng chứng không phù hợp.

## 15. Lỗi thường gặp khi mapping requirement và control

- **Đồng nhất nguồn với requirement:** ghi tên luật hoặc tiêu chuẩn nhưng không chỉ ra điều khoản và nghĩa vụ cụ thể.
- **Sao chép điều khoản quá dài:** một dòng chứa nhiều nghĩa vụ, không thể giao trách nhiệm hoặc đánh giá từng phần.
- **Tự thêm nghĩa vụ:** đưa thời hạn, tần suất hoặc yêu cầu kỹ thuật không có trong nguồn mà không phân biệt đó là tiêu chuẩn nội bộ.
- **Không xác định tính áp dụng:** đưa mọi điều khoản vào danh sách mà không xét đối tượng, phạm vi và điều kiện.
- **Đồng nhất control với công cụ:** ghi tên sản phẩm nhưng không mô tả hoạt động, phạm vi và kết quả.
- **Một-một hóa mapping:** ép mỗi requirement chỉ có một control hoặc một control chỉ hỗ trợ một requirement.
- **Liên kết hình thức:** gắn control có tên gần giống requirement nhưng không xử lý đúng mục tiêu.
- **Chỉ kiểm tra tài liệu:** chính sách tồn tại nhưng không có bằng chứng triển khai và vận hành.
- **Không xét kỳ đánh giá:** dùng bằng chứng hiện tại để kết luận cho giai đoạn trước.
- **Không lưu phiên bản:** không thể biết điều khoản và control nào có hiệu lực tại thời điểm được đánh giá.
- **Không có chủ sở hữu:** requirement hoặc khoảng trống không được theo dõi đến khi hoàn thành.
- **Không rà soát bên thứ ba:** bỏ sót nghĩa vụ được thực hiện thông qua nhà cung cấp hoặc nhà thầu phụ.

## 16. Bài tập áp dụng

Một công ty cung cấp dịch vụ xử lý đơn hàng trực tuyến. Công ty thu thập thông tin liên hệ và lịch sử giao dịch của khách hàng, thuê nhà cung cấp đám mây lưu trữ dữ liệu và sử dụng một đối tác khác để gửi thông báo. Bộ phận pháp chế nhận được yêu cầu cập nhật bản đồ quy định sau khi có thay đổi trong một nguồn nghĩa vụ áp dụng. Bản đồ hiện tại có một số dòng chỉ ghi tên văn bản, một số control liên kết với nhiều requirement nhưng không có bằng chứng cho kỳ đánh giá gần nhất.

**Yêu cầu:**

1. Xác định các nhóm nguồn có thể tạo requirement cho hoạt động của công ty; phân biệt nghĩa vụ pháp lý, hợp đồng và tiêu chuẩn tự nguyện.
2. Chọn một điều khoản giả định về bảo vệ dữ liệu hoặc quản lý truy cập và phân rã thành requirement có thể kiểm tra.
3. Xác định phạm vi áp dụng đối với công ty, nhà cung cấp đám mây và đối tác gửi thông báo.
4. Đề xuất ít nhất ba control liên quan và nêu mục tiêu của từng control.
5. Liệt kê evidence có thể chứng minh thiết kế, triển khai và hiệu lực vận hành.
6. Xây một dòng mapping gồm source reference, requirement ID, applicability, control ID, owner, evidence và trạng thái.
7. Xác định khoảng trống của mapping hiện tại và lập kế hoạch cập nhật khi nguồn nghĩa vụ thay đổi.

**Gợi ý phân tích:**

- Nguồn có thể gồm luật/quy định áp dụng cho hoạt động xử lý dữ liệu, hợp đồng với khách hàng, điều khoản dịch vụ của nhà cung cấp và chính sách nội bộ.
- Cần xác minh vai trò của công ty và từng nhà cung cấp trong luồng dữ liệu, loại dữ liệu, phạm vi dịch vụ và nghĩa vụ hợp đồng.
- Control có thể gồm quản lý truy cập, mã hóa, quản lý nhà cung cấp, giám sát, ứng phó sự cố và quản lý yêu cầu dữ liệu.
- Evidence có thể gồm cấu hình, phê duyệt, nhật ký, kết quả rà soát, báo cáo nhà cung cấp và hồ sơ xử lý sự cố.
- Không kết luận requirement được đáp ứng chỉ vì có control liên kết; phải xác minh phạm vi và bằng chứng đúng kỳ.
- Khi nguồn thay đổi, cần phân tích điều khoản, đánh giá tác động và cập nhật control/bằng chứng, đồng thời giữ lịch sử phiên bản.

## Ghi nhớ

- Requirement là nghĩa vụ hoặc kết quả cần đạt; control là cách tổ chức đáp ứng và duy trì yêu cầu; evidence chứng minh việc thực hiện.
- Nguồn yêu cầu có thể là luật, quy định, tiêu chuẩn, hợp đồng, cam kết hoặc chính sách; cần ghi rõ tính chất và cơ sở áp dụng.
- Đọc điều khoản trong ngữ cảnh, phân rã nghĩa vụ và xác định chủ thể, hành động, đối tượng, điều kiện, thời hạn và ngoại lệ.
- Kiểm tra tính áp dụng trước khi mapping và ghi căn cứ cho kết luận không áp dụng.
- Quan hệ requirement–control thường là nhiều–nhiều; mỗi liên kết cần có mục tiêu, phạm vi và bằng chứng phù hợp.
- Đánh giá đáp ứng phải xét thiết kế, phạm vi, triển khai, hiệu lực vận hành và bằng chứng trong kỳ.
- Khoảng trống cần có nguyên nhân, hành động, chủ sở hữu, thời hạn và tiêu chí kiểm chứng.
- Duy trì phiên bản, theo dõi thay đổi nguồn và rà soát mapping khi tổ chức hoặc hoạt động thay đổi.

Mapping requirement và control giúp tổ chức chuyển nghĩa vụ thành hoạt động có người chịu trách nhiệm, có bằng chứng và có thể kiểm tra. Bản đồ chỉ có giá trị khi phản ánh đúng nguồn đang áp dụng, control thực sự vận hành và các khoảng trống được theo dõi đến khi giải quyết.
