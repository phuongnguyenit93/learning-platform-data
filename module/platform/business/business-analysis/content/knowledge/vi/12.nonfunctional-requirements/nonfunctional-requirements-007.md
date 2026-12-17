# Xác định khả năng mở rộng, bảo trì và tích hợp

Một giải pháp có thể hoạt động tốt với tải hiện tại nhưng không đáp ứng khi thêm đơn vị, dữ liệu hoặc đối tác. Nó cũng có thể chạy ổn định nhưng mỗi thay đổi nhỏ phải sửa nhiều nơi, khó kiểm tra hoặc làm mất khả năng trao đổi với phiên bản cũ. BA cần làm rõ những nhu cầu này trước khi chúng trở thành một yêu cầu chung như “hệ thống phải linh hoạt”.

Khả năng mở rộng nói về việc đáp ứng sự tăng trưởng trong điều kiện xác định. Khả năng bảo trì nói về việc hiểu, kiểm tra, sửa và thay đổi giải pháp với công sức, thời gian cùng rủi ro phù hợp. Khả năng tích hợp nói về việc các bên trao đổi và sử dụng thông tin đúng nghĩa, đúng trách nhiệm trong những điều kiện cùng ngoại lệ đã thống nhất.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định chiều tăng trưởng và chất lượng cần giữ khi mở rộng.
- Đặc tả nhu cầu bảo trì bằng những loại thay đổi cụ thể, công sức, thời gian và bằng chứng.
- Phân biệt chức năng tích hợp với thuộc tính chất lượng, khả năng tương thích và vận hành của tích hợp.
- Nhận diện phụ thuộc, định danh, phiên bản và ngoại lệ khi dữ liệu đi qua nhiều hệ thống.
- Viết tiêu chí kiểm chứng mà không tự buộc một kiến trúc hoặc công nghệ thiếu căn cứ.

## 1. Ba nhóm nhu cầu cần liên kết nhưng không gộp

| Nhóm | Câu hỏi chính | Ví dụ cần lượng hóa |
|---|---|---|
| Mở rộng | Khi tải, dữ liệu hoặc phạm vi tăng, giải pháp có giữ kết quả/chất lượng cần thiết không? | Tăng số yêu cầu/phút trong cao điểm mà không mất/trùng và không để tồn tăng ngoài điều kiện cho phép. |
| Bảo trì | Loại thay đổi nào cần thực hiện, bởi ai, với công sức, thời gian và mức kiểm chứng nào? | Thêm phiên bản tích hợp có xác nhận ý nghĩa dữ liệu mà không làm hỏng kênh đang dùng. |
| Tích hợp | Thông tin/hành động giữa các bên có đúng nghĩa, đúng phạm vi và có thể đối chiếu không? | Nhận diện sự kiện gửi lại theo mã vận đơn và mã sự kiện, xử lý sai thứ tự hoặc thiếu. |

Một hệ thống dễ tăng năng lực xử lý chưa chắc dễ thay đổi quy tắc. Một API kết nối được chưa chắc dữ liệu đủ nghĩa. Một cấu hình thay nhanh chưa chắc an toàn nếu không giữ lịch sử hoặc kiểm tra hồi quy.

Không chỉ gắn ba nhãn phi chức năng vào tài liệu. Chúng cần được nối với hành vi chức năng, dữ liệu và người vận hành. Ví dụ, tiếp nhận sự kiện là chức năng; duy trì hành vi đúng qua các phiên bản/tải là yêu cầu chất lượng cùng ràng buộc liên quan.

## 2. Khả năng mở rộng: phải nói tăng cái gì

### 2.1. Các chiều tăng trưởng

| Chiều | Câu hỏi cần khảo sát |
|---|---|
| Tốc độ yêu cầu/giao dịch | Mức hiện tại, cao điểm, thời gian giữ tải và cách phân bố? |
| Đồng thời | Số yêu cầu đang chờ/đang xử lý hay số tài khoản đăng nhập? |
| Khối lượng dữ liệu | Số giao dịch, lịch sử, chứng từ, kích thước và cách truy vấn? |
| Phạm vi tổ chức | Thêm đơn vị, vai trò, quyền, cấu hình và loại công việc nào? |
| Đối tác/kênh | Thêm giao tiếp, phiên bản, giới hạn và kiểu lỗi khác nhau ra sao? |
| Địa bàn/điều kiện sử dụng | Múi giờ, kết nối, thiết bị và yêu cầu vận hành khác gì? |

Dự báo phải có nguồn cùng giới hạn. “Tăng gấp mười” không đủ nếu chưa biết từ bao nhiêu, chiều nào và trong bao lâu. Nếu chưa có dữ liệu, ghi giả định, tín hiệu cần theo dõi và thời điểm xem lại thay vì biến dự báo thành sự thật.

### 2.2. Chất lượng nào phải được giữ?

Có thể cần phản hồi, thông lượng, giới hạn lỗi, tính đúng tiền/trạng thái, quyền truy cập và khả năng đối soát. Chi phí cũng có thể là giới hạn nếu tổ chức đã xác nhận, không tự suy rằng thêm tài nguyên vô hạn là phương án chấp nhận được.

Một yêu cầu mở rộng có cấu trúc:

```text
Đối tượng và cơ cấu công việc:
Từ mức hiện tại đến mức cần kiểm chứng:
Cách tăng tải/dữ liệu/phạm vi và khoảng thời gian:
Môi trường, cấu hình, nguồn bên ngoài:
Hành vi, phản hồi, thông lượng, lỗi và tồn cần giữ:
Nguồn bằng chứng, người xác nhận cùng giới hạn kết luận:
```

Ví dụ giả lập: “Với cơ cấu thông báo của kế hoạch P-02, tiếp nhận 300 bản/phút trong mười phút, không mất dữ liệu đã tiếp nhận, không nhân đôi sự kiện nghiệp vụ và giữ điều kiện phản hồi/tồn đã chốt”. Các mức và điều kiện còn thiếu phải được xác nhận trước kiểm tra; ví dụ chưa là một cam kết sản phẩm đầy đủ.

### 2.3. Tồn đọng giúp thấy giới hạn bị che

```text
Tồn cuối = tồn đầu + số tiếp nhận − số hoàn tất
```

Công thức cần cùng đơn vị và phạm vi, không có hủy, mất hoặc chuyển việc chưa được tính. Nếu nhận thông điệp nhưng hoàn tất đếm sự kiện độc lập sau khử trùng, hai số không cùng đơn vị; cần tách hoặc ánh xạ trước đối chiếu.

Xử lý được một đợt tăng tồn rồi làm hết sau đó có thể phù hợp nếu có điều kiện cho phép cùng mức chờ được chấp thuận. Nó khác với xử lý bền vững đúng tốc độ cao điểm. Cần mục đích nghiệp vụ để chọn tiêu chí, không tự gọi mọi tồn đọng là lỗi hoặc mọi hàng chờ là đã đáp ứng.

Kiểm tra tải không được bỏ kiểm tra nghiệp vụ để đạt tốc độ. Phản hồi lỗi nhanh hoặc bỏ dữ liệu trùng một cách sai có thể làm số tốc độ trông tốt nhưng kết quả không đạt.

## 3. Khả năng bảo trì: chọn một loại thay đổi có thể kiểm tra

“Dễ bảo trì” cần được chuyển thành câu hỏi về những thay đổi tổ chức dự kiến thực hiện:

- Làm rõ hoặc cập nhật một quy tắc đã được quyết định đúng quyền.
- Thêm loại chứng từ/đơn vị trong phạm vi có căn cứ.
- Hỗ trợ một phiên bản giao tiếp mới.
- Sửa lỗi trạng thái, bổ sung dấu vết hoặc thay nguồn dữ liệu.
- Nâng cấp thành phần trong điều kiện vận hành đã xác nhận.

Không phải mọi thay đổi đều nhỏ. Thêm một đơn vị có thể kéo theo quyền, chính sách và dữ liệu khác. Cần phạm vi mẫu để không so một việc sửa nhãn với một thay đổi toàn bộ luồng tiền.

### Những đại lượng có thể dùng

| Đại lượng/bằng chứng | Ý nghĩa | Giới hạn |
|---|---|---|
| Công sức theo vai trò | Tổng giờ-người cho phân tích, thực hiện, kiểm tra và bàn giao trong phạm vi. | Không đồng nghĩa thời gian lịch, cần tránh bỏ công sức vai trò khác. |
| Thời gian lịch đến sẵn sàng | Từ sự kiện bắt đầu đã chốt đến điều kiện kết thúc đã chốt. | Có thể gồm chờ quyết định, quyền hoặc môi trường. |
| Phạm vi tác động | Những yêu cầu, chức năng, dữ liệu và kênh cần sửa/kiểm tra. | Ít tệp sửa không tự chứng minh ít rủi ro. |
| Bằng chứng hồi quy | Các hành vi liên quan còn đúng sau thay đổi. | Đạt ca đã chọn chưa chứng minh mọi khả năng chưa kiểm tra. |
| Khả năng chẩn đoán | Có thể lần từ hiện tượng tới nguồn, phiên bản, giao dịch và trách nhiệm không? | Có nhiều log chưa chắc đủ nghĩa hoặc dễ đối chiếu. |
| Khả năng bàn giao | Người phù hợp có thể tìm nguồn, quyết định và thao tác cần thiết không? | Tài liệu dài không tự chứng minh sử dụng được. |

Một mục tiêu giả lập có thể giới hạn công sức cùng thời gian lịch riêng. Cần chốt phần công việc, năng lực và điều kiện đầu vào; không dùng một con số “mất hai ngày” mà không biết ngày công hay ngày lịch.

### Giữ thẩm quyền khi thay đổi nhanh

Cấu hình được ngưỡng không có nghĩa mọi người được quyền đổi ngưỡng. Cần nguồn quyết định, ngày hiệu lực, phân quyền, lịch sử và kiểm tra liên quan. Khả năng bảo trì tốt phải hỗ trợ thay đổi đúng, không tạo đường bỏ chính sách để nhanh hơn.

BA nêu nhu cầu cùng bằng chứng. Nhóm kỹ thuật chọn cách tổ chức giải pháp phù hợp; không tự bắt buộc microservices, một cơ sở dữ liệu hoặc “mỗi quy tắc sửa một dòng” nếu chưa có ràng buộc cùng phân tích cần thiết.

## 4. Khả năng tích hợp: kết nối được chưa đủ

Một API trả kết quả không chứng minh các bên hiểu cùng đối tượng, tiền, trạng thái hoặc thời điểm. Cần làm rõ hợp đồng trao đổi và trách nhiệm đối với kết quả.

| Nội dung | Câu hỏi |
|---|---|
| Mục đích và trách nhiệm | Bên nào khởi tạo, bên nào quyết định kết quả, ai xử lý sai lệch? |
| Định danh | Mã đơn, yêu cầu, sự kiện, lần gửi dùng cho điều gì, duy nhất ở phạm vi nào? |
| Ý nghĩa dữ liệu | Trường, đơn vị, giá trị thiếu, danh mục và trạng thái có cùng nghĩa không? |
| Thời điểm | Xảy ra, gửi, nhận và xử lý được phân biệt ra sao? |
| Kết quả | Đã tiếp nhận khác hoàn tất nghiệp vụ thế nào; nguồn nào xác nhận? |
| Ngoại lệ | Trùng, sai thứ tự, thiếu, xung đột, lỗi hoặc không có phản hồi được xử lý thế nào? |
| Phiên bản | Những trường/ý nghĩa nào đổi, thời gian chuyển, hệ thống nào còn dùng bản cũ? |
| Chất lượng và giới hạn | Tải, phản hồi, sẵn sàng, giới hạn gọi, bảo vệ dữ liệu và vận hành ra sao? |
| Đối soát | Nguồn kỳ vọng/thực tế, mã liên kết, kỳ, người chịu trách nhiệm và cách sửa? |

Các chức năng như nhận thông báo, tra cứu hoặc phát hiện trùng cần yêu cầu hành vi. Các chất lượng như đáp ứng tải, giữ tương thích và thời gian phản hồi cần điều kiện đo. Không gộp mọi nội dung có chữ API thành một yêu cầu phi chức năng chung.

### Phiên bản thay tên khác thay nghĩa

Nếu đối tác đổi tên trường nhưng xác nhận ý nghĩa cùng phạm vi định danh không đổi, có thể phân tích ánh xạ và kiểm tra cả hai phiên bản. Nếu một trạng thái hoặc mã đổi nghĩa, chỉ đổi tên trường có thể không đủ; cần làm rõ chính sách, dữ liệu lịch sử và hành vi người dùng.

“Giữ tương thích” phải có đối tượng: hệ thống nào, phiên bản nào, trong thời gian và phạm vi nào. Không cam kết hỗ trợ mọi phiên bản mãi mãi khi chưa có căn cứ. Thời điểm dừng bản cũ, người nhận thông báo và điều kiện chuyển phải được xác nhận.

### Nhận lại không có nghĩa thực hiện lại

Một bên có thể gửi lại vì chưa nhận phản hồi. Cần biết đây vẫn là cùng yêu cầu/sự kiện hay đối tượng mới. Phản hồi tiếp nhận không tự chứng minh tiền đã hoàn hoặc hàng đã giao. Trạng thái chưa rõ phải có nguồn tra cứu và trách nhiệm, không mặc định thất bại rồi tạo lại.

## 5. Tình huống tích hợp giao hàng

Dữ kiện mô-đun yêu cầu đối soát theo **mã vận đơn và mã sự kiện** khi thông báo đến sai thứ tự, trùng hoặc thất lạc. Phải giữ ý nghĩa sự kiện và nguồn tham chiếu, không chỉ thứ tự các dòng đã nhận.

```mermaid
flowchart LR
    A[Thông báo nhiều phiên bản] --> B[Kiểm tra nguồn, dữ liệu, ánh xạ]
    B --> C[Nhận diện theo mã vận đơn và mã sự kiện]
    D[Nguồn tra cứu được xác nhận] --> E[Đối soát đủ, trùng, khác biệt]
    C --> E
    E --> F[Trạng thái và dữ liệu có căn cứ]
    E --> G[Sai lệch cần người có trách nhiệm xác minh]
```

Sơ đồ mô tả trách nhiệm cần có, không ấn định kiến trúc hay công cụ triển khai. Các câu hỏi phải được giữ:

- Bản gửi lại cùng cặp mã có cùng nội dung hay xung đột?
- Sự kiện xảy ra lúc nào, nhận lúc nào; trạng thái được quyết định theo nguồn/quy tắc nào?
- Sự kiện thiếu được xác định từ nguồn tham chiếu nào?
- Phiên bản mới có làm mã cùng ý nghĩa bị hiểu thành đối tượng khác không?
- Có nguồn đủ để khôi phục/đối soát khi xử lý trễ, mất thông báo hoặc gián đoạn không?
- Ai được sửa trạng thái và ai theo dõi sai lệch còn mở?

Không đếm bản gửi lại thành hoạt động giao hàng mới; không lùi trạng thái chỉ vì sự kiện cũ đến sau. Không tự tạo sự kiện để lấp chuỗi. Nguồn tham chiếu có thể chứng minh một sự kiện tồn tại nhưng chưa cho biết nguyên nhân thông báo thiếu; giữ riêng hai khẳng định.

## 6. Giữ nguyên tắc khi mở rộng luồng tiền và duyệt phiếu

### Hoàn tiền: giới hạn không được mất dưới tải

Bối cảnh độc lập: đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn 300.000 đồng và 200.000 đồng, yêu cầu thứ hai gửi trùng. Nếu hai yêu cầu độc lập đã thành công một lần và bản gửi lại không tạo khoản mới, tổng đúng 500.000 đồng, phần giá trị chưa hoàn 400.000 đồng.

Khi tăng tải hoặc đổi tích hợp, phải giữ định danh yêu cầu, nguồn kết quả và không ghi tiền hai lần. Có ba lần gửi không thành ba khoản hoàn độc lập; không khử trùng bằng tiền vì yêu cầu độc lập có thể cùng giá trị. Xử lý đồng thời, cùng mã khác nội dung và kết quả chưa rõ cần kiểm tra theo quy tắc được xác nhận.

Một thay đổi phiên bản “tương thích” về cấu trúc nhưng tạo thêm tiền ra là không đáp ứng nghiệp vụ. Một kế hoạch bảo trì có thể tách màn hình nâng cao sang sau, nhưng không dời khả năng bảo vệ tiền ra khi mở luồng thật.

### Duyệt phiếu: tăng đơn vị không tự đổi chính sách

Dữ kiện giả lập, số tiền tính bằng đồng Việt Nam:

1. Trong luồng nghiệp vụ, trước tiên tiền phải là **số nguyên dương**.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không làm tròn phần lẻ hoặc đổi 0 để cho qua. Phiếu 25 triệu thiếu chứng từ chưa được chọn giám đốc; đúng 20 triệu đủ chứng từ thuộc giám đốc. Mở rộng phạm vi có thể cần khảo sát quyền theo đơn vị, danh mục chứng từ và người phụ trách; không tự thay ngưỡng hoặc cấp thêm quyền khi chưa có quyết định.

Trong bài có thể định nghĩa:

```text
Chờ tại cấp duyệt = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  số phiếu đủ điều kiện được phân lần đầu sai cấp
  / tổng phiếu đủ điều kiện đã được phân cấp lần đầu × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ; mỗi phiếu tính lần phân đầu, sửa lại không xóa sai. Mẫu số bằng 0 thì chưa xác định tỷ lệ; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng. Phiếu còn chờ cần số lượng/tuổi ở mốc chốt, không gán chờ 0; đã bắt đầu nhưng thiếu mốc là vấn đề dữ liệu khác.

Mốc quyết định gồm cả xử lý, không thay bắt đầu xem xét. Chuẩn bị/bổ sung ngoài hàng đợi cần nguồn riêng nếu đo toàn hành trình. Phần mềm mở rộng thông lượng chưa tự làm thời gian người duyệt bắt đầu xem xét giảm; cần năng lực và trách nhiệm vận hành phù hợp.

## 7. Xây một kế hoạch kiểm chứng theo rủi ro

| Nhóm nhu cầu | Kiểm chứng có thể dùng | Bằng chứng cần giữ |
|---|---|---|
| Mở rộng. | Tải bình thường/cao điểm/tăng đột ngột theo mô hình đã chốt; dữ liệu và nguồn ngoài phù hợp. | Tốc độ vào/ra cùng đơn vị, phản hồi, lỗi, tồn, tuổi, tính đúng. |
| Bảo trì. | Thực hiện một thay đổi đại diện có phạm vi, quyền và điều kiện đầu vào rõ. | Công sức từng vai trò, thời gian lịch, chờ, phạm vi tác động, kiểm tra hồi quy và bàn giao. |
| Tích hợp. | Trao đổi đúng phiên bản, dữ liệu chuẩn/không hợp lệ, trùng/sai thứ tự/thiếu/xung đột. | Mã, thời điểm, nội dung, nguồn, phản hồi và kết quả nghiệp vụ. |

Không cần viết kiểm tra cho mọi khả năng tưởng tượng. Chọn theo quyết định, quy tắc và tác động có căn cứ. Với hành vi quan trọng như tiền, quyền và định danh, không chỉ kiểm tra tốc độ hoặc kết nối thuận lợi.

Rà mô hình/tài liệu giúp thống nhất cách hiểu, chưa chứng minh giải pháp đã chạy. Kết quả chạy trên bản/môi trường cụ thể chưa tự chứng minh đã phát hành hoặc mọi điều kiện đều đáp ứng. Sau dùng cần theo dõi tải, chi phí, công sức cùng sai lệch thực tế và giao người quyết định điều chỉnh.

## 8. Bài thực hành: phiên bản mới chạy được nhưng dữ liệu có đúng không?

### Đề bài và ba nhóm dữ liệu độc lập

Toàn bộ dữ liệu là giả lập. Không cộng số thông điệp của phần B vào bài tải phần A hoặc dùng giờ-người như thời gian lịch phần C.

**A — Mở rộng tải.** Một hệ thống tiếp nhận và xử lý công việc độc lập, không có gửi trùng trong phép tính này. Bắt đầu không tồn. Trong mười phút, nhận đều 300 công việc/phút, hoàn tất đúng đều 240 công việc/phút. Không có mất, lỗi, hủy hoặc chuyển phạm vi. Sau đó tốc độ nhận giảm về 120/phút; hệ thống vẫn xử lý đúng 240/phút khi còn việc.

Dùng mô hình dòng đều đơn giản cho phép tính, bỏ qua dao động và thời gian khởi động. Có đề xuất yêu cầu xử lý bền vững 300/phút không tăng tồn; đây là mục tiêu giả lập để đối chiếu, không phải cam kết đã được xác nhận cho hệ thống thật.

**B — Tương thích và đối soát.** Đối tác đổi phiên bản thông báo từ v1 dùng trường `eventCode` sang v2 dùng `eventId`. Trong tình huống này, đối tác đã xác nhận hai trường cùng nghĩa và cùng phạm vi mã sự kiện, không tạo sự kiện mới khi đổi phiên bản. Cả hai chứa mã vận đơn, nội dung và thời điểm xảy ra.

Nguồn tra cứu được xác nhận đầy đủ cho vận đơn W01 tại thời điểm chốt:

| Mã sự kiện | Nội dung | Thời điểm xảy ra ngày D1 |
|---|---|---|
| E01 | Đã nhận hàng. | 10:00 |
| E02 | Đang vận chuyển. | 11:00 |
| E03 | Đã giao. | 12:00 |

Chủ nghiệp vụ xác nhận E03 là trạng thái cuối của tình huống, không có hoàn trả hoặc đảo trạng thái khác. Nhật ký nhận:

| Lần nhận | Phiên bản/trường | Mã vận đơn | Giá trị mã sự kiện | Nhận ngày D1 |
|---|---|---|---|---|
| N1 | v1/eventCode | W01 | E03 | 12:01 |
| N2 | v2/eventId | W01 | E02 | 12:02 |
| N3 | v2/eventId | W01 | E03 | 12:03 |

Hai bản E03 có cùng nội dung. Chưa có thông báo khác đến mốc 12:05, cũng chưa có nguồn khác được nạp. Bản sửa hiển thị “đang vận chuyển” và đếm ba sự kiện nghiệp vụ khác nhau. Chưa biết cơ chế bên trong gây hai kết quả đó. Bộ đếm được xác nhận phải tính sự kiện khác nhau đã biết, không tính lần nhận.

**C — Bảo trì.** Thay đổi hỗ trợ v2 có phạm vi cùng đầu vào đã chốt. Công sức: phân tích bốn giờ-người, thực hiện sáu, kiểm tra tám, bàn giao bốn; không trùng hoạt động, đã gồm làm lại trong phạm vi. Tổng thời gian lịch từ bắt đầu đến sẵn sàng bàn giao là bốn ngày làm việc, trong đó có chờ nguồn ngoài. Mục tiêu giả lập đặt trước là không quá 24 giờ-người **và** không quá ba ngày làm việc. Chưa có bằng chứng phát hành vận hành.

Thực hiện:

1. Tính tồn sau mười phút phần A; tính thời gian cần làm hết phần tồn khi giảm tải, theo mô hình dòng đều. Phân biệt chịu được đợt cao điểm với đáp ứng bền vững 300/phút không tăng tồn.
2. Đối soát B theo mã vận đơn/mã sự kiện; chỉ ra gửi trùng qua phiên bản, sai thứ tự và thiếu ở kênh thông báo.
3. Đánh giá trạng thái/bộ đếm, giữ riêng kết luận có căn cứ với giả thuyết nguyên nhân; nêu điều cần giữ khi ánh xạ v1/v2.
4. Tính công sức C và đối chiếu riêng hai mục tiêu; không dùng đạt giờ-người bù vượt thời gian lịch.
5. Viết một yêu cầu mở rộng, một yêu cầu bảo trì và một nhóm yêu cầu tích hợp có điều kiện/bằng chứng; nêu phần còn phải xác nhận.
6. Đề xuất kiểm tra lại trước kết luận bản sửa đáp ứng; phân biệt kết nối thành công, hành vi nghiệp vụ đúng và đã phát hành.

Hãy tự phân tích trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Tồn và thời gian làm hết**

```text
Nhận trong mười phút = 300 × 10 = 3.000 công việc
Hoàn tất = 240 × 10 = 2.400 công việc
Tồn cuối = 0 + 3.000 − 2.400 = 600 công việc

Sau giảm tải:
  tốc độ giảm tồn = 240 − 120 = 120 công việc/phút
  thời gian làm hết 600 tồn = 600 / 120 = 5 phút
```

Đây là kết quả trong mô hình đều đã cho, chưa gồm dao động hoặc thay đổi năng lực. Hệ thống có thể làm hết đợt tồn sau năm phút khi tải giảm, nhưng chưa đáp ứng mục tiêu bền vững 300/phút không tăng tồn: ở mức 300, tồn tăng 60/phút trong dữ kiện.

Muốn quyết định tồn 600 và năm phút làm hết có chấp nhận được không cần giới hạn chờ, phản hồi, loại công việc, rủi ro và quyền quyết định. Không tự đặt một mức cho phép sau khi nhìn kết quả. Cần thêm dữ liệu phản hồi từng công việc nếu muốn kết luận phân vị hoặc thời gian chờ cụ thể, không lấy năm phút làm chờ của mọi công việc.

**2. Định danh không đổi vì phiên bản đổi**

N1, N3 cùng `(W01,E03)` nên là hai lần nhận một sự kiện; không thành hai sự kiện mới vì trường đổi từ `eventCode` sang `eventId`. Trước tra cứu chỉ có hai sự kiện khác nhau qua thông báo: E03, E02.

E02 xảy ra trước E03 nhưng nhận sau. E01 có trong nguồn tham chiếu nhưng thiếu ở kênh thông báo tại 12:05. Chưa đủ dữ kiện biết nguyên nhân thiếu; không tự tạo thông báo mới hoặc đoán đối tác không thực hiện sự kiện.

Cần ánh xạ trường về cùng ý nghĩa/mã trong phạm vi đã được xác nhận, giữ phiên bản cùng lần nhận để đối chiếu. Nếu nguồn chưa xác nhận cùng nghĩa, phải đặt câu hỏi trước khi khử trùng xuyên phiên bản; ở bài này căn cứ đã có.

**3. Hành vi của bản sửa**

Đếm ba sự kiện khác nhau không phù hợp: có ba lần nhận nhưng hai cặp mã khác nhau. “Đang vận chuyển” khác trạng thái cuối đã xác nhận cho tình huống dù A đã nhận E03. Cần kiểm tra nguồn hiển thị, quy tắc cập nhật và nhật ký xử lý; chưa tự khẳng định do lệnh lấy dòng đến cuối, bộ nhớ đệm hay lỗi cụ thể nào.

Bản sửa nhận được thông báo v2 chưa đủ chứng minh tương thích nghiệp vụ. Nó phải giữ cùng định danh, ý nghĩa, thứ tự/nguồn trạng thái và khả năng đối soát; không chỉ đọc được tên trường.

**4. Công sức và thời gian lịch**

```text
Tổng công sức = 4 + 6 + 8 + 4 = 22 giờ-người → đạt mức ≤ 24
Thời gian lịch = 4 ngày làm việc → không đạt mức ≤ 3
```

Bộ mục tiêu gồm cả hai nên chưa đạt trọn. Cần phân tích phần chờ, phụ thuộc cùng khả năng điều chỉnh; không gọi bốn ngày là 32 giờ-người hoặc bỏ thời gian chờ khỏi định nghĩa lịch đã đặt. Đạt mục tiêu bảo trì giả lập cũng không tự chứng minh bản sửa đúng hoặc đã phát hành.

**5. Đặc tả theo ba nhóm**

Yêu cầu mở rộng cần ghi công việc, tốc độ/cơ cấu, mười phút cao điểm hoặc bền vững theo mục tiêu được chọn, phản hồi/lỗi/tồn cùng bằng chứng. Không chỉ viết tăng gấp ba hoặc tự chọn một kiến trúc.

Yêu cầu bảo trì cần loại thay đổi v1/v2, đầu vào, nhóm vai trò, phạm vi công sức/lịch và kiểm tra hành vi cũ/mới, giữ các điều kiện đạt riêng. Phần chưa có là quyết định phát hành, thời điểm ngừng v1 và trách nhiệm vận hành trong bối cảnh thật.

Nhóm yêu cầu tích hợp phải nhận/ánh xạ đúng hai phiên bản, nhận diện cùng cặp mã, không đếm lại E03, không lùi trạng thái chỉ vì E02 đến muộn, đối soát E01 với nguồn được xác nhận. Cần thêm cách xử lý nội dung xung đột, tra cứu chưa sẵn, quyền và trách nhiệm theo nguồn chính sách; không tự viết bản đến sau luôn thắng.

**6. Kiểm tra lại có mục đích**

Chạy lại đúng ca trùng xuyên phiên bản, sai thứ tự, thiếu so nguồn cùng các biến thể quan trọng trên bản đã sửa, giữ dữ liệu, mã, thời điểm, nguồn và kết quả. Kiểm tra hành vi v1 vẫn đúng trong phạm vi còn hỗ trợ và v2 không làm sai ý nghĩa, kết hợp điều kiện tải khi quyết định cần.

Rà mô hình là bằng chứng cách hiểu; chạy trên môi trường/bản cụ thể là bằng chứng hành vi ở điều kiện đó; phát hành cần nguồn xác nhận triển khai và sẵn sàng theo cơ chế tổ chức; giá trị sau dùng cần dữ liệu vận hành. Giữ các cấp riêng giúp đánh giá mở rộng, bảo trì và tích hợp bằng kết quả có nghĩa, thay vì chỉ thấy nhiều tài nguyên hơn, sửa nhanh hơn hoặc API đã kết nối.