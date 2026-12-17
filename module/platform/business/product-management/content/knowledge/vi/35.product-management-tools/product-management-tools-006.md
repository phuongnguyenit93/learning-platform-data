# Lưu phiên bản PRD cùng lý do thay đổi và người duyệt trên Confluence

> **Trọng tâm bài học:** lưu được đúng mốc PRD, lý do thay đổi và bằng chứng người có trách nhiệm đã xem xét mốc đó. **Nguyên tắc cốt lõi:** xuất bản trang, lịch sử sửa và nhãn trạng thái không tự thay thế phê duyệt nghiệp vụ; chỉ bàn giao khi đúng phạm vi và phép đo đã được xác nhận.

## Mục tiêu học tập

- Phân biệt phiên bản nghiệp vụ, phiên bản trang, trạng thái nội dung và hồ sơ phê duyệt bằng ví dụ cụ thể.
- Thiết kế hồ sơ liên kết yêu cầu, bằng chứng, lý do thay đổi và một nguồn quản lý tiến độ duy nhất.
- Sửa PRD Q01 dựa trên mã nguồn, giữ ràng buộc cấp thưởng và khả năng tiếp cận khi xử lý ngoại lệ.
- Viết nhật ký thay đổi có trước/sau, tác động và người quyết định cho đúng mốc nội dung.
- Kiểm tra điều kiện bàn giao, phát hiện thay đổi cần duyệt lại và ghi đúng tình trạng chờ khi thiếu xác nhận.

Một PRD có thể rất dễ tìm nhưng vẫn không dùng được để triển khai: đường dẫn đang trỏ tới nội dung mới nhất, người phát triển đã đọc bản cũ, còn dòng “đã duyệt” không cho biết ai duyệt phần nào. Giá trị của Confluence trong quản lý sản phẩm không chỉ là lưu văn bản. Đó là giúp đội ngũ lần ngược từ một quyết định về đúng yêu cầu, bằng chứng, lý do thay đổi và người chịu trách nhiệm.

Bài học này hướng dẫn xây hồ sơ PRD có thể truy vết trong quy trình PRODUCT_MANAGEMENT: từ xác định vấn đề, kiểm chứng giả thuyết đến chốt phạm vi, bàn giao triển khai và điều chỉnh bằng số liệu. Bài dùng Confluence Cloud; tên nút và tính năng có thể khác theo gói, cấu hình và giao diện của từng tổ chức. Các mã trang, mã việc, phiên bản và vai trò trong ví dụ là mô phỏng, không phải hồ sơ đã được tạo hoặc phê duyệt trên một hệ thống thật.

## 1. Ba câu hỏi mà một hồ sơ PRD phải trả lời

**PRD (Product Requirements Document)** là tài liệu yêu cầu sản phẩm, nêu vấn đề cần giải quyết, kết quả mong muốn, phạm vi, hành vi cần có, cách đo và các ràng buộc. PRD không thay thế thiết kế chi tiết, kế hoạch kiểm thử hay bảng trạng thái giao việc.

Khi có người hỏi “đội đang làm theo bản nào?”, hồ sơ cần trả lời đồng thời:

1. **Bản nội dung nào?** Ví dụ mã PRD `PRD-Q01`, phiên bản nghiệp vụ `0.3`, liên kết tới phiên bản trang cụ thể.
2. **Vì sao bản này khác bản trước?** Có thay đổi gì, bằng chứng nào dẫn đến thay đổi, và điều gì bị ảnh hưởng?
3. **Ai đã chấp thuận điều gì?** Người duyệt, vai trò, phạm vi trách nhiệm, thời điểm, kết quả và bằng chứng quyết định.

### Phân biệt các lớp thông tin

| Lớp | Trả lời câu hỏi | Không tự chứng minh được điều gì? |
|---|---|---|
| Bản nháp và việc xuất bản trang | Nội dung nào đang được soạn hoặc được công bố cho người có quyền? | Không tự chứng minh nội dung đã qua thẩm định |
| Lịch sử phiên bản trang | Nội dung trang thay đổi ra sao qua các lần cập nhật? | Người sửa/xuất bản không mặc nhiên là người duyệt |
| Phiên bản nghiệp vụ của PRD | Đội gọi mốc yêu cầu này là gì, ví dụ `0.3`? | Không phải số phiên bản trang do Confluence quản lý |
| Nhật ký thay đổi | Đã đổi gì và vì sao? | Một dòng lý do do tác giả viết không phải quyết định của người duyệt |
| Hồ sơ phê duyệt | Ai chấp thuận đúng bản nào, phạm vi nào, còn điều kiện gì? | Duyệt phạm vi không đồng nghĩa xác nhận số liệu hay cho phép phát hành |
| Việc triển khai | Ai làm gì, tiến độ ở đâu? | Trạng thái hoàn thành việc không chứng minh PRD đã được phê duyệt |

Có thể có nhiều lần sửa câu chữ trên cùng một phiên bản nghiệp vụ. Ngược lại, một thay đổi ngắn về mẫu số chỉ số có thể quan trọng hơn hàng chục thay đổi định dạng. Vì vậy không dùng số lần sửa trang để suy ra mức độ quan trọng hoặc mức sẵn sàng triển khai.

## 2. Chọn cơ chế Confluence đúng với nhu cầu

### Trang có mốc xuất bản, không chỉ tài liệu cộng tác trực tiếp

Confluence Cloud phân biệt **page** và **live doc**: page có bản nháp và các mốc Publish/Update; live doc hiển thị sửa đổi trực tiếp, không cần xuất bản. Với PRD cần chốt mốc, bài này chọn page. Khi xuất bản/cập nhật, có thể thêm **version comment** để tóm tắt thay đổi; đó không phải phiếu duyệt. [Tài liệu Atlassian về tạo, cập nhật nội dung](https://support.atlassian.com/confluence-cloud/docs/create-edit-and-publish-a-page/).

Đội cần tự quy định thế nào là “bản đang soạn”, “bản chờ duyệt” và “bản được dùng cho triển khai”. Đây là quy ước quản trị sản phẩm, không phải cứ đặt tên trạng thái là công cụ sẽ tự thực thi đầy đủ quy trình.

**Content status** dùng để truyền đạt tình trạng nội dung; người có quyền sửa có thể đặt trạng thái theo cấu hình của space. Một nhãn tự đặt “Đã duyệt” không thay thế hồ sơ phê duyệt. [Tài liệu Atlassian về content status](https://support.atlassian.com/confluence-cloud/docs/add-a-status-to-your-page-or-blog/).

### Có hoặc không có Confluence Approvals

Theo tài liệu Atlassian, **Confluence Approvals** có trên Premium/Enterprise, chỉ hỗ trợ page. Dùng **Start approval** để chọn người duyệt; họ chọn **Approve** hoặc **Request changes**. Nội dung bị khóa sửa/xuất bản trong vòng duyệt; xem lịch sử ở **Approval Activity**. Chỉ khi tất cả người duyệt chấp thuận, trạng thái mới thành **Approved**; sửa tiếp phải qua vòng duyệt riêng để giữ trạng thái này. Quản trị space có thể bật **Require approval before publishing**, không phải mọi space đều chặn xuất bản. [Hướng dẫn Confluence Approvals](https://support.atlassian.com/confluence-cloud/docs/request-and-manage-approvals-in-confluence/).

Nếu môi trường học không có cơ chế đó, áp dụng hồ sơ duyệt thủ công được đội thống nhất: người duyệt tự xác nhận bản cố định, phạm vi và kết quả, rồi lưu liên kết bằng chứng. Không gọi bảng theo dõi này là workflow tự động hoặc tuyên bố nó tự ngăn người khác xuất bản.

Cơ chế nào cũng cần phân biệt **quyền thao tác** với **thẩm quyền quyết định**. Một thành viên có thể có quyền sửa tài liệu nhưng không được tổ chức giao quyền chốt phạm vi sản phẩm. Người được chỉ định phê duyệt số liệu cũng không mặc nhiên được duyệt toàn bộ trải nghiệm.

## 3. Thiết kế một hồ sơ gọn nhưng truy vết được

### Một nguồn yêu cầu, một nơi quản lý tiến độ

Một cấu trúc đề xuất cho đội nhỏ:

```text
Hồ sơ Q01 trong Confluence
├── PRD-Q01: yêu cầu hiện hành và lịch sử nội dung
├── Nhật ký quyết định: lý do, mốc PRD, kết quả duyệt và bằng chứng
└── Liên kết: nghiên cứu, thiết kế, đặc tả đo và việc triển khai

Jira Product Discovery: ý tưởng và bằng chứng khám phá
Jira: nguồn duy nhất quản lý trạng thái giao việc trong ví dụ này
Linear: bản mô phỏng thay thế, không là bảng tiến độ song song
```

Đây là cấu trúc tổ chức tài liệu đề xuất, không yêu cầu tạo nhiều bản PRD giống nhau. Nếu đội dùng Linear làm nguồn giao việc thật thì thay Jira bằng Linear trong quy ước; không duy trì hai trạng thái “đang làm” độc lập cho cùng một việc.

Trong tình huống học, ý tưởng về trạng thái nhận thưởng nằm trong Jira Product Discovery, có liên kết tới bằng chứng và một việc triển khai trên Jira. Confluence lưu yêu cầu và quyết định. Bản mô phỏng Linear chỉ để so sánh cách mô tả cùng công việc. Việc duyệt PRD không được “đồng bộ” bằng cách tự tay đặt mọi công cụ thành “Approved”.

### Phần đầu PRD nên có gì?

| Trường | Ví dụ mô phỏng | Mục đích |
|---|---|---|
| Mã và tên | `PRD-Q01` – Trạng thái nhận thưởng sau gián đoạn | Nhận diện ổn định, không phụ thuộc tên tệp đính kèm |
| Chủ tài liệu | Một thành viên được chỉ định, vai trò PM | Có người tiếp nhận câu hỏi và yêu cầu đổi |
| Phiên bản nghiệp vụ | `0.3` | Mốc nội dung do đội quy định |
| Tình trạng nghiệp vụ | Chờ duyệt | Không nhầm với việc trang đã xuất bản |
| Bản được phép triển khai | Chưa có; hoặc liên kết hồ sơ duyệt hợp lệ | Đội không mặc định lấy nội dung mới nhất |
| Người duyệt phạm vi | Người được giao vai trò Product Manager | Chốt vấn đề, giải pháp và phạm vi |
| Người xác nhận phép đo | Người phụ trách phân tích | Xác nhận định nghĩa sự kiện, mẫu số, cửa sổ đo |
| Tham chiếu | Ý tưởng, việc triển khai, thiết kế, đặc tả đo | Lần được sang các đầu việc liên quan |
| Câu hỏi chưa chốt | Ngưỡng mục tiêu, dữ liệu cần bổ sung, phụ thuộc | Không biến khoảng trống thành cam kết |

Không để ô người duyệt chỉ có chức danh chung khi bàn giao thật. Cần danh tính tài khoản hoặc người cụ thể được tổ chức phân công. Không tự điền tên giả rồi xem đó là xác nhận.

### Hai loại phiên bản cần ánh xạ rõ

Có thể dùng quy ước nội bộ sau, không coi đây là chuẩn bắt buộc của Confluence:

- `0.x`: các ứng viên yêu cầu chưa có mốc chấp thuận dùng cho triển khai.
- `1.0`: mốc yêu cầu đầu tiên được duyệt theo quy trình của đội.
- `1.1`: thay đổi có ảnh hưởng đến yêu cầu hoặc cách đo, cần xem xét lại phạm vi duyệt.
- Sửa chính tả không làm đổi nghĩa: ghi lại nhưng có thể giữ mã nghiệp vụ nếu chính sách đội cho phép.

Một dòng ánh xạ minh họa:

```text
PRD: PRD-Q01
Bản nội dung đã xem xét: 0.3
Mốc trang Confluence: v7 (số minh họa, phải lấy từ hệ thống thật)
Liên kết: [liên kết mở đúng phiên bản đã xem xét]
Hồ sơ quyết định: DEC-Q01-03
Kết quả: Chờ duyệt, chưa có bằng chứng chấp thuận
```

Không đoán trước rằng lần xuất bản tiếp theo chắc chắn là v7. Sau thao tác, kiểm tra số thực tế rồi hoàn tất ánh xạ. Đường dẫn trang thông thường có thể mở nội dung hiện hành; người nhận phải kiểm tra nó đang mở đúng mốc được viện dẫn, không chỉ kiểm tra “link có mở được”.

## 4. Viết lý do thay đổi để người sau hiểu được quyết định

Một bản so sánh nội dung cho biết chữ nào đổi. Nhật ký quyết định phải giải thích **tại sao đội đổi hướng**. “Cập nhật theo góp ý” hoặc “cải thiện UX” không đủ để đánh giá lại quyết định sau này.

Dùng một bản ghi cho một quyết định có ý nghĩa:

| Thành phần | Cần ghi |
|---|---|
| Mã thay đổi và mốc liên quan | Bản trước, bản đề nghị, mục yêu cầu bị sửa |
| Trước → sau | Mô tả ngắn nhưng cụ thể về hành vi hoặc quy tắc đo |
| Lý do và nguồn | Mã bằng chứng, liên kết hợp lệ, giới hạn suy luận |
| Phương án đã cân nhắc | Lựa chọn khác và lý do chưa chọn |
| Tác động | Thiết kế, kiểm thử, dữ liệu, ước lượng, lịch và phụ thuộc nào cần xem lại |
| Người đề xuất và người duyệt | Không nhập chung thành “người phụ trách” |
| Quyết định | Chấp thuận, yêu cầu sửa, từ chối hoặc chờ bổ sung |
| Thời điểm và điều kiện | Ghi múi giờ; điều kiện chưa đạt thì chưa qua cổng bàn giao |
| Bằng chứng xác nhận | Liên kết hồ sơ duyệt hoặc xác nhận do chính người có trách nhiệm đưa ra |

### Mẫu bản ghi có thể tái sử dụng

```text
Mã: DEC-Q01-03
Tài liệu: PRD-Q01 / bản nội dung 0.3 / [mốc trang cụ thể]
Đề xuất: Bỏ yêu cầu hộp thoại bắt buộc; bổ sung xác nhận trong màn chơi,
         khả năng xem lại sau gián đoạn và yêu cầu thông báo trạng thái.
Lý do: PV02 cần kiểm tra vàng; PV03 không muốn thêm bước đóng hộp thoại;
       PV04 cần xem lại; PV05 nêu khoảng trống phản hồi với trình đọc màn hình.
Giới hạn: Chưa chứng minh một thiết kế đáp ứng tất cả người dùng.
Tác động: Cập nhật luồng Figma, điều kiện chấp nhận và phạm vi kiểm thử.
Người đề xuất: [người cụ thể]
Duyệt phạm vi: [PM cụ thể] / Chờ duyệt / [thời điểm khi có quyết định]
Xác nhận phép đo: [người phân tích cụ thể] / Chờ xác nhận
Bằng chứng quyết định: Chưa có
Nguồn trạng thái giao việc: Jira / [mã việc thật khi tạo]
```

Một người tổng hợp có thể điền đề xuất và lý do, nhưng không được tự ghi “PM đã duyệt” chỉ vì đã gửi yêu cầu. Chỉ ghi thời điểm chấp thuận sau khi có xác nhận thực tế. “Đã gửi”, “đã xem” và “đã đồng ý” là ba tình trạng khác nhau.

## 5. Sản phẩm mẫu: hồ sơ PRD Q01 có thể truy vết

### Dữ kiện dùng trong bài

Mã tình huống: **`nghien-cuu-va-do-luong-q01`**. Hành Trình Sao thử cách hiển thị trạng thái sau khi mất phản hồi. Trong mùa **M01**, mỗi tài khoản đủ điều kiện chỉ nhận **Q01 một lần, trị giá 100 vàng**. Dữ liệu là giả lập. Mẫu năm tài khoản thử cách đo độc lập với hai đợt thử nghiệm ra mắt; không gộp chúng để khẳng định hiệu quả.

Các câu phỏng vấn đã ẩn danh:

| Mã | Hoàn cảnh | Câu gốc |
|---|---|---|
| PV01 | Kết nối bị ngắt | “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.” |
| PV02 | Vừa thắng trận | “Tôi muốn xem số vàng đã cộng trước khi thoát màn.” |
| PV03 | Chơi các trận liên tiếp | “Tôi muốn vào trận kế tiếp ngay, đừng bắt tôi đóng thêm một hộp thoại.” |
| PV04 | Mở lại ứng dụng sau khi mất mạng | “Tôi cần chỗ xem lại lần nhận gần nhất.” |
| PV05 | Dùng trình đọc màn hình | “Tôi nghe thấy chữ đang chờ, sau đó chẳng nghe gì nữa.” |

Bằng chứng **GD01**, do người rà soát giữ để kiểm tra riêng, cho biết hai yêu cầu của P01 cho cùng Q01 trỏ tới **một** bút toán cộng 100 vàng. **Không có khóa nối** người trả lời phỏng vấn với P01. Chỉ các câu đã ẩn danh và mã PV được phép đưa vào thử công cụ AI. Không đưa GD01, mã tài khoản, bản ghi âm, tên hoặc địa chỉ liên hệ vào đầu vào AI; không đưa liên kết cho phép AI truy xuất gián tiếp các dữ liệu bị loại.

Bản tóm tắt AI đang cần kiểm tra có bốn lỗi: khẳng định cả năm người muốn hộp thoại bắt buộc; gán cho PV02 câu “Tôi bị trừ mất vàng”; nói GD01 xác nhận cộng hai lần cho người trả lời PV01; và đề xuất bỏ thông báo âm thanh. PRD do AI đề xuất chỉ ghi: “Khi thành công thì hiện hộp thoại, mục tiêu là phản hồi nhanh hơn.” Đây là **đầu vào cần sửa**, không phải kết luận nghiên cứu hay yêu cầu đã duyệt.

### Đối chiếu trước khi viết lịch sử quyết định

| Nhận định cần kiểm tra | Kết luận người rà soát nên ghi | Hệ quả với PRD |
|---|---|---|
| Tất cả đều muốn hộp thoại bắt buộc | Không có nguồn; PV03 còn nêu rõ không muốn thêm bước đóng | Không đóng cứng nhu cầu thành một loại giao diện |
| PV02 nói bị trừ vàng | Không đúng câu gốc | Xóa trích dẫn bịa; dẫn lại nhu cầu kiểm tra số vàng đã cộng |
| GD01 chứng minh cộng hai lần và nối với PV01 | Sai cả nội dung bằng chứng lẫn quan hệ định danh | Không dùng làm căn cứ công bố lỗi cấp trùng hay quy kết cho PV01 |
| Có thể bỏ thông báo âm thanh | Không được hỗ trợ; PV05 nêu vấn đề nghe trạng thái chưa đầy đủ | Giữ yêu cầu phản hồi bằng trình đọc màn hình và kiểm thử trên ứng dụng |

Một lỗi trong tóm tắt AI không trở thành bằng chứng chỉ vì được đưa vào trang Confluence có lịch sử phiên bản. Nhật ký cần giữ dấu vết **AI đề xuất gì, con người sửa gì và dựa vào mã nào**, thay vì xóa sạch nguồn gốc rồi để người đọc tưởng PRD luôn đúng.

### Bản nội dung đề nghị thay thế

**Vấn đề:** sau gián đoạn, người chơi có thể không biết trạng thái nhận Q01, khó kiểm tra kết quả hoặc mất phản hồi khi dùng trình đọc màn hình. Các câu PV cho thấy nhu cầu khác nhau, chưa chứng minh mức phổ biến trong toàn bộ tập người chơi.

**Giả thuyết cần kiểm chứng:** xác nhận ngay trong màn chơi, kết hợp khả năng xem lại sau gián đoạn, có thể giúp người chơi hiểu kết quả mà không buộc mọi người phải đóng thêm hộp thoại. Đây là hướng thiết kế để thử, chưa phải giải pháp được người dùng hoặc PM xác nhận.

**Phạm vi đề nghị:**

- Hiển thị rõ đang xử lý, đã nhận và tình trạng chưa xác định khi chưa có xác nhận đáng tin cậy.
- Người chơi có thể xem kết quả nhận gần nhất sau khi quay lại ứng dụng.
- Hỗ trợ thông báo trạng thái cho người dùng trình đọc màn hình, không chỉ đổi màu hoặc nội dung nhìn thấy.
- Giữ ràng buộc mỗi tài khoản đủ điều kiện nhận Q01 đúng một lần trong M01, trị giá 100 vàng. Nhấn lại không được biến thành yêu cầu nhận thêm một phần thưởng khác.

**Ngoài phạm vi của đề nghị này:** đổi giá trị Q01, mở rộng số lần nhận trong M01, hoặc kết luận hệ thống đã cấp trùng cho một người phỏng vấn. Không dùng ràng buộc cấp thưởng đúng làm thứ có thể cắt bỏ để giảm công sức giao diện.

### Điều kiện chấp nhận đưa vào mốc PRD chờ duyệt

| Mã | Tình huống | Kết quả cần kiểm tra |
|---|---|---|
| AC01 | Người chơi mất phản hồi rồi nhấn lại | Luồng xử lý vẫn quy về cùng quyền nhận Q01; khi xác nhận đã nhận, giao diện không mời nhận thêm. Kiểm tra riêng dữ liệu cấp thưởng để bảo đảm đúng một lần, không chỉ xem thông báo |
| AC02 | Ứng dụng đóng trước khi người chơi thấy kết quả rồi mở lại | Người chơi có đường tra cứu lần nhận gần nhất và trạng thái phù hợp với kết quả đã được xác nhận; chưa rõ kết quả thì không báo thành công giả |
| AC03 | Trình đọc màn hình đã đọc trạng thái đang chờ, sau đó trạng thái kết thúc | Trạng thái mới được thông báo theo đặc tả tiếp cận đã thống nhất; kiểm thử trên ứng dụng bằng trình đọc màn hình, không suy từ hình Figma |
| AC04 | Người chơi muốn tiếp tục trận kế tiếp | Không ép mọi người đóng thêm hộp thoại chỉ để tiếp tục; xác minh đường đi này trong thử nghiệm thiết kế |

Các điều kiện này là **đề xuất nội dung PRD**. Trước khi triển khai, nhóm thiết kế, kỹ thuật và kiểm thử phải làm rõ các trạng thái, điều kiện tái hiện và tiêu chí quan sát tương ứng; không xem bảng là bằng chứng kiểm thử đã chạy.

### Phần đo lường để người phân tích có thể duyệt

“Mục tiêu là phản hồi nhanh hơn” chưa xác định đo cái gì hoặc cho ai. Mốc PRD đề nghị cần mô tả ít nhất:

- **Đơn vị đếm:** tài khoản đủ điều kiện, loại trùng tài khoản trong phạm vi Q01/M01 đã thống nhất.
- **Mẫu số:** tài khoản có sự kiện `eligible` trong tập được xét.
- **Tử số:** tài khoản trong mẫu số có `confirmed` xuất hiện sau `eligible` và cách mốc đó tối đa 60 giây, tức `0 < Δt ≤ 60 giây`.
- **Thứ tự:** `eligible → confirmed`, cho phép sự kiện xen giữa; không bắt buộc `tap` vì ứng dụng có thể hiển thị lại kết quả cũ.
- **Thời gian:** dùng múi giờ địa phương UTC+7; xác nhận qua nửa đêm vẫn có thể đạt nếu đủ điều kiện trên. Không cắt cặp sự kiện chỉ vì hai ngày lịch khác nhau.
- **Chỉ số chính:** số tài khoản đạt chia số tài khoản đủ điều kiện. Ngưỡng mục tiêu sản phẩm và tiêu chí quyết định còn phải được chốt, không suy ra từ một mẫu thử phép đo.
- **Ràng buộc riêng:** cấp thưởng đúng và khả năng tiếp cận phải được xác minh riêng; tỷ lệ xác nhận cao không tự chứng minh hai điều này.

Phép đo trên dùng để xác nhận định nghĩa có thể triển khai và kiểm tra. Nó không tự biến thành bằng chứng thiết kế mới tốt hơn. Nếu thay đổi tử số, mẫu số hoặc cửa sổ thời gian, phải ghi đó là thay đổi phép đo, đánh giá lại khả năng so sánh và xin xác nhận lại, không gọi là “sửa câu chữ”.

### Đầu ra hoàn chỉnh của ca: gói ứng viên chờ duyệt

Đây là ca đầu-cuối từ bản AI có lỗi đến hồ sơ **sẵn sàng gửi xem xét**, không phải ca đã được phê duyệt. Nội dung vấn đề, giả thuyết, phạm vi, AC01–AC04 và phép đo ở trên hợp thành PRD `0.3`. Bảng sau hoàn tất phần truy vết của gói đó. Các mã `v6`, `v7`, `DISC-Q01`, `DEV-Q01` chỉ dùng trong mô phỏng; trong hệ thống thật phải thay bằng mốc và liên kết đã đọc lại, không tạo URL giả.

| Thành phần bàn giao để xem xét | Giá trị trong gói mẫu | Kết quả kiểm tra |
|---|---|---|
| Ứng viên nội dung | `PRD-Q01 / 0.3 / trang v7` gồm các phần và AC ở trên | Mốc cố định để người duyệt mở lại; không lấy trang hiện hành làm bằng chứng duyệt |
| Thay đổi nghiên cứu `CHG-Q01-01` | `0.2/v6 → 0.3/v7`: bỏ hộp thoại bắt buộc, xóa câu PV02 bịa và kết luận gán GD01 cho PV01 | Lý do: đối chiếu PV01–PV05 và kiểm tra riêng GD01; tác động: sửa lập luận và luồng Figma, giữ nhật ký AI sai/con người sửa |
| Thay đổi yêu cầu `CHG-Q01-02` | Câu “phản hồi nhanh hơn” → định nghĩa tài khoản, `eligible → confirmed`, `0 < Δt ≤ 60 giây`, UTC+7 và AC01–AC04 | Phải xác nhận lại đặc tả đo, kiểm thử ngoại lệ và trình đọc màn hình; chưa đặt ngưỡng sản phẩm |
| Nhật ký quyết định | `DEC-Q01-03` trỏ tới `0.3/v7`, hai mã thay đổi và nguồn liên quan | Người đề xuất khác người xác nhận; lưu rõ điều kiện chưa đạt |
| Phạm vi duyệt | PM: vấn đề/phạm vi/giải pháp; người phân tích: đơn vị, thứ tự, cửa sổ đo | Cả hai đang chờ phản hồi; chưa có tên, giờ duyệt hoặc chữ ký được bịa thêm |
| Liên kết công việc | `DISC-Q01 → PRD-Q01 0.3/v7 + DEC-Q01-03 → DEV-Q01` | Jira là nguồn trạng thái duy nhất; Linear chỉ là mô phỏng thay thế |
| Quyết định bàn giao hiện tại | **Chưa được chuyển cho đội phát triển** | Chờ hai xác nhận có bằng chứng, chốt ngưỡng/tiêu chí quyết định và làm rõ điều kiện kiểm thử còn mở |

Luồng thực hiện: người rà soát đối chiếu nguồn → tác giả sửa PRD và tạo hai bản ghi thay đổi → lưu mốc ứng viên → kiểm tra quyền và liên kết → gửi đúng người xem xét → giữ cổng bàn giao đóng cho đến khi có đủ xác nhận và điều kiện. Hồ sơ vẫn là đầu ra hoàn chỉnh dù kết quả duyệt đang chờ, vì nó không giả lập một quyết định chưa xảy ra.

**Ba quyết định thiết kế hồ sơ:**

1. **Tách mốc PRD khỏi kết quả duyệt:** yêu cầu ở `0.3/v7` được cố định, kết quả về sau ghi vào `DEC-Q01-03`. Cách này tránh sửa thân PRD chỉ để thêm người duyệt rồi vô tình tạo một mốc khác.
2. **Tách nguồn, nhận định và quyết định:** mã PV hỗ trợ nhu cầu, GD01 chỉ được người có quyền kiểm tra riêng; không có khóa nối nên không quy lỗi cho người phỏng vấn. Tác giả giữ dấu vết sửa nhận định AI mà không sao chép dữ liệu tài khoản vào hồ sơ chia sẻ.
3. **Tách trách nhiệm và nơi quản lý:** PM không được suy ra là đã duyệt từ xác nhận của người phân tích; Jira không cạnh tranh trạng thái với Linear. Nhờ vậy người triển khai biết cả bản được làm lẫn nơi kiểm tra tiến độ.

**Nhánh ngoại lệ:** nếu người phân tích yêu cầu thêm `tap` bắt buộc, không sửa âm thầm `0.3/v7`. Ghi đây là đề nghị đổi phép đo, tạo ứng viên mới và đối chiếu tác động; chỉ số cũ không còn so trực tiếp được. Nếu thiếu phản hồi của PM, giữ trạng thái chờ dù người phân tích đã xác nhận. Nếu space không có Approvals, dùng nhánh thủ công ở mục 6, không bỏ qua cổng nghiệp vụ.

## 6. Từ bản sửa đến quyết định có người chịu trách nhiệm

### Quy trình đề xuất của đội

```mermaid
flowchart TD
    A["Bằng chứng đã rà soát"] --> B["Ứng viên PRD và nhật ký thay đổi"]
    B --> C["Cố định mốc nội dung được xem xét"]
    C --> D["PM xem phạm vi và người phân tích xem phép đo"]
    D --> E{"Có yêu cầu sửa?"}
    E -->|Có| B
    E -->|Không| F{"Đủ hai xác nhận và điều kiện bàn giao?"}
    F -->|Chưa| G["Giữ chờ và bổ sung bằng chứng còn thiếu"]
    G --> D
    F -->|Đủ| H["Ghi quyết định gắn đúng mốc PRD"]
    H --> I["Liên kết việc triển khai tại một nơi duy nhất"]
```

Nếu có yêu cầu sửa, quay lại bước soạn ứng viên mới. Nếu có duyệt nhưng còn điều kiện chặn bàn giao, giữ việc ở trước cổng triển khai cho tới khi điều kiện được đáp ứng và ghi nhận. “Đồng ý hướng đi” không tương đương “đã đủ điều kiện giao phát triển”.

### Thao tác lưu mốc và đọc lại

1. Xác định ứng viên đang đề nghị duyệt, các mục thay đổi và người phải phản hồi. Đảm bảo không còn dữ liệu thô hoặc nhận định AI sai được trình bày như sự thật.
2. Lưu ứng viên theo cơ chế duyệt áp dụng tại space. Phần tóm tắt thay đổi nên có mã quyết định, ví dụ: `DEC-Q01-03: sửa căn cứ PV, bổ sung ngoại lệ và phép đo; chưa bàn giao`. Không dùng thông báo cập nhật thay xác nhận của người duyệt.
3. Đọc lại trang, kiểm tra liên kết nguồn, bản nội dung và tình trạng nghiệp vụ. Lưu ánh xạ mốc trang vào hồ sơ quyết định.
4. Để so sánh các mốc đã lưu, mở **More actions → Version history**, chọn hai phiên bản rồi **Compare selected versions**. Đọc nội dung khác biệt, không chỉ nhìn người cập nhật cuối. Khôi phục phiên bản cũ tạo một bản mới từ nội dung cũ, không xóa các bản ở giữa. [Hướng dẫn lịch sử và so sánh của Atlassian](https://support.atlassian.com/confluence-cloud/docs/create-edit-and-publish-a-page/).

**Nhánh có Approvals:** dùng cơ chế ở mục 2 và lưu tham chiếu vòng duyệt với ứng viên nội dung. Sau khi có kết quả, kiểm tra mốc trang cuối cùng tương ứng đúng nội dung được xem xét. Không thay nội dung giữa lúc duyệt rồi gán kết quả cũ cho nội dung mới.

**Nhánh duyệt thủ công:** lưu một mốc trang để người duyệt mở đúng bản đó, ghi rõ chưa được dùng cho triển khai. Yêu cầu từng người xác nhận chính xác bản, phạm vi và kết quả trong hồ sơ có thể truy về người xác nhận. Một bình luận chung “OK” không chỉ bản nào hoặc chỉ một xác nhận do tác giả tự chép lại là chưa đủ. Với nhánh này, trang có thể đã xuất bản để đọc nhưng vẫn chưa qua cổng duyệt nghiệp vụ.

### Mẫu bằng chứng xác nhận thủ công

Đây là **mẫu câu**, không phải xác nhận đã có trong tình huống:

```text
Người xác nhận: [tài khoản của người phụ trách phân tích]
Nội dung đã xem: PRD-Q01 / bản 0.3 / [liên kết mốc trang]
Phạm vi: định nghĩa chỉ số xác nhận trong 60 giây và đơn vị tài khoản
Kết quả: [Xác nhận / Yêu cầu sửa]
Điều kiện hoặc ngoại lệ còn lại: [ghi rõ]
Thời điểm: [YYYY-MM-DD HH:mm, UTC+7]
```

PM cần một xác nhận riêng về phạm vi sản phẩm. Không lấy câu xác nhận phép đo của người phân tích để suy ra PM đã chọn giải pháp hay đội được phép ra mắt.

### Tránh vòng lặp “ghi người duyệt lại làm đổi bản đã duyệt”

Nếu chèn quyết định duyệt vào chính thân PRD, trang có thể phát sinh một mốc nội dung khác với mốc người duyệt đã đọc. Để rõ ràng, có thể giữ PRD đã xem xét làm mốc cố định, còn kết quả duyệt ghi ở nhật ký quyết định liên kết tới mốc đó. Như vậy:

- Mốc yêu cầu được duyệt không bị thay chỉ để thêm tên người duyệt.
- Nhật ký có thể tiếp tục ghi thời điểm, liên kết và điều kiện thực hiện.
- Việc triển khai trỏ tới cả mốc yêu cầu và hồ sơ quyết định.

Nếu đội vẫn cập nhật phần hành chính trong PRD sau duyệt, phải nói rõ mốc trước và sau khác gì, chính sách nào cho phép, và xác nhận không đổi yêu cầu. Thay đổi thực chất phải có quyết định mới; không dùng nhãn “hành chính” để né duyệt.

## 7. Giữ hồ sơ đáng tin khi có thay đổi tiếp theo

### Khi nào cần đưa lại cho người duyệt?

| Thay đổi | Cách xử lý đề xuất |
|---|---|
| Sửa lỗi gõ không đổi nghĩa | Ghi lịch sử; theo chính sách sửa biên tập của đội |
| Đổi từ xác nhận trong màn chơi sang hộp thoại bắt buộc | Đánh giá lại trải nghiệm và phạm vi, dẫn lại PV02/PV03, đưa PM xem xét |
| Bỏ AC03 để giảm thời gian | Không tự cắt yêu cầu tiếp cận; ghi đề xuất, tác động và yêu cầu quyết định có trách nhiệm |
| Thêm `tap` thành bước bắt buộc của chỉ số chính | Xem là đổi định nghĩa phép đo; yêu cầu người phân tích xác nhận, không so trực tiếp với chỉ số cũ |
| GD01 bị đọc sai trong bản đã gửi | Ghi đính chính có nguồn, xác định bản chịu ảnh hưởng và thông báo người đang dùng bản đó |
| Quay lại nội dung cũ | Tạo hồ sơ quyết định quay lại, nêu lý do và đánh giá lại điều kiện hiện tại; không mặc định phục hồi cả hiệu lực phê duyệt cũ |

Tình trạng trong bảng là quy ước xử lý nghiệp vụ của đội, không mô tả hành vi tự động của một nhãn Confluence. Khi công cụ đang áp dụng cơ chế duyệt riêng, phải tuân thủ thêm các ràng buộc của cơ chế đó.

### Quyền truy cập và vệ sinh dữ liệu

Confluence có kiểm soát xem/sửa nội dung nhưng không hỗ trợ hạn chế truy cập nội dung trên gói Free như các gói có tính năng này. Kiểm tra cả đối tượng truy cập ở space và trang; đừng xem một liên kết khó đoán là biện pháp bảo mật. [Tài liệu Atlassian về quyền truy cập nội dung](https://support.atlassian.com/confluence-cloud/docs/add-or-remove-page-restrictions/).

Với hồ sơ Q01, nên áp dụng nguyên tắc tối thiểu cần thiết:

- PRD dùng câu ẩn danh và mã nguồn; bằng chứng vận hành để ở nơi người được phân quyền có thể đối chiếu, không sao chép dữ liệu tài khoản vào PRD chỉ cho tiện.
- Trước khi chia sẻ, kiểm tra lịch sử nội dung, bình luận, tệp đính kèm và quyền của tài liệu liên kết. Xóa dữ liệu nhạy cảm khỏi bản hiện hành không bảo đảm nó chưa từng xuất hiện ở các vị trí khác.
- Nếu môi trường không đáp ứng quyền cần có, không tải dữ liệu hạn chế lên rồi hy vọng sẽ khóa lại sau.
- Không xóa lịch sử để che việc sửa sai. Nếu phải xử lý dữ liệu nhạy cảm đã lộ, phối hợp người quản trị theo quy trình của tổ chức và ghi nhận phạm vi khắc phục.

### Một phép thử bàn giao trong hai phút

Nhờ người không tham gia soạn PRD mở việc triển khai rồi tìm:

1. Đúng mốc yêu cầu được phép làm, không phải chỉ trang mới nhất.
2. Lý do bỏ hộp thoại bắt buộc, cùng mã bằng chứng liên quan.
3. Ai duyệt phạm vi và ai xác nhận phép đo, mỗi người đã xác nhận điều gì.
4. Các điều kiện chặn bàn giao còn mở hoặc đã được giải quyết thế nào.
5. Nơi duy nhất theo dõi trạng thái giao việc.

Nếu người đó chỉ tìm được tên người sửa cuối hoặc một trạng thái màu xanh, hồ sơ chưa đạt mục tiêu truy vết.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi “Đã duyệt” vì tác giả vừa xuất bản trang | Nhầm quyền thao tác với thẩm quyền quyết định; đội phát triển có thể làm yêu cầu chưa được chốt | Sai: “Đã Update nên giao việc”. Đúng: ghi chờ duyệt, xác minh xác nhận của PM và người phân tích cho đúng mốc trước khi bàn giao |
| Chỉ gửi liên kết trang hiện hành, không ghi mốc đã xem | Nội dung tại cùng đường dẫn có thể đã đổi; người nhận không biết quyết định áp dụng cho bản nào | Ghi `PRD-Q01 / 0.3 / mốc trang thực tế`, mở lại mốc đó và liên kết hồ sơ quyết định; không đoán số trang tiếp theo |
| Nhật ký chỉ có “cải thiện UX theo góp ý” | Không thấy bằng chứng, phương án thay thế hoặc tác động nên không đánh giá lại được quyết định | Ghi trước/sau, PV02/PV03, lý do bỏ bước đóng bắt buộc, AC bị ảnh hưởng và ai cần xem xét; dùng một mã thay đổi truy được |
| Chép kết luận AI sai vào PRD rồi coi lịch sử là chứng nhận | Lưu vết không làm nội dung thành đúng; dễ gán lỗi cấp trùng cho người không có khóa nối | Đối chiếu bốn nhận định với PV/GD được phép kiểm tra, xóa câu PV02 bịa khỏi kết luận, ghi rõ phần AI đề xuất và phần con người sửa |
| Ghi tên PM hoặc “OK” như bằng chứng đầy đủ | Tên do tác giả nhập hoặc bình luận mơ hồ không xác định người xác nhận đã đọc mốc nào | Dùng xác nhận từ chính người có trách nhiệm, chỉ rõ mốc, phạm vi, kết quả, điều kiện, thời điểm và tham chiếu; thiếu thì giữ chờ |
| Thêm `tap` vào chỉ số hoặc bỏ AC03 nhưng vẫn viện quyết định cũ | Đổi phép đo làm mất khả năng so sánh; bỏ kiểm thử tiếp cận làm đổi phạm vi đã xem xét | Tạo ứng viên và bản ghi tác động mới, xin xác nhận lại đúng trách nhiệm; không gọi là sửa biên tập, không dùng tỷ lệ xác nhận thay kiểm chứng tiếp cận |
| Cho Jira và Linear cùng là tiến độ chính, hoặc chép dữ liệu tài khoản vào mọi trang | Tình trạng xung đột và phạm vi lộ dữ liệu tăng theo số bản sao | Chọn một nguồn trạng thái, để nơi còn lại là mô phỏng; PRD dùng mã ẩn danh, kiểm tra quyền cả lịch sử, bình luận, tệp và nguồn liên kết |

## Bài thực hành

Mỗi bài dưới đây có thể làm độc lập bằng văn bản mô phỏng, không cần truy cập tài khoản thật hay gửi yêu cầu cho người thật. Dùng dữ kiện gốc Q01 ở mục 5; các trạng thái bổ sung trong đề là giả định diễn tập, không phải quyết định đã xảy ra. Không đưa GD01 hay dữ liệu bị loại vào công cụ AI. Sản phẩm nộp cần thể hiện được PRD, bảng đối chiếu nguồn, phần AI đề xuất/con người sửa và hồ sơ quyết định khi đề yêu cầu, không tạo người duyệt giả.

### Bài 1. Nhận diện đúng mốc nội dung

**Đầu vào:** ứng viên `PRD-Q01 / 0.3` được lưu ở trang `v7`; tác giả vừa có `v8` sửa bố cục. Chưa có xác nhận PM hoặc người phân tích. Đường dẫn thông thường đang mở v8.

**Đầu ra:** viết phần đầu PRD có ít nhất sáu trường: mã, phiên bản nghiệp vụ, mốc đề nghị xem xét, tình trạng nghiệp vụ, người duyệt theo hai trách nhiệm và bản được phép triển khai. Thêm một quy tắc chọn liên kết để không tự gán đề nghị duyệt v7 sang v8.

### Bài 2. Chuyển đầu vào AI thành ứng viên có nguồn

**Đầu vào:** năm câu PV01–PV05, kết quả đối chiếu riêng GD01 và bản AI sai ở mục 5. PM chưa chọn giải pháp.

**Đầu ra:** lập bốn dòng đối chiếu nhận định sai → nguồn kiểm tra → câu sửa; soạn một khối PRD gồm vấn đề, giả thuyết, phạm vi/ngoài phạm vi và định nghĩa chỉ số 60 giây. Viết ba điều kiện chấp nhận cho nhấn lại, mở lại ứng dụng và trình đọc màn hình. Phân biệt việc cấp vàng đúng với việc người chơi biết kết quả.

### Bài 3. Giải thích thay đổi và chọn một nguồn tiến độ

**Đầu vào:** bản `0.2/v6` chứa câu AI “hộp thoại bắt buộc, phản hồi nhanh hơn”; ứng viên `0.3/v7` thay bằng xác nhận trong màn chơi, xem lại và phép đo ở mục 5. Jira đang ghi “Chờ duyệt PRD”, Linear mô phỏng lại ghi “Đang làm”.

**Đầu ra:** viết hai bản ghi: sửa căn cứ nghiên cứu và sửa yêu cầu/phép đo. Mỗi bản có trước/sau, nguồn, lý do, tác động, người cần quyết định và kết quả hiện tại. Vẽ chuỗi liên kết ý tưởng khám phá → PRD/mốc + nhật ký quyết định → việc triển khai, rồi chỉ định nguồn trạng thái duy nhất và xử lý mâu thuẫn Jira/Linear.

### Bài 4. Trang đã xuất bản nhưng chưa có xác nhận đủ nghĩa

**Đầu vào:** space thực hành không có Approvals; `0.3/v7` đã xuất bản. Nhật ký có dòng “đã gửi”; một người đọc bình luận “OK” không ghi phiên bản hay phạm vi; chưa có phản hồi PM và chưa có xác nhận phép đo.

**Đầu ra:** viết hai mẫu đề nghị xác nhận thủ công, một cho PM và một cho người phân tích, gắn đúng `0.3/v7`. Lập bảng bằng chứng còn thiếu, xác định tình trạng bàn giao và chỉ rõ trường nào chưa được điền giờ/chữ ký. Đây là bản nháp đề nghị, không phải xác nhận thay người duyệt.

### Bài 5. Diễn tập yêu cầu sửa phép đo

**Đầu vào:** mốc `0.3/v7` dùng `eligible → confirmed`, cho phép sự kiện xen giữa, `0 < Δt ≤ 60 giây` và không bắt buộc `tap`. Người phân tích đề nghị thêm `tap` bắt buộc; PM chưa phản hồi. Dữ kiện gốc: U03 đủ điều kiện lúc `2027-04-12 09:04:00`, được xác nhận lúc `09:05:00`, không có `tap`; giờ địa phương UTC+7.

**Đầu ra:** phân loại đây là sửa biên tập hay sửa thực chất; xác định U03 theo quy ước cũ và đề nghị mới. Viết tác động lên khả năng so sánh và chuỗi xử lý nếu nhóm đưa đề nghị vào ứng viên tiếp theo: mốc nào giữ nguyên, mốc nào tạo mới, ai phải xem lại, có được bàn giao ngay không. Không coi lời đề nghị của người phân tích là PM đã chọn đổi chỉ số.

### Bài 6. Nghiệm thu hồ sơ và kiểm tra truy vết

**Đầu vào:** việc `DEV-Q01` chỉ có liên kết trang hiện hành; tác giả tự ghi “PM đã duyệt” mà không có bằng chứng. Có đề nghị bỏ AC03 để giảm thời gian nhưng chưa được quyết định. Bảng tiến độ chính đã chọn Jira. Bản hiện hành đã xóa tên người phỏng vấn, song lịch sử và tệp đính kèm chưa được kiểm tra.

**Đầu ra:** lập bảng các điểm chặn cùng cách khắc phục và hồ sơ cần đọc lại. Soạn kịch bản kiểm tra hai phút gồm năm điểm truy vết cho người khác mở từ việc triển khai; nếu tự làm, ghi rõ là tự kiểm chứ không bịa một người đã nghiệm thu. Kết luận có được chuyển đội phát triển chưa và nêu điều kiện để đổi kết luận.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–6</summary>

**Bài 1.** Phần đầu có thể ghi: mã `PRD-Q01`; phiên bản nghiệp vụ `0.3`; mốc đề nghị xem xét `v7`; tình trạng “Chờ duyệt”; người cần xác nhận “PM phụ trách phạm vi và người phụ trách phân tích phép đo, chờ điền tài khoản thật trong thực hành thật”; bản được phép triển khai “Chưa có”. Liên kết phải mở đúng v7 kèm hồ sơ đề nghị, không chỉ mở trang hiện hành v8. Vì chưa ai xác nhận, thay đổi bố cục v8 không tự làm phát sinh hay kế thừa quyết định duyệt. Ghi rõ v8 khác gì; nếu chọn v8 làm ứng viên, thay đề nghị xem xét sang mốc mới một cách minh bạch.

**Bài 2.** Bốn dòng sửa cần cho ra: (1) không có bằng chứng tất cả muốn hộp thoại, PV03 còn phản đối thêm bước đóng; (2) PV02 muốn xem vàng đã cộng, không nói bị trừ; (3) GD01 là một bút toán 100 vàng, không có khóa nối với PV01, nên không kết luận cấp trùng cho người đó; (4) PV05 cần phản hồi trình đọc màn hình đầy đủ, không có căn cứ bỏ thông báo. GD01 chỉ do người rà soát đối chiếu riêng, không đưa vào đầu vào AI. PRD đề nghị giải quyết sự không rõ trạng thái sau gián đoạn, thử xác nhận trong màn chơi và xem lại, giữ Q01 một lần/M01/100 vàng; không đổi giá trị hay số lần nhận. Chỉ số đếm tài khoản có `eligible`, tử số có `confirmed` theo sau trong `0 < Δt ≤ 60 giây`, UTC+7, không buộc `tap`, ngưỡng mục tiêu chờ chốt. Ba AC phải tương ứng AC01–AC03: nhấn lại không tạo quyền nhận thêm, mở lại chỉ hiển thị kết quả đã xác nhận, trình đọc màn hình thông báo chuyển trạng thái và được kiểm thử trên ứng dụng. Cấp vàng đúng cần kiểm tra dữ liệu riêng; một giao diện báo thành công không chứng minh bút toán đúng.

**Bài 3.** Bản ghi nghiên cứu đổi kết luận “tất cả muốn hộp thoại” thành nhu cầu có khác biệt, dẫn PV02/PV03/PV04/PV05 và đánh dấu các câu bịa đã loại; lý do là sửa suy luận không có nguồn, tác động là thiết kế phải thử hai luồng thay vì áp một hộp thoại. Bản ghi yêu cầu đổi mục tiêu mơ hồ thành phép đo tài khoản/60 giây và bổ sung AC01–AC04; tác động là cập nhật đặc tả sự kiện, ngoại lệ, kiểm thử và ước lượng. Cả hai ghi `0.2/v6 → 0.3/v7`, PM xem phạm vi, người phân tích xem phép đo và kết quả “Chờ”, vì đề chưa cấp bằng chứng duyệt. Chuỗi hợp lệ là `DISC-Q01 → PRD-Q01 0.3/v7 + DEC-Q01-03 → DEV-Q01`. Chọn Jira làm nguồn chính trong bài; Linear ghi rõ mô phỏng, không dùng trạng thái “Đang làm” của nó để vượt cổng duyệt. Chọn Linear cũng được nếu công khai đổi quy ước và chỉ giữ một nguồn thật, không hợp thức hóa hai trạng thái song song.

**Bài 4.** Mẫu cho PM: “Đề nghị xem `PRD-Q01 / 0.3 / v7` về vấn đề, hướng thiết kế và phạm vi; vui lòng xác nhận hoặc yêu cầu sửa, ghi điều kiện còn lại.” Mẫu cho người phân tích: “Đề nghị xem cùng mốc về đơn vị tài khoản, thứ tự `eligible → confirmed`, cửa sổ 60 giây và UTC+7; vui lòng xác nhận hoặc yêu cầu sửa, ghi điều kiện còn lại.” Trong thực hành thật, kèm liên kết đúng mốc và yêu cầu phản hồi từ tài khoản được phân công. Bảng còn thiếu gồm danh tính người xác nhận, bản/phạm vi họ đã xem, kết quả, điều kiện, thời điểm và liên kết phản hồi. “Đã gửi” hoặc “OK” không đủ nên giữ chờ, chưa bàn giao; không tự điền giờ chấp thuận hoặc chữ ký. Trang xuất bản giúp đọc nội dung, không thay hai quyết định này.

**Bài 5.** Đây là đổi phép đo thực chất. U03 đạt quy ước cũ vì xác nhận xuất hiện sau đúng 60 giây, vẫn thuộc biên cho phép; theo đề nghị có `tap` bắt buộc thì U03 không đạt. Như vậy cùng dữ liệu nhưng tập chuyển đổi có thể khác; phải ghi đổi định nghĩa và đánh giá lại khả năng so sánh, không báo là hiệu quả sản phẩm giảm. Giữ `0.3/v7` làm mốc lịch sử. Ghi yêu cầu sửa vào nhật ký, phân tích tính phù hợp với khả năng hiển thị lại kết quả cũ; nếu nhóm chọn xem xét phương án này, tạo ứng viên nghiệp vụ `0.4`, lưu và đọc lại số mốc trang thực tế rồi gửi lại đúng trách nhiệm. Không đoán trước số trang mới. Người phân tích xác nhận định nghĩa sửa, PM xem tác động phạm vi/mục tiêu; thiếu PM hoặc còn điều kiện chặn thì chưa bàn giao. Nếu không chọn đề nghị, ghi lý do và vẫn chờ xác nhận đầy đủ cho ứng viên được giữ.

**Bài 6.** Chặn ít nhất bốn điểm: liên kết chưa cố định mốc; lời “PM đã duyệt” chưa có bằng chứng; AC03 có đề nghị cắt nhưng chưa quyết định; quyền/lịch sử/tệp chưa rà soát. Khắc phục tương ứng: ánh xạ đúng mốc PRD với hồ sơ quyết định; thay tuyên bố chưa kiểm chứng bằng “Chờ xác minh” và lấy xác nhận thật; giữ AC03 trong ứng viên đang xét, ghi tác động của đề nghị cắt; rà quyền cùng các nơi có thể còn dữ liệu cá nhân, không coi xóa ở bản hiện hành là hoàn tất. Kịch bản hai phút kiểm tra được: (1) mở mốc được phép làm từ DEV-Q01, (2) tìm lý do thay đổi cùng nguồn, (3) xác định ai duyệt phần nào và bằng chứng, (4) tìm điều kiện chặn còn mở/đã giải quyết, (5) tìm nguồn tiến độ Jira duy nhất. Chưa được chuyển phát triển vì chưa có gói xác nhận đáng tin và còn rủi ro dữ liệu. Chỉ đổi kết luận sau khi các điểm chặn được xử lý, có đủ xác nhận phạm vi/phép đo và đọc lại mọi liên kết cần thiết.

</details>

## Câu hỏi tự kiểm tra

1. Số phiên bản trang và phiên bản nghiệp vụ khác nhau ở điểm nào? Khi nào một thay đổi rất ngắn vẫn cần xem xét lại?
2. Vì sao người sửa cuối cùng không tự động là người duyệt PRD?
3. Nhật ký quyết định bổ sung điều gì mà màn hình so sánh nội dung không giải thích được?
4. PM đã đồng ý hướng thiết kế nhưng người phân tích chưa xác nhận phép đo. Theo cổng bàn giao của bài, nhóm được chuyển phát triển chưa? Vì sao?
5. Tại sao nên ghi kết quả duyệt ở hồ sơ liên kết thay vì chỉ chèn thêm chữ “Đã duyệt” vào thân PRD?
6. Khôi phục nội dung PRD cũ có tự khôi phục hiệu lực quyết định cũ và cho phép ra mắt không?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

**Câu 1.** Số trang phản ánh mốc nội dung công cụ lưu; phiên bản nghiệp vụ là quy ước của đội cho mốc yêu cầu. Sửa một từ làm đổi mẫu số, cửa sổ đo hoặc điều kiện chấp nhận vẫn là thay đổi có nghĩa, nên cần xem lại tác động và phạm vi duyệt, dù khác biệt văn bản rất ngắn.

**Câu 2.** Người sửa có quyền thao tác và được ghi nhận đã đóng góp nội dung; người duyệt có trách nhiệm ra quyết định với một phạm vi được giao. Hai vai trò có thể trùng người theo chính sách nhưng cần bằng chứng xác nhận, không suy ra từ tên xuất hiện cuối lịch sử.

**Câu 3.** So sánh cho thấy chữ hoặc khối nội dung đổi; nhật ký giải thích nguồn, lý do, phương án đã cân nhắc, tác động và ai quyết định. Thiếu lớp này, người đến sau thấy hộp thoại bị bỏ nhưng không biết PV03 và mục tiêu tiếp tục chơi đã ảnh hưởng thế nào.

**Câu 4.** Chưa. Quy trình của tình huống yêu cầu PM duyệt phạm vi và người phân tích xác nhận phép đo, đồng thời giải quyết điều kiện chặn. Đồng ý hướng thiết kế không chứng minh sự kiện hay cửa sổ đo đã đúng và cũng chưa phải cho phép ra mắt.

**Câu 5.** Thêm chữ vào thân PRD có thể tạo mốc khác với mốc đã đọc. Hồ sơ liên kết giữ được nội dung đã xem, người xác nhận, phạm vi và điều kiện mà không làm mốc yêu cầu bị thay chỉ vì cập nhật hành chính. Nếu đội cập nhật trong trang, vẫn phải phân biệt trước/sau và tuân thủ quy trình đang áp dụng.

**Câu 6.** Không. Quay lại nội dung không chứng minh các giả định, phụ thuộc, phép đo hoặc thẩm quyền quyết định hiện tại còn phù hợp. Cần ghi quyết định quay lại và đánh giá điều kiện dùng bản đó; duyệt PRD cũng không tự thay cho quyết định phát hành.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ mã PRD, phiên bản nghiệp vụ và mốc trang thực tế; người nhận mở lại được đúng nội dung được viện dẫn.
- [ ] Phân biệt trạng thái trang, tình trạng chờ duyệt nghiệp vụ và bản được phép triển khai; không dùng tên người sửa cuối làm bằng chứng duyệt.
- [ ] Nhật ký có trước/sau, lý do, nguồn, tác động và người cần quyết định cho từng thay đổi có nghĩa.
- [ ] Bốn nhận định AI sai đã được đối chiếu: không có câu PV02 bị trừ vàng, không suy ra cộng hai lần, không nối PV01 với GD01 và không gán hộp thoại cho cả năm người.
- [ ] PRD giữ nhu cầu kiểm tra vàng, tiếp tục chơi, xem lại sau gián đoạn và thông báo trình đọc màn hình; AC ghi được kết quả cần quan sát trên ứng dụng.
- [ ] Giữ ràng buộc Q01 đúng một lần/M01/100 vàng và kế hoạch kiểm tra dữ liệu cấp thưởng riêng, không suy từ thông báo giao diện.
- [ ] Phép đo ghi đủ đơn vị tài khoản, mẫu số, tử số, thứ tự, `0 < Δt ≤ 60 giây`, UTC+7 và không bắt buộc `tap`; không bỏ trường hợp qua nửa đêm.
- [ ] Không bịa ngưỡng mục tiêu hoặc coi mẫu thử phép đo là kết quả ra mắt; thay đổi định nghĩa được đánh dấu để xác nhận lại khả năng so sánh.
- [ ] Có bằng chứng PM duyệt phạm vi và người phân tích xác nhận phép đo cho đúng mốc trước bàn giao; thiếu phản hồi/điều kiện thì hồ sơ ghi chờ và cổng vẫn đóng.
- [ ] Jira hoặc Linear là nguồn tiến độ duy nhất; việc triển khai trỏ tới cả mốc PRD lẫn hồ sơ quyết định, không nhận hiệu lực duyệt cũ chỉ vì cùng URL.
- [ ] Đã kiểm tra quyền trang/space, lịch sử, bình luận, tệp và nguồn liên kết; không đưa GD01, dữ liệu tài khoản hay liên kết truy xuất chúng vào đầu vào AI.
- [ ] Đã diễn tập truy vết năm điểm từ việc triển khai, ghi rõ ai kiểm tra hoặc là tự kiểm; lỗi tìm kiếm và điều kiện còn mở được ghi lại, không tạo xác nhận giả.

## Tổng kết

**Lịch sử trang lưu dấu vết nội dung; nhật ký thay đổi giải thích quyết định; hồ sơ duyệt xác nhận trách nhiệm với một mốc cụ thể.** Giữ ba lớp này gắn với nhau và chỉ bàn giao đúng mốc đã qua cổng nghiệp vụ. Khi chưa có phản hồi, một hồ sơ ghi “Chờ duyệt” rõ ràng đáng tin hơn dòng “Đã duyệt” không truy được nguồn.

## Tài liệu tham khảo

- [Atlassian: Create, update, and manage written content](https://support.atlassian.com/confluence-cloud/docs/create-edit-and-publish-a-page/). Tra cứu page/live doc, xuất bản, lịch sử, so sánh và khôi phục nội dung.
- [Atlassian: Request and manage approvals in Confluence](https://support.atlassian.com/confluence-cloud/docs/request-and-manage-approvals-in-confluence/). Tra cứu cơ chế duyệt và cấu hình áp dụng cho space.
- [Atlassian: Add a status to your content](https://support.atlassian.com/confluence-cloud/docs/add-a-status-to-your-page-or-blog/). Tra cứu cách đặt trạng thái nội dung và quyền thay đổi theo cấu hình space.
- [Atlassian: Change who can find content and what they can do with it](https://support.atlassian.com/confluence-cloud/docs/add-or-remove-page-restrictions/). Tra cứu quyền xem/sửa, giới hạn gói Free và kiểm tra đối tượng được truy cập.
