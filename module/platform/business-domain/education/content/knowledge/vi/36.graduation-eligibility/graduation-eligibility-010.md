# Điều chỉnh danh sách sau khi phát hiện dữ liệu sai

> **Trọng tâm bài học:** Lần theo dữ liệu sai tới đúng điều kiện xét, tính lại hồ sơ bị ảnh hưởng và giải thích chênh lệch theo từng người học. **Nguyên tắc cốt lõi:** Chỉ dùng bản thay thế đã được phê duyệt với nguồn và chính sách còn phù hợp, đồng thời giữ lịch sử và xử lý riêng các quyết định hoặc đầu ra đã phát sinh.

## Mục tiêu học tập

Bài này tập trung vào nghiệp vụ điều chỉnh danh sách trong quản lý đào tạo:

- Xác định ai bị ảnh hưởng và dữ liệu sai làm thay đổi điều kiện nào.
- Phân biệt sửa dữ liệu với thay đổi chính sách hoặc bổ sung thành tích mới.
- Giữ lịch sử danh sách, bằng chứng và lý do thêm, loại hoặc tạm chờ xác minh.
- Xử lý khác nhau khi danh sách còn dự thảo, đã được duyệt hoặc đã dẫn đến quyết định công nhận tốt nghiệp.
- Ngăn kết quả cũ tiếp tục được dùng để phát hành thông báo, quyết định hoặc văn bằng.

## 1. Bối cảnh và phạm vi

Danh sách xét tốt nghiệp là kết quả của việc đối chiếu hồ sơ người học với chương trình và quy định học vụ áp dụng. Khi phát hiện điểm bị nhập nhầm, tín chỉ được cộng hai lần hoặc điều kiện hoàn thành chương trình bị xác nhận sai, sửa một ô trên danh sách không giải quyết được nguyên nhân. Cần sửa dữ liệu có thẩm quyền, tính lại kết quả bị ảnh hưởng và đưa phiên bản danh sách mới qua đúng cấp phê duyệt.

Không ôn lại phương pháp BA cơ bản. Các tên trường, mã chương trình, ngưỡng và tình huống dưới đây đều là **giả định học tập**, không phải quy định chung cho mọi cơ sở đào tạo. Khi triển khai, phải thay bằng văn bản của cơ sở, xác định đúng phiên bản, đối tượng áp dụng và thẩm quyền xử lý.

## 2. Phải biết đang điều chỉnh loại danh sách nào

Một người có tên trong danh sách đề nghị xét chưa có nghĩa là đã được công nhận tốt nghiệp. Cần lưu rõ bản chất của từng danh sách và mốc nghiệp vụ của hồ sơ.

| Đối tượng | Ý nghĩa | Cách xử lý khi phát hiện sai |
|---|---|---|
| Tập ứng viên | Người được đưa vào đợt xét để kiểm tra | Điều chỉnh phạm vi ứng viên có lý do; không suy diễn thành quyết định công nhận |
| Danh sách kết quả dự thảo | Kết quả kiểm tra điều kiện tại một bộ dữ liệu và quy tắc xác định | Tạo bản tính lại, so sánh chênh lệch và trình duyệt |
| Danh sách đã được phê duyệt | Tập kết quả đã được cấp có thẩm quyền chấp thuận | Mở hồ sơ điều chỉnh và xin duyệt lại theo quy trình của cơ sở |
| Quyết định công nhận tốt nghiệp và phụ lục | Văn bản nghiệp vụ chính thức, có số, người ký và hiệu lực | Chuyển xử lý văn bản theo thẩm quyền; không âm thầm thay phụ lục |
| Dữ liệu đã chuyển sang cấp văn bằng, bảng điểm hoặc xác minh | Kết quả đã tạo tác động ở hệ thống khác | Khoanh vùng tác động, yêu cầu xác nhận cập nhật và theo dõi đến khi đồng bộ |

Một bản tính lại có thể cho thấy người học không đáp ứng điều kiện, nhưng không tự động làm mất hiệu lực quyết định đã ban hành. Ngược lại, điểm đã được sửa và đủ điều kiện cũng không tự tạo quyết định công nhận mới. **Kết quả kiểm tra điều kiện và trạng thái công nhận là hai trục khác nhau.**

Ví dụ, hồ sơ có thể đồng thời mang:

- Kết quả kiểm tra mới: `KHONG_DU_DIEU_KIEN`.
- Trạng thái công nhận: `DA_CO_QUYET_DINH`.
- Trạng thái xử lý: `CHO_CO_QUAN_CO_THAM_QUYEN_XEM_XET`.

Đây không phải dữ liệu mâu thuẫn; nó phản ánh một sai lệch đang chờ giải quyết chính thức.

## 3. Ranh giới dữ liệu quyết định kết quả

### 3.1. Không gộp học phần, lớp học phần, lần đăng ký và lần thi

Điều chỉnh điểm chỉ an toàn khi xác định đúng bản ghi nguồn.

| Khái niệm | Ví dụ giả định | Vai trò trong điều chỉnh |
|---|---|---|
| Học phần | HP-BB401, 3 tín chỉ | Đơn vị trong yêu cầu của chương trình |
| Lớp học phần | BB401-262-03 | Lớp được mở cho một học phần trong kỳ cụ thể |
| Kỳ học | 2026-2 | Bối cảnh thời gian học, không đồng nhất với đợt xét tốt nghiệp |
| Lần đăng ký | DK-018, học lại ở kỳ 2026-2 | Quan hệ người học với lớp học phần; một học phần có thể có nhiều lần đăng ký |
| Lần thi | THI-018-02 | Một lần đánh giá thuộc lần đăng ký, không phải một học phần mới |
| Kết quả phúc khảo | PK-087, sửa kết quả THI-018-02 | Căn cứ điều chỉnh kết quả liên quan; không tự phát sinh tín chỉ thứ hai |
| Công nhận tín chỉ | CN-114, ánh xạ vào nhóm tương đương TC-E11 | Nguồn hoàn thành yêu cầu được phê duyệt; phải tránh cộng trùng với kết quả học tại trường |

Khi một lần thi được điều chỉnh, phải tính lại kết quả cuối của đúng lần đăng ký theo quy tắc tương ứng, rồi mới xác định kết quả học phần được sử dụng trong xét tốt nghiệp. Không thay điểm cho mọi lần thi cùng mã học phần. Không cộng tín chỉ của cả lần học trước và lần học lại chỉ vì cả hai đều đạt.

Danh sách chờ, một suất đăng ký vừa giành được hoặc việc đã có tên trong lớp học phần chưa chứng minh người học đã hoàn thành học phần. Lỗi dữ liệu đăng ký có thể dẫn đến kiểm tra tính hợp lệ của kết quả học, nhưng không được suy thẳng từ lỗi đăng ký sang kết luận về tốt nghiệp khi chưa có quy định và kết luận có thẩm quyền.

### 3.2. Chương trình theo khóa là điểm neo

Cùng mã ngành nhưng hai khóa có thể khác học phần bắt buộc, nhóm tự chọn hoặc cách công nhận tương đương. Mỗi lần đánh giá cần khóa tối thiểu:

- Cơ sở đào tạo, chương trình, khóa tuyển sinh và hồ sơ chuyển chương trình nếu có.
- Phiên bản chương trình áp dụng và ánh xạ học phần thay thế/tương đương đã được duyệt.
- Phiên bản chính sách học vụ và các ngoại lệ được phê duyệt cho đúng đối tượng.
- Đợt xét, thời điểm chốt điều kiện và bộ dữ liệu sử dụng.

Không lấy chương trình mới nhất trên hệ thống để áp lại cho mọi khóa. Cũng không dùng một quyết định công nhận tín chỉ của chương trình khác làm bằng chứng cho chương trình đang xét nếu chưa có ánh xạ hợp lệ.

Điều kiện tiên quyết, trùng lịch hoặc tính hợp lệ của lần đăng ký chỉ được xét theo chương trình và quy định tương ứng với thời điểm phát sinh. Nếu phát hiện sai ở các khâu này, hồ sơ điều chỉnh cần kết luận của đơn vị học vụ về ảnh hưởng tới kết quả được công nhận; không tự xóa kết quả đã chốt chỉ vì kiểm tra bằng quy tắc hiện tại cho ra cảnh báo.

## 4. Nhận diện loại sai trước khi chọn hành động

| Loại phát hiện | Ví dụ | Hành động nghiệp vụ chính |
|---|---|---|
| Sai ở bản sao tổng hợp | Nguồn điểm chính thức đã đúng nhưng bảng xét dùng dữ liệu cũ | Nạp lại nguồn đã xác nhận và tính lại; không yêu cầu giảng viên sửa điểm lần nữa |
| Sai ở dữ liệu nguồn | Kết quả chính thức bị nhập vào nhầm người hoặc nhầm lần thi | Đơn vị sở hữu dữ liệu xác minh và sửa theo thẩm quyền trước khi chốt kết quả mới |
| Sai ánh xạ hoặc công thức | Công nhận tín chỉ và học tại trường cùng được tính vào một nhóm tương đương | Sửa quy tắc xử lý đã được phê duyệt; mở rộng rà soát tới mọi hồ sơ dùng quy tắc đó |
| Thiếu bằng chứng | Chứng chỉ trong hồ sơ có chủ sở hữu không khớp | Chuyển chờ xác minh, không mặc định đủ điều kiện hoặc khẳng định người học gian lận |
| Sai chính sách áp dụng | Khóa K22 bị xét theo chương trình K23 | Xác định lại chính sách đúng cho K22 và đánh giá toàn bộ phạm vi bị áp sai |
| Thành tích mới sau mốc chốt | Người học thi đạt sau ngày chốt điều kiện | Xử lý theo đợt sau hoặc cơ chế bổ sung được phép; không đổi ngày hiệu lực để biến thành sửa lỗi |

Một phản ánh là đầu mối điều tra, chưa phải bằng chứng đủ để sửa kết quả. Yêu cầu từ người học cần gắn với mã hồ sơ, điều kiện bị phản ánh và tài liệu hỗ trợ; không chấp nhận chỉ dẫn như “thêm tên em vào danh sách” làm căn cứ nghiệp vụ.

Phải tách hai chiều thời gian:

- **Thời điểm nghiệp vụ:** khi kết quả hoặc xác nhận có hiệu lực theo văn bản nguồn.
- **Thời điểm ghi nhận:** khi hệ thống nhận, nhập hoặc sửa bản ghi.

Một quyết định phúc khảo đã có hiệu lực trước mốc chốt nhưng bị đồng bộ muộn khác với một lần thi đạt mới sau mốc chốt. Quy tắc tiếp nhận điều chỉnh muộn vẫn phải do cơ sở quy định. Hệ thống không được tự cho phép mọi bản ghi có ngày lùi về trước vượt qua mốc chốt.

## 5. Hồ sơ điều chỉnh tối thiểu

Hồ sơ điều chỉnh phải đủ để người có thẩm quyền hiểu thay đổi mà không cần dò lại toàn bộ hệ thống.

| Nhóm thông tin | Nội dung cần giữ |
|---|---|
| Định danh | Mã hồ sơ điều chỉnh, đợt xét, cơ sở, chương trình, khóa |
| Điểm xuất phát | Mã phiên bản danh sách và trạng thái pháp lý/nghiệp vụ của bản đang dùng |
| Phát hiện | Người/đơn vị phản ánh, thời điểm, mô tả sai, cách phát hiện |
| Phạm vi nguồn | Người học, học phần, lớp học phần, lần đăng ký, lần thi hoặc quyết định công nhận có liên quan |
| Bằng chứng | Tham chiếu tài liệu có thẩm quyền, đơn vị xác nhận, phiên bản và thời điểm hiệu lực |
| Giá trị trước/sau | Dữ liệu cũ, dữ liệu đề nghị sửa, lý do, ai được quyền sửa |
| Chính sách | Mã và phiên bản chương trình, quy tắc học lại, phúc khảo, công nhận và xét tốt nghiệp |
| Tác động | Điều kiện đổi kết quả, tổng tín chỉ, GPA, nhóm yêu cầu còn thiếu, người học bị ảnh hưởng |
| Phê duyệt | Người kiểm tra, người duyệt, quyết định đồng ý/từ chối và phạm vi được duyệt |
| Phân phối | Đơn vị đã nhận bản cũ, hành động cần làm với bản mới và xác nhận tiếp nhận |

Bằng chứng nên được tham chiếu tại kho hồ sơ có kiểm soát. Không sao chép tràn lan giấy tờ định danh, toàn bộ hồ sơ học tập hoặc nhận xét nội bộ vào tệp danh sách được chia sẻ rộng.

Một điều chỉnh có thể ảnh hưởng nhiều người. Ví dụ, lỗi ánh xạ tín chỉ không nên tạo một hồ sơ rời cho từng sinh viên mà không liên kết nguyên nhân chung. Có thể dùng một hồ sơ sự cố chung và các kết quả đánh giá riêng cho từng người để vừa quản lý phạm vi, vừa bảo vệ dữ liệu cá nhân.

## 6. Luồng xử lý từ phát hiện đến bản danh sách thay thế

### Bước 1: Tiếp nhận và bảo toàn bản đang dùng

Ghi mã danh sách, phiên bản, thời điểm tạo và nơi đã sử dụng. Giữ nguyên bản chụp dữ liệu của lần xét cũ. Không ghi đè tệp được phê duyệt bằng một tệp cùng tên nhưng khác nội dung.

Nếu lỗi có thể làm phát sinh quyết định sai hoặc phát hành sai văn bằng, chuyển cảnh báo cho đầu mối được phân quyền để quyết định tạm dừng phần việc liên quan. Khoanh vùng theo người học hoặc phạm vi có bằng chứng; không mặc định khóa mọi hoạt động của cả trường.

### Bước 2: Xác minh nguồn và quyền sửa

Đơn vị sở hữu dữ liệu xác nhận:

1. Bản ghi nào sai, bản ghi nào đúng và vì sao.
2. Kết quả đã chốt hay còn tạm thời.
3. Căn cứ nào cho phép điều chỉnh.
4. Ngày hiệu lực đúng là ngày nào.
5. Có đang có phúc khảo, khiếu nại hoặc yêu cầu khác làm kết quả chưa ổn định không.

Phòng đào tạo có thể quản lý danh sách xét nhưng không có nghĩa được tự sửa mọi loại nguồn. Điểm, công nhận tín chỉ, chứng chỉ, học phí và thông tin định danh có thể thuộc những đơn vị quản lý khác nhau theo phân quyền của cơ sở.

### Bước 3: Sửa tại nguồn hoặc xác lập bản nguồn được chấp nhận

Nếu nguồn đã đúng, sửa luồng lấy dữ liệu hoặc ánh xạ, không tạo một “điểm ngoại lệ” trong tệp xét để che lỗi đồng bộ. Nếu nguồn sai, hoàn tất điều chỉnh ở hệ thống sở hữu dữ liệu và lưu lịch sử trước/sau.

Không sửa dữ liệu nguồn để ép một kết luận định sẵn. Ví dụ, thiếu tín chỉ tự chọn phải được giải quyết bằng kết quả hoặc quyết định công nhận hợp lệ, không bằng cách nâng tổng tín chỉ trên danh sách.

### Bước 4: Xác định toàn bộ phạm vi bị ảnh hưởng

Đi từ bản ghi sai tới các quan hệ phụ thuộc:

```text
Kết quả lần thi / quyết định công nhận / xác nhận điều kiện
  -> kết quả lần đăng ký và học phần được chọn
  -> nhóm yêu cầu của chương trình áp dụng cho khóa
  -> tín chỉ tích lũy, GPA và các điều kiện liên quan
  -> kết quả xét theo đợt
  -> danh sách / quyết định / đầu ra đã sử dụng kết quả
```

Nếu nguyên nhân là lỗi quy tắc chung, phạm vi không chỉ là người đã phản ánh. Cần tìm mọi hồ sơ trong phạm vi được ủy quyền đã dùng cùng quy tắc, cùng phiên bản ánh xạ hoặc cùng đợt nhập dữ liệu.

### Bước 5: Tính lại trên bộ dữ liệu được khóa phiên bản

Lần đánh giá mới phải có mã riêng, chỉ rõ phiên bản thay thế và chỉ dùng các nguồn đủ điều kiện theo mốc chốt. Đánh giá lại **toàn bộ điều kiện tốt nghiệp của người bị ảnh hưởng**, không chỉ ô vừa sửa.

Ví dụ, tăng điểm một học phần có thể giúp đủ tín chỉ nhưng GPA vẫn dưới ngưỡng. Công nhận thêm tín chỉ có thể đủ tổng số nhưng chưa đủ nhóm bắt buộc. Điều chỉnh nhân thân có thể khiến chứng chỉ đang gắn không còn xác minh được.

Nếu bộ dữ liệu có thay đổi trong lúc tính, đánh dấu kết quả cần kiểm tra lại. Không ghép điểm mới với xác nhận công nợ hoặc chứng chỉ của một bản chụp không còn tương thích mà không ghi rõ thời điểm và quy tắc chấp nhận.

### Bước 6: So sánh chênh lệch và trình duyệt

Bảng đối chiếu cần phân biệt:

- Thêm vào nhóm đủ điều kiện.
- Bỏ khỏi nhóm đủ điều kiện và chuyển không đủ điều kiện.
- Bỏ khỏi nhóm đủ điều kiện nhưng chuyển chờ xác minh.
- Không đổi kết luận nhưng đổi số liệu hoặc lý do.
- Không có thay đổi nghiệp vụ sau khi kiểm chứng phản ánh.

Mọi thay đổi phải giải thích được bằng nguồn và quy tắc. Người duyệt cần thấy kết quả trước/sau, không chỉ một tệp danh sách mới không có dấu vết.

### Bước 7: Kích hoạt bản mới và xử lý đầu ra liên quan

Chỉ bản được duyệt theo đúng quy trình mới trở thành bản đang sử dụng. Bản cũ được gắn trạng thái đã được thay thế trong phạm vi tương ứng, vẫn giữ để đối chiếu.

Đơn vị nhận bản cũ cần biết bản nào thay thế, thay từ lúc nào và hồ sơ nào bị tác động. Nếu đã có quyết định hoặc văn bằng, tiếp tục theo luồng xử lý chính thức dành cho các đối tượng đó. Không đóng hồ sơ chỉ vì màn hình danh sách đã hiện dữ liệu mới.

## 7. Sản phẩm mẫu: điều chỉnh danh sách An Phú từ D1 sang D2

### 7.1. Bộ quy tắc giả định

Cơ sở đào tạo **An Phú** xét đợt TN-2027-06 cho khóa K22, ngành CNTT:

| Tham số | Giá trị giả định của tình huống |
|---|---|
| Chương trình áp dụng | CT-CNTT-K22, phiên bản 1.3 |
| Chính sách xét | AP-DH-2026.1, áp dụng cho K22 trong đợt này |
| Yêu cầu tín chỉ | 120 tín chỉ: 96 bắt buộc và 24 tự chọn đúng nhóm |
| Ngưỡng GPA | Từ 2,00/4; so sánh giá trị chưa làm tròn, hiển thị hai chữ số thập phân |
| Học lại | Chọn kết quả hợp lệ có điểm cao nhất theo chính sách giả định; một học phần/nhóm tương đương chỉ tích lũy tín chỉ một lần |
| Phúc khảo | Chỉ dùng kết quả cuối đã được cấp có thẩm quyền xác nhận |
| Công nhận tín chỉ | Chỉ dùng quyết định còn hiệu lực, đúng ánh xạ; không cộng trùng, không đưa tín chỉ công nhận vào GPA |
| Các điều kiện khác | Hoàn thành yêu cầu chứng chỉ, không còn học phần bắt buộc chưa hoàn thành và có xác nhận hoàn tất nghĩa vụ học phí theo chính sách giả định |
| Mốc chốt | Hết ngày 30/06/2027 theo thời gian của cơ sở |
| Bản nguồn điều chỉnh muộn | Hồ sơ có hiệu lực trước mốc chốt nhưng bị ghi nhận sai/muộn phải được duyệt tiếp nhận điều chỉnh; thành tích mới sau mốc chốt không tự nhập vào đợt này |

Các điều kiện không được nêu là bị lỗi trong từng ca dưới đây đều đã được xác nhận đạt. Đây là năm ca riêng trong cùng tập ứng viên, không cộng kết quả học tập của người này sang người khác.

Bản dự thảo D1 được lập sau mốc chốt. Ngày 01/07/2027 phát hiện dữ liệu sai. Chưa có quyết định công nhận tốt nghiệp. Việc tiếp nhận các nguồn điều chỉnh muộn hợp lệ trong tình huống đã được cấp có thẩm quyền chấp thuận; hồ sơ vẫn phải qua kiểm tra và duyệt danh sách mới.

### 7.2. Dữ liệu và chênh lệch theo người học

| Người học | Dữ liệu dùng ở D1 | Phát hiện đã được xác minh | Kết quả tính lại |
|---|---|---|---|
| SV01 | 117 tín chỉ: 93 bắt buộc + 24 tự chọn; thiếu HP-BB401, 3 tín chỉ | Kết quả cuối sau phúc khảo của đúng lần thi đã có hiệu lực 25/06 là đạt C; bản tổng hợp vẫn giữ F | 120 tín chỉ: 96 + 24; đủ điều kiện sau khi nạp kết quả đúng và kiểm tra lại |
| SV02 | 120 tín chỉ: 96 bắt buộc + 24 tự chọn | HP-TC211 đã đạt tại trường và quyết định công nhận cùng nhóm tương đương TC-E11 bị cộng hai lần, thừa 3 tín chỉ tự chọn | 117 tín chỉ: 96 + 21; chưa đủ nhóm tự chọn |
| SV03 | 120 tín chỉ: 96 + 24; GPA 226,5 / 114, hiển thị 1,99 | Kết quả cuối của một học phần 3 tín chỉ bị nhập C+ thay vì B; quyết định nguồn có hiệu lực 28/06 | Tín chỉ giữ nguyên 120; GPA tăng lên 228 / 114 = 2,00; đủ điều kiện |
| SV04 | Được ghi đạt đủ mọi điều kiện | Hồ sơ chứng chỉ bị liên kết với tài liệu của người khác; chưa tìm thấy chứng chỉ hợp lệ của SV04 | Chờ xác minh điều kiện chứng chỉ; chưa có cơ sở đưa vào danh sách đủ điều kiện mới |
| SV05 | Đạt đủ điều kiện | Không liên quan tới các bản ghi hoặc quy tắc lỗi đã xác định | Giữ nguyên kết quả đủ điều kiện và dấu vết đã rà soát phạm vi |

Với SV01, kết quả C giả định tương đương 2,00/4 và GPA sau tính lại đã được xác nhận trên ngưỡng. Điều quan trọng của ca này là cập nhật đúng **kết quả cuối của lần đăng ký** từ quyết định phúc khảo, không tạo thêm một lần tích lũy 3 tín chỉ.

Với SV03, chính sách giả định quy đổi C+ = 2,50 và B = 3,00. Tổng điểm có trọng số tăng:

```text
3 tín chỉ × (3,00 - 2,50) = 1,50

GPA cũ = 226,50 / 114 ≈ 1,9868421053
GPA mới = (226,50 + 1,50) / 114 = 2,000000
```

SV03 có 6 tín chỉ được công nhận ngoài GPA, vì vậy 120 tín chỉ hoàn thành không có nghĩa mẫu số GPA phải là 120. Điểm sửa từ C+ sang B đều là điểm đạt nên số tín chỉ tích lũy không thay đổi. Nếu chỉ tính lại tổng tín chỉ, hệ thống sẽ bỏ sót việc người học vừa vượt qua ngưỡng GPA.

Với SV02, loại bỏ phần cộng trùng không có nghĩa xóa cả hai nguồn. Cần giữ kết quả học tại trường và quyết định công nhận trong hồ sơ lịch sử, nhưng chỉ phân bổ một lần hoàn thành cho cùng yêu cầu theo quy tắc đã duyệt.

### 7.3. Danh sách phiên bản mới

Nhóm đủ điều kiện ở D1:

```text
{SV02, SV04, SV05}
```

Nhóm đủ điều kiện đề nghị ở D2:

```text
{SV01, SV03, SV05}
```

| Loại thay đổi | Người học | Lý do chính |
|---|---|---|
| Thêm vào nhóm đủ điều kiện | SV01 | Kết quả phúc khảo hợp lệ đã tồn tại trước mốc chốt nhưng chưa được tổng hợp |
| Thêm vào nhóm đủ điều kiện | SV03 | Sửa điểm nguồn làm GPA đạt ngưỡng |
| Chuyển sang không đủ điều kiện | SV02 | Cộng trùng tín chỉ làm thiếu 3 tín chỉ tự chọn sau điều chỉnh |
| Chuyển sang chờ xác minh | SV04 | Chưa có bằng chứng chứng chỉ đúng chủ sở hữu |
| Giữ nguyên đủ điều kiện | SV05 | Không chịu tác động theo phạm vi đã kiểm tra |

Cả D1 và D2 đều có ba người đủ điều kiện. Kiểm tra riêng tổng số sẽ không phát hiện sai lệch. Phải so sánh theo định danh người học, điều kiện và giá trị trước/sau.

Tập ứng viên có năm người vẫn được giữ để đối chiếu:

```text
D1: 3 đủ điều kiện + 2 không đủ điều kiện = 5
D2: 3 đủ điều kiện + 1 không đủ điều kiện + 1 chờ xác minh = 5

Số đủ điều kiện D2
= 3 ở D1 + 2 được thêm - 2 rời nhóm đủ điều kiện
= 3
```

Không xóa SV02 hoặc SV04 khỏi hồ sơ đợt xét để làm danh sách trông “sạch”. Họ rời nhóm đủ điều kiện, nhưng lý do và trạng thái xử lý vẫn cần được theo dõi.

### 7.4. Phiếu đầu ra hoàn chỉnh và các lựa chọn thiết kế

Phiếu DC-TN-2027-06-01 gói kết quả ở trên thành sản phẩm trình kiểm tra. Nguồn đã xác minh và việc tiếp nhận điều chỉnh muộn đã được chấp thuận như giả định của mục 7.1; phê duyệt danh sách D2 vẫn là bước tiếp theo, không được suy từ việc nguồn đã đúng.

| Thành phần phiếu | Giá trị hoặc hành động |
|---|---|
| Phạm vi | An Phú; đợt TN-2027-06; K22; CT-CNTT-K22 phiên bản 1.3; AP-DH-2026.1 |
| Mốc và giai đoạn | Chốt hết 30/06/2027; phát hiện 01/07; D1 là dự thảo, chưa có quyết định công nhận |
| Nguồn đối chiếu | SV01: kết quả cuối sau phúc khảo đúng lần thi/lần đăng ký; SV02: hai nguồn cùng TC-E11; SV03: quyết định sửa điểm; SV04: tài liệu sai chủ sở hữu; SV05: kết quả rà soát không chịu tác động |
| Kết quả D2 đề nghị | SV01 đủ, SV02 không đủ, SV03 đủ, SV04 chờ xác minh, SV05 đủ |
| Nhóm đủ điều kiện | D1 = {SV02, SV04, SV05}; D2 đề nghị = {SV01, SV03, SV05}; số lượng đều là 3 |
| Đối soát tập ứng viên | Giữ đủ 5 người; D2 có 3 đủ + 1 không đủ + 1 chờ; bảng chênh lệch giữ đủ bốn người đổi nhóm |
| Kiểm tra tính toán | SV01 120 = 96 + 24; SV02 117 = 96 + 21; SV03 GPA 228/114 = 2,00, không đổi 120 tín chỉ |
| Việc còn mở | Xác minh chứng chỉ SV04; rà soát nguồn/chính sách không đổi trước trình duyệt; người kiểm tra và cấp phê duyệt xác nhận theo phân quyền của An Phú |
| Điều kiện kích hoạt | D2 chỉ được dùng sau phê duyệt; giữ D1, tham chiếu D2 thay thế D1 trong phạm vi được duyệt và kiểm tra mọi nơi đã nhận D1 |
| Điểm đóng hồ sơ | Có kết luận chính thức về từng thay đổi và xác nhận xử lý đầu ra liên quan; trạng thái chứng chỉ chưa giải quyết không được che bằng việc bỏ SV04 khỏi tập ứng viên |

**Ba lựa chọn thiết kế và lý do:**

1. **Giữ tập ứng viên riêng với nhóm đủ điều kiện.** Nhờ vậy SV02 và SV04 vẫn có hồ sơ theo dõi, còn phép đối soát 3 + 1 + 1 = 5 phát hiện được người bị mất khi thay danh sách.
2. **Gắn kết quả với nguồn, chương trình và mốc xét.** Cùng một điểm sửa hoặc tín chỉ công nhận chỉ có ý nghĩa trong đúng lần đăng ký và ánh xạ của K22; không dùng chương trình mới để làm SV02 đủ nhóm tự chọn.
3. **Tách đề nghị D2 khỏi bản đã được duyệt và đầu ra chính thức.** Việc tính đúng chưa trao thẩm quyền kích hoạt hay sửa văn bằng; sự tách biệt này ngăn người tiếp nhận hiểu nhầm D2 đang có hiệu lực.

**Ngoại lệ cần nghiệm thu.** Nếu SV04 chỉ có chứng chỉ mới được cấp 02/07, đó là thành tích sau mốc chốt chứ không sửa được thiếu hụt bằng chứng trước 30/06; không tự thêm SV04 vào D2. Nếu trước khi duyệt có nguồn điểm mới liên quan SV03, dừng sử dụng bản tính D2 hiện tại để trình duyệt, đối chiếu phiên bản và tính lại phần bị ảnh hưởng; giữ D2 đã tính như lịch sử. Nếu phát hiện D1 thực ra đã gắn với quyết định, chuyển hồ sơ sang luồng điều chỉnh chính thức, không coi thao tác duyệt D2 là đã thay quyết định.

## 8. Tách trạng thái hồ sơ điều chỉnh khỏi trạng thái người học

Một luồng hồ sơ điều chỉnh có thể là:

```mermaid
flowchart TD
    A["Tiếp nhận và giữ bản đang dùng"] --> B["Xác minh nguồn, phạm vi và thẩm quyền"]
    B --> C{"Đủ chứng cứ để xử lý?"}
    C -->|Chưa đủ| D["Chờ bổ sung bằng chứng"]
    D -->|Bổ sung hợp lệ| B
    C -->|Đã đủ| E{"Có sai lệch hợp lệ?"}
    E -->|Không| F["Lưu kết luận không sai hoặc từ chối có lý do"]
    E -->|Có| G["Sửa nguồn hoặc lấy bản nguồn được chấp nhận"]
    G --> H["Tính lại và lập bảng chênh lệch theo người học"]
    H --> I{"Nguồn và mốc xét còn đúng bản tính?"}
    I -->|Đã đổi| B
    I -->|Còn đúng| J["Trình cấp có thẩm quyền phê duyệt"]
    J --> K{"Đã phê duyệt bản thay thế?"}
    K -->|Chưa| L["Giữ đề nghị riêng, xử lý yêu cầu hoặc kết luận từ chối"]
    L -->|Có căn cứ điều chỉnh| B
    K -->|Đã duyệt| M["Kích hoạt bản mới và xử lý đầu ra theo đúng luồng"]
    M --> N{"Các nơi nhận đã xác nhận xử lý?"}
    N -->|Chưa| O["Giữ hồ sơ mở, theo dõi phần chưa xử lý"]
    O --> M
    N -->|Đã đủ| P["Đóng hồ sơ, giữ lịch sử và kết quả từng người"]
```

Các nhánh khác gồm `KHONG_CO_SAI_LECH`, `TU_CHOI_DIEU_CHINH` và `CHO_BO_SUNG_BANG_CHUNG`. Đây là trạng thái của công việc xử lý, không thay cho kết quả học vụ.

Trong khi đó, kết quả của người học ở một phiên bản đánh giá có thể là:

- `DU_DIEU_KIEN`: mọi điều kiện đã được xác nhận đạt.
- `KHONG_DU_DIEU_KIEN`: có ít nhất một điều kiện được xác định không đạt.
- `CHO_XAC_MINH`: có điều kiện chưa xác định đủ căn cứ để kết luận.

Với hồ sơ có cả điều kiện không đạt và điều kiện chưa xác minh, phải giữ chi tiết cả hai. Nhãn tổng hợp và thứ tự ưu tiên hiển thị do cơ sở thống nhất; không dùng nhãn tổng hợp để làm mất thông tin.

Nếu hồ sơ bị từ chối điều chỉnh, không xóa phản ánh hoặc bằng chứng đã nộp. Giữ quyết định từ chối và lý do, chẳng hạn tài liệu không thuộc đúng người học hoặc thành tích mới nằm ngoài mốc chốt của đợt.

## 9. Kiểm soát các trường hợp dễ gây sai lần nữa

### 9.1. Hai điều chỉnh đồng thời

Một cán bộ đang tính lại điểm trong khi đơn vị khác sửa quyết định công nhận tín chỉ của cùng người học. Bản tính chỉ dựa trên một trong hai thay đổi có thể không còn đúng lúc được duyệt.

Cần lưu phiên bản nguồn đã dùng và kiểm tra lại trước khi phê duyệt/kích hoạt. Nếu nguồn thay đổi liên quan tới điều kiện xét, đánh dấu bản tính cũ cần tính lại. Không chấp nhận kiểu “bản lưu cuối thắng” cho kết quả xét tốt nghiệp.

### 9.2. Một phúc khảo chưa có kết quả cuối

Đơn xin phúc khảo không phải điểm mới. Khi chưa có kết quả chính thức, hệ thống phải thể hiện trạng thái chờ hoặc cách xử lý được quy định cho đợt xét. Không dự đoán điểm tăng rồi đưa tên vào nhóm đủ điều kiện.

### 9.3. Tín chỉ học lại, thay thế và công nhận cùng tồn tại

Không chỉ khử trùng theo mã học phần. Hai mã khác nhau vẫn có thể cùng đáp ứng một nhóm tương đương; một học phần cũng không tự được dùng nhiều lần cho các yêu cầu nếu chương trình không cho phép.

Kết quả cần có bảng phân bổ: nguồn hoàn thành nào được dùng cho yêu cầu nào, bao nhiêu tín chỉ, phần nào không được tính và lý do. Điều chỉnh ánh xạ phải giữ đúng chương trình của khóa, không chuyển sang chương trình mới chỉ để đủ tín chỉ.

### 9.4. Học phí được cập nhật sau khi lập danh sách

Trong cơ sở có điều kiện hoàn tất nghĩa vụ học phí như tình huống giả định, phải phân biệt ngày thanh toán, ngày khoản thu được ghi nhận, giao dịch bị hoàn và thời điểm xác nhận hoàn tất nghĩa vụ. Một ảnh chụp chuyển khoản không tự thay thế xác nhận có thẩm quyền.

Nếu cơ sở không đặt học phí là điều kiện xét tốt nghiệp, không tự thêm điều kiện này vào hệ thống. Nếu là nghĩa vụ riêng ở khâu khác, phải mô hình đúng khâu và đúng văn bản.

### 9.5. Sai thông tin hiển thị nhưng không sai điều kiện

Sửa lỗi chính tả tên có thể không đổi kết luận đủ điều kiện, nhưng vẫn có tác động tới quyết định, bảng điểm hoặc văn bằng nếu các đầu ra đã dùng giá trị cũ. Phân loại là “không đổi kết quả xét” không có nghĩa “không cần theo dõi tác động”.

### 9.6. Phát hiện sai sau khi đã công nhận

Giữ nguyên kết quả đánh giá cũ và tạo kết quả kiểm tra mới. Lập hồ sơ nêu rõ quyết định, phụ lục và đầu ra đã sử dụng; chuyển đúng cấp xử lý theo quy định của cơ sở và quy định pháp luật áp dụng.

Tùy kết luận có thẩm quyền, có thể cần điều chỉnh thông tin, xử lý quyết định hoặc văn bằng bằng một thủ tục riêng. Bài học không quy định sẵn hình thức xử lý pháp lý. Hệ thống không tự thu hồi văn bằng, xóa quyết định hay ghi lùi ngày để làm mất dấu sai sót.

## 10. Điều kiện chấp nhận cho chức năng điều chỉnh danh sách

Các kiểm tra sau bám vào nghiệp vụ, không chỉ kiểm tra nút “Lưu”.

| Tình huống kiểm chứng | Kết quả phải quan sát được |
|---|---|
| Nguồn điểm đúng nhưng danh sách cũ | Bản mới tham chiếu nguồn đúng, bản cũ vẫn truy vết được; không phát sinh lần sửa điểm không cần thiết |
| Sửa đúng lần thi của một lần đăng ký học lại | Chỉ chuỗi kết quả liên quan được tính lại; tín chỉ không cộng thêm chỉ vì có nhiều lần thi |
| Học phần bắt buộc chưa đạt sau khi sửa | Không được kết luận đủ chỉ vì tổng tín chỉ vượt 120 |
| Công nhận trùng nhóm tương đương | Mỗi yêu cầu được tính đúng theo ánh xạ; lịch sử cả hai nguồn vẫn còn |
| GPA dưới ngưỡng nhưng hiển thị làm tròn bằng ngưỡng | Kết luận theo quy tắc so sánh đã cấu hình cho phiên bản chính sách, không theo chuỗi hiển thị |
| Thêm hai người và bỏ hai người | Bảng chênh lệch chỉ rõ bốn người thay đổi dù tổng số đủ điều kiện giữ nguyên |
| Chứng chỉ chưa xác minh đúng chủ sở hữu | Không bị mặc định đạt; trạng thái chờ và việc cần xác minh được lưu rõ |
| Nguồn thay đổi sau khi tính lại | Bản tính không được âm thầm duyệt như thể vẫn còn mới; phải kiểm tra/tính lại phần bị ảnh hưởng |
| Chạy lại cùng bộ nguồn và cùng chính sách | Không tạo bản ghi trùng hoặc nhân đôi tín chỉ; kết quả nghiệp vụ nhất quán |
| Nguồn có hiệu lực sau mốc chốt | Không tự đưa vào đợt cũ bằng cách sửa thời điểm ghi nhận |
| Người sửa nguồn tự xin duyệt danh sách | Phân quyền kiểm tra/phê duyệt được thực thi theo quy định cơ sở |
| Bản cũ đã chuyển sang hệ thống cấp văn bằng | Hồ sơ còn mở cho tới khi đầu ra liên quan được xử lý hoặc có kết luận chính thức về phần chưa xử lý |

Một điều kiện toàn vẹn quan trọng: mỗi người học trong phạm vi xét phải có đúng kết quả được sử dụng ở mỗi phiên bản, nhưng có thể có nhiều kết quả lịch sử. Danh sách chính thức không được trộn người học từ các phiên bản tính với bộ chính sách hoặc nguồn dữ liệu khác nhau mà không có cơ chế hợp nhất được duyệt.

## 11. Thông báo thay đổi mà không gây hiểu lầm

Thông báo cho đơn vị nghiệp vụ cần có mã đợt, bản cũ/bản thay thế, phạm vi tác động, hành động cần làm và đầu mối xác nhận. Không chỉ gửi một tệp mới kèm câu “dùng bản này”.

Thông báo cho người học cần nói đúng giai đoạn:

- Khi đang xác minh: nêu điều kiện cần kiểm tra và kênh bổ sung tài liệu.
- Khi bản dự thảo thay đổi: nói rõ là kết quả dự thảo hoặc đề nghị điều chỉnh.
- Khi có kết luận chính thức: dùng đúng nội dung và hiệu lực đã được duyệt.
- Khi cần phản hồi: nêu thời hạn theo chính sách cơ sở, không tự đặt một thời hạn có vẻ chính thức.

Không gửi cả bảng chênh lệch chứa điểm, nghĩa vụ học phí hoặc chứng chỉ của người khác cho một sinh viên. Danh sách công khai và hồ sơ xử lý nội bộ phải có phạm vi hiển thị khác nhau.

Việc gửi thành công chưa chứng minh bên nhận đã thay bản cũ. Với đầu ra quan trọng như cấp văn bằng, cần có xác nhận phiên bản đã tiếp nhận và trạng thái xử lý các hồ sơ bị ảnh hưởng.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Sửa tổng tín chỉ trên tệp xét khi nguồn hoặc ánh xạ vẫn sai | Lần chạy sau tái phát lỗi; không giải thích được tín chỉ nào hoàn thành yêu cầu nào | Xác minh và sửa đúng nguồn có thẩm quyền hoặc luồng lấy dữ liệu, rồi tính lại theo chương trình áp dụng |
| Chỉ so số người đủ điều kiện trước và sau | Bỏ sót hai người vào và hai người rời nhóm khi tổng vẫn bằng 3 | So tập định danh, trạng thái và điều kiện từng người; đối soát cả tập ứng viên |
| Cộng cả kết quả học tại trường và công nhận cùng nhóm tương đương | Tín chỉ ảo che thiếu nhóm bắt buộc hoặc tự chọn | Giữ lịch sử hai nguồn nhưng phân bổ một lần hoàn thành vào đúng yêu cầu, lưu lý do phần không tính |
| Xem đơn phúc khảo hoặc chứng chỉ sai chủ sở hữu là điều kiện đã đạt | Đưa tên vào nhóm đủ khi nguồn cuối hoặc chứng cứ vẫn chưa hợp lệ | Tách trạng thái chờ xác minh; chỉ tính kết quả cuối hoặc tài liệu đúng chủ sở hữu đã được xác nhận |
| Lấy ngày nhập muộn để bỏ mọi hồ sơ, hoặc ghi lùi hiệu lực để nhận thành tích mới | Từ chối nhầm sửa lỗi cũ hoặc vượt mốc chốt trái chính sách | Giữ riêng ngày hiệu lực và ngày ghi nhận; áp dụng thủ tục tiếp nhận điều chỉnh muộn đã được duyệt |
| Duyệt bản tính sau khi nguồn liên quan đã đổi | Kích hoạt danh sách dựa trên bộ nguồn không còn nhất quán | So phiên bản ngay trước phê duyệt; dừng dùng bản lỗi thời, tính lại và trình đúng bản mới |
| Thay âm thầm phụ lục quyết định hoặc đóng hồ sơ ngay sau khi gửi tệp mới | Mất lịch sử, nơi cấp văn bằng vẫn dùng dữ liệu cũ; hiệu lực văn bản bị hiểu sai | Mở luồng xử lý chính thức theo thẩm quyền, giữ bản cũ và yêu cầu từng nơi nhận xác nhận phiên bản, trạng thái xử lý |

## Bài thực hành

### Bài 1. Nguồn đã đúng nhưng bản xét vẫn cũ

Hồ sơ độc lập AP-A01 tại An Phú dùng CT-CNTT-K22 phiên bản 1.3 và AP-DH-2026.1, chốt hết 30/06/2027. Điều kiện là 120 tín chỉ gồm 96 bắt buộc + 24 tự chọn, GPA chưa làm tròn từ 2,00 và các điều kiện khác đã xác nhận đạt. Nguồn chính thức đã có kết quả C của HP-BB401 (3 tín chỉ), đúng lần đăng ký DK-A01/lần thi T-A01; bản nguồn xác nhận 120 = 96 + 24, GPA 2,20. Dự thảo D-A vẫn dùng bản đồng bộ cũ, ghi 117 = 93 + 24 và thiếu HP-BB401. Kết quả nguồn có hiệu lực 25/06; việc tiếp nhận đồng bộ muộn đã được duyệt, chưa có quyết định công nhận. Hãy nêu loại lỗi, hành động ở nguồn/bản xét, dữ liệu cần truy vết và kết luận đề nghị sau tính lại.

### Bài 2. Hai bản ghi đến muộn, hai cách xử lý

Hai hồ sơ độc lập AP-B01 và AP-B02 đều thuộc CT-CNTT-K22 1.3, AP-DH-2026.1; chốt hết 30/06/2027. Mỗi hồ sơ có 117 tín chỉ (93 bắt buộc + 24 tự chọn), thiếu một học phần bắt buộc 3 tín chỉ; các điều kiện khác và GPA sau khi hoàn thành học phần đều đạt. B01 có kết quả phúc khảo cuối đạt C, hiệu lực 29/06, được ghi nhận 02/07; cấp có thẩm quyền đã duyệt tiếp nhận điều chỉnh muộn cho đúng nguồn này. B02 chỉ có kết quả đạt mới có hiệu lực 02/07, được ghi nhận cùng ngày; không có cơ chế bổ sung sau mốc chốt được chấp thuận. Lập bảng phân loại, khả năng dùng nguồn trong đợt cũ, tín chỉ được tính và kết luận; không cộng dữ kiện hai người với nhau.

### Bài 3. Nguồn đổi khi đang xin điều chỉnh quyết định

Đây là hồ sơ độc lập AP-C01 của An Phú, dùng chương trình và chính sách nêu trong Bài 2. D-C đã được phê duyệt, gắn với quyết định QD-C01 và đã chuyển sang đơn vị cấp văn bằng. Phát hiện công nhận trùng làm bản tính R21 trên bộ nguồn S21 giảm từ 120 xuống 117 tín chỉ; R21 mới là đề nghị. Trước khi duyệt điều chỉnh, bộ nguồn S22 nhận thêm kết quả học lại có khả năng liên quan, nhưng đơn vị sở hữu chưa xác minh hiệu lực; chưa có kết luận tác động cuối cùng. Thiết kế ít nhất bốn bước xử lý có thứ tự, phân biệt trạng thái kết quả kiểm tra với hiệu lực QD-C01 và nêu điều kiện đóng hồ sơ. Không giả định đã có quyết định thu hồi hoặc đã phát hành văn bằng.

### Bài 4. Đối chiếu toàn bộ danh sách An Phú

Dùng đúng tình huống An Phú ở mục 7:

1. Lập danh sách thêm, rời nhóm đủ điều kiện, giữ nguyên và chờ xác minh từ D1 sang D2.
2. Nêu dữ liệu nguồn tối thiểu phải truy vết ở SV01 và SV02; giải thích vì sao không chỉ sửa ô tổng tín chỉ.
3. Tính lại GPA SV03 và giải thích mẫu số 114 thay vì 120.
4. Ngày 02/07, SV04 nộp chứng chỉ mới được cấp ngày 02/07. Có được tự đưa vào đợt chốt 30/06 không?
5. Nếu D1 đã được phê duyệt và gắn với quyết định công nhận, bước nào của luồng phải thay đổi?
6. Trước khi duyệt D2, xuất hiện một quyết định thay đổi kết quả học lại của SV03. Có thể tiếp tục duyệt bản tính đã có không?

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.** Đây là sai bản sao tổng hợp, không phải nguồn điểm sai. Giữ nguyên điểm nguồn đúng; sửa cách lấy hoặc đồng bộ nguồn và lập bản đánh giá mới cho AP-A01, so với D-A. Truy vết đúng người học, HP-BB401, lớp học phần/kỳ học, DK-A01, T-A01, phiên bản nguồn, mốc hiệu lực và chấp thuận tiếp nhận muộn. Kết quả đề nghị là đủ: 120 = 96 + 24, GPA 2,20 và các điều kiện khác đã đạt. Bản mới vẫn phải kiểm tra/phê duyệt trước sử dụng; không tạo thêm điểm hoặc cộng thêm một lần 3 tín chỉ vào nguồn vốn đã đủ 120.

**Bài 2.**

| Hồ sơ | Phân loại và căn cứ | Xử lý trong đợt chốt 30/06 |
|---|---|---|
| B01 | Kết quả cuối có hiệu lực 29/06, ghi nhận muộn; đã được phép tiếp nhận điều chỉnh | Dùng nguồn đã xác minh để tính lại 120 = 96 + 24; đủ theo các dữ kiện đã cho, trình danh sách điều chỉnh |
| B02 | Thành tích mới hiệu lực 02/07, không phải sửa kết quả đã có trước chốt | Không tự đưa vào đợt cũ; tại mốc đợt cũ vẫn 117 và thiếu bắt buộc, nên chưa đủ; xử lý đợt sau hoặc cơ chế khác nếu được cho phép |

Ngày nhập 02/07 giống nhau không làm hai hồ sơ có cùng bản chất. Không sửa ngày hiệu lực của B02 để hợp thức hóa.

**Bài 3.** (1) Giữ D-C, QD-C01 và R21 cùng bằng chứng phát hiện; khoanh vùng AP-C01, chuyển cảnh báo cho đầu mối được phân quyền về phần cấp văn bằng có liên quan. (2) S22 khác S21 nên không trình duyệt R21 như bản tính còn mới; yêu cầu chủ nguồn xác minh kết quả học lại và thời điểm hiệu lực. (3) Tính lại trên bộ nguồn được chấp nhận với đúng chương trình, mốc và chính sách, tránh tích lũy trùng; chưa đủ dữ kiện thì giữ hồ sơ điều chỉnh chờ xác minh, không đoán AP-C01 đủ hay thiếu. (4) Trình kết quả và chênh lệch qua luồng điều chỉnh chính thức của quyết định; QD-C01 không tự mất hiệu lực vì R21 tính thiếu tín chỉ. (5) Sau kết luận có thẩm quyền, phối hợp xử lý đúng bản danh sách, quyết định và dữ liệu đã chuyển, nhận xác nhận từ nơi cấp văn bằng. Chỉ đóng khi lịch sử còn đủ, kết luận đã được áp dụng đúng phạm vi và các đầu ra bị tác động đã được xử lý hoặc có kết luận chính thức về phần còn lại.

**Bài 4.** Đối chiếu sáu yêu cầu của tình huống An Phú:

1. Thêm SV01, SV03; SV02 chuyển không đủ; SV04 chuyển chờ xác minh; SV05 giữ đủ. Tập đủ điều kiện có ba người nhưng không cùng thành viên như D1.
2. SV01 cần người học, lần đăng ký, lớp học phần, lần thi, quyết định phúc khảo và kết quả cuối được chấp nhận. SV02 cần cả kết quả học tại trường, quyết định công nhận và ánh xạ nhóm TC-E11 của CT-CNTT-K22 1.3. Sửa tổng mà không sửa nguồn/ánh xạ sẽ làm lần chạy sau sai lại.
3. Phần tăng là 1,50 điểm có trọng số; GPA mới là 228 / 114 = 2,00. Sáu tín chỉ công nhận không tham gia GPA theo chính sách giả định.
4. Không tự đưa vào. Đây là thành tích có hiệu lực sau mốc chốt, khác với hồ sơ cũ bị ghi nhận sai. Phải xử lý theo đợt sau hoặc cơ chế bổ sung được cơ sở cho phép và phê duyệt.
5. Vẫn xác minh nguồn và tính lại, nhưng kết quả mới chỉ là căn cứ mở luồng điều chỉnh chính thức. Không thay quyết định hay phụ lục đã duyệt bằng thao tác cập nhật danh sách.
6. Phải đánh giá ảnh hưởng của nguồn mới và tính lại nếu liên quan. D2 không còn đủ căn cứ để duyệt nếu đang dựa trên kết quả cũ của SV03.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tổng số người đủ điều kiện không đổi vẫn có thể phản ánh sai lệch nghiêm trọng?
2. Khi nguồn chính thức đã đúng nhưng danh sách dùng dữ liệu cũ, đơn vị nào cần sửa gì?
3. Vì sao phải giữ cả ngày hiệu lực nghiệp vụ và ngày ghi nhận dữ liệu?
4. Tại sao một học phần đã đạt và quyết định công nhận cùng nhóm không được tự cộng hai lần?
5. Kết quả kiểm tra mới không đủ điều kiện có tự làm quyết định công nhận cũ hết hiệu lực không? Vì sao?
6. Đã gửi bản thay thế thành công thì còn cần bằng chứng gì để đóng hồ sơ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Số đếm không phản ánh thành viên. Có thể có người bị loại hoặc thêm sai dù tổng giữ nguyên; cần so theo định danh, điều kiện và lý do chuyển nhóm.
2. Người sở hữu luồng tổng hợp sửa cách lấy hoặc ánh xạ nguồn đã được xác nhận, rồi tính lại và trình duyệt bản xét. Không bắt chủ nguồn sửa lại điểm vốn đúng hoặc tạo điểm ngoại lệ để che lỗi bản sao.
3. Ngày hiệu lực xác định nguồn có đáp ứng mốc xét không, còn ngày ghi nhận cho biết hệ thống nhận chứng cứ lúc nào. Tách hai ngày mới phân biệt sửa lỗi cũ với thành tích mới và giải thích được vì sao bản xét cũ đã sai.
4. Cùng một yêu cầu chương trình chỉ được hoàn thành theo quy tắc phân bổ đã duyệt. Cộng cả hai tạo tín chỉ ảo; cần giữ lịch sử nguồn nhưng chỉ tính phần hợp lệ vào đúng nhóm, theo chương trình áp dụng.
5. Không. Kết quả tính lại là căn cứ để xử lý; hiệu lực quyết định thuộc luồng có thẩm quyền. Hệ thống phải giữ hai trục trạng thái và lịch sử thay vì tự xóa hoặc thay văn bản đã ban hành.
6. Cần xác nhận nơi nhận đã dùng đúng phiên bản và xử lý từng đầu ra bị ảnh hưởng, hoặc có kết luận chính thức về phần chưa xử lý. Biên nhận gửi tệp chỉ chứng minh việc gửi, chưa chứng minh bản cũ không còn được dùng.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Xác định bản đang dùng là dự thảo, đã duyệt hay đã gắn với quyết định và đầu ra cấp văn bằng.
- [ ] Khóa đúng cơ sở, khóa tuyển sinh, chương trình, phiên bản chính sách và mốc xét.
- [ ] Phân loại sai bản sao, sai nguồn, sai ánh xạ, thiếu chứng cứ hay thành tích mới sau mốc.
- [ ] Truy vết đúng người học, học phần, lớp học phần, kỳ học, lần đăng ký và lần thi liên quan.
- [ ] Có nguồn hợp lệ, ngày hiệu lực và chấp thuận tiếp nhận điều chỉnh muộn nếu cần.
- [ ] Đánh giá toàn bộ điều kiện của hồ sơ bị ảnh hưởng, mở rộng phạm vi khi nguyên nhân dùng chung.
- [ ] Phân bổ đúng tín chỉ bắt buộc/tự chọn, tránh cộng trùng và dùng đúng mẫu số GPA.
- [ ] So chênh lệch theo từng người và điều kiện, đối soát không mất thành viên trong tập ứng viên.
- [ ] Giữ riêng không đủ điều kiện với chờ xác minh và không đánh đồng kết quả tính với hiệu lực quyết định.
- [ ] Chặn sử dụng bản tính lỗi thời khi nguồn hoặc mốc đổi trước lúc phê duyệt.
- [ ] Kích hoạt đúng bản được duyệt, giữ lịch sử, phân quyền và thông báo không lộ dữ liệu người khác.
- [ ] Xác nhận xử lý các đầu ra đã dùng bản cũ trước khi đóng hồ sơ hoặc ghi nhận kết luận phần còn mở.

## 12. Những điểm cần giữ

- Sửa ở nguồn có thẩm quyền rồi tính lại, không sửa danh sách để che sai lệch.
- Khóa đúng cơ sở, khóa học, chương trình, chính sách, mốc chốt và phiên bản dữ liệu.
- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi để không sửa nhầm hoặc cộng trùng.
- Tính lại toàn bộ điều kiện của hồ sơ bị ảnh hưởng và mở rộng phạm vi khi nguyên nhân là lỗi dùng chung.
- So sánh theo người học và điều kiện, không chỉ so tổng số người.
- Giữ riêng trạng thái đủ điều kiện, trạng thái xác minh và hiệu lực của quyết định công nhận.
- Chỉ đóng điều chỉnh khi bản mới được duyệt đúng thẩm quyền, lịch sử còn truy vết và các đầu ra liên quan đã được xử lý.

## Tài liệu tham khảo

Các nguồn giúp tra cứu căn cứ đào tạo, quản lý đầu ra và dấu vết dữ liệu. AP-DH-2026.1, các ngưỡng, mốc và quyền xử lý ở tình huống là giả định riêng; khi áp dụng thực tế phải đối chiếu văn bản sửa đổi, chuyển tiếp và quy chế của cơ sở cho đúng khóa, không lấy bài học thay quyết định có thẩm quyền.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra khung đào tạo, đánh giá, công nhận kết quả và tốt nghiệp để xác định điều kiện nào cần tính lại, cùng phạm vi quy chế của cơ sở áp dụng cho hồ sơ. [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **Bộ Giáo dục và Đào tạo, Thông tư 10/2026/TT-BGDĐT, Quy chế văn bằng, chứng chỉ của hệ thống giáo dục quốc dân.** Tra quy trình, hồ sơ và thẩm quyền liên quan văn bằng, chứng chỉ khi sai lệch danh sách đã tác động tới đầu ra chính thức; không suy từ sửa dữ liệu sang tự thay hoặc thu hồi văn bằng. [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=217140&pageid=27160).
3. **W3C, PROV-Overview, tổng quan họ tài liệu PROV.** Tra cách mô tả nguồn gốc dữ liệu, hoạt động tạo dữ liệu, người chịu trách nhiệm và quan hệ phiên bản; dùng để phân tích dấu vết D1/D2 và các bản nguồn, không thay thế quy định học vụ. [Tài liệu W3C](https://www.w3.org/TR/prov-overview/).

