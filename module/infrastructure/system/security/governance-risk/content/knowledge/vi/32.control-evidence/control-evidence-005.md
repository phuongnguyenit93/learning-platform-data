# Evidence integrity

Trong quản trị rủi ro an toàn thông tin, bằng chứng kiểm soát chỉ có giá trị khi người đánh giá có thể tin cậy rằng nội dung được xem xét phản ánh đúng nguồn, đúng thời điểm và chưa bị thay đổi trái phép. Một báo cáo có thể chứa đủ trường dữ liệu nhưng đã bị chỉnh sửa; một tệp log có thể được xuất đúng cách nhưng thiếu các sự kiện trước đó; một ảnh chụp màn hình có thể không cho biết nó được tạo từ môi trường nào. Vì vậy, tổ chức cần bảo vệ **evidence integrity (tính toàn vẹn của bằng chứng)** trong toàn bộ vòng đời thu thập, truyền, lưu trữ, sử dụng và hủy bằng chứng.

**Evidence integrity** là khả năng duy trì và chứng minh rằng bằng chứng giữ nguyên nội dung và trạng thái đã được ghi nhận, không bị sửa đổi, xóa, thay thế hoặc làm sai lệch ngoài quy trình được phép. Với bằng chứng số, tính toàn vẹn thường được hỗ trợ bằng mã băm, chữ ký số, dấu thời gian, kiểm soát truy cập, lưu trữ chống sửa đổi, nhật ký thao tác và chuỗi bàn giao (chain of custody). Các cơ chế này cần được thiết kế kết hợp; một mã băm riêng lẻ không chứng minh đầy đủ nguồn gốc hoặc tính xác thực của dữ liệu.

Bài học này giải thích cách bảo vệ tính toàn vẹn và nguồn gốc của bằng chứng kiểm soát, cách thu thập và bảo quản bằng chứng số, cách sử dụng hash, chữ ký và dấu thời gian đúng mục đích, đồng thời xây dựng hồ sơ có thể truy xuất để phục vụ đánh giá rủi ro, ứng phó sự cố và kiểm toán.

## 1. Evidence integrity là gì?

Evidence integrity là thuộc tính bảo đảm bằng chứng không bị thay đổi ngoài kiểm soát kể từ thời điểm được tạo hoặc thu thập theo quy trình đã xác định. Khi cần, tổ chức phải có khả năng phát hiện thay đổi và giải thích mọi thao tác hợp lệ đã tác động đến bằng chứng.

Ví dụ:

- Nhật ký đăng nhập được chuyển từ hệ thống nguồn sang kho log tập trung. Tổ chức cần bảo đảm bản ghi không bị sửa hoặc xóa trái phép trong quá trình truyền và lưu trữ.
- Báo cáo rà soát quyền được xuất để làm bằng chứng kiểm soát. Tổ chức cần lưu nguồn truy vấn, thời điểm xuất, người thực hiện, phạm vi dữ liệu và cách xác nhận tệp không bị thay đổi sau khi thu thập.
- Ảnh pháp chứng của ổ đĩa được tạo trong điều tra sự cố. Tổ chức cần ghi nhận thiết bị nguồn, công cụ, người thực hiện, thời điểm, mã băm và các lần chuyển giao.
- Biên bản phê duyệt thay đổi được lưu trong hệ thống quản lý thay đổi. Tổ chức cần giữ lịch sử phiên bản, danh tính người phê duyệt và dấu thời gian để chứng minh phê duyệt diễn ra trước khi triển khai.

Tính toàn vẹn không đồng nghĩa với việc nội dung chắc chắn đúng. Một tệp có thể giữ nguyên từng bit từ lúc thu thập nhưng dữ liệu trong đó đã sai ngay từ hệ thống nguồn. Vì vậy, cần phân biệt tính toàn vẹn với tính chính xác, tính xác thực và tính đầy đủ của bằng chứng.

## 2. Phân biệt integrity, authenticity, accuracy và completeness

Các thuộc tính này hỗ trợ nhau nhưng trả lời những câu hỏi khác nhau.

| Thuộc tính | Câu hỏi | Ví dụ cần xác minh |
|---|---|---|
| Integrity (toàn vẹn) | Nội dung có bị thay đổi ngoài kiểm soát sau khi được ghi nhận không? | Mã băm hiện tại có khớp mã băm được lưu tại thời điểm thu thập không? |
| Authenticity (xác thực) | Bằng chứng có đúng là đến từ nguồn hoặc chủ thể được tuyên bố không? | Báo cáo có thực sự được xuất từ hệ thống IAM đã nêu không? |
| Accuracy (chính xác) | Thông tin trong bằng chứng có phản ánh đúng sự thật hoặc trạng thái cần kiểm tra không? | Đồng hồ hệ thống có đúng giờ; truy vấn có lấy đúng trường và giá trị không? |
| Completeness (đầy đủ) | Bằng chứng có bao phủ toàn bộ phạm vi cần thiết không? | Báo cáo có bỏ sót tài khoản dịch vụ hoặc hệ thống ngoài bộ lọc không? |
| Reliability (độ tin cậy) | Nguồn và cách tạo bằng chứng có đáng tin để hỗ trợ kết luận không? | Log có được bảo vệ, đồng bộ thời gian và kiểm soát quyền sửa không? |
| Traceability (khả năng truy xuất) | Có thể lần theo nguồn, thao tác, người xử lý và lịch sử bằng chứng không? | Có Evidence ID, nguồn, thời điểm, người thu thập và lịch sử bàn giao không? |

Ví dụ, một tệp báo cáo được lưu trong kho chống sửa đổi và mã băm không thay đổi có thể có integrity tốt kể từ lúc lưu. Nhưng nếu báo cáo ban đầu được tạo với bộ lọc sai, tính chính xác hoặc đầy đủ vẫn không đạt. Nếu không có bằng chứng xác nhận nguồn xuất, authenticity cũng chưa được chứng minh.

Do đó, kết luận kiểm soát cần xem xét nhiều thuộc tính. Không nên dùng một cơ chế kỹ thuật như hash để thay thế việc kiểm tra nguồn, phạm vi, phương pháp thu thập và chất lượng dữ liệu.

## 3. Vì sao phải bảo vệ tính toàn vẹn của bằng chứng?

Bằng chứng thường được dùng để xác nhận kiểm soát đang hoạt động, đánh giá residual risk, điều tra sự cố và chứng minh tổ chức đã thực hiện nghĩa vụ. Nếu bằng chứng bị thay đổi hoặc không thể xác minh nguồn gốc, các quyết định dựa trên nó có thể sai lệch.

Bảo vệ evidence integrity giúp:

1. **Giữ độ tin cậy của đánh giá kiểm soát:** người đánh giá có cơ sở xác nhận dữ liệu chưa bị sửa sau khi thu thập.
2. **Hỗ trợ điều tra sự cố:** bảo toàn log, ảnh pháp chứng, cấu hình và hồ sơ giao dịch để tái dựng diễn biến.
3. **Bảo vệ quyết định quản trị:** lãnh đạo có thể dựa vào bằng chứng có nguồn và lịch sử rõ ràng khi chấp nhận hoặc xử lý rủi ro.
4. **Đáp ứng kiểm toán và yêu cầu tuân thủ:** tổ chức có thể giải thích ai đã truy cập, thay đổi, bàn giao hoặc sử dụng bằng chứng.
5. **Phát hiện hành vi can thiệp:** thay đổi bất thường, xóa log hoặc thay thế tệp có thể được nhận diện và điều tra.
6. **Giảm tranh chấp:** hồ sơ có nguồn, thời điểm và chuỗi bàn giao rõ ràng giúp các bên hiểu cùng một dữ liệu.
7. **Bảo đảm khả năng tái kiểm tra:** người đánh giá khác có thể truy xuất bản gốc, tái hiện phương pháp và xác nhận kết luận.

Nếu không bảo vệ bằng chứng, tổ chức có thể không chứng minh được kiểm soát đã vận hành, không xác định được thời điểm sự cố hoặc không phân biệt được dữ liệu gốc với bản đã qua xử lý. Điều này có thể làm giảm độ tin cậy của Risk Register, báo cáo kiểm toán và hồ sơ ứng phó.

## 4. Các mối đe dọa đối với tính toàn vẹn bằng chứng

Rủi ro đối với bằng chứng có thể xuất hiện từ hành vi cố ý, lỗi vận hành hoặc sự cố kỹ thuật.

| Nhóm đe dọa | Tình huống | Hậu quả có thể có |
|---|---|---|
| Sửa đổi có chủ đích | Người có quyền chỉnh sửa hoặc xóa log để che giấu hoạt động | Mất khả năng điều tra, kết luận sai về hiệu lực kiểm soát |
| Xóa hoặc ghi đè tự động | Chính sách lưu log hoặc vòng đời lưu trữ cấu hình sai | Mất dữ liệu cần thiết trước khi kết thúc kỳ đánh giá |
| Giả mạo nguồn | Tệp được tạo thủ công nhưng được trình bày như báo cáo hệ thống | Người đánh giá tin vào dữ liệu không có nguồn đáng tin |
| Sai lệch trong truyền dữ liệu | Lỗi truyền, chuyển đổi định dạng hoặc đồng bộ làm thay đổi nội dung | Bản nhận không khớp bản nguồn |
| Sai lệch thời gian | Đồng hồ hệ thống lệch hoặc múi giờ không được ghi nhận | Dòng thời gian sự kiện sai, khó xác định thứ tự thao tác |
| Quyền truy cập quá rộng | Nhiều người có thể sửa, thay thế hoặc xóa bằng chứng | Khó quy trách nhiệm và tăng nguy cơ can thiệp |
| Công cụ thu thập sai | Truy vấn, bộ lọc hoặc script xuất dữ liệu không đúng | Bằng chứng thiếu, thừa hoặc sai phạm vi |
| Hỏng phương tiện lưu trữ | Lỗi đĩa, lỗi hệ thống tệp hoặc hư hỏng vật lý | Mất hoặc biến đổi dữ liệu |
| Nhiễm mã độc | Bằng chứng bị mã hóa, sửa hoặc thay thế bởi mã độc | Không thể sử dụng bản lưu làm căn cứ |
| Quản lý phiên bản yếu | Bản mới ghi đè bản cũ mà không lưu lịch sử | Không xác định được nội dung tại thời điểm quyết định |
| Bàn giao không kiểm soát | Tệp được gửi qua kênh không an toàn hoặc không có xác nhận | Không rõ ai giữ bản nào và bản nào được dùng |
| Lỗi con người | Chọn nhầm tệp, thao tác chỉnh sửa bản gốc hoặc ghi sai metadata | Bằng chứng không còn nguyên trạng hoặc mất ngữ cảnh |

Tổ chức cần đánh giá cả nguy cơ nội bộ và bên ngoài. Người có quyền quản trị kho log, nhà cung cấp dịch vụ, công cụ tự động và quy trình lưu trữ đều có thể ảnh hưởng đến tính toàn vẹn bằng chứng.

## 5. Nguyên tắc bảo vệ bằng chứng trong toàn bộ vòng đời

Bảo vệ bằng chứng không chỉ bắt đầu khi tệp được đưa vào kho lưu trữ. Tính toàn vẹn cần được xem xét từ lúc dữ liệu được tạo ra cho đến khi hết thời hạn lưu giữ và được hủy.

```text
Tạo dữ liệu tại hệ thống nguồn
            ↓
Thu thập / trích xuất có kiểm soát
            ↓
Xác minh nguồn, phạm vi và thời điểm
            ↓
Tạo hash / ký / đóng dấu thời gian khi phù hợp
            ↓
Truyền và bàn giao có ghi nhận
            ↓
Lưu trữ được bảo vệ, kiểm soát truy cập
            ↓
Truy xuất, kiểm tra và sử dụng có nhật ký
            ↓
Lưu giữ theo thời hạn / legal hold nếu có
            ↓
Hủy an toàn và lưu bằng chứng hủy
```

Các nguyên tắc cốt lõi gồm:

- Giữ bản gốc hoặc bản thu thập ban đầu ở trạng thái chỉ đọc khi phù hợp.
- Ghi lại nguồn, thời gian, công cụ, người thu thập và phương pháp.
- Tạo bản sao làm việc để phân tích; không chỉnh sửa bản gốc.
- Xác minh tính toàn vẹn tại các điểm quan trọng như sau thu thập, sau truyền và trước khi sử dụng.
- Giới hạn quyền truy cập, ghi log thao tác và tách biệt trách nhiệm.
- Bảo vệ bằng chứng bằng mã hóa, sao lưu và lưu trữ chống sửa đổi theo mức độ nhạy cảm.
- Quản lý phiên bản, thời hạn lưu và yêu cầu giữ lại khi có điều tra hoặc tranh chấp.
- Ghi nhận mọi ngoại lệ, sự cố và thao tác ảnh hưởng đến bằng chứng.

## 6. Mã băm (hash) và cách sử dụng

Mã băm mật mã là giá trị được tính từ nội dung dữ liệu bằng một hàm băm. Với cùng một thuật toán và cùng một nội dung, kết quả băm sẽ giống nhau. Nếu nội dung thay đổi, kết quả băm có xác suất rất cao thay đổi. Vì vậy, hash thường được dùng để kiểm tra xem tệp có còn giống với bản đã được ghi nhận hay không.

Ví dụ, khi thu thập một báo cáo kiểm soát, người thu thập có thể tính SHA-256 cho tệp, lưu giá trị hash cùng Evidence ID và metadata. Khi tệp được chuyển sang kho lưu trữ hoặc lấy ra để kiểm toán, tính lại hash và so sánh với giá trị đã lưu.

### 6.1. Quy trình dùng hash cơ bản

1. Xác định đúng tệp hoặc tập dữ liệu cần bảo vệ.
2. Thu thập từ nguồn được phê duyệt và ghi nhận nguồn, thời điểm, người thực hiện.
3. Tính mã băm bằng thuật toán được tổ chức chấp thuận, chẳng hạn SHA-256 hoặc SHA-512.
4. Lưu giá trị hash trong manifest hoặc hồ sơ evidence có kiểm soát truy cập.
5. Bảo vệ manifest và liên kết nó với bản ghi thu thập.
6. Tính lại hash sau khi truyền, khi nhận, khi truy xuất hoặc trước khi phân tích theo quy trình.
7. Nếu giá trị khác nhau, giữ nguyên các bản liên quan, ghi nhận sự kiện sai lệch và điều tra nguyên nhân; không tự ghi đè để làm cho hash khớp.

Ví dụ lệnh tính hash trên các hệ điều hành:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "evidence-export.csv"
```

```bash
sha256sum evidence-export.csv
```

Các lệnh chỉ tính hash của tệp tại thời điểm chạy. Để có giá trị chứng minh, tổ chức còn phải bảo vệ kết quả hash, ghi nhận ai tính, nguồn nào được băm và thời điểm nào. Nếu người có quyền có thể thay cả tệp lẫn manifest, hash không còn là căn cứ độc lập.

### 6.2. Hash chứng minh điều gì và không chứng minh điều gì?

Hash có thể hỗ trợ phát hiện thay đổi nội dung so với một giá trị tham chiếu đáng tin cậy. Hash không tự chứng minh:

- Tệp đến từ hệ thống được tuyên bố.
- Nội dung ban đầu là chính xác hoặc đầy đủ.
- Tệp được tạo tại thời điểm ghi trong tên tệp hoặc metadata.
- Người tạo tệp là người được xác nhận.
- Không có thay đổi trước thời điểm tính hash.
- Bản thân giá trị hash không bị thay đổi.

Do đó, cần bảo vệ hash trong một hệ thống có kiểm soát, gắn với nguồn và thời điểm, hoặc kết hợp chữ ký số, dấu thời gian và nhật ký bàn giao. Hash chỉ là một thành phần trong chuỗi bằng chứng.

### 6.3. Chọn thuật toán hash

Nên dùng thuật toán băm mật mã hiện đại được tổ chức phê duyệt. Tránh dùng MD5 hoặc SHA-1 cho mục đích cần khả năng chống va chạm mạnh vì các thuật toán này có hạn chế đã biết. Nếu cần tương thích với hệ thống cũ, phải ghi rõ lý do, giới hạn và biện pháp bổ sung. Việc chọn thuật toán cần theo chính sách mật mã và yêu cầu pháp lý, hợp đồng của tổ chức.

## 7. Chữ ký số và dấu thời gian

Hash giúp kiểm tra nội dung có giống bản tham chiếu hay không. Chữ ký số và dấu thời gian có thể bổ sung thông tin về chủ thể ký và thời điểm tồn tại của dữ liệu.

### 7.1. Chữ ký số

Chữ ký số sử dụng khóa riêng để ký dữ liệu hoặc hash của dữ liệu; bên xác minh dùng khóa công khai tương ứng để kiểm tra chữ ký. Khi quy trình và khóa được quản lý đáng tin cậy, chữ ký có thể hỗ trợ:

- Xác minh dữ liệu không thay đổi kể từ khi ký.
- Xác minh chữ ký được tạo bằng khóa riêng tương ứng với chứng thư hoặc danh tính được xác nhận.
- Gắn trách nhiệm ký với một chủ thể theo chính sách quản lý khóa và quy trình xác thực.

Chữ ký số không tự chứng minh người giữ khóa là người có thẩm quyền hoặc đã hiểu nội dung. Cần kiểm tra danh tính, thẩm quyền, trạng thái chứng thư, thời điểm ký, quy trình cấp/thu hồi khóa và khả năng bảo vệ khóa riêng.

### 7.2. Dấu thời gian

Dấu thời gian đáng tin cậy có thể xác nhận dữ liệu hoặc chữ ký đã tồn tại tại một thời điểm nhất định theo dịch vụ đóng dấu thời gian được tin cậy. Dấu thời gian hữu ích khi cần chứng minh một báo cáo, log hoặc quyết định đã được tạo trước hoặc sau một sự kiện.

Metadata ngày giờ của tệp hoặc đồng hồ máy trạm không tương đương dấu thời gian tin cậy. Người dùng có quyền chỉnh sửa metadata; đồng hồ hệ thống có thể sai. Cần dùng nguồn thời gian được quản lý, đồng bộ và có thể kiểm tra; với yêu cầu cao hơn, sử dụng dịch vụ đóng dấu thời gian phù hợp.

### 7.3. Quản lý khóa và chứng thư

Chữ ký số chỉ đáng tin khi khóa được bảo vệ. Tổ chức cần quản lý cấp phát, lưu trữ, sử dụng, luân chuyển, thu hồi và hết hạn khóa/chứng thư. Khóa ký bằng chứng có thể cần bảo vệ trong HSM hoặc cơ chế quản lý khóa phù hợp, tách quyền phê duyệt và ghi log hoạt động. Nếu khóa bị xâm phạm, phải đánh giá lại độ tin cậy của các chữ ký liên quan.

## 8. Chain of custody – chuỗi bàn giao bằng chứng

**Chain of custody** là hồ sơ liên tục ghi nhận việc thu thập, kiểm soát, truy cập, chuyển giao, lưu trữ và xử lý bằng chứng. Mục tiêu là cho biết bằng chứng đã nằm trong sự kiểm soát của ai, ở đâu, vào thời điểm nào và có những thao tác gì xảy ra.

Chuỗi bàn giao đặc biệt quan trọng với bằng chứng phục vụ điều tra sự cố, kiểm toán có tranh chấp, xử lý vi phạm hoặc yêu cầu pháp lý. Tuy nhiên, nguyên tắc truy xuất cũng hữu ích với bằng chứng kiểm soát thông thường.

Một bản ghi chain of custody nên có:

| Trường | Nội dung |
|---|---|
| Evidence ID | Mã định danh duy nhất |
| Mô tả bằng chứng | Tên, loại, định dạng, kích thước, thiết bị hoặc hệ thống nguồn |
| Nguồn và vị trí ban đầu | Hệ thống, tài khoản, thiết bị, đường dẫn hoặc địa điểm thu thập |
| Người thu thập | Danh tính, vai trò và đơn vị |
| Thời điểm | Ngày giờ, múi giờ và nguồn thời gian nếu có yêu cầu |
| Phương pháp/công cụ | Lệnh, công cụ, phiên bản, bộ lọc và thao tác thu thập |
| Hash ban đầu | Thuật toán và giá trị hash của bản thu thập |
| Bàn giao | Người giao, người nhận, thời điểm, mục đích và xác nhận |
| Vị trí lưu trữ | Kho, thiết bị hoặc hệ thống lưu giữ và mã tham chiếu |
| Truy cập/xử lý | Ai truy cập, lý do, thời gian và thao tác thực hiện |
| Hash kiểm tra lại | Giá trị hash sau bàn giao hoặc trước khi sử dụng |
| Kết thúc lưu giữ | Căn cứ, phê duyệt và phương pháp hủy nếu áp dụng |

Mỗi lần bàn giao cần được ghi nhận ngay khi diễn ra. Không nên dựa vào trí nhớ để bổ sung hàng loạt sau khi điều tra kết thúc. Nếu có khoảng trống trong chuỗi, phải ghi rõ, đánh giá ảnh hưởng và không che giấu thiếu sót.

## 9. Thu thập và bảo quản bằng chứng số

Quy trình thu thập phụ thuộc loại bằng chứng. Log, báo cáo cấu hình, email, ảnh đĩa, dữ liệu đám mây và hồ sơ phê duyệt có đặc điểm khác nhau. Dù vậy, một số nguyên tắc chung cần được duy trì.

### 9.1. Chuẩn bị trước khi thu thập

- Xác định mục tiêu, phạm vi, kỳ thời gian và câu hỏi cần trả lời.
- Xác định nguồn dữ liệu, chủ sở hữu và người có thẩm quyền truy cập.
- Xác định yêu cầu bảo toàn, quyền riêng tư, pháp lý và hợp đồng.
- Chọn công cụ, phương pháp, định dạng và nơi lưu trữ được phê duyệt.
- Chuẩn bị mã Evidence ID, biểu mẫu chain of custody và phương pháp xác minh hash.
- Với dữ liệu dễ mất hoặc thay đổi nhanh, xác định thứ tự thu thập phù hợp.

### 9.2. Thu thập bản gốc và tạo bản làm việc

Khi có thể, giữ bản thu thập ban đầu ở trạng thái chỉ đọc và tạo bản sao để phân tích. Với ảnh pháp chứng, sử dụng quy trình và công cụ phù hợp để hạn chế ghi lên phương tiện nguồn; khi cần, dùng write blocker. Ghi rõ nếu việc thu thập có thể làm thay đổi trạng thái nguồn, chẳng hạn truy cập hệ thống đang chạy hoặc xuất dữ liệu qua API.

Không phải lúc nào cũng có thể tạo ảnh bit-by-bit. Với dịch vụ SaaS hoặc hệ thống đám mây, bằng chứng có thể được xuất qua API hoặc báo cáo nhà cung cấp. Khi đó cần lưu truy vấn, tham số, danh tính tài khoản, thời điểm, phạm vi, phiên bản API và phản hồi của hệ thống.

### 9.3. Bảo quản bản gốc

Lưu bản gốc trong kho có kiểm soát truy cập, mã hóa và sao lưu. Hạn chế quyền ghi; tách quyền quản trị kho bằng chứng với quyền tạo dữ liệu nguồn nếu có thể. Ghi nhật ký truy cập và thay đổi cấu hình kho. Nếu sử dụng lưu trữ bất biến hoặc WORM, xác định thời hạn khóa lưu giữ, quyền ngoại lệ và quy trình hủy sau khi hết hạn.

### 9.4. Xác minh khi truy xuất

Trước khi phân tích hoặc cung cấp cho kiểm toán, kiểm tra Evidence ID, vị trí, quyền truy cập, hash và metadata. Nếu tệp được chuyển giữa các hệ thống, so sánh hash tại điểm gửi và nhận. Nếu hash không khớp, cách ly các bản liên quan và điều tra; không tiếp tục sử dụng như thể chưa có vấn đề.

## 10. Bảo vệ log và dấu vết kiểm toán

Log là nguồn bằng chứng quan trọng để chứng minh hoạt động của kiểm soát và tái dựng sự kiện. Log có thể bị thay đổi bởi quản trị viên, ứng dụng, mã độc hoặc quy trình lưu trữ tự động nếu không được bảo vệ.

Các biện pháp bảo vệ log gồm:

- Chuyển log quan trọng đến kho tập trung tách biệt khỏi hệ thống nguồn.
- Hạn chế quyền xóa, sửa và thay đổi cấu hình thu thập log.
- Phân tách quyền vận hành hệ thống với quyền quản trị kho log khi phù hợp.
- Đồng bộ thời gian bằng nguồn thời gian được quản lý và giám sát độ lệch.
- Ghi nhận trạng thái collector, lỗi chuyển tiếp, khoảng trống dữ liệu và thay đổi cấu hình.
- Áp dụng lưu trữ chống sửa đổi hoặc cơ chế kiểm tra toàn vẹn theo mức độ trọng yếu.
- Bảo vệ log bằng mã hóa, sao lưu, phân loại và thời hạn lưu giữ.
- Giám sát hành vi truy cập hoặc xóa log bất thường.

Không nên chỉ dựa vào log tại máy chủ bị xâm nhập để chứng minh điều gì đã xảy ra, vì tác nhân có thể có quyền sửa log cục bộ. Log tập trung, nguồn độc lập, nhật ký mạng, log định danh và bằng chứng từ nhà cung cấp có thể hỗ trợ kiểm tra chéo.

### 10.1. Đồng bộ thời gian

Thứ tự sự kiện có thể bị hiểu sai nếu hệ thống dùng múi giờ hoặc đồng hồ khác nhau. Tổ chức nên xác định chuẩn thời gian, đồng bộ từ nguồn được phê duyệt và ghi rõ múi giờ hoặc dùng UTC khi trao đổi giữa hệ thống. Cần theo dõi độ lệch và ghi nhận sự kiện đồng bộ thời gian thất bại.

### 10.2. Khoảng trống log

Nếu log ngừng thu thập hoặc bị mất, cần ghi nhận khoảng thời gian, hệ thống, loại sự kiện và nguyên nhân đã biết. Không nên diễn giải “không có log” thành “không có sự kiện”. Khoảng trống log là một giới hạn bằng chứng và có thể là một phát hiện kiểm soát cần xử lý.

## 11. Lưu trữ chống sửa đổi và phân tách trách nhiệm

Lưu trữ chống sửa đổi (immutable storage/WORM) có thể ngăn hoặc hạn chế thay đổi dữ liệu trong một khoảng thời gian. Cơ chế này hữu ích với log, hồ sơ kiểm toán, báo cáo kiểm soát và bằng chứng điều tra.

Khi thiết kế, cần xem xét:

- Thời hạn lưu giữ và điều kiện khóa dữ liệu.
- Ai có thể tạo, đọc, xuất, thay đổi chính sách hoặc xóa dữ liệu sau khi hết hạn.
- Có cơ chế legal hold hoặc giữ lại khi có điều tra/tranh chấp không.
- Có bản sao ở vùng lỗi độc lập và kiểm thử khôi phục không.
- Có log ghi lại mọi truy cập, thay đổi chính sách và yêu cầu xóa không.
- Dữ liệu có thể được truy xuất ở định dạng dùng được trong suốt thời hạn lưu không.
- Chi phí, dung lượng, quyền riêng tư và yêu cầu hủy dữ liệu có được cân bằng không.

Lưu trữ bất biến không loại bỏ mọi rủi ro. Nếu dữ liệu sai ngay từ đầu, hệ thống có thể lưu giữ sai dữ liệu trong thời gian dài. Nếu tài khoản quản trị hoặc chính sách retention bị cấu hình sai, khả năng bảo vệ có thể bị suy yếu. Vì vậy, cần kiểm soát cả quá trình tạo, xác minh, quản trị kho và hủy.

Phân tách trách nhiệm giúp giảm nguy cơ một cá nhân có thể tự tạo, sửa và xóa bằng chứng mà không bị phát hiện. Ví dụ, người vận hành hệ thống tạo báo cáo; người quản lý bằng chứng tiếp nhận và lưu trữ; người đánh giá độc lập xác minh nguồn và hash; quản trị kho không được tự ý thay đổi kết luận kiểm toán.

## 12. Kiểm tra toàn vẹn trong quá trình truyền và bàn giao

Bằng chứng có thể đi qua nhiều hệ thống, nhóm và nhà cung cấp. Mỗi lần chuyển giao là một điểm cần kiểm tra.

Quy trình bàn giao có thể gồm:

1. Người gửi xác nhận Evidence ID, phiên bản, kích thước và hash.
2. Người gửi sử dụng kênh truyền được phê duyệt, có xác thực và mã hóa.
3. Người nhận xác nhận đã nhận đúng tệp và tính lại hash.
4. Hai bên ghi thời điểm, danh tính, mục đích và trạng thái bàn giao.
5. Nếu hash không khớp hoặc tệp không mở được, ghi nhận sự cố và yêu cầu truyền lại từ bản gốc được bảo vệ.
6. Người nhận lưu bằng chứng vào kho được phê duyệt và cập nhật chain of custody.

Không nên gửi bằng chứng nhạy cảm qua tài khoản cá nhân, liên kết công khai hoặc dịch vụ chia sẻ không được phê duyệt. Nếu cần cung cấp cho kiểm toán viên hoặc bên thứ ba, sử dụng kênh chia sẻ có thời hạn, xác thực, phân quyền và nhật ký truy cập.

## 13. Quản lý phiên bản và chỉnh sửa hợp lệ

Trong quá trình đánh giá, bằng chứng có thể cần được chú giải, che dữ liệu hoặc chuyển đổi định dạng. Các thao tác này phải được thực hiện trên bản làm việc, có ghi nhận và giữ lại bản gốc theo chính sách.

Nên phân biệt:

- **Bản gốc (original):** bản được thu thập từ nguồn hoặc bản nguồn được xác định trong quy trình.
- **Bản bảo toàn (preserved copy):** bản được lưu với biện pháp bảo vệ và thông tin xác minh.
- **Bản làm việc (working copy):** bản dùng để phân tích, lọc, chú giải hoặc che dữ liệu.
- **Bản phát hành (released copy):** bản được cung cấp cho người nhận hoặc kiểm toán theo phạm vi phê duyệt.

Mỗi bản phát sinh cần liên kết với bản nguồn bằng ID, phiên bản, thời gian, người tạo, thao tác đã thực hiện và hash riêng. Nếu che dữ liệu, cần ghi rõ trường nào bị che và lý do. Không được trình bày bản đã chỉnh sửa như bản gốc.

Khi cần sửa lỗi metadata hoặc bổ sung ngữ cảnh, tạo phiên bản mới và ghi lịch sử. Không ghi đè tệp gốc để sửa tên, ngày hoặc nội dung mà không lưu dấu vết.

## 14. Bảo vệ bằng chứng nhạy cảm và quyền riêng tư

Bằng chứng kiểm soát có thể chứa thông tin xác thực, dữ liệu cá nhân, địa chỉ IP, sơ đồ kiến trúc, cấu hình bảo mật, lỗ hổng và thông tin khách hàng. Việc bảo vệ tính toàn vẹn phải đi cùng bảo mật và quyền riêng tư.

Các nguyên tắc cần áp dụng:

- Thu thập đúng mức cần thiết cho mục tiêu đánh giá.
- Phân loại bằng chứng theo mức độ nhạy cảm và gắn nhãn xử lý.
- Mã hóa khi lưu trữ và truyền theo chính sách mật mã.
- Giới hạn quyền đọc, xuất, tải xuống và chia sẻ.
- Ghi log truy cập và rà soát quyền định kỳ.
- Che hoặc giả danh dữ liệu trong bản phát hành khi không cần giá trị thật.
- Lưu giữ theo thời hạn pháp lý, hợp đồng và chính sách; áp dụng legal hold khi cần.
- Hủy an toàn khi hết thời hạn và không còn nghĩa vụ giữ.

Che dữ liệu làm thay đổi nội dung của bản phát hành, vì vậy cần ghi rõ đây là bản đã xử lý và giữ mối liên kết với bản gốc được bảo vệ. Mã hóa giúp bảo mật nội dung nhưng không tự bảo đảm tính toàn vẹn nếu không có cơ chế xác thực hoặc kiểm tra phù hợp.

## 15. Bằng chứng từ nhà cung cấp và dịch vụ đám mây

Khi bằng chứng nằm tại nhà cung cấp, tổ chức có thể không trực tiếp quản lý hạ tầng lưu trữ hoặc quy trình tạo log. Cần xác định trách nhiệm và bằng chứng có thể nhận được theo hợp đồng, kiến trúc dịch vụ và mức độ trọng yếu.

Các câu hỏi cần đặt ra:

- Nhà cung cấp tạo và lưu bằng chứng ở hệ thống nào?
- Ai có quyền quản trị, sửa, xóa hoặc thay đổi retention?
- Log có được bảo vệ khỏi quản trị viên dịch vụ hoặc tài khoản bị xâm nhập không?
- Có cơ chế export, API, chữ ký, hash hoặc báo cáo toàn vẹn không?
- Nhà cung cấp có ghi nhận truy cập và thay đổi đối với kho log không?
- Bằng chứng có bao phủ dịch vụ phụ hoặc subservice organization liên quan không?
- Khi xảy ra sự cố, thời gian cung cấp log và hỗ trợ điều tra là bao lâu?
- Khi chấm dứt hợp đồng, tổ chức có thể xuất dữ liệu, xác minh và hủy bản sao ra sao?

Hợp đồng có thể quy định quyền truy cập báo cáo, thời hạn thông báo sự cố, thời hạn lưu log, định dạng xuất, quyền kiểm toán và trách nhiệm bảo toàn bằng chứng. Tổ chức cần xác minh các điều khoản này được thực hiện, không chỉ lưu hợp đồng như bằng chứng duy nhất.

## 16. Quy trình xử lý khi phát hiện bằng chứng bị thay đổi

Nếu hash không khớp, log bị thiếu hoặc có dấu hiệu sửa đổi, cần xử lý như một sự kiện ảnh hưởng đến độ tin cậy của bằng chứng.

1. **Bảo toàn các bản hiện có:** không xóa, ghi đè hoặc cố sửa cho khớp; cách ly bản nghi vấn theo quy trình.
2. **Ghi nhận phát hiện:** Evidence ID, nguồn, thời điểm, người phát hiện, giá trị hash và sai lệch quan sát được.
3. **Giới hạn truy cập:** tạm thời hạn chế quyền có thể tiếp tục thay đổi dữ liệu nếu phù hợp và được phê duyệt.
4. **Xác minh nguồn độc lập:** tìm bản sao, log truyền, bản gửi/nhận, snapshot hoặc nguồn thứ cấp để đối chiếu.
5. **Điều tra nguyên nhân:** xác định lỗi truyền, chuyển đổi, cấu hình, thao tác hợp lệ hay hành vi can thiệp trái phép.
6. **Đánh giá ảnh hưởng:** xác định kết luận kiểm soát, điều tra sự cố hoặc quyết định nào đang dựa trên bằng chứng bị ảnh hưởng.
7. **Thông báo và chuyển cấp:** báo cho chủ sở hữu bằng chứng, quản trị rủi ro, an toàn thông tin, pháp chế hoặc cấp quản lý theo mức độ.
8. **Khôi phục hoặc thu thập lại:** lấy lại từ nguồn đáng tin cậy nếu còn khả năng; ghi nhận rõ bản thay thế và giới hạn.
9. **Cập nhật kết luận:** đánh dấu bằng chứng không đáng tin hoặc chưa đủ; đánh giá lại residual risk nếu cần.
10. **Khắc phục nguyên nhân:** cải thiện quyền, lưu trữ, truyền, đồng bộ, giám sát hoặc quy trình bàn giao.

Không nên xóa bản sai lệch sau khi đã thu thập lại bản mới. Bản sai lệch có thể là bằng chứng quan trọng để xác định nguyên nhân. Việc giữ lại, cách ly hoặc hủy phải tuân theo quy trình và yêu cầu pháp lý liên quan.

## 17. Ví dụ thực hành: bảo toàn bằng chứng về thay đổi quyền truy cập

Một tổ chức cần chứng minh rằng mọi thay đổi quyền truy cập vào kho dữ liệu khách hàng đều được phê duyệt và ghi nhận. Trong kỳ kiểm toán, người đánh giá yêu cầu log thay đổi quyền, ticket phê duyệt và danh sách quyền hiện tại.

### 17.1. Rủi ro đối với bằng chứng

Log hiện được lưu cục bộ trên máy chủ ứng dụng trong 30 ngày. Quản trị viên hệ thống có quyền xóa log; thời gian máy chủ chưa đồng bộ ổn định. Báo cáo quyền được xuất thủ công thành bảng tính và gửi qua email. Không có hash hoặc lịch sử phiên bản.

Các điểm yếu này làm giảm khả năng chứng minh log đầy đủ, đúng thời điểm và chưa bị thay đổi. Bảng tính có thể bị sửa sau khi xuất; email có thể chứa bản khác với bản được lưu; thời gian lệch khiến khó đối chiếu với ticket phê duyệt.

### 17.2. Thiết kế biện pháp bảo vệ

| Rủi ro | Biện pháp | Bằng chứng xác minh |
|---|---|---|
| Quản trị viên xóa log cục bộ | Chuyển log đến kho tập trung tách biệt; giới hạn quyền xóa | Cấu hình forwarder, quyền kho log, log quản trị |
| Log thiếu hoặc không đúng thời gian | Đồng bộ thời gian và giám sát trạng thái thu thập | Cấu hình NTP, báo cáo độ lệch, cảnh báo collector |
| Bảng tính bị sửa sau xuất | Lưu bản gốc chỉ đọc, tính SHA-256 và bảo vệ manifest | Bản gốc, hash, manifest và log tiếp nhận |
| Không rõ ai đã nhận bằng chứng | Áp dụng Evidence ID và chain of custody | Phiếu bàn giao, người gửi/nhận, thời điểm và xác nhận hash |
| Không thể tái hiện báo cáo | Lưu truy vấn, bộ lọc, phiên bản công cụ và thời điểm xuất | Query/script, metadata và hướng dẫn tái tạo |

### 17.3. Quy trình thu thập cho kỳ kiểm toán

Người phụ trách xác định tổng thể các thay đổi quyền từ hệ thống quản lý thay đổi và log nguồn. Dữ liệu được xuất qua tài khoản có quyền chỉ đọc; ghi lại truy vấn, thời gian, phạm vi và nguồn. Tệp được tính hash ngay sau khi thu thập, đưa vào kho bằng chứng có kiểm soát và xác nhận hash khi tiếp nhận. Người đánh giá đối chiếu log với ticket và danh sách quyền, ghi nhận các trường hợp không khớp.

Nếu phát hiện log không có trong kho tập trung trong một khoảng thời gian, tổ chức cần ghi nhận khoảng trống và tìm nguồn thay thế như audit log của nền tảng, snapshot hoặc bản sao của nhà cung cấp. Không được kết luận rằng không có thay đổi chỉ vì không có log.

## 18. Kiểm thử và giám sát hiệu lực bảo vệ bằng chứng

Các cơ chế bảo vệ bằng chứng cũng cần được kiểm thử như những kiểm soát khác. Tổ chức nên xác định tiêu chí và tần suất theo mức độ trọng yếu.

| Kiểm soát | Cách kiểm thử | Kết quả mong đợi |
|---|---|---|
| Hash và manifest | Tính lại hash sau truyền và truy xuất | Giá trị khớp với bản ghi đáng tin cậy |
| Quyền truy cập kho | Thử bằng tài khoản theo vai trò; rà soát quyền ghi/xóa | Chỉ người được phép thực hiện thao tác phù hợp |
| Lưu trữ bất biến | Kiểm tra chính sách retention và thử thao tác sửa/xóa trong môi trường kiểm thử | Thao tác trái phép bị ngăn hoặc ghi nhận theo thiết kế |
| Đồng bộ thời gian | Đo độ lệch và kiểm tra cảnh báo khi nguồn thời gian lỗi | Độ lệch nằm trong ngưỡng đã phê duyệt và lỗi được cảnh báo |
| Chain of custody | Chọn mẫu hồ sơ để lần theo các lần bàn giao | Có đủ người, thời gian, mục đích, vị trí và xác nhận |
| Sao lưu kho bằng chứng | Thực hiện khôi phục mẫu và so sánh hash | Bản khôi phục dùng được và giữ nguyên nội dung |
| Nhật ký truy cập | Kiểm tra log truy cập và cảnh báo hành vi bất thường | Truy cập được ghi nhận và có thể điều tra |

Các chỉ số có thể theo dõi:

- Tỷ lệ bằng chứng có hash và metadata đầy đủ.
- Tỷ lệ lần kiểm tra hash thành công.
- Số trường hợp hash không khớp hoặc bằng chứng bị thiếu.
- Tỷ lệ bản ghi chain of custody đầy đủ.
- Số tài khoản có quyền sửa/xóa kho bằng chứng.
- Số lần khoảng trống log vượt ngưỡng.
- Tỷ lệ kiểm thử khôi phục kho bằng chứng đạt yêu cầu.
- Số phát hiện về retention, quyền truy cập hoặc đồng bộ thời gian.

Mỗi chỉ số cần có định nghĩa, phạm vi, nguồn, tần suất và người chịu trách nhiệm. Tỷ lệ hash khớp cao không tự chứng minh mọi bằng chứng là xác thực hoặc đầy đủ; cần kết hợp với kiểm tra nguồn và phạm vi.

## 19. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu kiểm soát | Xác định bằng chứng cần có, nguồn, kỳ và tiêu chí chấp nhận |
| Người thu thập bằng chứng | Thực hiện thu thập theo quy trình, ghi metadata, tạo hash và chain of custody |
| Chủ sở hữu hệ thống nguồn | Bảo đảm log và dữ liệu nguồn được tạo, bảo vệ và cung cấp theo phạm vi |
| Quản trị kho bằng chứng | Quản lý lưu trữ, quyền, retention, sao lưu và nhật ký truy cập |
| Bộ phận an toàn thông tin/SOC | Bảo toàn log, hỗ trợ điều tra, kiểm tra dấu hiệu can thiệp và xác minh kỹ thuật |
| Quản trị rủi ro | Liên kết bằng chứng với kiểm soát, residual risk, phát hiện và kế hoạch xử lý |
| Pháp chế/tuân thủ | Tư vấn yêu cầu lưu giữ, chia sẻ, legal hold và nghĩa vụ liên quan |
| Kiểm toán/đảm bảo độc lập | Kiểm tra nguồn, phạm vi, tính toàn vẹn và giới hạn bằng chứng |
| Nhà cung cấp | Bảo toàn và cung cấp bằng chứng theo hợp đồng, hỗ trợ xác minh và điều tra |

Với bằng chứng trọng yếu, nên tách người tạo dữ liệu, người quản trị kho và người xác minh. Quyền quản trị không nên mặc nhiên bao gồm quyền thay đổi kết luận hoặc xóa dấu vết truy cập. Các quyền ngoại lệ phải được phê duyệt và ghi nhận.

## 20. Hồ sơ và trường dữ liệu cho Evidence Register

Evidence Register là nơi quản lý danh mục bằng chứng, giúp liên kết từng tệp hoặc tập dữ liệu với kiểm soát, kỳ đánh giá và kết luận.

| Trường | Nội dung |
|---|---|
| Evidence ID | Mã định danh duy nhất |
| Control ID / Risk ID | Kiểm soát và rủi ro liên quan |
| Evidence title/type | Tên và loại bằng chứng |
| Source | Hệ thống, thiết bị, nhà cung cấp hoặc người tạo |
| Scope/period | Phạm vi và kỳ dữ liệu |
| Collected by/at | Người thu thập và thời điểm |
| Method/tool | Phương pháp, công cụ, phiên bản, truy vấn hoặc bộ lọc |
| Original/reference | Vị trí bản gốc hoặc tham chiếu bản bảo toàn |
| Hash algorithm/value | Thuật toán và giá trị hash |
| Signature/timestamp | Thông tin chữ ký hoặc dấu thời gian nếu áp dụng |
| Chain of custody | Liên kết hồ sơ bàn giao và truy cập |
| Integrity status | Trạng thái kiểm tra toàn vẹn gần nhất |
| Sensitivity/access | Phân loại dữ liệu và quyền truy cập |
| Retention/legal hold | Thời hạn lưu giữ và trạng thái giữ lại |
| Review conclusion | Nhận định được hỗ trợ, giới hạn và kết quả |
| Version/history | Phiên bản và lịch sử thao tác |

Evidence Register không nhất thiết chứa toàn bộ dữ liệu bằng chứng. Có thể lưu metadata và tham chiếu đến kho được bảo vệ. Cần bảo đảm liên kết không bị đứt khi đổi tên, di chuyển hoặc thay đổi hệ thống lưu trữ.

## 21. Những sai lầm thường gặp

- **Cho rằng hash chứng minh nguồn gốc:** hash chỉ giúp so sánh nội dung với giá trị tham chiếu; cần xác minh nguồn và thời điểm độc lập.
- **Lưu hash cùng tệp mà không bảo vệ:** nếu cả hai có thể bị sửa bởi cùng một người, khả năng phát hiện can thiệp bị suy yếu.
- **Chỉ giữ bản đã chỉnh sửa:** bản làm việc hoặc bản che dữ liệu không thay thế bản gốc được bảo vệ.
- **Không ghi người và thời điểm bàn giao:** chuỗi custody bị đứt và khó xác định ai kiểm soát bằng chứng.
- **Dựa vào metadata tệp để chứng minh thời gian:** ngày tạo/sửa có thể thay đổi; cần nguồn thời gian và dấu thời gian phù hợp.
- **Bỏ qua đồng bộ thời gian:** log từ nhiều hệ thống có thể tạo dòng thời gian sai.
- **Cho quản trị viên nguồn toàn quyền sửa kho bằng chứng:** thiếu phân tách trách nhiệm và tăng nguy cơ che giấu.
- **Không kiểm tra tổng thể và truy vấn:** bằng chứng có thể giữ nguyên nhưng thiếu dữ liệu do bộ lọc sai.
- **Coi lưu trữ bất biến là đủ:** dữ liệu sai từ nguồn vẫn có thể được lưu bất biến; cần xác minh trước khi đưa vào kho.
- **Không xử lý hash không khớp:** ghi đè hoặc tính lại hash mà không điều tra làm mất dấu vết của sai lệch.
- **Không quản lý retention và legal hold:** bằng chứng có thể bị xóa trước khi hoàn thành điều tra hoặc bị lưu quá mức cần thiết.
- **Không bảo vệ tính bảo mật:** bằng chứng toàn vẹn nhưng bị lộ cho người không có quyền vẫn tạo ra rủi ro mới.

## 22. Bài tập tự kiểm tra

Một nhóm kiểm toán nhận được tệp CSV báo cáo tài khoản đặc quyền qua email. Người gửi cho biết tệp được xuất từ hệ thống IAM vào cuối tháng. Tệp không có mã băm, không ghi truy vấn hoặc bộ lọc; tên tệp có ngày xuất nhưng không có dấu thời gian đáng tin cậy. Sau hai ngày, người gửi gửi lại một tệp cùng tên với một số dòng khác nhau và nói rằng đã “sửa định dạng”.

Hãy đề xuất cách xử lý:

1. Những thuộc tính nào của bằng chứng chưa được chứng minh?
2. Nhóm kiểm toán cần yêu cầu thông tin và bằng chứng bổ sung nào?
3. Cần làm gì với hai tệp đã nhận?
4. Quy trình thu thập lại và bảo toàn nên thực hiện ra sao?
5. Khi nào có thể sử dụng báo cáo để kết luận về kiểm soát?

**Gợi ý trả lời:**

- Chưa chứng minh đầy đủ authenticity, integrity, completeness, timeliness và traceability. Tên tệp không đủ chứng minh thời điểm; hai bản khác nhau không có lịch sử giải thích.
- Cần yêu cầu nguồn hệ thống, tài khoản xuất, thời điểm và múi giờ, truy vấn/bộ lọc, tổng thể tài khoản, người thực hiện, lý do chỉnh sửa và bằng chứng về thay đổi.
- Giữ cả hai tệp như các bản đã nhận, ghi Evidence ID riêng, hash từng bản và ghi nhận thời điểm/người gửi; không ghi đè hoặc xóa bản đầu.
- Yêu cầu xuất lại từ nguồn được phê duyệt bằng tài khoản phù hợp; ghi truy vấn, phạm vi và metadata; tính hash ngay khi thu thập; truyền qua kênh an toàn; xác nhận hash khi nhận; lưu bản gốc chỉ đọc và tạo bản làm việc riêng.
- Chỉ sử dụng để kết luận sau khi nguồn, phạm vi, tính đầy đủ và lịch sử chỉnh sửa được xác minh ở mức phù hợp. Nếu không thể xác minh, ghi nhận giới hạn và không coi báo cáo là bằng chứng đầy đủ.

## 23. Kết nối evidence integrity với chu trình quản trị rủi ro

Evidence integrity bảo vệ cơ sở dữ liệu mà tổ chức sử dụng để đánh giá kiểm soát và đưa ra quyết định. Khi bằng chứng có nguồn gốc, tính toàn vẹn và lịch sử rõ ràng, tổ chức có thể xác minh hiệu lực kiểm soát, đánh giá residual risk, điều tra sự cố, xử lý phát hiện và giải trình với kiểm toán.

```text
Xác định mục tiêu và yêu cầu bằng chứng
                 ↓
      Thu thập từ nguồn được xác nhận
                 ↓
 Ghi metadata, hash/chữ ký/dấu thời gian
                 ↓
   Bàn giao theo chain of custody
                 ↓
  Lưu trữ và truy cập có kiểm soát
                 ↓
  Kiểm tra integrity và chất lượng dữ liệu
                 ↓
 Đánh giá kiểm soát và residual risk
                 ↓
 Kiểm toán, xử lý phát hiện, cải tiến
```

Một quy trình evidence integrity tốt phải giúp trả lời được: bằng chứng đến từ đâu; ai thu thập; khi nào được tạo và bàn giao; có bị thay đổi không; ai đã truy cập; dữ liệu có đầy đủ và chính xác không; và bản nào được dùng để đưa ra kết luận. Khi các câu hỏi này được trả lời bằng hồ sơ và cơ chế kiểm soát phù hợp, bằng chứng có thể hỗ trợ các quyết định quản trị rủi ro an toàn thông tin một cách đáng tin cậy và có thể kiểm tra lại.
