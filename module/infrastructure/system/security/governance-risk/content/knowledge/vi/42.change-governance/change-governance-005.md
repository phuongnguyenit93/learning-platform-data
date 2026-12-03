# Standard change

Trong vận hành hệ thống thông tin, nhiều thay đổi được thực hiện lặp lại với mục tiêu và cách triển khai đã biết: cấp một máy chủ từ mẫu chuẩn, gia hạn chứng thư theo quy trình đã kiểm thử, cập nhật cấu hình giám sát theo baseline hoặc thay đổi một tham số dịch vụ trong giới hạn đã phê duyệt. Nếu mỗi lần đều phải đi qua toàn bộ quy trình đánh giá và phê duyệt như một thay đổi mới, tổ chức có thể tạo ra nhiều thủ tục lặp lại, làm chậm vận hành và khiến người thực hiện tìm cách đi vòng quy trình.

**Standard change (thay đổi tiêu chuẩn)** là thay đổi có mức rủi ro thấp, lặp lại, đã được hiểu rõ, có quy trình thực hiện được tài liệu hóa, đã được kiểm thử hoặc chứng minh ổn định và được cấp có thẩm quyền phê duyệt trước theo một mô hình thay đổi xác định. Khi một yêu cầu đáp ứng đầy đủ tiêu chí của mô hình đã phê duyệt, tổ chức có thể cho phép thực hiện theo quy trình rút gọn hoặc cơ chế ủy quyền định trước.

Trong quản trị rủi ro an toàn thông tin, standard change giúp cân bằng tốc độ vận hành với kiểm soát. Tổ chức vẫn phải xác định phạm vi, điều kiện áp dụng, người có quyền thực hiện, bằng chứng, kiểm tra sau thay đổi và điều kiện dừng hoặc quay lui. Một thay đổi chỉ được xem là tiêu chuẩn khi nó đáp ứng đúng mô hình đã phê duyệt; tính lặp lại tự nó không đủ để phân loại.

## 1. Standard change là gì?

Standard change là một loại thay đổi được quản lý bằng mô hình đã được đánh giá và phê duyệt trước. Mô hình mô tả chính xác mục đích, phạm vi, điều kiện, các bước thực hiện, rủi ro, kiểm soát, tiêu chí thành công, kế hoạch quay lui và bằng chứng cần lưu.

Một standard change thường có các đặc điểm:

- **Lặp lại và có thể dự đoán:** các lần thực hiện có mục tiêu và kết quả tương tự.
- **Rủi ro thấp trong phạm vi xác định:** tác động tiềm tàng đã được đánh giá và nằm trong ngưỡng được phép.
- **Quy trình chuẩn hóa:** có runbook hoặc hướng dẫn từng bước, người thực hiện và điểm kiểm tra rõ ràng.
- **Đã được kiểm thử hoặc chứng minh:** cách triển khai đã có lịch sử thành công hoặc kết quả kiểm thử phù hợp.
- **Được phê duyệt trước:** cấp có thẩm quyền đã phê duyệt mô hình và điều kiện áp dụng.
- **Có thể kiểm tra và truy xuất:** mỗi lần thực hiện vẫn để lại bản ghi, kết quả và bằng chứng theo yêu cầu.
- **Có giới hạn và điều kiện loại trừ:** nếu yêu cầu vượt phạm vi hoặc điều kiện thay đổi, phải chuyển sang quy trình đánh giá khác.

Ví dụ có thể là tạo một máy ảo từ image đã được harden, trong một môi trường và cấu hình tài nguyên đã xác định; hoặc gia hạn chứng thư cho một nhóm dịch vụ đã có quy trình tự động, giám sát và quay lui được kiểm thử. Đây chỉ là ví dụ. Một thay đổi tương tự có thể không còn là standard change nếu ảnh hưởng đến hệ thống trọng yếu, thay đổi kiến trúc, mở rộng quyền hoặc phát sinh điều kiện chưa được đánh giá.

## 2. Vì sao cần standard change?

Quản lý thay đổi có hai nhu cầu song song: kiểm soát rủi ro do thay đổi gây ra và cho phép hoạt động vận hành diễn ra kịp thời. Standard change hỗ trợ hai nhu cầu này bằng cách đánh giá mô hình một lần ở cấp phù hợp, sau đó cho phép thực hiện nhiều lần trong các giới hạn đã xác định.

Giá trị chính gồm:

1. **Rút ngắn thời gian xử lý:** tránh lặp lại các bước đánh giá và phê duyệt giống nhau cho từng lần thực hiện trong phạm vi ổn định.
2. **Tăng tính nhất quán:** sử dụng cùng runbook, điều kiện và tiêu chí kiểm tra.
3. **Giảm lỗi thao tác:** hướng dẫn chuẩn hóa và tự động hóa giúp hạn chế sai sót do thực hiện tùy ý.
4. **Duy trì khả năng kiểm soát:** mô hình đã có chủ sở hữu, phê duyệt, giới hạn, bằng chứng và lịch rà soát.
5. **Hỗ trợ tự động hóa:** các thay đổi đủ điều kiện có thể được thực hiện qua pipeline hoặc workflow có kiểm soát.
6. **Tập trung đánh giá sâu vào thay đổi mới hoặc rủi ro cao:** nguồn lực quản lý thay đổi được sử dụng phù hợp hơn.
7. **Tạo dữ liệu vận hành:** kết quả mỗi lần chạy giúp đo tỷ lệ thành công, lỗi, rollback và xu hướng rủi ro.

Standard change không phải cơ chế bỏ qua change management. Cơ chế này chuyển phần đánh giá và phê duyệt lặp lại sang mô hình được phê duyệt trước, đồng thời vẫn giữ việc kiểm tra điều kiện của từng lần thực hiện.

## 3. Phân biệt standard change, normal change và emergency change

Ba loại thay đổi thường được sử dụng trong quản lý dịch vụ và vận hành công nghệ. Tổ chức cần định nghĩa tiêu chí cụ thể trong chính sách.

| Loại thay đổi | Đặc điểm | Cách phê duyệt thường gặp |
|---|---|---|
| Standard change | Lặp lại, rủi ro thấp, quy trình đã được tài liệu hóa và phê duyệt trước | Phê duyệt mô hình trước; từng yêu cầu được kiểm tra điều kiện và ủy quyền theo mô hình |
| Normal change | Không thuộc mô hình standard đã phê duyệt hoặc cần đánh giá riêng | Đánh giá tác động/rủi ro và phê duyệt theo thẩm quyền trước khi triển khai |
| Emergency change | Cần xử lý khẩn cấp để khôi phục dịch vụ, giảm nguy cơ nghiêm trọng hoặc đáp ứng tình huống khẩn | Phê duyệt khẩn cấp theo cơ chế riêng, lưu căn cứ và hậu kiểm sau triển khai |

Không nên phân loại một thay đổi là standard chỉ vì đã từng thực hiện. Nếu thay đổi có tác động lớn, chưa có quy trình ổn định, chứa bất định hoặc vượt giới hạn mô hình, cần đánh giá như normal change. Nếu cần xử lý ngay để hạn chế thiệt hại, có thể dùng emergency change theo quy trình khẩn cấp.

### 3.1. Ví dụ so sánh

- Cấp máy chủ từ image chuẩn, trong vùng mạng và cấu hình tài nguyên đã định nghĩa, có thể là standard change.
- Nâng cấp phiên bản cơ sở dữ liệu trọng yếu với thay đổi cấu trúc, phụ thuộc và thời gian dừng dịch vụ cần đánh giá riêng, thường là normal change.
- Cô lập khẩn cấp một máy chủ đang phát tán mã độc hoặc thu hồi khóa bị xâm phạm có thể cần emergency change.

Việc phân loại phụ thuộc môi trường, phạm vi, rủi ro và mô hình được tổ chức phê duyệt. Không có danh sách ví dụ nào tự động đúng cho mọi tổ chức.

## 4. Tiêu chí để một thay đổi trở thành standard change

Trước khi đưa một loại thay đổi vào danh mục standard, tổ chức cần chứng minh mô hình có thể được kiểm soát và lặp lại an toàn.

Các tiêu chí thường dùng:

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Tần suất/lặp lại | Thay đổi có phát sinh thường xuyên và có mẫu thực hiện ổn định không? |
| Mức độ rủi ro | Rủi ro vốn có và residual risk của mô hình có nằm trong ngưỡng cho phép không? |
| Tính dự đoán | Kết quả và tác động có thể dự đoán trong phạm vi xác định không? |
| Tài liệu hóa | Có runbook, điều kiện đầu vào, bước thực hiện và tiêu chí hoàn thành không? |
| Kiểm thử | Quy trình đã được kiểm thử trong môi trường phù hợp hoặc có lịch sử vận hành đủ tin cậy chưa? |
| Phạm vi | Hệ thống, môi trường, phiên bản, nhóm người dùng và cấu hình có giới hạn rõ không? |
| Năng lực | Người thực hiện có được ủy quyền và có năng lực phù hợp không? |
| Kiểm soát bảo mật | Có kiểm soát truy cập, phân tách nhiệm vụ, logging và xác minh sau thay đổi không? |
| Quay lui/khôi phục | Có phương án quay lui hoặc phục hồi khả thi và đã kiểm tra chưa? |
| Bằng chứng | Có thể lưu bản ghi yêu cầu, người thực hiện, thời gian, kết quả và ngoại lệ không? |
| Giám sát | Có chỉ số và điều kiện để tạm dừng hoặc thu hồi mô hình không? |
| Phê duyệt | Chủ sở hữu và cấp có thẩm quyền đã phê duyệt mô hình, phạm vi và thời hạn chưa? |

Một tổ chức có thể đặt tiêu chí bổ sung như giới hạn thời gian dừng dịch vụ, số lượng tài sản mỗi lần, loại dữ liệu, mức quyền cần sử dụng, cửa sổ thay đổi hoặc yêu cầu thông báo cho khách hàng.

### 4.1. Trường hợp không phù hợp để chuẩn hóa

Không nên đưa vào danh mục standard nếu:

- Tác động tiềm tàng cao hoặc chưa hiểu rõ.
- Mỗi lần thực hiện cần quyết định kiến trúc hoặc nghiệp vụ riêng.
- Có khả năng ảnh hưởng dữ liệu trọng yếu, quyền truy cập đặc quyền hoặc dịch vụ thiết yếu ngoài giới hạn đã kiểm soát.
- Quy trình thường xuyên thất bại, cần xử lý thủ công tùy tình huống hoặc chưa có phương án rollback tin cậy.
- Phụ thuộc vào nhà cung cấp hoặc điều kiện bên ngoài chưa ổn định.
- Chưa có chủ sở hữu, người phê duyệt hoặc bằng chứng phù hợp.
- Đã có sự cố hoặc thay đổi môi trường khiến đánh giá trước đó không còn phù hợp.

## 5. Standard change model và danh mục thay đổi tiêu chuẩn

Một standard change model là bản mô tả được phê duyệt trước cho một loại thay đổi. Danh mục standard changes là tập hợp các mô hình còn hiệu lực mà người dùng và nhóm vận hành có thể lựa chọn.

Một mô hình nên có các trường:

| Trường | Nội dung cần ghi |
|---|---|
| Standard Change ID | Mã định danh duy nhất |
| Tên/mục đích | Thay đổi thực hiện điều gì và vì sao cần thiết |
| Phạm vi được phép | Hệ thống, môi trường, phiên bản, tài sản và đơn vị áp dụng |
| Điều kiện đầu vào | Điều kiện cần có trước khi bắt đầu |
| Điều kiện loại trừ | Trường hợp không được dùng mô hình này |
| Mức rủi ro và tác động | Đánh giá, giả định và giới hạn đã phê duyệt |
| Runbook | Các bước thực hiện, người thực hiện và điểm kiểm tra |
| Kiểm soát bảo mật | Phê duyệt, quyền, xác thực, logging, kiểm tra và phân tách nhiệm vụ |
| Lịch/cửa sổ thực hiện | Thời gian, tần suất và hạn chế vận hành |
| Tiêu chí thành công | Kết quả cần đạt và cách xác minh |
| Kế hoạch rollback | Điều kiện kích hoạt, bước quay lui, người quyết định và thời gian |
| Bằng chứng | Hồ sơ cần lưu cho từng lần thực hiện |
| Chủ sở hữu mô hình | Người duy trì nội dung và đánh giá lại |
| Cấp phê duyệt | Người hoặc hội đồng phê duyệt mô hình |
| Ngày hiệu lực/hết hạn | Thời điểm bắt đầu và thời điểm phải rà soát/gia hạn |
| Lịch sử | Phiên bản, thay đổi, sự cố và quyết định liên quan |

Mô hình cần được quản lý phiên bản. Khi thay đổi runbook, phạm vi, quyền, công cụ hoặc điều kiện, chủ sở hữu phải đánh giá xem thay đổi đó có cần phê duyệt lại hay không.

## 6. Vai trò và trách nhiệm

Standard change cần phân định trách nhiệm giữa người đề xuất, người sở hữu mô hình, người thực hiện, người phê duyệt và người giám sát.

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Change Manager | Duy trì quy trình, danh mục, trạng thái và báo cáo quản lý thay đổi |
| Chủ sở hữu dịch vụ/hệ thống | Xác nhận phạm vi, tác động nghiệp vụ và điều kiện vận hành |
| Chủ sở hữu standard change model | Thiết kế, tài liệu hóa, rà soát và đề xuất thay đổi mô hình |
| Change Authority/CAB theo phân quyền | Phê duyệt mô hình, phạm vi, điều kiện và thay đổi có rủi ro cần xem xét |
| Người thực hiện | Kiểm tra điều kiện, thực hiện đúng runbook, lưu bằng chứng và báo cáo sai lệch |
| An toàn thông tin | Xem xét tác động bảo mật, quyền, dữ liệu, logging và kiểm soát kỹ thuật |
| Quản trị rủi ro | Hỗ trợ đánh giá rủi ro, appetite, ngoại lệ và rủi ro còn lại |
| Chủ sở hữu kiểm soát | Xác nhận kiểm soát trước/sau thay đổi được duy trì |
| Bộ phận vận hành/giám sát | Theo dõi cảnh báo, dịch vụ và kết quả sau triển khai |
| Kiểm toán/đảm bảo độc lập | Đánh giá độc lập thiết kế và hiệu lực quy trình khi thuộc phạm vi |

Một mô hình có thể được phê duyệt ở cấp Change Authority, nhưng từng lần thực hiện chỉ được ủy quyền cho vai trò được nêu trong mô hình. Người thực hiện không được tự mở rộng phạm vi hoặc tự bỏ qua điều kiện đầu vào.

## 7. Đánh giá rủi ro cho standard change

Mặc dù standard change thường có rủi ro thấp, tổ chức vẫn cần đánh giá rủi ro của mô hình trước khi phê duyệt và xem xét rủi ro phát sinh ở từng lần thực hiện.

### 7.1. Thành phần rủi ro cần xem xét

- **Tính sẵn sàng:** thay đổi có thể gây gián đoạn, suy giảm hiệu năng hoặc lỗi phụ thuộc không?
- **Bảo mật:** có thay đổi quyền, cấu hình mạng, chứng thư, khóa, bí mật hoặc bề mặt tấn công không?
- **Toàn vẹn:** dữ liệu hoặc cấu hình có thể bị sai lệch, ghi đè hoặc mất không?
- **Quyền riêng tư:** thay đổi có làm thay đổi mục đích, nơi xử lý, người truy cập hoặc luồng dữ liệu không?
- **Tuân thủ/hợp đồng:** có ảnh hưởng đến nghĩa vụ lưu trữ, thông báo, kiểm toán, vị trí dữ liệu hoặc SLA không?
- **Phụ thuộc:** có ảnh hưởng hệ thống dùng chung, nhà cung cấp hoặc dịch vụ downstream không?
- **Khả năng phục hồi:** có thể rollback hoặc khôi phục trong giới hạn đã định không?
- **Tính tích lũy:** nhiều lần thực hiện nhỏ có thể tạo tác động lớn khi cộng dồn không?

### 7.2. Rủi ro vốn có và rủi ro còn lại

Đánh giá inherent risk dựa trên kịch bản trước khi tính tác dụng của kiểm soát. Sau đó xem xét runbook, giới hạn phạm vi, phê duyệt, kiểm tra, tự động hóa, logging và rollback để xác định residual risk của mô hình.

Nếu residual risk vượt khẩu vị hoặc giới hạn của tổ chức, mô hình không nên được phê duyệt ở dạng standard. Có thể thiết kế lại phạm vi, bổ sung kiểm soát hoặc xử lý từng lần như normal change.

### 7.3. Kiểm tra rủi ro của từng lần thực hiện

Ngay cả khi mô hình đã được phê duyệt, mỗi yêu cầu vẫn cần xác nhận các điều kiện như:

- Đúng tài sản, môi trường, phiên bản và chủ sở hữu.
- Không có thay đổi hoặc sự cố đang diễn ra khiến điều kiện ban đầu không còn đúng.
- Đủ dung lượng, bản sao lưu, cửa sổ và phụ thuộc cần thiết.
- Người thực hiện có quyền và năng lực phù hợp.
- Không vượt giới hạn số lượng, thời gian, mức quyền hoặc phạm vi.
- Có phương án dừng hoặc rollback sẵn sàng.

Nếu bất kỳ điều kiện quan trọng nào không đạt, yêu cầu phải dừng để đánh giá lại hoặc chuyển loại thay đổi.

## 8. Quy trình phê duyệt mô hình standard change

Trước khi sử dụng thường xuyên, mô hình cần trải qua một quy trình thiết kế và phê duyệt có bằng chứng.

### Bước 1: Đề xuất loại thay đổi

Đơn vị vận hành xác định thay đổi lặp lại, mục đích, tần suất, phạm vi, vấn đề hiện tại và lợi ích khi chuẩn hóa.

### Bước 2: Xác định phạm vi và điều kiện

Mô tả hệ thống, môi trường, phiên bản, tài sản, dữ liệu, quyền và các điều kiện áp dụng. Ghi rõ trường hợp bị loại trừ.

### Bước 3: Đánh giá rủi ro và tác động

Phân tích kịch bản lỗi, tác động đến dịch vụ, dữ liệu, bảo mật, tuân thủ và phụ thuộc. Xác định inherent risk và residual risk dự kiến.

### Bước 4: Thiết kế runbook và kiểm soát

Viết các bước thực hiện, điều kiện đầu vào, kiểm tra trước/sau, điểm dừng, phân quyền, logging, rollback và tiêu chí thành công.

### Bước 5: Kiểm thử

Thử nghiệm trong môi trường phù hợp, kiểm tra tình huống thành công, thất bại, gián đoạn, rollback và ngoại lệ. Ghi kết quả và giới hạn.

### Bước 6: Rà soát chuyên môn

Chủ sở hữu dịch vụ, vận hành, an toàn thông tin, quản trị rủi ro và các bên liên quan xem xét thiết kế. Xác nhận các ràng buộc hợp đồng, cửa sổ và phụ thuộc.

### Bước 7: Phê duyệt mô hình

Change Authority hoặc cấp được ủy quyền phê duyệt mô hình, phạm vi, rủi ro, runbook, quyền thực hiện, tiêu chí và thời hạn rà soát.

### Bước 8: Công bố vào danh mục

Gán mã, phiên bản, trạng thái, chủ sở hữu, ngày hiệu lực và đường dẫn tài liệu. Thông báo cho nhóm được phép sử dụng.

### Bước 9: Theo dõi hiệu lực

Thu thập kết quả từng lần thực hiện, theo dõi lỗi, rollback, sự cố và ngoại lệ. Đánh giá lại khi đạt ngưỡng hoặc đến kỳ rà soát.

## 9. Quy trình thực hiện một standard change

Việc phê duyệt mô hình không đồng nghĩa mọi yêu cầu đều tự động đủ điều kiện. Mỗi lần thực hiện cần có bản ghi và kiểm tra điều kiện.

### Bước 1: Tạo yêu cầu

Người yêu cầu chọn đúng Standard Change ID, nêu tài sản, môi trường, thời gian, mục đích và thông tin cần thiết. Nếu không tìm được mô hình phù hợp, không tự chọn một mô hình gần giống.

### Bước 2: Kiểm tra điều kiện áp dụng

Đối chiếu yêu cầu với phạm vi, điều kiện đầu vào và trường hợp loại trừ. Xác minh chủ sở hữu, quyền, phụ thuộc, cửa sổ và tình trạng hệ thống.

### Bước 3: Xác nhận ủy quyền

Hệ thống hoặc vai trò được giao xác nhận yêu cầu đủ điều kiện theo mô hình. Nếu mô hình yêu cầu phê duyệt riêng cho từng lần, phải có phê duyệt đó trước khi thực hiện.

### Bước 4: Chuẩn bị

Kiểm tra backup/snapshot nếu cần, xác nhận phương án rollback, thông báo bên liên quan, kiểm tra giám sát và chuẩn bị nguồn lực.

### Bước 5: Thực hiện theo runbook

Thực hiện đúng phiên bản quy trình đã phê duyệt. Ghi thời điểm, người thực hiện, lệnh hoặc thao tác quan trọng, kết quả và các sai lệch.

### Bước 6: Kiểm tra sau thay đổi

Xác minh dịch vụ, cấu hình, bảo mật, dữ liệu và tích hợp hoạt động theo tiêu chí. Kiểm tra log, cảnh báo và các chỉ số liên quan.

### Bước 7: Hoàn tất hoặc rollback

Nếu tiêu chí thành công đạt, cập nhật trạng thái hoàn tất và lưu bằng chứng. Nếu thất bại hoặc có điều kiện dừng, thực hiện rollback theo runbook và thông báo theo quy trình.

### Bước 8: Đóng bản ghi và cập nhật dữ liệu

Lưu kết quả, ngoại lệ, thời gian, người thực hiện và liên kết đến bằng chứng. Cập nhật CMDB hoặc danh mục tài sản nếu trạng thái tài sản thay đổi.

## 10. Kiểm soát bảo mật trong standard change

Một mô hình thay đổi tiêu chuẩn cần tích hợp kiểm soát an toàn thông tin ngay trong quy trình, thay vì bổ sung sau khi thiết kế xong.

### 10.1. Xác thực và phân quyền

Chỉ người được ủy quyền mới có thể yêu cầu hoặc thực hiện mô hình. Tài khoản sử dụng cần định danh được, áp dụng MFA phù hợp và quyền tối thiểu. Với thay đổi đặc quyền, cần kiểm soát phiên, lưu log và xem xét phân tách người yêu cầu với người thực hiện/phê duyệt khi cần.

### 10.2. Bảo vệ cấu hình và mã nguồn

Runbook, script, template, image và cấu hình chuẩn cần được quản lý phiên bản, rà soát và bảo vệ khỏi sửa đổi trái phép. Pipeline phải lấy đúng phiên bản được phê duyệt và xác minh nguồn artifact.

### 10.3. Kiểm soát bí mật và khóa

Không ghi mật khẩu, token, private key hoặc secret trực tiếp vào script hay ticket. Sử dụng kho quản lý bí mật được phê duyệt, giới hạn quyền và ghi nhận hoạt động truy cập.

### 10.4. Logging và giám sát

Ghi nhận ai thực hiện, thay đổi gì, ở đâu, khi nào, từ phiên bản nào sang phiên bản nào và kết quả ra sao. Log cần được bảo vệ, đồng bộ thời gian và có thể truy xuất khi kiểm tra.

### 10.5. Phân tách nhiệm vụ

Với mô hình có ảnh hưởng đến dữ liệu hoặc quyền trọng yếu, không để một cá nhân có thể tự đề xuất, tự sửa runbook, tự phê duyệt và tự xác nhận kết quả mà không có kiểm tra phù hợp.

### 10.6. Bảo vệ dữ liệu và quyền riêng tư

Đánh giá liệu thay đổi có làm phát sinh dữ liệu mới, thay đổi vị trí xử lý, quyền truy cập, retention hoặc chia sẻ dữ liệu không. Nếu có, cần đánh giá lại nghĩa vụ và kiểm soát liên quan trước khi áp dụng mô hình.

## 11. Tự động hóa standard change

Tự động hóa có thể giúp thực hiện thay đổi nhất quán, nhưng cũng có thể nhân rộng lỗi nhanh hơn nếu mô hình hoặc pipeline sai.

Một pipeline standard change nên có:

- Xác thực yêu cầu và Standard Change ID.
- Kiểm tra điều kiện đầu vào, phạm vi và quyền thực hiện.
- Lấy artifact hoặc template từ nguồn được kiểm soát.
- Kiểm tra chính sách, cấu hình và trạng thái phụ thuộc.
- Thực hiện theo thứ tự và giới hạn đã định.
- Kiểm tra sau thay đổi và xác nhận tiêu chí thành công.
- Tự động dừng hoặc rollback khi phát hiện điều kiện lỗi.
- Ghi log, kết quả và bằng chứng vào hệ thống quản lý.

### 11.1. Guardrails cho pipeline

Guardrails là các điều kiện kỹ thuật ngăn pipeline thực hiện hành động vượt phạm vi. Ví dụ:

- Chỉ cho phép image đã được ký hoặc xác minh nguồn.
- Chặn triển khai nếu phát hiện cấu hình không đạt baseline.
- Giới hạn số lượng tài nguyên được tạo trong một lần.
- Không cho phép áp dụng vào môi trường sản xuất nếu yêu cầu thuộc danh mục thử nghiệm.
- Dừng nếu có cảnh báo sự cố hoặc thay đổi xung đột.
- Yêu cầu xác nhận bổ sung khi thay đổi vượt ngưỡng tác động.

Pipeline cần được kiểm thử và quản lý phiên bản giống như một thành phần hệ thống. Thay đổi logic guardrail hoặc quyền pipeline có thể tự nó là một change cần đánh giá.

## 12. Ví dụ thực hành: cấp máy ảo từ image chuẩn

Một tổ chức thường xuyên cần tạo máy ảo cho môi trường phát triển nội bộ. Nhóm hạ tầng đề xuất mô hình standard change để tạo máy ảo từ image đã được harden và phê duyệt.

### 12.1. Phạm vi mô hình

- Chỉ áp dụng cho môi trường phát triển và kiểm thử.
- Chỉ dùng image có phiên bản, chữ ký hoặc checksum được xác minh.
- Giới hạn cấu hình CPU, RAM, dung lượng và mạng theo danh mục.
- Không chứa dữ liệu sản xuất hoặc dữ liệu cá nhân thật.
- Không cấp quyền quản trị ngoài nhóm được ủy quyền.
- Máy ảo có nhãn chủ sở hữu, mục đích và ngày hết hạn.
- Không cho phép mở cổng truy cập Internet trực tiếp ngoài baseline.

### 12.2. Đánh giá rủi ro và kiểm soát

| Rủi ro | Kiểm soát trong mô hình | Bằng chứng |
|---|---|---|
| Image bị thay đổi hoặc không an toàn | Chỉ dùng image được phê duyệt, kiểm tra chữ ký/checksum | Image ID, phiên bản, kết quả xác minh |
| Cấu hình mạng mở rộng ngoài dự kiến | Áp dụng network template và policy guardrail | Cấu hình mạng, kết quả policy check |
| Máy ảo không có chủ sở hữu | Bắt buộc gắn owner, mục đích và ngày hết hạn | Yêu cầu, tag tài sản, bản ghi CMDB |
| Tạo tài nguyên vượt ngân sách hoặc phạm vi | Giới hạn quota và cấu hình | Log quota, kết quả pipeline |
| Secret bị đưa vào image | Quét image và sử dụng secret manager | Báo cáo scan, log truy cập secret |

### 12.3. Điều kiện chuyển sang normal change

Nếu yêu cầu cần image mới chưa được phê duyệt, kết nối đến mạng sản xuất, dữ liệu thật, cấu hình vượt quota hoặc quyền đặc biệt, mô hình standard không còn phù hợp. Yêu cầu phải dừng và chuyển sang đánh giá riêng.

### 12.4. Kiểm tra sau thực hiện

Pipeline xác minh máy ảo được tạo từ đúng image, cấu hình đạt baseline, mạng đúng phạm vi, agent giám sát hoạt động, chủ sở hữu và ngày hết hạn được ghi nhận. Nếu một kiểm tra không đạt, pipeline dừng hoặc thực hiện rollback theo mô hình.

## 13. Ví dụ thực hành: gia hạn chứng thư dịch vụ

Một nhóm vận hành gia hạn định kỳ chứng thư TLS cho một nhóm endpoint nội bộ. Quy trình có thể được chuẩn hóa nếu phạm vi, CA, tên miền, cơ chế triển khai, kiểm tra chuỗi chứng thư và rollback đã được xác định.

Điều kiện mô hình có thể gồm:

- Chỉ áp dụng cho danh sách endpoint và tên miền đã đăng ký.
- Chứng thư phát hành từ CA được phê duyệt.
- Khóa riêng được tạo/lưu trong cơ chế quản lý khóa phù hợp.
- Có kiểm tra ngày hết hạn, SAN, thuật toán và chuỗi tin cậy.
- Có cơ chế triển khai và xác minh từ nhiều điểm quan sát.
- Có phương án quay lại chứng thư trước nếu triển khai thất bại.
- Không áp dụng khi đổi CA, đổi thuật toán, đổi kiến trúc TLS hoặc thay đổi phạm vi dịch vụ.

Mỗi lần thực hiện cần lưu yêu cầu, endpoint, serial/fingerprint, thời điểm, người hoặc pipeline thực hiện, kết quả kiểm tra và bằng chứng không để lộ private key. Nếu phát hiện khóa bị nghi xâm phạm, đây không còn là một lần gia hạn định kỳ thông thường; cần kích hoạt quy trình xử lý sự cố hoặc thay đổi khẩn cấp phù hợp.

## 14. Điều kiện dừng, rollback và xử lý thất bại

Mô hình phải xác định trước khi nào cần dừng và ai có quyền quyết định. Không nên để người thực hiện tự suy đoán khi gặp tình huống ngoài runbook.

Điều kiện dừng có thể gồm:

- Phạm vi hoặc tài sản không khớp yêu cầu.
- Phiên bản artifact, image hoặc script không đúng.
- Kiểm tra bảo mật trước thay đổi không đạt.
- Phát hiện sự cố, cảnh báo nghiêm trọng hoặc thay đổi xung đột.
- Thiếu backup, snapshot hoặc khả năng rollback theo yêu cầu.
- Không thể xác minh quyền hoặc người thực hiện.
- Thay đổi có nguy cơ vượt thời gian dừng hoặc tác động đã phê duyệt.
- Tiêu chí sau thay đổi không đạt.

Kế hoạch rollback cần xác định:

1. Điều kiện kích hoạt rollback.
2. Người có quyền ra quyết định hoặc quy tắc tự động.
3. Các bước quay lại trạng thái trước.
4. Dữ liệu hoặc giao dịch cần đối soát.
5. Thời gian dự kiến và giới hạn khôi phục.
6. Cách xác minh dịch vụ và bảo mật sau rollback.
7. Cách thông báo và ghi nhận sự kiện.

Nếu rollback không khả thi, mô hình phải có phương án khôi phục hoặc giảm thiểu thay thế được phê duyệt. Sau một lần thất bại, cần ghi nhận nguyên nhân, đánh giá liệu mô hình còn phù hợp và xem xét tạm dừng danh mục nếu có dấu hiệu lỗi hệ thống.

## 15. Quản lý ngoại lệ và chuyển loại thay đổi

Người yêu cầu có thể gặp trường hợp gần giống mô hình nhưng không đáp ứng một điều kiện. Không nên bỏ qua điều kiện hoặc tự sửa runbook để hoàn tất.

Quy trình xử lý:

1. Ghi nhận điều kiện không đạt và lý do.
2. Dừng việc thực hiện theo standard change.
3. Xác định liệu có thể điều chỉnh yêu cầu để nằm trong phạm vi hay không.
4. Nếu cần thay đổi phạm vi hoặc thiết kế, tạo normal change để đánh giá riêng.
5. Nếu có tình huống khẩn cấp, kích hoạt quy trình emergency change theo thẩm quyền.
6. Ghi liên kết giữa yêu cầu ban đầu và bản ghi thay đổi mới.
7. Cập nhật mô hình nếu phát hiện điều kiện thường xuyên không phù hợp.

Ngoại lệ không được dùng để hợp thức hóa việc vượt giới hạn đã phê duyệt. Nếu tổ chức muốn thay đổi giới hạn mô hình, phải rà soát rủi ro, kiểm thử và phê duyệt lại mô hình trước khi áp dụng.

## 16. Rà soát, gia hạn và thu hồi standard change model

Mô hình standard cần được xem xét định kỳ và theo sự kiện. Một mô hình từng an toàn có thể trở nên không phù hợp khi hệ thống, mối đe dọa, kiến trúc, phiên bản hoặc yêu cầu pháp lý thay đổi.

Các điều kiện kích hoạt rà soát:

- Có sự cố hoặc near miss liên quan đến mô hình.
- Tỷ lệ thất bại, rollback hoặc ngoại lệ tăng.
- Thay đổi hệ thống, kiến trúc, nhà cung cấp, công cụ hoặc runbook.
- Thay đổi về dữ liệu, quyền truy cập hoặc mức độ trọng yếu.
- Thay đổi baseline, chính sách, nghĩa vụ pháp lý hoặc hợp đồng.
- Có lỗ hổng mới ảnh hưởng đến thành phần được thay đổi.
- Đến kỳ rà soát hoặc hết hạn phê duyệt.
- Chủ sở hữu hoặc người thực hiện không còn phù hợp.

Kết quả rà soát có thể là giữ nguyên, cập nhật và phê duyệt lại, giới hạn phạm vi, tạm dừng hoặc thu hồi mô hình. Khi thu hồi, cần ngăn yêu cầu mới sử dụng mô hình và xử lý các yêu cầu đang mở.

## 17. Bằng chứng và hồ sơ quản lý

Quản lý standard change cần bằng chứng ở cả cấp mô hình và cấp từng lần thực hiện.

### 17.1. Hồ sơ mô hình

- Đề xuất và lý do chuẩn hóa.
- Mô tả phạm vi, điều kiện và trường hợp loại trừ.
- Đánh giá rủi ro và tác động.
- Runbook, script, template và phiên bản.
- Kết quả kiểm thử, rollback và rà soát bảo mật.
- Quyết định phê duyệt, người phê duyệt và thời hạn.
- Chủ sở hữu, lịch sử sửa đổi và ngày rà soát.

### 17.2. Hồ sơ từng lần thực hiện

- Standard Change ID và yêu cầu liên quan.
- Tài sản, môi trường, phiên bản và phạm vi thực hiện.
- Người yêu cầu, người thực hiện và thời gian.
- Kết quả kiểm tra điều kiện và ủy quyền.
- Nhật ký thao tác hoặc pipeline run ID.
- Kết quả kiểm tra sau thay đổi.
- Rollback, sai lệch hoặc ngoại lệ nếu có.
- Liên kết bằng chứng và cập nhật danh mục tài sản.

Hồ sơ cần được lưu trong hệ thống quản lý thay đổi hoặc kho được phê duyệt, có quyền truy cập phù hợp, thời hạn lưu giữ và khả năng truy xuất. Không đưa bí mật, token hoặc khóa riêng vào ticket hay log.

## 18. Chỉ số theo dõi hiệu lực standard change

Chỉ số giúp nhận diện mô hình nào ổn định, mô hình nào cần rà soát và mức độ kiểm soát có bị suy giảm không.

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Số lần thực hiện theo mô hình | Mức độ sử dụng | Xác định mô hình phổ biến và tải vận hành |
| Tỷ lệ thành công lần đầu | Mức độ thực hiện đạt tiêu chí ngay lần đầu | Theo dõi chất lượng runbook và điều kiện đầu vào |
| Tỷ lệ thất bại | Tỷ lệ lần thực hiện không đạt | Kích hoạt phân tích nguyên nhân khi tăng |
| Tỷ lệ rollback | Tần suất phải quay lại trạng thái trước | Đánh giá độ ổn định và mức rủi ro |
| Tỷ lệ yêu cầu bị chuyển loại | Mức độ yêu cầu không phù hợp mô hình | Rà soát tiêu chí, phạm vi và cách người dùng chọn |
| Số ngoại lệ/vi phạm điều kiện | Mức độ vượt giới hạn mô hình | Kiểm tra quyền, đào tạo và guardrails |
| Sự cố liên quan | Tác động thực tế sau thay đổi | Đánh giá lại mô hình và residual risk |
| Tuổi mô hình và ngày rà soát | Mức độ cập nhật | Nhắc rà soát hoặc tự động hết hạn theo chính sách |
| Tỷ lệ bản ghi đủ bằng chứng | Khả năng truy xuất và kiểm toán | Phát hiện thiếu log, phê duyệt hoặc kiểm tra sau thay đổi |

Không nên tối ưu chỉ số tốc độ hoặc số lượng standard change. Nếu thời gian xử lý giảm nhưng lỗi và rollback tăng, mô hình có thể đang được áp dụng quá rộng. Chỉ số cần có định nghĩa, phạm vi, nguồn dữ liệu và ngưỡng cảnh báo.

## 19. Tích hợp standard change với các quy trình khác

Standard change có liên hệ với nhiều hoạt động quản trị và vận hành:

- **Configuration Management/CMDB:** cập nhật trạng thái, phiên bản và quan hệ phụ thuộc của tài sản.
- **Release Management:** điều phối phát hành, artifact và lịch triển khai.
- **Incident Management:** xử lý khi thay đổi gây sự cố hoặc phát hiện bất thường.
- **Problem Management:** phân tích nguyên nhân gốc của lỗi lặp lại trong mô hình.
- **Vulnerability Management:** đảm bảo thay đổi vá lỗi hoặc cấu hình đáp ứng mức ưu tiên và kiểm thử.
- **Access Management:** kiểm soát quyền yêu cầu, phê duyệt và thực hiện thay đổi.
- **Risk Management:** đánh giá rủi ro, residual risk, appetite và ngoại lệ.
- **Compliance Management:** kiểm tra nghĩa vụ pháp lý, hợp đồng và yêu cầu lưu bằng chứng.
- **Business Continuity/DR:** bảo đảm phương án rollback, khôi phục và phụ thuộc phục hồi phù hợp.
- **Supplier Management:** quản lý thay đổi do nhà cung cấp thực hiện và trách nhiệm chia sẻ.

Khi thay đổi ảnh hưởng đến nhiều quy trình, bản ghi standard change cần liên kết với các hồ sơ liên quan thay vì tạo thông tin tách rời.

## 20. Những sai lầm thường gặp

- **Coi thay đổi lặp lại là standard:** tần suất không chứng minh rủi ro thấp hoặc quy trình ổn định.
- **Phê duyệt mô hình quá rộng:** phạm vi chung chung khiến người dùng áp dụng cho tài sản hoặc môi trường chưa được đánh giá.
- **Không có điều kiện loại trừ:** yêu cầu bất thường vẫn được thực hiện theo runbook tiêu chuẩn.
- **Không kiểm tra từng lần:** mô hình được phê duyệt nhưng trạng thái hệ thống hoặc phụ thuộc đã thay đổi.
- **Runbook lỗi thời:** script, phiên bản hoặc bước kiểm tra không còn phù hợp với môi trường.
- **Không có rollback khả thi:** chỉ ghi “có thể khôi phục” mà chưa kiểm thử cách thực hiện.
- **Thiếu bằng chứng:** không lưu người thực hiện, thời điểm, phiên bản, kết quả và ngoại lệ.
- **Tự động hóa không có guardrail:** pipeline có thể nhân rộng cấu hình sai hoặc vượt phạm vi.
- **Không rà soát sau sự cố:** mô hình tiếp tục được sử dụng dù đã có lỗi hoặc near miss.
- **Dùng standard để né phê duyệt:** đổi nhãn loại thay đổi nhằm tránh đánh giá rủi ro hoặc kiểm soát cần thiết.
- **Không quản lý quyền:** người không đủ thẩm quyền có thể thực hiện thay đổi đặc quyền.
- **Không phân biệt phê duyệt mô hình và ủy quyền thực hiện:** người dùng hiểu nhầm rằng mọi yêu cầu tương tự đều được phép.

## 21. Bài tập tự kiểm tra

Một nhóm vận hành muốn đưa thao tác mở rộng dung lượng ổ đĩa cho máy chủ ứng dụng vào danh mục standard change. Trong sáu tháng qua, nhóm đã thực hiện thao tác này nhiều lần. Tuy nhiên, mỗi lần cần kiểm tra mức sử dụng, loại ổ đĩa, dung lượng dự phòng, cấu hình phân vùng, trạng thái backup và tác động đến hiệu năng. Một số máy chủ chạy cơ sở dữ liệu trọng yếu; các máy chủ khác thuộc môi trường phát triển.

Hãy đề xuất cách quản lý:

1. Có nên đưa toàn bộ thao tác mở rộng dung lượng vào một standard change model không? Vì sao?
2. Những điều kiện nào cần xác định để giới hạn phạm vi?
3. Cần đánh giá rủi ro và kiểm soát nào?
4. Trường hợp nào phải chuyển sang normal change?
5. Bằng chứng nào cần lưu cho mỗi lần thực hiện?
6. Chỉ số nào giúp quyết định tiếp tục, cập nhật hay thu hồi mô hình?

**Gợi ý trả lời:**

- Không nên gom mọi loại máy chủ và tình huống vào một mô hình duy nhất nếu mức trọng yếu và tác động khác nhau. Có thể xây mô hình giới hạn cho môi trường phát triển với loại ổ đĩa, hệ thống tệp và mức dung lượng đã xác định; máy chủ cơ sở dữ liệu trọng yếu có thể cần đánh giá riêng.
- Điều kiện cần gồm hệ thống/nhóm môi trường, loại ổ đĩa, ngưỡng dung lượng, trạng thái backup, dung lượng dự phòng, cửa sổ, phụ thuộc, người thực hiện và điều kiện loại trừ.
- Rủi ro gồm gián đoạn, lỗi hệ thống tệp, ảnh hưởng hiệu năng, thiếu backup, sai phân vùng và tác động dữ liệu. Kiểm soát gồm kiểm tra trước, xác minh backup, giới hạn quyền, runbook, giám sát, rollback/restore và kiểm tra sau.
- Chuyển normal change nếu vượt ngưỡng, thay đổi kiến trúc lưu trữ, tác động cơ sở dữ liệu trọng yếu, thiếu backup, cần dừng dịch vụ ngoài giới hạn hoặc có phụ thuộc chưa đánh giá.
- Lưu yêu cầu, tài sản, dung lượng trước/sau, kết quả kiểm tra backup, người thực hiện, thời điểm, log thao tác, kết quả kiểm tra dịch vụ và rollback nếu có.
- Theo dõi tỷ lệ thành công, lỗi, rollback, sự cố, ngoại lệ, yêu cầu chuyển loại và mức độ đầy đủ bằng chứng.

Điểm chính là xác định mô hình đủ hẹp để có thể dự đoán và kiểm soát. Nếu một yêu cầu cần đánh giá riêng vì điều kiện hoặc tác động khác biệt, phải chuyển sang loại thay đổi phù hợp.

## 22. Kết nối standard change với chu trình quản trị rủi ro

Standard change giúp tổ chức quản lý những thay đổi lặp lại bằng mô hình đã đánh giá và phê duyệt trước. Mỗi lần thực hiện vẫn phải kiểm tra điều kiện, tuân thủ runbook, xác minh kết quả và lưu bằng chứng. Dữ liệu về lỗi, rollback, sự cố và ngoại lệ được dùng để đánh giá lại rủi ro và quyết định duy trì, sửa đổi hoặc thu hồi mô hình.

```text
Đề xuất loại thay đổi lặp lại
             ↓
 Xác định phạm vi và điều kiện
             ↓
 Đánh giá rủi ro và kiểm soát
             ↓
 Runbook, kiểm thử và rollback
             ↓
 Phê duyệt standard change model
             ↓
 Kiểm tra điều kiện từng yêu cầu
             ↓
 Thực hiện và xác minh kết quả
             ↓
 Lưu bằng chứng, theo dõi chỉ số
             ↓
 Rà soát, cập nhật hoặc thu hồi mô hình
```

Một standard change có chất lượng phải có phạm vi rõ, rủi ro được đánh giá, quy trình được kiểm thử, quyền thực hiện phù hợp, điều kiện dừng và rollback khả thi, cùng bằng chứng cho từng lần triển khai. Khi các điều kiện này được duy trì, tổ chức có thể tăng tốc vận hành mà vẫn giữ được khả năng kiểm soát và giải trình.
