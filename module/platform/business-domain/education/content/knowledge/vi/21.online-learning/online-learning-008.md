# Xử lý sự cố truy cập ảnh hưởng quyền nộp bài

> **Trọng tâm bài học:** Xác định đúng quyền nộp bị ảnh hưởng, phê duyệt biện pháp và đối soát đúng phiên bản bài cho từng lần đăng ký. **Nguyên tắc cốt lõi:** Khôi phục truy cập hoặc gia hạn không tự tạo tư cách học vụ, lần thi, điểm hay tín chỉ; mọi điều chỉnh phải có phạm vi, căn cứ chính sách và bằng chứng thực thi.

## Mục tiêu học tập

- Phân biệt sự cố truy cập, mất quyền do lệch danh sách lớp và từ chối đúng điều kiện học vụ.
- Xác định hồ sơ ảnh hưởng theo cơ sở, chương trình áp dụng cho khóa, kỳ học, lớp học phần, lần đăng ký và bài đánh giá.
- Tính hạn áp dụng theo chính sách sự cố và hạn cá nhân, kể cả trường hợp tiếp nhận đúng bằng hạn.
- Thiết kế quyết định khôi phục quyền có phạm vi, thẩm quyền, kênh nộp và quy tắc chọn phiên bản để chấm.
- Kiểm chứng việc thực thi, đối soát bài và chuyển đúng quy trình ngoại lệ, sửa điểm hoặc phúc khảo.

## 1. Vấn đề nghiệp vụ: giữ quyền nộp, không tự công nhận kết quả

Một sinh viên có thể đã đăng ký hợp lệ vào lớp học phần nhưng không thể nộp bài vì không đăng nhập được, không nhìn thấy bài tập hoặc hệ thống không ghi nhận tệp. Nếu chỉ căn cứ vào thời điểm hệ thống hoạt động trở lại, người học có thể bị tính nộp muộn cho một sự cố họ không kiểm soát. Ngược lại, mở lại mọi bài tập hoặc chấp nhận mọi lời báo lỗi sẽ làm sai điều kiện đánh giá, tạo lợi thế không đồng đều và gây tranh chấp điểm.

Trong nghiệp vụ giáo dục và đào tạo, mục tiêu xử lý là:

- Xác định đúng người đang có quyền nộp cho đúng bài và đúng lần đánh giá.
- Phân biệt lỗi truy cập, lỗi tiếp nhận bài và vấn đề điều kiện học vụ.
- Bảo toàn cơ hội được đánh giá khi có căn cứ, không biến sự cố thành một lần thi mới hoặc một khoản miễn trừ không được duyệt.
- Giữ bằng chứng về thời điểm, phiên bản bài, quyết định và người phê duyệt.
- Đưa dữ liệu đã đối soát về sổ điểm mà không làm mất lịch sử.

Bài này tập trung vào quy tắc nghiệp vụ tại giao điểm giữa hệ thống quản lý đào tạo, nền tảng học trực tuyến và tổ chức đánh giá. Cách sửa máy chủ, cấu hình mạng hoặc hướng dẫn đặt lại mật khẩu không thay thế cho quyết định bảo vệ quyền nộp.

> Các cơ sở đào tạo có thể quy định khác nhau về gia hạn, nộp thay thế và thi bổ sung. Những mốc thời gian, vai trò và mã chính sách trong ví dụ dưới đây đều là giả định học tập của một cơ sở cụ thể, không phải quy định chung cho mọi trường.

## 2. Gắn yêu cầu nộp bài với đúng đối tượng học vụ

Không nên chỉ lưu “sinh viên A không nộp được môn B”. Một báo cáo như vậy chưa đủ để xác định quyền và hậu quả.

| Đối tượng | Ý nghĩa đối với xử lý sự cố |
|---|---|
| Học phần | Đơn vị trong chương trình, có mã, tín chỉ và yêu cầu đánh giá; không phải một lớp đang mở |
| Lớp học phần | Đợt tổ chức học phần trong kỳ, có danh sách người học, giảng viên, lịch và hoạt động đánh giá cụ thể |
| Kỳ học | Ngữ cảnh thời gian học vụ; không được lấy hạn nộp của kỳ trước để xử lý kỳ hiện tại |
| Lần đăng ký | Quan hệ tham gia của một người học với lớp học phần; cần biết đang hiệu lực, đã hủy, đang chờ hay đăng ký học lại |
| Bài đánh giá | Bài tập, đồ án, kiểm tra hoặc thành phần đánh giá được giao cho một phạm vi người học |
| Cơ hội/lượt nộp | Quyền nộp lần đầu, thay thế hoặc nộp lại theo thiết kế của bài đánh giá |
| Lần thi | Một lần tham dự thi được tổ chức và quản lý theo quy định khảo thí; không mặc nhiên tăng khi mở lại bài tập |
| Phiên bản bài nộp | Nội dung cụ thể được tiếp nhận; có thể có nhiều phiên bản trong cùng một lượt nộp |

Một sinh viên học lại cùng học phần ở kỳ khác có một lần đăng ký khác. Việc mở quyền nộp cho lần đăng ký cũ không giải quyết quyền của lần học lại. Tương tự, người nằm trong danh sách chờ chưa chắc đã có quyền nộp bài được tính điểm.

### Khóa đối chiếu tối thiểu

Một hồ sơ sự cố nên xác định được: cơ sở đào tạo, người học, kỳ học, lớp học phần, lần đăng ký, bài đánh giá và lượt nộp bị ảnh hưởng. Nếu hoạt động là thi, bổ sung mã kỳ thi và lần thi tương ứng.

Chương trình áp dụng cho khóa cũng phải được biết khi quyết định cần kiểm tra điều kiện học vụ. Ví dụ, cùng mã học phần nhưng chương trình khóa 2024 và khóa 2025 có thể có cấu phần đánh giá hoặc điều kiện học lại khác nhau. Không áp chương trình mới nhất cho mọi sinh viên chỉ vì đó là cấu hình đang được hiển thị.

Hồ sơ nên tham chiếu các phiên bản:

- Chương trình áp dụng cho khóa và các quyết định chuyển tiếp, nếu có.
- Quy chế học vụ/khảo thí của cơ sở đào tạo có hiệu lực cho trường hợp đó.
- Đề cương và phương án đánh giá của lớp học phần.
- Chính sách xử lý sự cố và quyết định ngoại lệ cụ thể.

Không cần chép toàn bộ các tài liệu vào mỗi phiếu sự cố. Cần lưu mã phiên bản và điều khoản làm căn cứ để có thể giải thích lại quyết định.

## 3. Mô hình quyền nộp: đừng gom mọi điều kiện vào một nút

Quyền nộp có nhiều lớp điều kiện. Khi giao diện chỉ báo “không thể nộp”, cán bộ xử lý cần biết lớp nào đang chặn.

| Lớp điều kiện | Câu hỏi nghiệp vụ |
|---|---|
| Danh tính và truy cập | Có xác thực được đúng tài khoản người học không? |
| Tư cách học vụ | Lần đăng ký có hiệu lực và người học có thuộc đối tượng được đánh giá không? |
| Phạm vi giao bài | Bài được giao cho cả lớp, một nhóm hay cá nhân? Người đó có thuộc phạm vi tại thời điểm cần xét không? |
| Cửa sổ nộp | Đã mở nộp chưa, đã đến hạn chưa, có thời gian nộp muộn hoặc hạn cá nhân không? |
| Quyền thay thế | Được thay tệp đến lúc nào, có giới hạn lượt nộp và phiên bản nào được chấm? |
| Trạng thái đánh giá | Bài đã khóa để chấm, công bố điểm hoặc chuyển sang lưu trữ chưa? |
| Quyết định ngoại lệ | Có gia hạn, kênh thay thế hoặc xử lý riêng được phê duyệt cho đúng người và đúng bài không? |

Cần phân biệt **đến hạn** với **đóng nộp**. Có bài cho phép nộp sau hạn và ghi nhận là muộn; có bài đóng hoàn toàn khi hết hạn. Gia hạn hạn nộp nhưng quên đổi thời điểm đóng nộp sẽ tạo ra một “quyền” mà người học vẫn không thực hiện được.

Quyền gia hạn cũng không đồng nghĩa tăng số lượt nộp. Nếu hệ thống đã tiếp nhận một bài hợp lệ và chỉ mất thông báo xác nhận, cấp thêm lượt nộp có thể tạo phiên bản ngoài ý muốn. Ngược lại, tăng lượt nộp nhưng không đổi cửa sổ thời gian cũng không giúp người bị chặn do hết hạn.

### Không dùng sự cố để bỏ qua mọi điều kiện

Một quyết định gia hạn vì nền tảng gián đoạn thường chỉ điều chỉnh điều kiện thời gian hoặc phương thức tiếp nhận. Nó không tự động:

- Chuyển sinh viên từ danh sách chờ sang đăng ký chính thức.
- Cho người đã hủy đăng ký được tính điểm trong lớp cũ.
- Bỏ chặn do thiếu điều kiện tiên quyết theo chương trình áp dụng cho khóa.
- Miễn điều kiện dự thi, đổi tỷ trọng điểm hoặc tạo một lần thi mới.
- Công nhận tín chỉ đã học ở nơi khác mà chưa có quyết định công nhận.

Nếu lỗi đồng bộ làm một lần đăng ký hợp lệ biến mất trên nền tảng, cần khôi phục ánh xạ từ nguồn dữ liệu học vụ có thẩm quyền và bảo vệ quyền bị ảnh hưởng. Không nên yêu cầu người học tranh lại suất cuối hoặc đăng ký lại như một yêu cầu mới. Cũng không được dùng thao tác “thêm vào lớp” để lách sĩ số hay đưa toàn bộ danh sách chờ vào lớp.

## 4. Phân loại sự cố trước khi quyết định biện pháp

| Nhóm tình huống | Dấu hiệu cần kiểm tra | Hướng xử lý nghiệp vụ |
|---|---|---|
| Gián đoạn nền tảng diện rộng | Nhiều người cùng lỗi trong cùng khoảng thời gian, sự kiện vận hành xác nhận | Xác định phạm vi tác động và áp dụng biện pháp theo chính sách sự cố chung |
| Hỏng tích hợp danh tính | Tài khoản hợp lệ nhưng xác thực thất bại; có dấu vết từ dịch vụ đăng nhập | Xác nhận tư cách bằng nguồn tin cậy, xem xét kênh tiếp nhận hoặc gia hạn đúng phạm vi |
| Lệch danh sách lớp | Hệ thống học vụ có đăng ký hợp lệ nhưng nền tảng thiếu quyền | Sửa ánh xạ và xem xét thời gian quyền bị mất; không tạo đăng ký học vụ trùng |
| Sai cấu hình bài | Bài giao nhầm nhóm, múi giờ sai, đóng nộp sớm hoặc giới hạn sai | Sửa cấu hình có kiểm soát, đánh giá quyền của toàn bộ nhóm chịu cùng lỗi |
| Tải tệp nhưng chưa ghi nhận | Có lần thử tải lên nhưng không có biên nhận hoàn tất | Kiểm tra bước tiếp nhận và nội dung còn lưu; không coi thanh tiến trình là bằng chứng đã nộp |
| Đã nộp nhưng không thấy xác nhận | Có mã bài nộp và thời gian tiếp nhận trên máy chủ | Khôi phục hiển thị/biên nhận, tránh yêu cầu nộp lại không cần thiết |
| Sự cố cá nhân | Mất mạng, thiết bị hỏng hoặc hạn chế truy cập chỉ xuất hiện ở một người | Xét theo chính sách trường hợp cá nhân; không tự coi là sự cố diện rộng hoặc tự bác bỏ |
| Từ chối đúng điều kiện | Đăng ký không hiệu lực, chưa được giao bài hoặc hết lượt hợp lệ | Giải thích căn cứ; chỉ thay đổi bằng quyết định học vụ phù hợp, không gắn nhãn lỗi hệ thống |

Một sự kiện có thể chứa nhiều nhóm. Ví dụ, hệ thống đã hoạt động trở lại nhưng danh sách lớp vẫn chưa đồng bộ, nên một số sinh viên tiếp tục mất quyền. Đóng sự cố vận hành không có nghĩa mọi quyền nộp đã được phục hồi.

Chưa xác minh được không đồng nghĩa báo cáo sai. Hồ sơ có thể ở trạng thái chờ bằng chứng bổ sung và có biện pháp bảo toàn tạm thời nếu chính sách cho phép. Ngược lại, một ảnh chụp lỗi không đủ để kết luận người học đã có bài hoàn chỉnh trước hạn.

## 5. Quy trình từ báo lỗi đến khôi phục quyền

```mermaid
flowchart TD
    A["Nhận báo lỗi và giữ dấu vết"] --> B["Đối chiếu lần đăng ký, bài và chính sách"]
    B --> C{"Có tư cách nộp đã xác nhận?"}
    C -->|Chưa rõ| D["Bổ sung bằng chứng hoặc chuyển học vụ"]
    C -->|Không| E["Giải thích căn cứ và lưu kết quả"]
    C -->|Có| F["Xác định phạm vi và khoảng ảnh hưởng"]
    F --> G["Phê duyệt biện pháp, hạn và kênh tiếp nhận"]
    G --> H["Áp dụng, thông báo và kiểm tra quyền thực tế"]
    H --> I{"Quyền đã thực hiện được?"}
    I -->|Chưa| F
    I -->|Rồi| J["Đối soát biên nhận và chọn phiên bản"]
    J --> K["Chuyển chấm hoặc xử lý học vụ còn tồn"]
    K --> L["Kết thúc hồ sơ với kết quả có căn cứ"]
```

Nhánh chưa rõ tư cách không phải nhánh tự động từ chối. Nếu có biện pháp bảo toàn tạm thời đã được chính sách cho phép, ghi riêng biện pháp đó trong khi chờ xác minh, không coi việc giữ tệp là quyết định cho tính điểm.

### Bước 1: Tiếp nhận và bảo toàn dấu vết

Ghi nhận người báo, thời điểm nhận báo cáo, hoạt động bị ảnh hưởng và mô tả ngắn. Tra cứu đúng lần đăng ký, hạn áp dụng và trạng thái bài nộp hiện có.

Không bắt sinh viên gửi mật khẩu, mã xác thực hoặc toàn bộ lịch sử trình duyệt để chứng minh sự cố. Chỉ thu dữ liệu cần thiết, chẳng hạn mã lỗi, mốc thời gian, mã bài đánh giá, biên nhận hoặc ảnh đã che thông tin không liên quan.

Nếu cần tiếp nhận tệp qua kênh thay thế, phải dùng kênh do cơ sở đào tạo cho phép. Một tin nhắn gửi giảng viên chưa tự động trở thành bài nộp chính thức.

### Bước 2: Kiểm tra tư cách và phiên bản chính sách

Xác định sinh viên có quyền nộp theo nguồn học vụ vào thời điểm liên quan hay không. Phân biệt:

- Đăng ký có hiệu lực trước sự cố nhưng nền tảng thiếu quyền.
- Đăng ký được phê duyệt muộn và cần quyết định về bài đã qua hạn.
- Người đang chờ suất, chưa được nhập vào danh sách chính thức.
- Người có quyết định công nhận tín chỉ, miễn học hoặc chuyển lớp cần đối chiếu riêng.

Việc xác minh này không phải cơ hội để thay đổi chương trình áp dụng cho khóa hoặc xử lý lại toàn bộ điều kiện đăng ký. Nếu phát hiện mâu thuẫn, chuyển đúng đầu mối học vụ và lưu trạng thái chưa xác nhận.

### Bước 3: Xác định khoảng và phạm vi tác động

Tách rõ các mốc:

1. Lần thử truy cập/nộp của người học.
2. Bắt đầu gián đoạn được xác nhận.
3. Thời điểm nhà trường nhận báo cáo.
4. Khôi phục kỹ thuật.
5. Khôi phục ổn định đủ điều kiện sử dụng.
6. Hạn nộp gốc và hạn cá nhân đã có.
7. Thời điểm thực sự tiếp nhận bài.

Nguồn giờ quyết định phải được quy định, thường là thời gian máy chủ hoặc thời gian kênh tiếp nhận được chấp thuận. Giờ trên ảnh chụp thiết bị chỉ là chứng cứ hỗ trợ, có thể sai múi giờ hoặc chưa đồng bộ.

Phạm vi có thể là một bài, một nhóm trong lớp, một lớp học phần, nhóm tài khoản dùng một nhà cung cấp đăng nhập hoặc toàn nền tảng. “Có lỗi đăng nhập” không đủ để mở lại mọi học phần trong kỳ.

### Bước 4: Đề xuất biện pháp tương xứng

Có thể dùng một hoặc kết hợp các biện pháp sau, theo đúng thẩm quyền:

- Khôi phục quyền bị thiếu.
- Gia hạn hạn nộp và thời điểm đóng nộp cho nhóm xác định.
- Mở lại đúng lượt nộp bị thất bại.
- Tiếp nhận tệp qua kênh thay thế, rồi đối soát vào nền tảng.
- Giữ bài hiện có và phục hồi biên nhận.
- Tổ chức đánh giá thay thế khi việc mở lại cùng đề không còn bảo đảm công bằng.

Không nên mặc định “gia hạn thêm đúng thời gian hệ thống hỏng”. Với sự cố kéo qua hạn, cộng thời lượng vào hạn gốc có thể vẫn cho một hạn đã trôi qua trước khi hệ thống phục hồi. Chính sách phải mô tả cả thời gian thao tác hợp lý sau khi khôi phục.

### Bước 5: Phê duyệt, áp dụng và thông báo

Mỗi quyết định cần có phạm vi, căn cứ, người duyệt, hạn mới, kênh nộp, cách tính muộn và phiên bản bài được chấm. Với hoạt động thi, cần cả tác động đến lần thi và điều kiện tổ chức; không dùng thẩm quyền của một bài tập thông thường để tự mở một ca thi khác.

Sau khi áp dụng, kiểm tra từ góc nhìn của đối tượng được hưởng quyền: thấy đúng bài, có thể nộp đúng lượt, hạn hiển thị khớp và có biên nhận. Không chỉ kiểm tra rằng thao tác quản trị báo thành công.

Thông báo cần tới đúng nhóm bị ảnh hưởng, không lộ danh sách hồ sơ cá nhân. Nếu hạn có thể tiếp tục thay đổi, nêu mốc cập nhật tiếp theo thay vì đưa một thời hạn chưa đủ căn cứ.

### Bước 6: Đối soát và kết thúc nghiệp vụ

Đối chiếu các biên nhận chính thức, tệp thay thế và quyết định gia hạn. Xử lý bản trùng, bài đã nộp trước sự cố và các hồ sơ cá nhân còn chờ.

Chỉ đóng xử lý quyền nộp khi đã biết mỗi đối tượng thuộc phạm vi được khôi phục quyền, đã có bài được ghi nhận, đã từ chối có căn cứ hoặc đang được chuyển sang một quy trình học vụ được theo dõi rõ ràng. Đừng để các trường hợp chưa giải quyết biến mất cùng với việc đóng phiếu kỹ thuật.

## 6. Ma trận thẩm quyền và trách nhiệm

Tên bộ phận thực tế phụ thuộc cơ sở đào tạo. Khi phân tích cần hỏi ai có quyền làm gì, không chỉ ai có tài khoản quản trị.

| Vai trò | Việc điển hình | Giới hạn cần giữ |
|---|---|---|
| Người học | Báo lỗi, cung cấp bằng chứng phù hợp, nộp theo kênh và hạn đã thông báo | Không tự tuyên bố tệp gửi bất kỳ đâu là bài chính thức |
| Bộ phận hỗ trợ nền tảng | Xác nhận sự cố, phạm vi kỹ thuật và dấu vết tiếp nhận | Không tự sửa điểm hoặc bỏ điều kiện dự thi |
| Giảng viên phụ trách | Xác định bài/nhóm ảnh hưởng, xử lý học thuật trong phạm vi được giao | Không mặc nhiên được đổi quy chế thi hay quyết định công nhận tín chỉ |
| Đơn vị đào tạo/khảo thí có thẩm quyền | Phê duyệt ngoại lệ, lần đánh giá thay thế, thay đổi liên quan đến hồ sơ học vụ | Phải nêu căn cứ chính sách và phạm vi quyết định |
| Quản trị triển khai | Áp dụng hạn/quyền theo quyết định và kiểm tra kết quả | Không tự mở rộng đối tượng vì thao tác hàng loạt thuận tiện |
| Người chấm/quản lý điểm | Chấm đúng bài được công nhận, xử lý thay đổi điểm theo quy trình | Không xóa dấu vết bài cũ để làm hồ sơ trông như chưa có sự cố |

Một người có thể đảm nhiệm nhiều vai trò tại cơ sở nhỏ, nhưng hệ thống vẫn phải ghi được họ xác nhận kỹ thuật, phê duyệt hay triển khai ở bước nào. Trường hợp rủi ro cao nên có kiểm tra độc lập theo chính sách của cơ sở.

## 7. Dữ liệu và trạng thái cần quản lý

### 7.1. Ba hồ sơ không nên trộn thành một

**Sự cố nền tảng** ghi nhận điều gì hỏng, khoảng tác động và kết luận vận hành.

**Hồ sơ ảnh hưởng quyền nộp** gắn sự cố với bài đánh giá, lần đăng ký và quyết định cho người/nhóm cụ thể. Một sự cố có thể liên quan nhiều hồ sơ ảnh hưởng; một hồ sơ cũng có thể có nhiều lần thử thất bại.

**Bài nộp** lưu nội dung được tiếp nhận, phiên bản, nguồn tiếp nhận, thời điểm và trạng thái xử lý học thuật. Không dùng trạng thái “sự cố đã khắc phục” thay cho “bài nộp được công nhận”.

### 7.2. Trường thông tin quan trọng

| Nhóm | Dữ liệu cần giữ |
|---|---|
| Ngữ cảnh | Cơ sở đào tạo, chương trình/khóa khi cần, kỳ học, lớp học phần, lần đăng ký |
| Hoạt động đánh giá | Bài đánh giá, lượt nộp, lần thi nếu có, đề/phiên bản đề khi liên quan |
| Thời gian | Hạn gốc, hạn cá nhân trước sự cố, cửa sổ lỗi, hạn mới, thời điểm tiếp nhận và múi giờ |
| Bằng chứng | Mã sự cố, mã yêu cầu, mã lần thử, biên nhận, dấu vết hệ thống, tệp được tiếp nhận |
| Quyết định | Phiên bản chính sách, lý do, phạm vi hưởng quyền, người duyệt, thời điểm hiệu lực |
| Thực thi | Quyền đã thay đổi, người áp dụng, kết quả kiểm tra, thông báo đã gửi |
| Đối soát | Bài/phiên bản được công nhận, cách tính muộn, xung đột cần xử lý, kết quả chuyển sang chấm |
| Kiểm tra lại | Lịch sử sửa đổi, liên kết khiếu nại, thời hạn lưu và quyền xem bằng chứng |

Mã kiểm tra nội dung của tệp có thể giúp đối chiếu rằng hai bản nhận được là cùng nội dung. Nó không chứng minh tác giả, tính trung thực học thuật hoặc thời điểm hoàn thành trước khi hệ thống tiếp nhận. Không diễn giải quá mức giá trị của một mã kiểm tra.

### 7.3. Trạng thái hồ sơ ảnh hưởng

Một luồng tham khảo:

**Đã tiếp nhận → Đang xác minh → Đã xác nhận ảnh hưởng → Chờ duyệt biện pháp → Đã áp dụng → Chờ đối soát → Đã giải quyết.**

Các nhánh khác gồm cần bổ sung bằng chứng, không thuộc phạm vi ảnh hưởng, không được chấp thuận và chuyển xử lý học vụ. Phải giữ lý do, không gom mọi nhánh thành “đóng”.

Trạng thái tiếp nhận bài nên độc lập: chưa có bài, đã nhận tạm thời, đã xác thực và được công nhận, cần bổ sung hoặc bị từ chối có căn cứ. “Đã nhận tạm thời” không có nghĩa bài đạt yêu cầu, không gian lận hay được điểm.

## 8. Quy tắc nghiệp vụ cần làm rõ

### 8.1. Một quyền có thể có nhiều hạn

Một sinh viên có thể đã được gia hạn cá nhân trước khi xảy ra sự cố chung. Chính sách cần nêu cách kết hợp. Không được cập nhật hàng loạt làm hạn của người này ngắn lại.

Ví dụ một chính sách có thể chọn hạn muộn hơn giữa hạn cá nhân hiện có và hạn khắc phục sự cố. Chính sách khác có thể tính riêng nhóm có điều chỉnh hỗ trợ. Phải dùng quy tắc được cơ sở đào tạo thông qua, không mặc định cộng chồng tất cả số phút.

Cần làm rõ thời điểm đúng bằng hạn có được chấp nhận không, độ chính xác đến giây hay phút và nguồn giờ dùng khi tiếp nhận. Giao diện và bộ phận xử lý phải diễn giải thống nhất.

### 8.2. Tiếp nhận tệp khác với hoàn tất nộp

Nếu quy trình yêu cầu tải tệp rồi bấm xác nhận, cần định nghĩa sự kiện nào tạo biên nhận chính thức. Trường hợp tải thành công nhưng bước xác nhận bị lỗi có thể cần một biện pháp ngoại lệ; không được bí mật thay định nghĩa “đã nộp” cho toàn bộ các bài.

Người học phải biết bài đang ở bản nháp, đang truyền, đã nộp hay chỉ đang chờ xác minh qua kênh thay thế. Khi tải lên thất bại, không hiển thị thông báo mang nghĩa đã hoàn tất.

### 8.3. Xử lý lặp không được tạo thêm quyền

Một báo cáo có thể đến từ sinh viên, giảng viên và bộ phận hỗ trợ. Cần liên kết các phiếu trùng vào cùng hồ sơ ảnh hưởng, thay vì cấp ba lần gia hạn hoặc ba lượt nộp.

Tương tự, một lần đồng bộ lại tệp thay thế không được tạo thêm bản được chấm. Dấu vết nguồn tiếp nhận phải được giữ để có thể nhận diện bản trùng mà không xóa tùy tiện bằng chứng.

### 8.4. Hạn mới không mặc nhiên cho phép thay bài cũ

Với bài đã nộp trước sự cố, chính sách cần trả lời có được thay phiên bản trong thời gian khắc phục không. Nếu chỉ hỗ trợ người chưa thể hoàn tất, người đã nộp có thể không được thay. Nếu mở lại cho toàn nhóm, phải thông báo rõ và kiểm tra nguy cơ lộ nội dung.

Không chọn “bản mới nhất” chỉ theo thời điểm nhập vào nền tảng. Một tệp nhận qua kênh thay thế trước hạn mới có thể được nhập thủ công sau một bản nộp trực tuyến. Cần dùng thứ tự sự kiện và quy tắc chọn phiên bản, không dùng giờ thao tác nhập liệu.

### 8.5. Mở lại có thể làm mất công bằng

Nếu đáp án, nhận xét chấm hoặc bài của người khác đã được công bố, mở lại cùng đề có thể không còn phù hợp. Cần chuyển sang quyết định đánh giá thay thế, xác định độ tương đương, người đủ điều kiện và tác động tới kết quả.

Với hoạt động thi đồng bộ, gia hạn phải xét lịch thi khác và các điều kiện tổ chức. Không được chữa lỗi truy cập bằng cách tạo một ca mới trùng lịch bắt buộc khác rồi coi người học vắng là tự bỏ quyền.

### 8.6. Công nhận bài không đồng nghĩa công nhận tín chỉ

Bài được tiếp nhận đúng quyết định vẫn phải được chấm theo tiêu chí. Điểm thành phần sau đó đi vào quy tắc tính điểm học phần, học lại, cải thiện hoặc xét đạt của chương trình áp dụng cho khóa.

Nếu điểm đã công bố, việc thay đổi bài được chấm có thể phải qua quy trình sửa điểm/phúc khảo của cơ sở. Khiếu nại việc bị tính muộn là vấn đề quyền nộp; yêu cầu xem lại nội dung chấm là vấn đề phúc khảo. Hai quy trình có thể liên quan nhưng không thay thế nhau.

## 9. Sản phẩm mẫu: quyết định bảo vệ quyền nộp tại Minh An

### 9.1. Dữ kiện và chính sách áp dụng

Cơ sở đào tạo Minh An tổ chức kỳ học HK1-2026. Sinh viên khóa K2025 ngành Kỹ thuật phần mềm áp dụng chương trình CT-KTPM-2025-v1. Học phần HP-LTWEB có lớp học phần LTWEB-01 và LTWEB-02; sự cố dưới đây được xét cho bài đồ án A3 của LTWEB-01.

Chính sách giả định MA-ONLINE-2026.2 và phương án đánh giá A3 quy định:

- Múi giờ nghiệp vụ là Asia/Ho_Chi_Minh, UTC+07:00; thời gian máy chủ tiếp nhận là nguồn giờ chính thức.
- A3 cho phép nộp và thay thế bài đến hết hạn; không nhận muộn thông thường. “Đến hết hạn” trong ví dụ nghĩa là thời điểm tiếp nhận không lớn hơn mốc hạn đã công bố.
- Khi có sự cố nền tảng được xác nhận kéo qua hạn, người phụ trách được ủy quyền phê duyệt hạn khắc phục cho mọi người có lần đăng ký hiệu lực và được giao A3 trong phạm vi bị ảnh hưởng.
- Hạn khắc phục bằng thời điểm xác nhận dịch vụ khôi phục ổn định cộng 60 phút. Hạn áp dụng cho từng người là mốc muộn nhất trong hạn gốc, hạn cá nhân đã được duyệt và hạn khắc phục; không cộng chồng thời lượng gia hạn.
- Người trong phạm vi được nộp hoặc thay thế đến hạn áp dụng của mình; đây không phải một lần thi mới và không tự tăng số lượt thi.
- Trong thời gian chờ khôi phục, cổng tiếp nhận sự cố của trường được nhận tệp tạm thời và cấp biên nhận. Chỉ tệp thuộc đối tượng hợp lệ, nhận trong cửa sổ cho phép và qua đối soát mới được công nhận.
- Bản đủ điều kiện có thời điểm tiếp nhận sau cùng trong cửa sổ nộp áp dụng là bản được chấm; giờ nhập thủ công không dùng để chọn bản.

Bài A3 có hạn gốc **22:00 ngày 12/10/2026**. Đến thời điểm này chưa công bố đáp án hoặc phản hồi chấm. Sự cố đăng nhập được xác nhận từ **21:40** và dịch vụ được xác nhận khôi phục ổn định lúc **22:25** cùng ngày. Đơn vị có thẩm quyền phê duyệt áp dụng chính sách trên cho A3 của LTWEB-01.

Vì vậy, hạn khắc phục là **23:25 ngày 12/10/2026**, không phải 22:45 do cộng 45 phút gián đoạn vào hạn gốc. Sinh viên có hạn cá nhân 23:45 giữ hạn 23:45.

### 9.2. Các hồ sơ cần giải quyết

| Người học | Dữ kiện |
|---|---|
| An | Đăng ký hiệu lực LTWEB-01; lần thử lúc 21:55 thất bại; chưa có bài chính thức; nộp trực tuyến thành công lúc 23:10 |
| Bình | Đăng ký hiệu lực LTWEB-01; cổng sự cố nhận tệp lúc 22:10 và có biên nhận; trực tuyến nhận bản thay thế lúc 23:20; cả hai bản đều đạt kiểm tra tiếp nhận |
| Chi | Đăng ký hiệu lực LTWEB-01; đã nộp lúc 21:30; nộp bản thay thế thành công lúc 23:15 |
| Dũng | Chỉ nằm trong danh sách chờ LTWEB-01, chưa có lần đăng ký hiệu lực và chưa được giao A3 |
| Hà | Đăng ký hiệu lực LTWEB-01; có hạn cá nhân 23:45 được duyệt trước sự cố; hệ thống nhận bài lúc 23:35 |
| Lan | Đăng ký hiệu lực LTWEB-01; đã báo lỗi và có ảnh chụp lúc 21:58; không có biên nhận hay tệp được tiếp nhận trước 23:25; lần nộp đầu được nhận lúc 23:40 |
| Minh | Có lần đăng ký học lại ở LTWEB-02; chưa có kết luận sự cố hoặc quyết định gia hạn cho A3 của LTWEB-02 |

### 9.3. Tự đối chiếu quyết định

- **An:** bài lúc 23:10 thuộc hạn khắc phục 23:25, không tính muộn vì sự cố theo quyết định đã duyệt. Hệ thống giữ cả hạn gốc và căn cứ điều chỉnh.
- **Bình:** công nhận bản trực tuyến lúc 23:20 để chấm theo quy tắc chọn phiên bản của chính sách này. Bản nhận tạm 22:10 vẫn được lưu và liên kết, không tạo hai điểm hoặc hai lượt thi.
- **Chi:** được thay thế vì chính sách giả định mở quyền thay cho toàn bộ đối tượng trong phạm vi. Chọn bản 23:15. Không thể suy ra kết quả này nếu chính sách chỉ cho người chưa có bài được nộp.
- **Dũng:** không được tạo quyền nộp tính điểm từ quyết định sự cố. Nếu sau đó được nhận vào lớp, việc xử lý bài đã qua hạn cần quyết định học vụ riêng; không hồi tố tư cách chỉ vì còn tệp.
- **Hà:** giữ hạn 23:45; bài 23:35 nằm trong hạn cá nhân. Cập nhật hàng loạt thành 23:25 sẽ làm mất quyền đã có và là lỗi nghiệp vụ.
- **Lan:** ảnh 21:58 hỗ trợ việc đã gặp lỗi, nhưng không chứng minh có bài được tiếp nhận trong cửa sổ. Bài 23:40 nằm ngoài hạn đã duyệt; không tự chấp nhận hoặc tự kết luận gian lận. Chuyển xét ngoại lệ cá nhân nếu quy trình của trường cho phép, lưu rõ kết quả.
- **Minh:** không áp quyết định LTWEB-01 chỉ vì cùng mã học phần hoặc là học lại. Trước hết xác minh phạm vi ảnh hưởng và chính sách của bài tại LTWEB-02; nếu có ảnh hưởng chưa được bao phủ, đề xuất quyết định bổ sung.

Điểm mấu chốt là quyền được xác định từ lần đăng ký và quyết định áp dụng, còn phiên bản bài được xác định từ các sự kiện tiếp nhận hợp lệ. Không suy quyền từ việc người học có thể nhìn thấy màn hình bài tập.

### 9.4. Hồ sơ quyết định và đầu ra đối soát hoàn chỉnh

Sản phẩm nghiệp vụ của tình huống là hồ sơ giả định **QD-A3-1210**, không phải yêu cầu mở lại toàn nền tảng. Hồ sơ này gồm các nội dung có thể bàn giao cho quản trị triển khai và người chấm:

| Thành phần quyết định | Nội dung bàn giao |
|---|---|
| Phạm vi | Minh An, CT-KTPM-2025-v1, khóa K2025, HK1-2026, HP-LTWEB, lớp LTWEB-01, bài A3; chỉ các lần đăng ký hiệu lực được giao A3 trong phạm vi ảnh hưởng |
| Căn cứ và phê duyệt | MA-ONLINE-2026.2 và phương án A3; kết luận gián đoạn 21:40–22:25 ngày 12/10/2026; đơn vị được ủy quyền đã duyệt; hồ sơ triển khai thực tế phải kèm mã biên bản và danh tính người duyệt |
| Hạn và quyền thay | Hạn khắc phục 23:25 cùng ngày; lấy mốc muộn nhất với hạn gốc/hạn cá nhân; cho nộp và thay bản trong hạn áp dụng; thời điểm nhận bằng hạn vẫn hợp lệ; dùng UTC+07:00 |
| Kênh và bằng chứng | Nền tảng trực tuyến hoặc cổng sự cố được chỉ định trong thời gian chờ khôi phục; mỗi tệp có nguồn, biên nhận, giờ nhận gốc, người học và lần đăng ký tương ứng |
| Quy tắc chọn bài | Sau kiểm tra tư cách, kênh và thời gian, chọn bản hợp lệ có giờ nhận gốc sau cùng; giữ bản còn lại; nếu hai bản khác nội dung có cùng thời điểm nhận thì chờ xác minh, không tự chọn bằng giờ nhập |
| Giới hạn | Không áp LTWEB-02, không đưa danh sách chờ vào lớp, không tăng lần thi, không sửa tiêu chí chấm, không tự công nhận tín chỉ |
| Thực thi và đóng hồ sơ | Đồng bộ cả hạn hiển thị và cửa sổ đóng nộp; kiểm tra người đại diện từng nhóm hạn; thông báo đúng đối tượng; đối soát từng người, chuyển hồ sơ còn tồn có đầu mối theo dõi |

Sổ đối soát bàn giao có kết quả: **An 23:10, Bình 23:20, Chi 23:15, Hà 23:35** là các bản được chuyển chấm, không bị tính muộn theo quyết định này. **Dũng** không có quyền nộp tính điểm; **Lan** chờ quyết định ngoại lệ cá nhân nếu quy trình cho phép, chưa chuyển bản 23:40 thành bài hợp lệ; **Minh** chuyển xác minh phạm vi LTWEB-02, chưa được dùng QD-A3-1210. Không ghi điểm cho bất cứ người nào chỉ từ bảng đối soát tiếp nhận này.

Ba tiêu chí chấp nhận minh họa cho chính sản phẩm trên:

- **Cho trước** An thuộc phạm vi và có hạn 23:25; **khi** máy chủ xác nhận bài lúc đúng 23:25; **thì** ghi nhận trong hạn, cấp biên nhận và lưu căn cứ QD-A3-1210.
- **Cho trước** Hà có hạn riêng 23:45; **khi** áp quyết định hàng loạt; **thì** Hà vẫn nộp được đến 23:45, không bị đóng lúc 23:25.
- **Cho trước** Bình có hai biên nhận 22:10 và 23:20; **khi** bản nhận tạm 22:10 được nhập muộn hơn; **thì** bản 23:20 vẫn được chuyển chấm, không tạo hai điểm và không xóa biên nhận cũ.

Các lựa chọn thiết kế có lý do riêng:

1. **Chốt phạm vi theo lần đăng ký và bài:** tránh gia hạn nhầm lớp học lại hoặc biến người chờ suất thành người học chính thức.
2. **Lưu hạn gốc, hạn cá nhân và hạn khắc phục riêng:** tính lại và giải thích được hạn áp dụng, không làm mất quyền đã duyệt của Hà.
3. **Chọn bản theo giờ tiếp nhận gốc và nguồn hợp lệ:** việc nhập thủ công không tạo lợi thế cho một bản cũ, đồng thời người chấm có một bản xác định.
4. **Tách quyết định, thực thi và đối soát:** một lệnh cấu hình thành công chưa chứng minh An nộp được; một bài nhận được cũng chưa chứng minh bài đủ điều kiện chấm.

Ngoại lệ Lan minh họa giới hạn của bằng chứng: ảnh lỗi bảo vệ quyền được xem xét, nhưng không tự thay thế biên nhận bài. Nếu sau đó có quyết định cá nhân chấp nhận bản 23:40, phải liên kết quyết định mới, cập nhật kết quả đối soát và thông báo đúng bên; không sửa giờ nhận thành trước 23:25.

## 10. Những nhánh dễ bị bỏ sót

### Bài nộp nhóm

Cần biết quyền nộp thuộc nhóm hay từng thành viên, danh sách nhóm nào áp dụng và ai được đại diện. Một thành viên mất truy cập không mặc nhiên khiến cả nhóm không thể nộp; cũng không mặc nhiên có người khác đủ quyền đại diện.

Nếu chấp nhận tệp từ đại diện thay thế, phải giữ nhóm, phiên bản bài và phạm vi thành viên được tính điểm. Không nhân một bài nhóm thành nhiều bài cá nhân chỉ vì nhiều thành viên cùng gửi hỗ trợ.

### Thay đổi lớp và đồng bộ muộn

Sinh viên chuyển lớp có thể thấy bài ở cả lớp cũ và lớp mới. Cần căn cứ quyết định chuyển, thời điểm hiệu lực và quy tắc chuyển điểm thành phần. Không lấy việc còn quyền kỹ thuật ở lớp cũ làm bằng chứng còn tư cách học vụ.

### Trùng lịch sau khi dời hạn

Hạn nộp mới có thể rơi vào ca thi bắt buộc khác. Với bài bất đồng bộ, cần xem chính sách có yêu cầu khoảng thời gian thao tác hoặc hỗ trợ riêng không. Với thi trực tuyến đồng bộ, cần kiểm tra xung đột lịch và ban hành lịch/đánh giá thay thế, không chỉ mở một nút nộp.

### Khiếu nại sau công bố điểm

Nếu người học phản ánh rằng bài bị chấm nhầm phiên bản hoặc bị trừ muộn sai quyết định, cần truy xuất được biên nhận và lịch sử hạn. Nếu kết quả thay đổi, cập nhật theo quy trình sửa điểm, giữ điểm trước và căn cứ thay đổi. Nếu họ không đồng ý với chuyên môn chấm, chuyển đúng quy trình phúc khảo, không sửa biên nhận để giải quyết tranh chấp điểm.

## Checklist nghiệm thu / rà soát

Các tiêu chí dưới đây cần được thay bằng ngưỡng và vai trò thực tế của cơ sở đào tạo khi triển khai.

- [ ] Hồ sơ ghi đủ cơ sở, chương trình/khóa, kỳ, lớp học phần, lần đăng ký, bài và phiên bản chính sách làm căn cứ.
- [ ] Đăng ký hiệu lực bị mất ánh xạ được khôi phục đúng quyền, không tạo đăng ký mới hoặc chiếm thêm suất; người trong danh sách chờ không được cấp quyền tính điểm.
- [ ] Sau hạn gốc nhưng trong hạn khắc phục, người thuộc phạm vi vẫn nộp được, có biên nhận và không bị tính muộn theo hạn gốc.
- [ ] Người có hạn riêng muộn hơn không bị rút ngắn; hạn hiển thị, hạn kiểm tra tiếp nhận và cửa sổ đóng nộp thống nhất.
- [ ] Phiếu trùng qua nhiều kênh được liên kết cùng hồ sơ, không cộng gia hạn hay lượt nộp nhiều lần.
- [ ] Bài đã tiếp nhận nhưng mất thông báo được phục hồi biên nhận, không tự cấp thêm lượt hoặc tạo bản mới.
- [ ] Tệp nhận qua kênh thay thế giữ nguồn và giờ nhận gốc dù nhập sau; quyền xem bằng chứng chỉ cấp cho vai trò cần thiết.
- [ ] Có quy tắc chọn một bản được chấm khi nhiều bản hợp lệ; bản còn lại và dấu vết quyết định không bị xóa.
- [ ] Ca tiếp nhận đúng bằng hạn được kiểm tra theo độ chính xác và múi giờ đã quy định, không theo phút làm tròn trên màn hình.
- [ ] Quyết định chỉ tác động đúng bài/lớp và đúng đối tượng; hồ sơ học lại hoặc lớp ngoài phạm vi có kết quả chuyển xử lý riêng.
- [ ] Nếu đáp án đã lộ hoặc lịch thi thay thế bị trùng, người có thẩm quyền đã quyết định phương án công bằng trước khi mở lại; không tự tăng lần thi.
- [ ] Sửa điểm sau đối soát giữ điểm cũ, căn cứ và phê duyệt; phúc khảo chuyên môn được tách khỏi khiếu nại quyền nộp và không tự phát sinh công nhận tín chỉ.

Kiểm tra thông báo cũng là kiểm tra nghiệp vụ: hạn nào áp dụng, người học phải nộp ở đâu, bản nào sẽ được chấm và liên hệ ở đâu khi vẫn bị chặn. Một cấu hình đúng nhưng thông báo sai có thể tiếp tục làm mất cơ hội nộp.

## 11. Chỉ số theo dõi và giới hạn sử dụng

Các chỉ số hữu ích gồm:

- Số người có quyền hợp lệ bị ảnh hưởng trên số người thuộc phạm vi đã xác định.
- Thời gian từ báo lỗi tới biện pháp bảo toàn quyền, tách khỏi thời gian sửa kỹ thuật.
- Số hồ sơ đã khôi phục truy cập nhưng chưa đối soát bài.
- Tỷ lệ tệp nhận tạm được đối soát và số trường hợp trùng phiên bản.
- Số lần tính muộn sai, chọn nhầm bản hoặc phải sửa điểm do xử lý sự cố.
- Số người còn bị chặn sau thông báo khôi phục.

Không dùng “không có phiếu hỗ trợ” làm bằng chứng rằng không ai bị ảnh hưởng. Người mất truy cập có thể cũng không vào được kênh báo lỗi. Không dùng số lượt đăng nhập lỗi thay số sinh viên, vì một người có thể thử nhiều lần.

Đối với hồ sơ đã giải quyết, giữ bằng chứng theo thời hạn và quyền truy cập của cơ sở. Người chấm cần thông tin đủ để chọn bài và áp dụng quyết định; họ không nhất thiết cần xem chi tiết sự cố thiết bị hoặc tài liệu cá nhân mà sinh viên đã cung cấp.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Mở nộp cho mọi người có tài khoản trong học phần | Bỏ qua lớp, kỳ và lần đăng ký; người chờ suất hoặc đã hủy có thể được tính điểm | Lấy danh sách từ nguồn học vụ đúng thời điểm, lọc theo bài và quyết định; khôi phục ánh xạ chứ không đăng ký lại |
| Cộng thời gian gián đoạn vào hạn gốc trong mọi trường hợp | Hạn mới có thể kết thúc trước khi người học sử dụng được dịch vụ | Áp công thức của chính sách và khoảng thao tác sau khôi phục ổn định; trong ví dụ Minh An dùng 22:25 + 60 phút = 23:25 |
| Đặt mọi người về cùng một hạn 23:25 | Cập nhật hàng loạt làm mất hạn 23:45 của Hà | Giữ từng loại hạn và tính hạn áp dụng theo quy tắc đã duyệt; kiểm tra ít nhất một hồ sơ có hạn riêng |
| Chỉ sửa ngày đến hạn, không sửa thời điểm đóng nộp | Thông báo có quyền nhưng người học vẫn bị chặn; khoảng ảnh hưởng tiếp tục kéo dài | Đối chiếu cả cửa sổ tiếp nhận và số lượt hợp lệ; thử luồng nộp của nhóm bị ảnh hưởng, đánh giá thời gian mất thêm |
| Coi ảnh chụp lỗi hoặc thanh tải 100% là bài đã nộp | Nhầm lần thử với sự kiện tiếp nhận; có thể chấm một tệp không có hoặc chưa xác minh | Tra biên nhận từ nguồn có thẩm quyền; nếu chưa có, giữ hồ sơ chờ xác minh/ngoại lệ, không sửa giả giờ nhận |
| Chọn tệp có giờ nhập vào nền tảng muộn nhất | Tệp cũ qua kênh thay thế ghi đè bản hợp lệ mới hơn, gây chấm nhầm hoặc nhân đôi điểm | Giữ giờ nhận gốc, nguồn và liên kết phiên bản; áp quy tắc chọn bài, chuyển xác minh nếu hòa thời điểm mà khác nội dung |

## Bài thực hành

Các bài sau là năm ca giả định độc lập; không cộng dồn thay đổi giữa các bài. Mọi giờ đều là UTC+07:00, có cùng ngày trong từng bài; các biên nhận nêu là đã kiểm tra được nguồn. Chỉ dùng chính sách ghi trong đề của từng bài.

1. **Tính hạn cơ bản.** Lớp M1 có hạn gốc 22:00; khôi phục ổn định lúc 22:50. Chính sách đã duyệt cho M1: hạn khắc phục = giờ khôi phục + 60 phút; hạn áp dụng là mốc muộn nhất trong hạn gốc, hạn riêng và hạn khắc phục. Người học H có đăng ký hiệu lực, được giao bài, có hạn riêng 23:45 và nộp lúc 23:48. Hãy ghi hạn khắc phục, hạn của H và kết luận trong/ngoài hạn kèm phép tính.
2. **Giới hạn quyền thay bản.** Lớp M2 có hạn gốc 22:00, quyết định mở đến 23:25 chỉ cho người chưa có bài chính thức; người đã nộp không được thay bản. C có đăng ký hiệu lực, nộp hợp lệ lúc 21:30; nền tảng vẫn nhận nhầm một bản thay lúc 23:15. Chưa công bố điểm. Hãy xác định bản chuyển chấm, trạng thái bản 23:15 và thao tác cần sửa; nêu việc gì cần phê duyệt nếu muốn cho C thay bản.
3. **Đối soát nhiều nguồn.** B thuộc đúng phạm vi M3, được thay bản đến hết 23:25. Có tệp qua cổng thay thế được cho phép lúc 22:10, bản trực tuyến hợp lệ lúc 23:20 và bản qua cổng lúc 23:30. Cán bộ nhập bản 22:10 vào nền tảng lúc 23:50. Chính sách chọn bản hợp lệ có giờ nhận gốc sau cùng, không nhận muộn. Hãy lập bảng ba bản với giờ nhận, giờ nhập nếu có, điều kiện thời gian và kết luận bản được chấm; giải thích vì sao giờ nhập không đổi kết quả.
4. **Ngoài phạm vi và bảo toàn quyền.** Hai lớp M4A và M4B cùng học phần có các lần đăng ký riêng. Quyết định gia hạn chỉ áp M4A; M đang học lại ở M4B, có đăng ký hiệu lực và được giao bài. Vận hành đã xác nhận M4B cũng gián đoạn nhưng chưa có quyết định biện pháp. Chính sách cho phép cổng sự cố giữ tệp tạm, không tự công nhận để chấm. Hãy viết luồng xử lý 4–5 bước, nêu trạng thái quyền của M, dữ liệu đề xuất bổ sung phạm vi và điều kiện chuyển tệp sang chấm.
5. **Nghiệm thu và tổng hợp.** Lớp M5 được duyệt hạn khắc phục 23:25; chính sách lấy mốc muộn nhất với hạn cá nhân. N có hạn riêng 23:45. Thông báo đã gửi nhưng nền tảng vẫn đóng lúc 22:00; đến 22:40 mới phát hiện lỗi, chưa công bố đáp án. Người có thẩm quyền phải xem xét thời gian bị mất thêm, không có công thức gia hạn tự động khác. Hãy lập bảng nghiệm thu ít nhất bốn dòng về hạn của N, cửa sổ nhận bài, bằng chứng thực thi và hồ sơ còn tồn; nêu việc có thể sửa ngay theo quyết định cũ và việc phải xin quyết định mới, không tự đặt hạn mới.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Hạn khắc phục là **23:50** vì 22:50 + 60 phút. Hạn của H là max(22:00, 23:45, 23:50) = **23:50**; bản 23:48 trong hạn. Không giữ 23:45 như một trần vì chính sách đề bài chọn mốc muộn nhất.
2. Chuyển bản **21:30** đi chấm. Bản 23:15 được lưu là đã tiếp nhận kỹ thuật nhưng không đủ quyền thay, không tự ghi đè bản chính thức; chỉnh cấu hình quyền thay và đối soát những người cùng bị lỗi. Muốn dùng bản mới phải có quyết định ngoại lệ đúng thẩm quyền, vì cấu hình tiếp nhận không thay đổi chính sách.
3. Bảng đối soát: **22:10 / nhập 23:50 / trong hạn / lưu, không chọn**; **23:20 / trực tuyến / trong hạn / chọn chấm**; **23:30 / qua cổng / ngoài hạn / không chọn**. Chọn 23:20 vì đây là giờ nhận gốc sau cùng của bản hợp lệ. Giờ nhập 23:50 chỉ mô tả thao tác đối soát, không biến bản 22:10 thành bài mới nhất.
4. (i) Xác minh M theo lần đăng ký M4B và bài được giao; (ii) liên kết kết luận gián đoạn, giờ lỗi, hạn hiện có và biên nhận tệp; (iii) giữ tệp tạm ở cổng theo quyền sẵn có, ghi rõ chưa công nhận để chấm; (iv) đề xuất người có thẩm quyền bổ sung M4B, kèm chính sách, phạm vi, hạn đề xuất và quy tắc chọn bản; (v) sau quyết định, thực thi, thông báo và đối soát. M có tư cách nộp của M4B nhưng chưa có quyền gia hạn từ quyết định M4A; chỉ chuyển chấm khi bản đạt điều kiện của quyết định áp dụng cho M4B, không suy quyền từ cùng mã học phần.
5. Bảng nghiệm thu tối thiểu: **hạn N: giữ 23:45, không đặt 23:25**; **cửa sổ nhận: bỏ chặn 22:00, thực thi hạn đúng từng nhóm**; **bằng chứng: kiểm tra thấy bài, nộp được, nhận biên nhận theo nguồn giờ quy định**; **hồ sơ còn tồn: thống kê ai bị chặn thêm, bài nào nhận qua kênh thay thế và ai tiếp nhận xử lý**. Sửa cấu hình khớp quyết định cũ và thông báo việc thực thi là phần có thể làm theo thẩm quyền đã giao. Phải trình xét ảnh hưởng thời gian mất thêm và hạn/biện pháp bổ sung; không tự cộng 40 phút hoặc tuyên bố xử lý xong chỉ vì thông báo đã gửi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khóa đối chiếu chỉ gồm người học và mã học phần chưa đủ để xử lý sự cố nộp bài?
2. “Đã tải tệp”, “đã tiếp nhận tạm” và “được công nhận để chấm” khác nhau ở đâu?
3. Khi khôi phục ánh xạ một đăng ký hợp lệ đã có, có cần cho người học tranh suất cuối với danh sách chờ không? Vì sao?
4. Điều gì phải xét thêm khi mở lại một bài mà đáp án đã công bố, hoặc khi chuyển một ca thi đồng bộ sang lịch mới?
5. Một mã kiểm tra nội dung tệp có chứng minh bài do đúng sinh viên viết và hoàn tất trước hạn không?
6. Khiếu nại bị tính muộn sai và yêu cầu phúc khảo nội dung chấm cần được phân luồng thế nào? Công nhận bài có tự mang lại tín chỉ không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một học phần có nhiều lớp, kỳ và lần đăng ký, kể cả học lại. Cần gắn đúng cơ sở, chương trình/khóa, lớp, kỳ, lần đăng ký, bài và chính sách để không áp quyền của lần cũ cho lần khác.
2. Tải tệp có thể chưa hoàn tất xác nhận; tiếp nhận tạm có dấu vết giữ bài nhưng còn chờ đối soát; công nhận để chấm đòi hỏi thỏa tư cách, kênh, thời gian và quyết định áp dụng. Ba trạng thái không đồng nghĩa bài đạt hay không gian lận.
3. Không, nếu nguồn học vụ xác nhận đăng ký vẫn hiệu lực và chỉ mất ánh xạ nền tảng. Đó là khôi phục quyền đã có, không tạo đăng ký mới; tranh lại suất hoặc thêm người chờ sẽ làm sai sĩ số và thứ tự xét đăng ký.
4. Phải xét công bằng khi nội dung đã lộ, thẩm quyền đánh giá thay thế, tính tương đương, xung đột lịch và tác động tới lần thi. Mở một cửa sổ nộp hoặc tạo một ca mới không tự giải quyết các điều kiện đó.
5. Không. Mã kiểm tra hỗ trợ đối chiếu nội dung và bản trùng, không chứng minh tác giả hoặc thời điểm hoàn thành trước tiếp nhận; cần bằng chứng khác phù hợp với mục đích xác minh.
6. Khiếu nại quyền nộp cần đối soát hạn, biên nhận và phiên bản; phúc khảo xem xét chuyên môn chấm theo quy trình tương ứng. Nếu cần sửa điểm phải có căn cứ và lịch sử; tín chỉ còn phụ thuộc kết quả học phần và chương trình áp dụng, không phát sinh từ việc tiếp nhận bài.

</details>

## 12. Tóm tắt

Xử lý sự cố truy cập trong đào tạo trực tuyến là một quy trình bảo vệ quyền được đánh giá, không chỉ là khôi phục đăng nhập. Một phương án tốt nối được bốn điều: **đúng tư cách học vụ, đúng phạm vi sự cố, đúng chính sách và đúng bài được công nhận**.

Luôn giữ riêng thời điểm gặp lỗi, thời điểm nhận tệp, thời điểm nhập liệu và hạn áp dụng. Khôi phục quyền không tự tạo lần đăng ký, lần thi, điểm hoặc tín chỉ. Kết thúc công việc khi quyền đã thực thi được và dữ liệu đã đối soát, không chỉ khi màn hình báo hệ thống đã hoạt động.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu cách nền tảng biểu diễn quyền nộp và trạng thái bài, không thay thế quy chế hay quyết định của cơ sở đào tạo. Chính sách MA-ONLINE-2026.2 trong bài là giả định, không được trích từ các nguồn này.

1. **MoodleDocs — Assignment settings, Using Assignment** — [MoodleDocs chính thức](https://docs.moodle.org/).
   Tra cứu hạn nộp, thời điểm đóng nộp, gia hạn và quy trình xác nhận bài để phân biệt cấu hình kỹ thuật với quyền đã được phê duyệt.
2. **Canvas Instructor Guide — Assignment due dates and availability dates** — [Instructure Community chính thức](https://community.instructure.com/).
   Tra cứu sự khác nhau giữa ngày đến hạn và cửa sổ cho phép nộp, cùng cách áp dụng thời gian khác nhau cho các đối tượng được giao bài.
3. **Open edX Documentation — Educators: course dates, assignment deadlines and learner submissions** — [Tài liệu Open edX chính thức](https://docs.openedx.org/).
   Tra cứu thời hạn hoạt động học tập và thao tác quản lý bài của người học để kiểm tra việc thực thi và xử lý hồ sơ còn tồn sau sự cố.
