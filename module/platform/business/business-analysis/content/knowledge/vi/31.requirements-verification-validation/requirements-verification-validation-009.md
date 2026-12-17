# Ghi nhận kết luận, điều kiện phê duyệt và trách nhiệm xử lý

Một buổi thẩm định yêu cầu có thể phát hiện đúng vấn đề nhưng vẫn không tạo ra kết quả sử dụng được. Biên bản chỉ ghi “cơ bản thống nhất, đội kỹ thuật xem lại” khiến người triển khai không biết phần nào được làm, người kiểm thử không biết phải đối chiếu với phiên bản nào và người quản lý không biết ai chịu trách nhiệm cho điểm còn mở.

Kết quả thẩm định cần trả lời được: **đã xem xét điều gì, dựa trên bằng chứng nào, kết luận đến đâu, ai có quyền quyết định, điều kiện nào phải hoàn thành và ai xác nhận việc hoàn thành**. Bài học này hướng dẫn BA ghi nhận các câu trả lời đó thành hồ sơ quyết định có thể theo dõi và kiểm chứng.

Trong phạm vi BUSINESS_ANALYSIS, hồ sơ này nối việc khảo sát, mô hình hóa quy trình và diễn đạt quy tắc với đặc tả, nghiệm thu và đánh giá sau thay đổi. Nó giúp các bên hành động theo cùng một quyết định, nhưng không thay thế thẩm quyền của chủ quy trình, người quản lý sản phẩm, kiểm soát hoặc người chịu trách nhiệm cho việc đưa thay đổi vào sử dụng.

Các mã hồ sơ, con người, ngày giờ, kết quả kiểm thử và thời hạn bổ sung trong bài đều là **giả lập phục vụ học tập**. Chúng không thể hiện một cuộc họp, phê duyệt hoặc triển khai đã diễn ra trong thực tế.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Tách dữ kiện quan sát, phát hiện, kết luận, quyết định và công việc cần xử lý.
- Ghi đúng đối tượng được phê duyệt và giới hạn của phê duyệt đó.
- Viết điều kiện có tiêu chí hoàn tất, bằng chứng, người xử lý và người xác nhận.
- Phân biệt đồng ý về nội dung yêu cầu với chấp thuận kết quả kiểm thử hoặc cho phép sử dụng một phiên bản sản phẩm.
- Theo dõi điểm mở đến khi được xác nhận đóng, thay vì chỉ ghi nhận người xử lý đã báo hoàn thành.
- Ghi nhận bất đồng, thay đổi quyết định và trách nhiệm khi một điều kiện quá hạn hoặc không thể đáp ứng.

BA thường tổ chức và duy trì hồ sơ. Việc BA lập biên bản hoặc đánh dấu một công việc đã được cập nhật không tự tạo ra quyền phê duyệt thay cho người có thẩm quyền.

## 2. Trước hết, xác định đang phê duyệt điều gì

Từ “duyệt” xuất hiện ở nhiều cấp độ. Nếu không nêu đối tượng, câu “đã duyệt” có thể bị hiểu quá phạm vi.

| Đối tượng | Câu hỏi được quyết định | Điều không tự suy ra từ quyết định đó |
|---|---|---|
| Nội dung yêu cầu | Yêu cầu có phù hợp, rõ ràng và đủ căn cứ để trở thành cơ sở làm việc không? | Sản phẩm đã đáp ứng yêu cầu |
| Đường cơ sở yêu cầu | Phiên bản nào trở thành mốc được quản lý thay đổi? | Mọi phiên bản tương lai đều được chấp thuận |
| Kết quả kiểm thử/nghiệm thu | Bằng chứng có chứng minh các tiêu chí trong phạm vi đã chốt không? | Mọi trường hợp chưa kiểm tra cũng đều đạt |
| Thử nghiệm giới hạn hoặc đưa vào sử dụng | Có được thực hiện hoạt động cụ thể, trong phạm vi và điều kiện nào không? | Được mở rộng sang đơn vị, dữ liệu hoặc chức năng khác |
| Một phiếu nghiệp vụ | Người có quyền quyết định gì với phiếu đó? | Người này được phê duyệt yêu cầu hoặc phát hành phần mềm |

Trong tình huống của bài, trưởng bộ phận hoặc giám đốc là **cấp duyệt phiếu theo quy tắc số tiền**. Điều này không mặc định họ là người có thẩm quyền phê duyệt đặc tả yêu cầu, chấp nhận sai lệch hoặc cho phép chạy thử hệ thống. Các quyền đó cần được xác định riêng trong cơ chế quản trị của dự án.

Ví dụ một câu rõ phạm vi:

> Chủ quy trình xác nhận quy tắc nghiệp vụ R-01 đến R-03 trong đặc tả phiên bản 0.3 để lập đường cơ sở. Quyết định này không xác nhận bản xây dựng 0.8 đã thực thi đúng các quy tắc đó.

Cần nêu phần giới hạn khi nó giúp tránh một suy luận sai có thể ảnh hưởng hành động. Không dùng một đoạn phủ nhận chung chung để thay thế việc xác định rõ phạm vi được quyết định.

## 3. Chuỗi ghi nhận: từ bằng chứng đến quyết định

Một hồ sơ dễ kiểm tra giữ riêng các lớp thông tin sau:

| Lớp thông tin | Nội dung | Ví dụ |
|---|---|---|
| Bằng chứng | Điều quan sát hoặc tài liệu có thể truy lại | Ở ca TC-04 của bản 0.8, phiếu thiếu chứng từ đã có một bản ghi chọn cấp duyệt trước khi được trả bổ sung |
| Phát hiện | Sai lệch hoặc điểm cần làm rõ so với tiêu chí | Trình tự xử lý không đáp ứng quy tắc phải bổ sung trước khi chọn cấp |
| Ảnh hưởng | Công việc, kiểm soát hoặc quyết định bị ảnh hưởng | Có thể phát sinh phân công cho một phiếu chưa đủ điều kiện; kết quả thử không chứng minh kiểm soát đầu vào hoạt động đúng |
| Kết luận thẩm định | Nhận định có phạm vi dựa trên bằng chứng | Bản 0.8 chưa đáp ứng R-02 trong ca đã kiểm tra |
| Quyết định | Hành động hoặc trạng thái do người có thẩm quyền xác nhận | Chưa cho phép chạy thử nghiệp vụ với bản 0.8; xem xét lại sau khi điều kiện bắt buộc được xác nhận |
| Công việc xử lý | Ai làm gì, khi nào, chứng minh bằng cách nào | Người phụ trách sửa đường xử lý, cung cấp bản mới và bằng chứng hồi quy trước thời hạn |

Không thay dữ kiện bằng suy đoán nguyên nhân. “Đã có bản ghi chọn cấp trước bước bổ sung” là quan sát; “lập trình viên bỏ qua yêu cầu” là một nhận định về nguyên nhân và trách nhiệm mà dữ kiện đó chưa chứng minh.

Không thay kết luận bằng công việc. Câu “đội kỹ thuật sửa lỗi” chưa cho biết yêu cầu hay kết quả hiện tại được chấp nhận đến đâu. Ngược lại, câu “chưa đạt” không đủ nếu không có tiêu chí, bằng chứng và người xử lý tiếp.

Một phát hiện cũng có thể dẫn đến kết luận **chưa đủ bằng chứng**, thay vì đạt hoặc không đạt. Ví dụ không có kết quả quan sát vì log bị mất không đồng nghĩa chức năng đã chạy sai; nhưng cũng không được xem là đạt chỉ vì chưa thấy lỗi.

## 4. Chốt phạm vi và phiên bản trước khi ghi kết luận

Trước buổi thẩm định, BA chuẩn bị một danh mục ngắn:

1. Mã và phiên bản yêu cầu, mô hình quy trình, bảng quy tắc hoặc tài liệu liên quan.
2. Phạm vi quyết định: nội dung yêu cầu, đường cơ sở, một kết quả kiểm thử hay quyền thực hiện hoạt động tiếp theo.
3. Những phần thuộc phạm vi và những phần còn ở một quyết định khác.
4. Tiêu chí dùng để đánh giá và nguồn bằng chứng đã được gửi cho người tham gia.
5. Người có quyền quyết định đối với từng loại vấn đề; cách xử lý khi người này không tham dự hoặc chưa có ý kiến.

Danh sách người tham dự không thay thế danh sách người phê duyệt. Một người được mời để cung cấp thông tin hoặc đánh giá khả thi không đương nhiên chịu trách nhiệm chấp nhận rủi ro kinh doanh.

Khi tài liệu thay đổi trong cuộc họp, phải xác định phiên bản cuối cùng được xem xét. Không chỉ ghi “theo bản mới nhất”, vì sau đó có thể xuất hiện một bản mới hơn. Có thể dùng mã phiên bản cùng liên kết và dấu thời gian; với hệ thống quản lý tài liệu phù hợp, thêm định danh bất biến để bảo đảm mọi người đang nói về cùng nội dung.

Nếu một thay đổi quan trọng chưa được người có thẩm quyền đọc lại, không ghi người đó đã phê duyệt toàn bộ bản sau chỉnh sửa. Hồ sơ cần ghi phần đã chấp thuận và phần đang chờ xác nhận.

## 5. Phân loại kết luận để dẫn đến hành động đúng

Tên trạng thái có thể khác giữa các tổ chức. Điều cần thống nhất là ý nghĩa và hệ quả hành động, không chỉ tên gọi.

| Kết luận/quyết định | Khi có thể dùng | Phải ghi thêm |
|---|---|---|
| Chấp thuận trong phạm vi xác định | Tiêu chí và bằng chứng đủ cho quyết định đó; người có thẩm quyền đã xác nhận | Đối tượng, phiên bản, phạm vi và thời điểm có hiệu lực |
| Chấp thuận có điều kiện | Cơ chế quản trị cho phép; điều kiện và quyền thực hiện trước/sau điều kiện được xác định rõ | Điều kiện, điểm chặn, chủ trách nhiệm, bằng chứng, người xác nhận và hệ quả nếu không hoàn thành |
| Hoãn quyết định/chưa đủ bằng chứng | Thiếu dữ liệu, thiếu người có quyền hoặc còn vấn đề phải làm rõ | Thông tin cần bổ sung và điều kiện để xem xét lại |
| Chưa chấp thuận | Bằng chứng cho thấy tiêu chí bắt buộc chưa được đáp ứng hoặc phương án hiện tại không phù hợp | Lý do, phần bị ảnh hưởng và hướng xử lý/xem xét lại |
| Ngoài phạm vi phiên thẩm định | Vấn đề có thật nhưng cần được quyết định ở một phạm vi khác | Đầu mối tiếp nhận, liên kết hồ sơ và cách bảo đảm không bị bỏ quên |

“Chấp thuận có điều kiện” không có nghĩa là được làm mọi việc ngay. Một quyết định có thể cho phép tiếp tục phân tích hoặc phát triển nhưng chưa cho phép chạy thử với dữ liệu thực. Hồ sơ phải nói rõ hoạt động nào được phép trong thời gian điều kiện chưa hoàn tất.

Một vi phạm bắt buộc không tự biến thành ngoại lệ hợp lệ chỉ bằng cách viết “chấp thuận có điều kiện”. Nếu tổ chức có cơ chế chấp nhận sai lệch, cần nêu thẩm quyền, phạm vi, thời hạn, kiểm soát thay thế và giới hạn không được miễn trừ. Không tự đưa ra cơ chế miễn trừ cho quy tắc nghiệp vụ bắt buộc của tình huống.

Đối với yêu cầu đã rõ nhưng sản phẩm thực hiện sai, kết luận về yêu cầu và kết luận về sản phẩm có thể khác nhau. Có thể chấp thuận nội dung quy tắc làm cơ sở sửa sản phẩm, đồng thời chưa chấp thuận cho phiên bản hiện tại đi vào hoạt động.

## 6. Viết điều kiện phê duyệt có thể kiểm chứng

Một điều kiện hữu ích trả lời bảy câu hỏi:

1. Phải thay đổi hoặc cung cấp điều gì?
2. Áp dụng cho đối tượng và phiên bản nào?
3. Tiêu chí nào dùng để xác nhận hoàn tất?
4. Bằng chứng phải cung cấp là gì?
5. Ai chịu trách nhiệm xử lý?
6. Ai kiểm tra và ai xác nhận điều kiện đã hoàn tất?
7. Phải hoàn tất trước mốc nào; khi chưa hoàn tất thì hoạt động nào bị chặn?

Ví dụ chưa đủ:

> Hoàn thiện phần chứng từ sớm, BA theo dõi.

Ví dụ có thể theo dõi:

> Trước khi xem xét chạy thử nghiệp vụ, người phụ trách sửa bản xây dựng phải cung cấp phiên bản mới không tạo cấp duyệt hoặc bản ghi phân công cho phiếu có số tiền hợp lệ nhưng thiếu chứng từ. Nhóm kiểm thử thực hiện lại TC-04 và tập hồi quy đầu vào/biên tiền đã được liên kết. Bằng chứng gồm kết quả thao tác và đối soát lịch sử theo mã phiếu, không chỉ ảnh chụp trạng thái cuối. Người kiểm tra độc lập ghi kết luận; người có thẩm quyền quyết định chạy thử xác nhận điều kiện hoàn tất. Thời hạn được ghi trong sổ công việc và quyền chạy thử vẫn bị chặn cho đến khi có xác nhận.

Câu này vẫn cần tên người, liên kết bộ ca và thời hạn cụ thể trong hồ sơ thực tế. Không thay chúng bằng “sẽ bổ sung” nếu điều kiện đang được dùng làm căn cứ cho một quyết định có hiệu lực.

### 6.1. Phân biệt điều kiện trước và công việc sau

| Loại | Ý nghĩa | Cách ghi |
|---|---|---|
| Điều kiện phải xong trước khi quyết định có hiệu lực | Chưa hoàn thành thì chưa phát sinh quyền thực hiện hoạt động đã nêu | “Có hiệu lực khi người A xác nhận điều kiện C đã đóng” |
| Điều kiện phải xong trước một bước tiếp theo | Có thể cho phép một số hoạt động trung gian, nhưng bước tiếp theo còn bị chặn | “Được chuẩn bị tài liệu đào tạo; chưa được chạy thử nghiệp vụ trước khi C đóng” |
| Công việc theo dõi sau quyết định | Được thực hiện sau khi quyết định đã có hiệu lực và không thay tiêu chí bắt buộc chưa đạt | Ghi thời hạn, chủ trách nhiệm, cách đánh giá và cơ chế xem xét lại nếu kết quả không phù hợp |

Ví dụ, cập nhật một liên kết tham chiếu không thay đổi ngữ nghĩa có thể là điều kiện hành chính trước khi lập đường cơ sở, nếu người có thẩm quyền đồng ý. Sửa lỗi cho phép chọn cấp khi thiếu chứng từ là điều kiện liên quan kiểm soát nghiệp vụ; không nên đẩy thành công việc “tối ưu sau” để coi hệ thống đã đạt quy tắc hiện tại.

### 6.2. Tránh điều kiện vòng tròn và không thể hoàn tất

“Được duyệt khi mọi người đồng ý” không xác định ai là người quyết định. “Đóng lỗi khi không còn lỗi” không có phạm vi hay phương pháp kiểm chứng. “Đảm bảo không bao giờ xảy ra sai cấp” là mong muốn rộng; bằng chứng từ một tập kiểm thử hữu hạn chỉ chứng minh tập đó trong điều kiện đã thử, không chứng minh mọi tình huống tương lai.

Có thể đặt yêu cầu quy tắc phải luôn được tuân thủ trong phạm vi nghiệp vụ, đồng thời định nghĩa một kế hoạch kiểm chứng và giám sát phù hợp. Hồ sơ cần giữ hai lớp đó: nghĩa vụ phải thực hiện và giới hạn của bằng chứng dùng để ra quyết định.

## 7. Giao trách nhiệm đến người và đến quyền quyết định

Một dòng công việc thường cần phân biệt các vai trò sau:

| Vai trò | Trách nhiệm chính | Không nên hiểu thành |
|---|---|---|
| Người ghi nhận/điều phối | Ghi phát hiện, liên kết bằng chứng, duy trì trạng thái và nhắc mốc | Tự thay người có quyền ra quyết định |
| Người chịu trách nhiệm xử lý | Tổ chức làm rõ, sửa hoặc cung cấp đầu ra đã giao; báo trở ngại và kết quả | Chỉ chuyển tiếp thông tin mà không có đầu mối chịu trách nhiệm |
| Người thực hiện | Thực hiện công việc chuyên môn có thể gồm nhiều người | Mỗi người đều có quyền xác nhận điều kiện đã đóng |
| Người kiểm chứng | Đánh giá bằng chứng so với tiêu chí đã chốt | Chỉ tin lời người xử lý “đã xong” |
| Người có thẩm quyền quyết định | Xác nhận trong phạm vi được giao, gồm chấp thuận, hoãn hoặc yêu cầu làm lại | Tự có quyền với mọi phạm vi nghiệp vụ và kỹ thuật |

Một người có thể giữ nhiều vai trò nếu cơ chế quản trị cho phép. Tuy vậy, với kiểm soát quan trọng, cần xem xét cách kiểm chứng đủ độc lập và thẩm quyền phù hợp. Không mặc định mỗi công việc bắt buộc có năm người khác nhau; cũng không mặc định người tự sửa được tự xác nhận mọi điều kiện.

Không chỉ ghi “IT”, “BA” hoặc “nghiệp vụ” trong ô chủ trách nhiệm. Hồ sơ cần một đầu mối được giao và đã biết nhiệm vụ, cùng đơn vị/vai trò để tránh nhầm người. Nếu công việc giao cho một nhóm, vẫn cần người chịu trách nhiệm điều phối và báo kết quả.

Nếu chưa có người nhận hoặc người được đề xuất chưa có quyền/hệ thống cần thiết, trạng thái là **chưa được giao đủ điều kiện**, không phải “đang xử lý” chỉ vì đã gõ một tên vào bảng. BA cần ghi trở ngại và chuyển đúng người phân công, không tự nhận trách nhiệm sửa kỹ thuật để làm đẹp danh sách.

## 8. Cấu trúc một biên bản quyết định

Có thể dùng biểu mẫu sau và liên kết với công cụ quản lý công việc đang sử dụng.

| Trường | Nội dung cần có |
|---|---|
| Mã quyết định | Định danh duy nhất để liên kết và truy vết |
| Mục tiêu phiên xem xét | Quyết định cần đưa ra và lý do cần đưa ra lúc này |
| Đối tượng và phiên bản | Yêu cầu, mô hình, dữ liệu, bản xây dựng hoặc kết quả kiểm thử cụ thể |
| Phạm vi | Hạng mục, đơn vị, loại dữ liệu và hoạt động thuộc quyết định |
| Tiêu chí | Cơ sở đánh giá có hiệu lực và nguồn tham chiếu |
| Bằng chứng | Mã/liên kết, phiên bản, thời điểm và người cung cấp |
| Phát hiện và ảnh hưởng | Điều gì đạt, chưa đạt, chưa rõ; ảnh hưởng đến quyết định |
| Kết luận | Nhận định theo đúng phạm vi bằng chứng |
| Quyết định | Được phép làm gì, chưa được làm gì nếu có điểm chặn liên quan |
| Điều kiện | Mã điều kiện, tiêu chí đóng, bằng chứng và quan hệ với hiệu lực quyết định |
| Trách nhiệm | Chủ xử lý, người kiểm chứng, người quyết định, người được thông báo |
| Thời hạn | Ngày giờ, múi giờ; phân biệt thời hạn xử lý và lịch xem xét lại |
| Bất đồng/ý kiến còn mở | Lập luận và cách xử lý; không quy im lặng thành đồng ý |
| Xác nhận | Người có thẩm quyền, phạm vi, kênh xác nhận và thời điểm |
| Lịch sử | Quyết định bị thay thế, lý do thay đổi và phiên bản mới |

Không nhất thiết chép nguyên bằng chứng dài vào biên bản. Liên kết phải đủ ổn định, có quyền truy cập phù hợp và cho phép nhận diện đúng phiên bản. Dữ liệu nhạy cảm cần được quản lý theo quyền; không đính kèm toàn bộ hồ sơ thật chỉ để làm biên bản “đầy đủ”.

## 9. Tình huống minh họa: quy trình duyệt phiếu

### 9.1. Dữ kiện nghiệp vụ bắt buộc

Thứ tự kiểm tra và chọn cấp:

1. Kiểm tra số tiền là **số nguyên dương**. Không tự làm tròn số thập phân để cho qua kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với phiếu có số tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt.

Việc chọn đúng cấp chưa chứng minh đúng quyền của một cá nhân. Quy tắc danh tính, phạm vi đơn vị và ủy quyền cần có thẩm quyền xác nhận riêng nếu nằm trong phạm vi hệ thống; bài không tự bổ sung một chính sách ủy quyền.

Những ca hoàn tiền, Fit-Gap CRM, lựa chọn nhà cung cấp và sự kiện API giao hàng thuộc các tình huống học tập độc lập. Chúng không cung cấp thêm phiếu hoặc mẫu số cho tình huống minh họa này.

### 9.2. Bộ yêu cầu giả lập đang được xem xét

Giả định có bộ đặc tả **RQ-AP phiên bản 0.3**, gồm:

| Mã | Nội dung ngắn |
|---|---|
| R-01 | Số tiền phải là số nguyên dương; dữ liệu không hợp lệ không đi tiếp sang chọn cấp |
| R-02 | Số tiền hợp lệ nhưng thiếu chứng từ phải trả bổ sung trước khi chọn cấp |
| R-03 | Phiếu đủ điều kiện dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc |
| R-04 | Lưu mốc phân công ban đầu và mốc thực sự bắt đầu xem xét; sửa phân công không xóa lịch sử hoặc đặt lại mốc chờ |
| R-05 | Báo tỷ lệ sai cấp ban đầu theo mã phiếu đủ điều kiện duy nhất; lỗi đưa phiếu chưa đủ điều kiện vào phân công được báo riêng |

Định nghĩa chỉ số được trình bày đầy đủ trong nội dung giả lập của bộ yêu cầu:

    Thời gian chờ = thời điểm người duyệt thực sự bắt đầu xem xét
                     − thời điểm phân công ban đầu vào hàng đợi

    Tỷ lệ sai cấp ban đầu = số phiếu đủ điều kiện chọn sai cấp ở lần phân công đầu
                            / số phiếu đủ điều kiện đã được phân công lần đầu

Sự kiện “bắt đầu xem xét” phải đại diện cho hành vi nghiệp vụ đã được thống nhất, không phải tải nền danh sách. Không dùng thời điểm hoàn tất thay thế. Phiếu chưa bắt đầu được báo số lượng và tuổi chờ ở thời điểm chốt; phiếu đã bắt đầu nhưng thiếu dấu thời gian được báo là thiếu dữ liệu. Nếu mẫu số của tỷ lệ sai cấp bằng không, kết quả chưa xác định.

Các định nghĩa này cần được giữ cùng phiên bản yêu cầu; không để mỗi người xem báo cáo tự chọn một công thức.

### 9.3. Bằng chứng EV-01: tập kiểm tra đầu vào và biên tiền

Giả định tập ca dưới đây được thực hiện trên **bản xây dựng B-0.8** trong môi trường kiểm tra đã ghi hồ sơ. Mỗi ca dùng một mã phiếu riêng. Dấu chấm tách hàng nghìn; 1,5 trong bảng là số thập phân.

| Ca | Số tiền, đồng | Chứng từ | Kỳ vọng | Quan sát giả lập |
|---|---:|---|---|---|
| TC-01 | 0 | Đủ | Báo số tiền không hợp lệ; không chọn cấp | Đúng kỳ vọng |
| TC-02 | -100 | Đủ | Báo số tiền không hợp lệ; không chọn cấp | Đúng kỳ vọng |
| TC-03 | 1,5 | Đủ | Báo số tiền không hợp lệ; không chọn cấp | Đúng kỳ vọng |
| TC-04 | 19.999.999 | Thiếu | Trả bổ sung trước khi chọn cấp | Có bản ghi chọn trưởng bộ phận trước, sau đó mới trả bổ sung |
| TC-05 | 19.999.999 | Đủ | Chọn trưởng bộ phận | Đúng kỳ vọng |
| TC-06 | 20.000.000 | Đủ | Chọn giám đốc | Đúng kỳ vọng |

TC-04 cho bằng chứng không đáp ứng R-02 trong đường xử lý đã thử. Không thể bỏ qua bằng cách nói “cuối cùng cũng trả bổ sung”, vì yêu cầu kiểm soát cả **trình tự** và việc chưa được chọn cấp khi thiếu chứng từ.

Không dùng kết quả năm trong sáu ca đạt để chấp nhận vi phạm còn lại bằng một tỷ lệ tổng. Các ca không phải những nghĩa vụ có thể bù trừ tùy ý. Ngược lại, sáu ca này cũng không đủ để tuyên bố R-01 và R-03 đúng trong mọi điều kiện; kết luận chỉ gắn với phạm vi kiểm tra đã thực hiện.

### 9.4. Bằng chứng EV-02: dữ liệu đo hàng đợi

Đây là **một nhóm dữ liệu giả lập độc lập với sáu ca EV-01**, cùng được đưa vào phiên thẩm định. Không cộng số ca EV-01 vào mẫu số EV-02.

EV-02 chứa 10 mã phiếu duy nhất, tất cả có số tiền nguyên dương, đủ chứng từ và đã được phân công lần đầu trong khoảng 09:00–09:30 ngày giả lập 15/03/2027. Thời điểm chốt là 10:00 cùng ngày, múi giờ UTC+7, tính phút lịch. Có đầy đủ dấu thời gian và cấp của lần phân công đầu cho cả 10 phiếu.

- Một trong 10 phiếu bị chọn sai cấp ban đầu rồi được sửa; lịch sử còn đủ để nhận biết lỗi ban đầu.
- Sáu phiếu đã bắt đầu xem xét và có đủ mốc thời gian; tổng thời gian chờ của sáu phiếu là 90 phút.
- Hai phiếu chưa bắt đầu; tuổi chờ lúc chốt lần lượt 60 và 45 phút, tương ứng phân công lúc 09:00 và 09:15.
- Hai phiếu đã bắt đầu xem xét nhưng thiếu mốc thời gian bắt đầu; trạng thái đã bắt đầu được xác nhận bằng nguồn riêng. Không có dữ liệu để tính chính xác thời gian chờ của hai phiếu này.
- Không có phiếu nào khác trong EV-02; các nhóm trạng thái nêu trên không chồng lặp.

Có thể tính:

- Tỷ lệ sai cấp ban đầu: 1/10 = **10%**; việc sửa sau đó không xóa lỗi.
- Chờ trung bình của sáu phiếu có đủ mốc và đã bắt đầu: 90/6 = **15 phút**.
- Nhóm chưa bắt đầu: hai phiếu, tuổi chờ 60 và 45 phút.
- Nhóm đã bắt đầu nhưng thiếu dấu thời gian: hai phiếu, cần xử lý chất lượng dữ liệu.

Không gọi 15 phút là thời gian chờ của toàn bộ 10 phiếu. Không ghi bốn phiếu còn lại thành không phút. Không có mục tiêu chờ nghiệp vụ hoặc số liệu trước thay đổi trong dữ kiện này, nên chưa thể kết luận quy trình đã giảm chờ hoặc tạo ra giá trị sau thay đổi.

Tỷ lệ 10% mô tả nhóm quan sát; nó không tự chứng minh nguyên nhân do thuật toán, cấu hình, thao tác thủ công hay phiên bản quy tắc. Bằng chứng về một lần sai cấp cần được điều tra, không được phủ nhận chỉ vì TC-05 và TC-06 trong một tập kiểm tra khác đã đạt.

## 10. Chuyển bằng chứng thành sổ phát hiện

Ngoài EV-01 và EV-02, giả định kiểm tra tài liệu **EV-03** phát hiện R-05 của RQ-AP 0.3 dẫn nhầm số bảng: ghi “Bảng 4” trong khi bảng công thức đúng nằm ở “Bảng 5”. Người tham gia đã xem đúng nội dung công thức của Bảng 5. Đây là lỗi tham chiếu được xác định cụ thể; nếu việc sửa làm thay đổi công thức thì không còn là sửa tham chiếu đơn thuần.

Sổ phát hiện có thể ghi:

| Mã | Bằng chứng | Phát hiện/kết luận giới hạn | Ảnh hưởng đến quyết định |
|---|---|---|---|
| F-01 | EV-01, TC-04 | B-0.8 chọn cấp trước khi trả phiếu thiếu chứng từ; không đáp ứng R-02 trong ca kiểm tra | Chặn việc chấp nhận đường xử lý này để chạy thử nghiệp vụ |
| F-02 | EV-02, lịch sử một phiếu | Có một lần phân công sai cấp ban đầu trong nhóm đủ điều kiện; nguyên nhân chưa được xác định | Cần điều tra, xử lý và kiểm chứng trước quyết định chạy thử |
| F-03 | EV-02, hai phiếu thiếu mốc | Chưa tính được thời gian chờ của hai phiếu đã bắt đầu; chưa biết thiếu ở nguồn sự kiện, lưu trữ hay trích xuất | Chưa đủ bằng chứng cho mức đầy đủ của dữ liệu đo; cần xác định và khắc phục điểm mất dữ liệu |
| F-04 | EV-03 | Tham chiếu số bảng trong R-05 chưa đúng; nội dung công thức thực tế đã được xem xét | Cần sửa và xác nhận đúng phiên bản trước khi lập đường cơ sở |

Không gộp F-01 và F-02 thành cùng một lỗi chỉ vì đều liên quan cấp duyệt. F-01 xảy ra trước điều kiện được phép chọn cấp; F-02 thuộc một phiếu đủ điều kiện nhưng chọn sai cấp. Chúng có thể có chung hoặc khác nguyên nhân, cần bằng chứng điều tra để biết.

Tương tự, F-03 chưa chứng minh tất cả sự kiện bắt đầu đều không được ghi. Hai trường hợp thiếu dữ liệu đủ để đặt vấn đề, nhưng hồ sơ phải giữ đúng phạm vi quan sát và giả thuyết chưa được xác nhận.

Mức ưu tiên được quyết định theo hậu quả, phạm vi và nghĩa vụ liên quan. Không chỉ xếp mức độ theo số dòng lỗi hoặc tỷ lệ ca đạt. Một vi phạm bắt buộc trong một ca có thể là điểm chặn dù số lượng ít.

## 11. Ví dụ phân định vai trò và hai quyết định riêng

### 11.1. Vai trò giả lập

Giả định cơ chế quản trị của tình huống phân công như sau. Đây là **phân công phục vụ minh họa**, không phải suy ra từ chức danh cấp duyệt phiếu.

| Người giả lập | Vai trò và thẩm quyền trong bài |
|---|---|
| Lan | Chủ quy trình, có quyền xác nhận nội dung và lập đường cơ sở RQ-AP trong phạm vi quy trình được giao |
| Quân | Người có quyền quyết định cho phép chạy thử nghiệp vụ trong phạm vi dự án giả lập |
| Minh | Đầu mối kỹ thuật chịu trách nhiệm xử lý F-01 và điều tra/xử lý F-02, phối hợp các người thực hiện |
| An | Đầu mối dữ liệu đo, chịu trách nhiệm điều tra và khắc phục F-03 cùng kỹ thuật nếu cần |
| Hạnh | Người kiểm chứng kết quả và đối chiếu bằng chứng; không có quyền thay Lan hoặc Quân phê duyệt |
| Thảo | BA điều phối, quản lý hồ sơ quyết định, xử lý lỗi tham chiếu F-04 và theo dõi các điểm mở |

Giả định các người được giao đã xác nhận tiếp nhận nhiệm vụ trong phiên minh họa. Trong một hồ sơ thực tế, nếu chưa xác nhận được điều này, phải ghi tình trạng chưa giao xong và yêu cầu phân công, thay vì trình bày như đã có người chịu trách nhiệm đầy đủ.

### 11.2. Quyết định D-REQ-01: nội dung yêu cầu và đường cơ sở

| Trường | Nội dung minh họa |
|---|---|
| Thời điểm xem xét | 15/03/2027, 10:30–11:30, UTC+7, hoàn toàn giả lập |
| Đối tượng | Nội dung R-01 đến R-05 của RQ-AP 0.3 và sửa tham chiếu F-04 |
| Cơ sở | Quy tắc đầu vào/chứng từ/cấp duyệt và định nghĩa chỉ số đã trình bày; EV-03 cho biết lỗi tham chiếu |
| Kết luận | Nội dung đã xem xét đủ rõ để làm cơ sở triển khai và kiểm chứng trong phạm vi này; cần sửa tham chiếu trước khi lập đường cơ sở |
| Quyết định | Lan chấp thuận có điều kiện việc lập đường cơ sở; hiệu lực đường cơ sở chỉ phát sinh khi C-DOC được xác nhận hoàn tất đối với đúng phiên bản cuối |
| Hoạt động có thể tiếp tục | Chuẩn bị sửa sản phẩm và bộ kiểm tra dựa trên nội dung đã được xem xét |
| Điểm chặn | Chưa ghi trạng thái đường cơ sở có hiệu lực cho bản sau chỉnh sửa khi C-DOC chưa đóng; không coi đây là quyền chạy thử nghiệp vụ |
| Điều kiện | C-DOC tại mục 12 |
| Bất đồng | Không có bất đồng còn mở về nội dung R-01 đến R-05 trong phiên giả lập; không suy ra sự đồng ý của người không thuộc phiên hoặc không có thẩm quyền |
| Xác nhận quyết định | Giả định Lan xác nhận D-REQ-01 lúc 11:30 cùng ngày bằng kênh quản lý hồ sơ đã thống nhất |

D-REQ-01 không kết luận rằng sản phẩm hiện tại đúng. EV-01 và EV-02 có thể chỉ ra lỗi triển khai hoặc dữ liệu ngay cả khi nội dung yêu cầu đủ rõ. Việc giữ yêu cầu rõ làm cơ sở sửa còn có thể giúp người thực hiện biết phải thay đổi gì.

### 11.3. Quyết định D-PILOT-01: chưa cho phép chạy thử với B-0.8

| Trường | Nội dung minh họa |
|---|---|
| Đối tượng | Đề nghị chạy thử nghiệp vụ bằng B-0.8 cho quy trình duyệt phiếu |
| Bằng chứng | EV-01, EV-02 và các phát hiện F-01, F-02, F-03 |
| Kết luận | Chưa có cơ sở chấp thuận đề nghị hiện tại; có vi phạm trình tự bắt buộc, một lần sai cấp chưa rõ nguyên nhân và dữ liệu chờ chưa đầy đủ |
| Quyết định | Quân chưa chấp thuận chạy thử nghiệp vụ với B-0.8; được sửa, điều tra và kiểm tra trong môi trường kiểm soát theo phạm vi đã cho phép |
| Điều kiện để đề nghị xem xét lại | C-DOC, C-01, C-02 và C-03 phải có kết quả kiểm chứng, cùng phiên bản đề nghị mới và bằng chứng liên kết |
| Hiệu lực sau khi điều kiện đóng | Đóng điều kiện chỉ làm hồ sơ đủ để trình xem xét lại; không tự tạo quyền chạy thử |
| Người quyết định tiếp | Quân xem xét bản đề nghị mới trong phạm vi thẩm quyền; kết quả có thể là chấp thuận, yêu cầu bổ sung hoặc tiếp tục chưa chấp thuận |
| Xác nhận quyết định | Giả định Quân xác nhận D-PILOT-01 lúc 11:35 ngày 15/03/2027, UTC+7 |

Điểm khác nhau cần giữ rõ: với D-REQ-01, cơ chế giả lập đã quy định điều kiện để đường cơ sở có hiệu lực sau xác nhận đúng phiên bản. Với D-PILOT-01, các điều kiện chỉ mở lại việc xem xét; vẫn phải có một quyết định mới về chạy thử. Không dùng chung câu “đủ điều kiện là tự động duyệt” cho hai loại quyết định này.

## 12. Sổ điều kiện và công việc xử lý của ví dụ

Các thời hạn dưới đây đều là giả lập, cùng múi giờ **UTC+7**. Đây là mốc xử lý đã được giả định thống nhất, không phải cam kết thực tế của bất kỳ cá nhân nào.

### C-DOC — Sửa tham chiếu và xác nhận phiên bản đường cơ sở

- **Liên kết:** F-04, D-REQ-01; đồng thời là một đầu vào cho hồ sơ xem xét chạy thử.
- **Chủ xử lý:** Thảo.
- **Đầu ra:** RQ-AP 0.3.1 chỉ sửa tham chiếu từ Bảng 4 sang Bảng 5 tại R-05, có bản so sánh với RQ-AP 0.3.
- **Tiêu chí hoàn tất:** tham chiếu dẫn đúng bảng công thức đã được xem xét; không có thay đổi ngữ nghĩa hoặc hạng mục ngoài phạm vi sửa này. Nếu có thay đổi như vậy, phải đánh giá và lấy xác nhận lại phần liên quan trước khi lập đường cơ sở.
- **Bằng chứng:** phiên bản cuối, bản so sánh và kết quả kiểm tra tham chiếu.
- **Người kiểm chứng:** Hạnh kiểm tra tính đúng của thay đổi so với phạm vi đã nêu.
- **Người xác nhận:** Lan xác nhận đúng phiên bản cuối và thời điểm đường cơ sở có hiệu lực.
- **Thời hạn xử lý:** 16/03/2027, 12:00.
- **Khi chưa hoàn tất:** chưa lập đường cơ sở có hiệu lực cho 0.3.1; không thay thế quyết định chạy thử.

### C-01 — Không chọn cấp cho phiếu thiếu chứng từ

- **Liên kết:** F-01, R-01/R-02, D-PILOT-01.
- **Chủ xử lý:** Minh.
- **Đầu ra:** bản xây dựng mới cùng mô tả thay đổi và kết quả kiểm tra.
- **Tiêu chí kiểm chứng:** ca TC-04 không tạo cấp duyệt hoặc phân công trước khi bổ sung; hồi quy cả kiểm tra số tiền để bảo đảm thứ tự R-01 rồi R-02 vẫn đúng. Kiểm tra lịch sử và tác động phụ, không chỉ màn hình cuối.
- **Tập đầu vào hồi quy giả lập:** tích kết hợp của bảy giá trị tiền 0; -100; 1,5; 1; 19.999.999; 20.000.000; 20.000.001 với hai trạng thái chứng từ đủ/thiếu, tổng 14 ca có mã riêng. Các số tiền không hợp lệ dừng ở kiểm tra đầu vào; số tiền hợp lệ nhưng thiếu chứng từ trả bổ sung trước chọn cấp; số tiền hợp lệ và đủ chứng từ chọn đúng cấp.
- **Bằng chứng:** dữ liệu đầu vào, kết quả từng ca, lịch sử theo mã phiếu, phiên bản phần mềm, quy tắc và cấu hình sử dụng.
- **Người kiểm chứng:** Hạnh đối chiếu 14 ca và TC-04 được liên kết bằng mã; không cộng TC-04 hai lần để làm đẹp số lượng.
- **Người xác nhận điều kiện đóng:** Quân dựa trên kết quả kiểm chứng và phạm vi trách nhiệm đã giả định; Lan được tham vấn khi cần làm rõ quy tắc.
- **Thời hạn xử lý:** 18/03/2027, 16:00.
- **Khi chưa hoàn tất:** đề nghị chạy thử chưa đủ điều kiện xem xét lại.

Trong 14 ca, có sáu ca số tiền không hợp lệ, bốn ca số tiền hợp lệ nhưng thiếu chứng từ và bốn ca số tiền hợp lệ, đủ chứng từ. Đây là cấu trúc kỳ vọng của tập kiểm tra, chưa phải kết quả một lần thực hiện mới.

### C-02 — Xử lý lần sai cấp và kiểm chứng phân công ban đầu

- **Liên kết:** F-02, R-03/R-05, D-PILOT-01.
- **Chủ xử lý:** Minh, phối hợp chủ quy trình và người quản lý dữ liệu nếu cần.
- **Đầu ra:** phân tích có bằng chứng về trường hợp sai cấp trong EV-02, biện pháp xử lý nguyên nhân được xác định và bản đề nghị kiểm tra lại. Không được chỉ sửa dòng dữ liệu cuối rồi báo rằng không còn sai cấp.
- **Tiêu chí kiểm chứng:** giữ nguyên được lịch sử của lỗi quan sát; chỉ ra thay đổi nào ngăn nguyên nhân đã xác định tái diễn trong kịch bản tương ứng. Bộ kiểm tra gồm ca tái hiện lỗi và 20 phiếu đủ điều kiện có mã riêng, bao phủ số tiền 19.999.999, đúng 20.000.000 và 20.000.001 cùng các giá trị hợp lệ khác đã ghi trong dữ liệu thử; mọi phân công ban đầu trong tập kiểm tra này phải đúng cấp.
- **Bằng chứng:** dữ liệu ca lỗi, dấu vết phiên bản/quy tắc, phân tích nguyên nhân, thay đổi, lịch sử và kết quả từng phiếu của lần kiểm chứng mới.
- **Người kiểm chứng:** Hạnh; kiểm tra mẫu số gồm đúng các mã phiếu đủ điều kiện được phân công ban đầu, không loại ca lỗi sau khi sửa.
- **Người xác nhận điều kiện đóng:** Quân trong phạm vi điều kiện chạy thử; Lan xác nhận phần diễn giải quy tắc nếu có câu hỏi nghiệp vụ.
- **Thời hạn xử lý:** 18/03/2027, 16:00.
- **Khi chưa hoàn tất:** không coi việc sửa cấp hiện tại của phiếu là đủ để cho phép chạy thử.

Hai mươi phiếu là tập kiểm chứng giả lập được chọn cho điều kiện này. Kết quả đạt, nếu có, sẽ chỉ chứng minh phạm vi kiểm tra đã thực hiện; không chứng minh xác suất sai cấp trong mọi hoạt động tương lai bằng không.

### C-03 — Làm rõ và khắc phục thiếu mốc bắt đầu

- **Liên kết:** F-03, R-04/R-05, D-PILOT-01.
- **Chủ xử lý:** An, có đầu mối phối hợp kỹ thuật là Minh.
- **Đầu ra:** xác định điểm thiếu dữ liệu của hai phiếu EV-02, khắc phục nguồn gây thiếu và cung cấp phép đo có thể tính lại.
- **Tiêu chí kiểm chứng mới:** dùng một nhóm 20 phiếu đủ điều kiện có mã riêng, độc lập với EV-02; ở thời điểm chốt của kịch bản mới có 16 phiếu thực sự đã bắt đầu và bốn phiếu chưa bắt đầu. Cả 20 có phân công ban đầu; cả 16 phiếu đã bắt đầu có mốc hợp lệ từ sự kiện nghiệp vụ đã định nghĩa; bốn phiếu chưa bắt đầu được báo số lượng và tuổi chờ, không gán bằng không. Sửa phân công trong các ca có chủ đích phải giữ mốc ban đầu.
- **Giới hạn dữ liệu cũ:** nếu không khôi phục được mốc của hai phiếu EV-02 bằng nguồn đáng tin cậy, giữ trạng thái thiếu dữ liệu và lý do; không bịa mốc để báo cáo đủ 100%.
- **Bằng chứng:** nguồn sự kiện, kết quả trích xuất, bảng đối soát mã phiếu, công thức và kết quả tính lại; có cấu hình, phiên bản và thời điểm chốt của kịch bản.
- **Người kiểm chứng:** Hạnh kiểm tra tính đầy đủ trong tập mới và tính trung thực của việc trình bày dữ liệu EV-02.
- **Người xác nhận điều kiện đóng:** Quân trong phạm vi hồ sơ đề nghị chạy thử.
- **Thời hạn xử lý:** 18/03/2027, 16:00.
- **Khi chưa hoàn tất:** dữ liệu chờ chưa đủ căn cứ cho việc xem xét lại theo điều kiện đã chốt.

Kịch bản 16 đã bắt đầu/bốn chưa bắt đầu là thiết kế phép kiểm chứng, chưa phải quan sát đã xảy ra. C-03 và C-02 có thể dùng chung một lần chạy chỉ khi kế hoạch và dữ liệu được liên kết rõ, vẫn tách tiêu chí và kết luận. Không tự cộng hai nhóm 20 thành 40 phiếu hoặc coi chúng là cùng một nhóm nếu hồ sơ không xác định điều đó.

## 13. Theo dõi trạng thái đến khi đóng được xác nhận

Sổ điều kiện có thể dùng chuỗi trạng thái:

> Mới ghi nhận → đã giao và tiếp nhận → đang xử lý → đã cung cấp bằng chứng → chờ kiểm chứng → chờ người có quyền xác nhận → đã đóng.

Nếu kiểm chứng không đạt, trạng thái quay về cần xử lý với lý do và liên kết lần kiểm chứng. Nếu đang thiếu thông tin hoặc phụ thuộc, ghi trạng thái bị chặn cùng người giải quyết phụ thuộc. Không xóa lịch sử các lần chưa đạt.

### 13.1. Mỗi trạng thái có một ý nghĩa

- **Đã cung cấp bằng chứng:** người xử lý đã gửi đầu ra; chưa có nghĩa đầu ra đúng hoặc điều kiện đã đóng.
- **Kiểm chứng đạt:** người kiểm chứng đã đối chiếu tiêu chí trong phạm vi đã ghi; cần xem điều kiện có yêu cầu người có quyền xác nhận tiếp hay không.
- **Đã đóng:** đúng người đã xác nhận trên bằng chứng và phiên bản cụ thể, theo quy tắc đóng đã thống nhất.
- **Đã hủy/được thay thế:** cần lý do và quyết định có thẩm quyền; không dùng để làm biến mất công việc quá hạn.

Hạn xử lý và ngày đóng thực tế là hai trường khác nhau. Một công việc hoàn thành sau hạn vẫn cần ghi nhận trễ hạn; không sửa lùi hạn mà không giữ lịch sử để báo cáo trông như đúng hạn.

### 13.2. Ví dụ cập nhật chưa đủ để đóng

Giả định Minh cập nhật C-01 lúc 18/03/2027, 14:00: “Đã sửa, màn hình trả bổ sung đúng”. Nếu chưa có đối soát lịch sử và chưa chạy bộ 14 ca, trạng thái phù hợp là đã có bản sửa hoặc đã cung cấp một phần bằng chứng. Hạnh chưa thể kết luận toàn bộ điều kiện đạt, và Thảo chưa được chuyển thành “đã đóng”.

Giả định tiếp theo C-DOC đã được Hạnh kiểm tra tham chiếu đúng, nhưng Lan chưa xác nhận phiên bản cuối. Điều kiện vẫn chờ xác nhận theo cơ chế D-REQ-01; không tự gắn Lan là người đã duyệt vì Lan từng đồng ý nội dung trong cuộc họp.

Các cập nhật này là các nhánh minh họa độc lập về trạng thái, chưa phải thông báo rằng mọi điều kiện của ví dụ đã được thực hiện hoặc đóng.

### 13.3. Khi điều kiện quá hạn

BA ghi rõ điều kiện nào quá hạn, ảnh hưởng đến hoạt động nào và thông tin nào còn thiếu. Chuyển đúng người có quyền phân công hoặc quyết định để lựa chọn: bổ sung nguồn lực, điều chỉnh kế hoạch, đổi phạm vi bằng quyết định mới hoặc tiếp tục hoãn bước bị chặn.

Một lịch xem xét lại có thể được lên trước để phối hợp nguồn lực; đến lịch đó mà điều kiện chưa đủ vẫn phải giữ trạng thái chưa đủ, không coi lịch đã tới là sự chấp thuận. Việc gửi nhắc việc hoặc biên bản cũng không thay thế bằng chứng về quyết định.

## 14. Ghi nhận bất đồng và thay đổi quyết định

Một biên bản trung thực không cần tạo cảm giác mọi người đều thống nhất. Nó cần cho biết vấn đề nào đã được giải quyết và vấn đề nào chưa.

Ví dụ có người đề xuất “chỉ cần trả bổ sung ở trạng thái cuối” còn người kiểm soát yêu cầu “không được chọn cấp trước đó”. Dữ kiện của tình huống đã quy định rõ thứ tự; BA dẫn lại quy tắc và bằng chứng TC-04, không lấy biểu quyết số đông để thay quy tắc đó. Nếu các bên muốn thay đổi yêu cầu, cần một đề nghị thay đổi riêng với người có thẩm quyền và đánh giá ảnh hưởng; trong bài tập này không tự đổi dữ kiện bắt buộc.

Với một ngưỡng chưa được quy định, chẳng hạn mục tiêu chờ bao nhiêu phút, BA ghi đề xuất, căn cứ và ý kiến khác nhau. Nếu chưa có quyết định đủ thẩm quyền, kết luận là điểm còn mở. Không lấy số trung bình 15 phút đang quan sát làm ngưỡng đạt một cách hồi tố.

Khi thay đổi quyết định:

1. Dẫn mã quyết định cũ và phần bị thay thế.
2. Ghi thông tin mới hoặc lý do thay đổi.
3. Đánh giá ảnh hưởng đến yêu cầu, bộ kiểm tra, công việc đang làm và những người chịu ảnh hưởng.
4. Nêu người có quyền xác nhận quyết định mới cùng thời điểm có hiệu lực.
5. Giữ lịch sử, không sửa biên bản cũ để tạo cảm giác quyết định mới đã tồn tại từ đầu.

Nếu người có thẩm quyền chưa trả lời, hồ sơ ghi chưa có xác nhận. Không mặc định im lặng, đã nhận thư, đã tham gia họp hoặc không phản đối tương đương phê duyệt, trừ khi có một quy trình hợp lệ đã quy định cụ thể cách xác nhận đó; bản thân BA không tự tạo quy tắc ngầm.

## 15. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu ở mục 16. Các bài A và B tiếp tục tình huống giả lập ở mục 9–13; bài C là một nhánh sửa tài liệu để người học phân tích, không phải thay đổi đã được chấp thuận. Không coi các cập nhật dưới đây là kết quả thực tế của dự án.

### A. Viết lại kết luận mơ hồ

Sau khi xem EV-01 và EV-02, một biên bản nháp ghi:

> Các bên cơ bản đồng ý. Năm trong sáu ca đạt nên có thể chạy thử. Một phiếu đã sửa đúng cấp nên hiện không còn sai cấp. Chờ trung bình 15 phút là đạt. IT sửa chứng từ, BA bổ sung số liệu khi nào xong thì cập nhật.

Hãy:

1. Chỉ ra những kết luận vượt quá bằng chứng hoặc sai với quy tắc của tình huống.
2. Viết lại phần kết luận trong tối đa ba đoạn, tách nội dung yêu cầu khỏi việc cho phép chạy thử B-0.8.
3. Liệt kê tối thiểu những thông tin phải bổ sung trước khi đoạn ghi “IT sửa chứng từ” trở thành một công việc được giao rõ ràng.
4. Nêu điều gì cần ghi nếu Quân chưa xác nhận quyết định về chạy thử, dù tất cả người tham dự đã đọc biên bản.

Không bịa thêm việc phê duyệt, kết quả kiểm tra hoặc nguồn dữ liệu không có trong đề. Có thể dẫn mã phát hiện/điều kiện trong tình huống để tránh lặp toàn bộ chi tiết.

### B. Đánh giá trạng thái của các điều kiện

Giả sử những cập nhật sau được bổ sung vào sổ. Các cập nhật của bài B thuộc cùng một nhánh thực hành, không thay kết quả của các nhánh minh họa trước đó.

| Điều kiện | Cập nhật giả lập |
|---|---|
| C-DOC | Thảo đã tạo 0.3.1; Hạnh xác nhận bản so sánh chỉ đổi đúng tham chiếu, nhưng Lan chưa xác nhận phiên bản cuối |
| C-01 | Minh gửi bản sửa, ảnh màn hình trả bổ sung và kết quả 14 ca ở giao diện đều đúng; chưa có đối soát lịch sử hoặc kiểm tra tác động tạo cấp/phân công |
| C-02 | Đã có phân tích nguyên nhân và biện pháp liên kết, giữ lịch sử lỗi cũ; Hạnh xác nhận toàn bộ tiêu chí và bằng chứng của C-02 đạt. Quân xác nhận đóng lúc 17:00 ngày 18/03/2027, UTC+7 |
| C-03 | Nhóm mới 20 phiếu đạt kiểm tra các mốc và nhóm trạng thái theo điều kiện; nhưng báo cáo sửa EV-02 đã tự điền mốc bắt đầu cho hai phiếu thiếu dữ liệu bằng thời điểm hoàn tất, không có căn cứ khác |

Hãy trả lời:

1. Điều kiện nào có thể ghi đã đóng theo các cập nhật đã cho? Điều kiện nào còn chờ xác nhận, còn thiếu bằng chứng hoặc cần xử lý lại?
2. C-02 có hoàn thành đúng hạn không? Cần giữ những thời điểm nào trong lịch sử?
3. Có được xóa F-02 vì kết quả kiểm chứng mới đã đạt không?
4. Đã có thể chạy thử nghiệp vụ theo D-PILOT-01 chưa? Nếu tất cả điều kiện được đóng sau đó, quyền chạy thử có tự phát sinh không?
5. Ai cần hành động tiếp cho từng điều kiện còn mở? BA có thể cập nhật và điều phối những gì mà không vượt thẩm quyền?

### C. Phân biệt sửa tham chiếu và thay đổi ngữ nghĩa

Trong khi thực hiện C-DOC, người sửa dự định tạo 0.3.1 với hai thay đổi:

- Đổi tham chiếu R-05 từ Bảng 4 sang Bảng 5.
- Đổi R-03 thành “trưởng bộ phận duyệt đến và bao gồm 20.000.000 đồng; giám đốc duyệt trên 20.000.000 đồng”.

Chưa có người có thẩm quyền xác nhận thay đổi thứ hai. Dữ kiện nghiệp vụ bắt buộc của bài vẫn là dưới 20.000.000 đồng chọn trưởng bộ phận và từ 20.000.000 đồng chọn giám đốc.

Hãy xác định:

1. Bản dự định có đáp ứng C-DOC không?
2. Dòng thay đổi thứ hai ảnh hưởng phiếu nào ở ranh giới và bằng chứng kiểm tra nào đã có?
3. BA nên ghi nhận, xử lý phiên bản và thông báo phạm vi thay đổi như thế nào?
4. Vì sao chữ ký trên D-REQ-01 không tự chứng minh thay đổi thứ hai đã được chấp thuận?

## 16. Gợi ý tự đối chiếu

### A. Ghi lại đúng phạm vi kết luận

Các điểm cần sửa:

- “Cơ bản đồng ý” không xác định đối tượng, phạm vi, phiên bản hoặc người có quyền xác nhận.
- Năm trong sáu ca đạt không bù trừ cho vi phạm R-02 ở TC-04. Đây là một kiểm soát bắt buộc, không phải một cuộc bỏ phiếu giữa các ca.
- Sửa cấp hiện tại không xóa một lần sai cấp ban đầu trong EV-02. Tỷ lệ đúng theo định nghĩa vẫn là 1/10 = 10% cho nhóm quan sát.
- Mười lăm phút chỉ là trung bình của sáu phiếu đã bắt đầu và có đủ dấu thời gian. Hai phiếu chưa bắt đầu và hai phiếu thiếu mốc phải được báo riêng. Không có ngưỡng chờ đã chốt hoặc nhóm trước thay đổi để kết luận “đạt” hay “đã cải thiện”.
- “IT” chưa xác định đầu mối chịu trách nhiệm; “khi nào xong” không có thời hạn hay tiêu chí xác nhận. BA không tự tạo các mốc dữ liệu thiếu để bổ sung báo cáo.

Một cách viết lại, theo đúng các quyết định giả lập đã trình bày:

> Nội dung R-01 đến R-05 của RQ-AP 0.3 đã được xem xét làm cơ sở triển khai và kiểm chứng. Việc lập đường cơ sở được Lan chấp thuận có điều kiện theo D-REQ-01; cần hoàn tất C-DOC và xác nhận đúng phiên bản cuối. Kết luận này áp dụng cho nội dung yêu cầu, không xác nhận B-0.8 đã đáp ứng.
>
> EV-01 cho thấy TC-04 trên B-0.8 không đáp ứng trình tự bổ sung trước chọn cấp. EV-02 có một lần sai cấp ban đầu trong 10 phiếu đủ điều kiện và hai phiếu đã bắt đầu nhưng thiếu mốc. D-PILOT-01 chưa chấp thuận chạy thử với B-0.8; cần xử lý và kiểm chứng C-01, C-02, C-03 cùng C-DOC để trình xem xét lại.
>
> Kết quả chờ 15 phút chỉ mô tả sáu phiếu có đủ mốc. Báo riêng hai phiếu chưa bắt đầu với tuổi chờ 60 và 45 phút cùng hai trường hợp thiếu dữ liệu. Chưa có căn cứ để kết luận mục tiêu chờ hoặc giá trị sau thay đổi đã đạt.

Nếu đề chỉ cung cấp biên bản nháp mà chưa có các xác nhận giả lập D-REQ-01/D-PILOT-01, người viết không được tự thêm tên người đã duyệt. Khi Quân chưa xác nhận, ghi đề nghị/kết luận đang chờ quyết định trong phạm vi chạy thử, kèm yêu cầu xác nhận và đầu mối theo dõi. Việc đã đọc biên bản không đủ để tự gắn trạng thái đã phê duyệt.

Tối thiểu công việc sửa chứng từ cần: mã phát hiện, tiêu chí và phiên bản liên quan, đầu ra cần sửa, người chịu trách nhiệm có thể phối hợp thực hiện, thời hạn có múi giờ, tập kiểm chứng, bằng chứng lịch sử/tác động cần cung cấp, người kiểm chứng, người xác nhận đóng và bước còn bị chặn.

### B. Đọc trạng thái và thời hạn

**C-DOC:** chờ Lan xác nhận phiên bản cuối. Thảo đã thực hiện đầu ra và Hạnh đã kiểm chứng phần sửa theo cập nhật, nhưng điều kiện yêu cầu đúng người xác nhận đường cơ sở. Không ghi Lan đã duyệt 0.3.1 khi chưa có xác nhận đó.

**C-01:** chưa đủ bằng chứng để đóng. Kết quả giao diện không chứng minh không có bản ghi chọn cấp/phân công trước bước bổ sung. Minh cần bổ sung đối soát lịch sử và tác động theo mã phiếu; Hạnh tiếp tục kiểm chứng; Quân xác nhận đóng khi đủ căn cứ. Không giảm điều kiện sau khi thấy thiếu bằng chứng.

**C-02:** có thể ghi đã đóng theo cập nhật vì người kiểm chứng và người có quyền xác nhận đều đã thực hiện trong phạm vi đã cho. Tuy nhiên, hạn là 18/03/2027 lúc 16:00 còn xác nhận đóng lúc 17:00, nên **đóng sau hạn một giờ**. Giữ thời điểm người xử lý cung cấp bằng chứng, kiểm chứng, xác nhận đóng và hạn gốc; không lùi hạn hoặc ghi đóng trước một giờ.

F-02 vẫn phải được giữ trong lịch sử cùng lần sai cấp, phân tích, cách xử lý và bằng chứng mới. Đóng phát hiện không có nghĩa xóa việc nó đã xảy ra. Kết quả kiểm chứng mới cũng không sửa hồi tố tỷ lệ 10% của EV-02.

**C-03:** chưa đủ điều kiện đóng, cần sửa báo cáo dữ liệu cũ. Dù kịch bản mới đạt, việc tự gán mốc bắt đầu bằng mốc hoàn tất trái định nghĩa và tiêu chí trung thực dữ liệu cũ. An cần bỏ giá trị suy diễn không có căn cứ, giữ hai trường hợp thiếu và lý do nếu không khôi phục được, rồi cung cấp lại bằng chứng cho Hạnh kiểm chứng. Không nhất thiết bịa một nguyên nhân mới hoặc chạy lại mọi phần đã đủ bằng chứng; cần đánh giá phần nào bị ảnh hưởng bởi báo cáo sai và bổ sung đúng phần đó.

Theo nhánh cập nhật này, vẫn có nhiều điều kiện còn mở, nên hồ sơ chưa đủ để đề nghị xem xét lại chạy thử theo D-PILOT-01. Kể cả sau khi mọi điều kiện đóng, **vẫn cần quyết định mới của Quân** về bản đề nghị, phiên bản và phạm vi chạy thử. Việc đóng điều kiện chỉ đáp ứng đầu vào cho quyết định đó.

BA có thể cập nhật trạng thái theo bằng chứng, chỉ rõ điểm còn thiếu, nhắc thời hạn, ghi việc quá hạn và điều phối xác nhận. BA không tự đóng thay Lan/Quân, không làm biến mất lỗi cũ và không tự cho phép bước chạy thử.

### C. Thay đổi ở đúng ngưỡng tiền

Bản dự định **không đáp ứng C-DOC**, vì điều kiện chỉ cho sửa tham chiếu mà không thay đổi ngữ nghĩa. Câu R-03 mới làm phiếu đúng 20.000.000 đồng chuyển sang trưởng bộ phận, trái với dữ kiện phải chọn giám đốc từ 20.000.000 đồng.

TC-06 trong EV-01 đã thể hiện kỳ vọng giám đốc tại đúng ngưỡng. Thay đổi câu chữ sẽ gây xung đột với quy tắc và kỳ vọng đó; không được âm thầm sửa cả ca kiểm tra để tạo sự nhất quán giả.

BA ghi phát hiện thay đổi vượt phạm vi C-DOC, giữ bản so sánh và trạng thái bản dự định, yêu cầu khôi phục đúng quy tắc để hoàn thành sửa tham chiếu. Nếu có một nhu cầu thay đổi nghiệp vụ ngoài bài tập, phải mở đề nghị riêng với thẩm quyền và đánh giá ảnh hưởng, không coi đó là thay đổi đã được phép trong tình huống hiện tại. Dữ kiện bắt buộc của bài không thay đổi.

D-REQ-01 chỉ xác nhận nội dung đã xem xét và điều kiện sửa tham chiếu. Nó không bao phủ một thay đổi ngữ nghĩa xuất hiện sau đó. Phiên bản sau sửa phải được nhận diện và xác nhận theo đúng phạm vi; chữ ký của bản trước không được sao chép để tạo cảm giác người ký đã đọc và đồng ý bản mới.

## 17. Mẫu ghi nhận ngắn cho một quyết định

Có thể dùng mẫu văn bản sau để khởi tạo hồ sơ, rồi liên kết sổ công việc chi tiết. Các dấu giữ chỗ cần được điền hoặc đánh dấu còn mở một cách rõ ràng; mẫu chưa điền không phải một quyết định có hiệu lực.

> **Mã quyết định:** [mã]
>
> **Đối tượng/phiên bản:** [yêu cầu, mô hình, kết quả kiểm thử, bản xây dựng hoặc hoạt động cụ thể]
>
> **Phạm vi và mục đích:** [cần quyết định điều gì cho ai và cho bước nào]
>
> **Tiêu chí và bằng chứng:** [mã/phiên bản/liên kết có thể truy lại]
>
> **Kết luận:** [đạt, chưa đạt hoặc chưa đủ bằng chứng trong phạm vi nào; điểm nào còn mở]
>
> **Quyết định:** [hoạt động được phép; mốc hiệu lực; điểm chặn liên quan]
>
> **Điều kiện:** [mã điều kiện, đầu ra, tiêu chí đóng, bằng chứng, chủ xử lý, người kiểm chứng, người xác nhận, thời hạn]
>
> **Khi điều kiện chưa hoàn tất hoặc quá hạn:** [trạng thái và người quyết định bước xử lý tiếp]
>
> **Bất đồng/giới hạn:** [ý kiến còn mở và điều không thể suy rộng từ bằng chứng]
>
> **Xác nhận:** [người có thẩm quyền, phạm vi, ngày giờ/múi giờ, kênh xác nhận]
>
> **Liên kết thay đổi:** [quyết định cũ bị thay thế hoặc phần cần xem xét lại]

Một dòng điều kiện trong sổ theo dõi nên có ít nhất các cột:

| Mã | Quyết định/phát hiện liên kết | Đầu ra và tiêu chí đóng | Chủ xử lý | Bằng chứng | Người kiểm chứng | Người xác nhận | Hạn | Trạng thái và lịch sử |
|---|---|---|---|---|---|---|---|---|
| [C-xx] | [D-xx/F-xx] | [mô tả kiểm chứng được] | [đầu mối] | [mã/phiên bản] | [người] | [người có quyền] | [ngày giờ/múi giờ] | [lần cập nhật, lý do, mốc đóng] |

## 18. Tự kiểm tra trước khi phát hành biên bản

Trước khi gửi biên bản cho các bên sử dụng, BA kiểm tra:

- Người đọc có biết chính xác đối tượng, phiên bản và phạm vi được quyết định không?
- Bằng chứng quan sát, suy luận nguyên nhân, kết luận và quyết định đã được tách rõ chưa?
- Có lời phê duyệt nào bị ghi vượt thẩm quyền hoặc vượt phạm vi người xác nhận đã xem không?
- Các điều kiện có đầu ra, tiêu chí, bằng chứng, chủ trách nhiệm, người kiểm chứng, người xác nhận và thời hạn không?
- Khi điều kiện chưa hoàn tất, người đọc có biết bước nào vẫn bị chặn không?
- Các mốc trước/sau quyết định, hạn xử lý và thời điểm đóng có phân biệt rõ không?
- Bất đồng, thiếu dữ liệu và điểm chưa quyết định có còn được nhìn thấy không?
- Việc sửa phiên bản có giữ lịch sử và dẫn đến đúng mức xem xét lại không?

Biên bản tốt giúp người xử lý biết phải làm gì và người có thẩm quyền biết mình đang xác nhận điều gì. Giá trị của nó nằm ở khả năng nối quyết định với hành động và bằng chứng, đến khi trách nhiệm đã được thực hiện và kết quả được xác nhận trong đúng phạm vi.
