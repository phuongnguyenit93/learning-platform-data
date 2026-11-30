# Tương thích giữa mục đích và thao tác xử lý

## 1. Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **mục đích xử lý dữ liệu cá nhân** với **thao tác xử lý** và hiểu vì sao một mục đích phải được xem xét xuyên suốt vòng đời dữ liệu.
2. Đánh giá một thao tác thu thập, truy cập, phân tích, suy luận, kết hợp, chia sẻ, lưu giữ hoặc xóa dữ liệu có **phù hợp với mục đích đã xác định** hay không.
3. Nhận diện trường hợp sử dụng tiếp dữ liệu cho mục đích liên quan, mục đích mới có thể tương thích và mục đích khác biệt cần đánh giá lại.
4. Thiết kế cơ chế **Privacy by Design** để giới hạn mục đích trong chính sách sản phẩm, kho dữ liệu, API, phân quyền, hợp đồng đối tác và thời hạn lưu.
5. Lập hồ sơ quyết định, xác định những trường hợp cần xem lại căn cứ xử lý, minh bạch, quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

> **Thông điệp chính:** Tổ chức có quyền truy cập kỹ thuật tới dữ liệu **không có nghĩa** mọi cách sử dụng dữ liệu đó đều phù hợp. Mỗi thao tác phải được gắn với một mục đích cụ thể, có lý do cần thiết, có giới hạn và đáp ứng các điều kiện pháp lý, quyền riêng tư, bảo mật tương ứng. Khi mục đích thay đổi, cần đánh giá trước khi triển khai; chỉ đổi tên một tính năng hoặc cập nhật văn bản thông báo chưa đủ.

## 2. Mục đích xử lý và thao tác xử lý là hai khái niệm khác nhau

### 2.1. Mục đích trả lời câu hỏi “để làm gì?”

**Mục đích xử lý** mô tả kết quả nghiệp vụ hoặc nhu cầu xác định khiến tổ chức xử lý dữ liệu cá nhân. Ví dụ:

- Xác minh tài khoản để người dùng đăng nhập.
- Xử lý đơn hàng và giao hàng theo yêu cầu.
- Hiển thị tiến độ học tập cho học viên.
- Gửi thông báo lịch học mà người dùng đã đăng ký.
- Phát hiện hành vi truy cập trái phép để bảo vệ tài khoản.
- Thống kê tỷ lệ hoàn thành khóa học nhằm cải thiện nội dung, với phạm vi dữ liệu phù hợp.

Mục đích tốt cần **đủ rõ để người xử lý biết dữ liệu nào cần, người dùng hiểu những gì sẽ diễn ra và người kiểm tra có thể đối chiếu thực tế**.

Ví dụ, “cung cấp dịch vụ” có thể là một mô tả tổng quát hữu ích ở mức khái quát, nhưng không giải thích riêng vì sao cần thu âm giọng nói, ghi vị trí liên tục hay phân tích hồ sơ người dùng cho quảng cáo. Các xử lý có tác động khác nhau cần được diễn đạt cụ thể hơn.

### 2.2. Thao tác xử lý trả lời câu hỏi “đã làm gì với dữ liệu?”

**Thao tác xử lý** là hành động thực hiện trên dữ liệu cá nhân, bằng phương thức thủ công hoặc tự động. Một số loại thường gặp:

| Nhóm thao tác | Ví dụ kỹ thuật/nghiệp vụ |
| --- | --- |
| Thu thập, tiếp nhận | Nhập biểu mẫu, nhận dữ liệu từ SDK hoặc đối tác |
| Ghi nhận, tổ chức | Ghi vào bảng tài khoản, lập chỉ mục và phân loại |
| Lưu trữ, sao lưu | Lưu database, tạo snapshot, đưa vào backup |
| Truy cập, tra cứu | Nhân viên mở hồ sơ, API truy vấn theo định danh |
| Cập nhật, chỉnh sửa | Sửa địa chỉ, đối soát trạng thái, chuẩn hóa bản ghi |
| Sử dụng, tính toán | Tạo hóa đơn, tính tiến độ, lọc sự kiện |
| Kết hợp, suy luận | Nối dữ liệu từ nhiều nguồn, lập điểm dự đoán |
| Tiết lộ, chia sẻ, chuyển giao | Gửi API cho nhà vận chuyển, gửi file cho đối tác |
| Hạn chế, xóa, hủy | Thu hồi quyền, xóa bản ghi, vô hiệu hóa bản sao |

**Thao tác không tự xác định mục đích.** Cùng thao tác “đọc số điện thoại” có thể phục vụ liên hệ giao hàng, xác thực tài khoản hoặc tạo danh sách tiếp thị. Từng trường hợp có mục đích, đối tượng truy cập và các điều kiện xử lý khác nhau.

### 2.3. Mối quan hệ mục đích–thao tác–dữ liệu

Một mục đích thường cần nhiều thao tác; một thao tác kỹ thuật có thể phục vụ nhiều mục đích. Vì vậy, nên quản lý theo mối quan hệ:

**Mục đích cụ thể → dữ liệu cần thiết → thao tác được phép → vai trò thực hiện → nơi nhận → thời hạn → cơ chế kiểm soát.**

Ví dụ, với mục đích **“giao đơn hàng đang xử lý”**:

| Thành phần | Phạm vi minh họa |
| --- | --- |
| Dữ liệu | Tên người nhận, số liên hệ, địa chỉ giao, mã đơn |
| Thao tác cần thiết | Thu thập khi đặt đơn, hiển thị cho bộ phận xử lý, gửi cho nhà vận chuyển, cập nhật trạng thái |
| Vai trò | Người xử lý đơn và nhà vận chuyển phụ trách đúng đơn |
| Giới hạn | Không chuyển lịch sử mua hàng nhiều năm cho nhà vận chuyển |
| Lưu giữ | Theo thời gian hoàn thành đơn, giải quyết phát sinh và nghĩa vụ áp dụng |
| Kết thúc | Hạn chế sử dụng, hết hạn, xóa hoặc giữ có kiểm soát khi còn căn cứ phù hợp |

Ví dụ trên không ấn định thời hạn lưu hay căn cứ pháp lý cho mọi doanh nghiệp. Cần xác định cụ thể theo bối cảnh, quy định áp dụng và nghiệp vụ thực tế.

## 3. Nguyên tắc giới hạn mục đích (purpose limitation)

Giới hạn mục đích yêu cầu **xác định mục đích rõ ràng khi thu thập hoặc bắt đầu xử lý, rồi không tự ý sử dụng dữ liệu ngoài phạm vi thích hợp**. Nguyên tắc này có quan hệ chặt với **tối thiểu hóa dữ liệu, tính minh bạch, giới hạn lưu giữ và trách nhiệm giải trình**.

### 3.1. Bốn câu hỏi cần trả lời trước một thao tác

1. **Mục đích là gì?** Có được xác định và ghi nhận đủ cụ thể không?
2. **Thao tác này có phục vụ mục đích đó không?** Nếu không thực hiện, mục đích có còn đạt được không?
3. **Phạm vi đã được thu hẹp chưa?** Có cần đúng trường dữ liệu, độ chính xác, số người, tần suất, thời hạn và bên nhận như đề xuất không?
4. **Có đáp ứng các yêu cầu khác không?** Căn cứ xử lý, thông báo, quyền người có dữ liệu, bảo mật, chia sẻ và nghĩa vụ liên quan đã được xem xét chưa?

Chẳng hạn, lưu địa chỉ giao hàng đến khi đơn hoàn tất có thể phục vụ trực tiếp giao hàng. Lưu lịch sử tọa độ GPS của người nhận 24 tháng để dự đoán sở thích mua sắm là xử lý khác về mục đích, tính cần thiết và tác động, dù đều liên quan đến cùng người dùng.

### 3.2. “Tương thích” và “cần thiết” không đồng nghĩa

Một thao tác **có vẻ liên quan** đến mục đích vẫn có thể thu thập quá mức.

Ví dụ, để gửi thông báo thay đổi lịch học, hệ thống có thể cần địa chỉ liên hệ hoặc kênh thông báo do người học lựa chọn. Không vì mục đích thông báo mà cần giữ cả ảnh giấy tờ, vị trí GPS chính xác, lịch sử duyệt web hoặc mọi tin nhắn riêng.

Tính tương thích giúp đánh giá mối quan hệ giữa các mục đích; **tính cần thiết và tương xứng** giúp giới hạn từng thao tác. Hai đánh giá bổ sung cho nhau, không thay thế nhau.

### 3.3. “Có quyền truy cập” không đồng nghĩa “có quyền dùng cho bất kỳ mục đích nào”

Nhân viên hỗ trợ có thể được cấp quyền xem số điện thoại để xác minh đơn và giải quyết khiếu nại. Quyền đó không tự cho phép họ xuất danh sách người mua để xây tệp quảng cáo cá nhân. Tương tự, hệ thống phân tích có thể đọc một bảng vì cấu hình kỹ thuật, nhưng vẫn phải tuân thủ phạm vi xử lý đã xác định.

Do đó, **phân quyền theo mục đích và vai trò** cần được bổ sung cho phân quyền đọc/ghi thông thường.

## 4. Thế nào là một mục đích sử dụng tiếp tương thích?

Khi dữ liệu đã được thu thập cho mục đích ban đầu, tổ chức có thể muốn **xử lý tiếp (further processing)** vì nhu cầu mới. Tính tương thích là việc xem xét **mối liên hệ giữa mục đích ban đầu và mục đích tiếp theo**, đặt trong bối cảnh thu thập, kỳ vọng của cá nhân, loại dữ liệu và hậu quả có thể xảy ra.

Đây không phải phép so khớp tên chức năng: “phân tích”, “cải thiện sản phẩm” hoặc “cá nhân hóa” là những nhãn quá rộng để kết luận tự động tương thích.

### 4.1. Các yếu tố đánh giá cốt lõi

| Yếu tố | Câu hỏi cần kiểm tra | Dấu hiệu nên thận trọng |
| --- | --- | --- |
| **Liên hệ giữa hai mục đích** | Mục đích mới hỗ trợ trực tiếp hay mở rộng hợp lý mục đích ban đầu? | Dùng dữ liệu phục vụ giao dịch cho hoạt động quảng cáo hoàn toàn khác |
| **Bối cảnh thu thập** | Dữ liệu được cung cấp trong quan hệ nào? Người dùng có thực sự có lựa chọn? | Nhà trường, người lao động, người bệnh hoặc dịch vụ thiết yếu khó từ chối |
| **Kỳ vọng hợp lý** | Người có dữ liệu có thể dự đoán cách dùng tiếp từ thông tin và hoàn cảnh lúc thu không? | Chia sẻ bất ngờ cho bên ngoài hoặc tạo hồ sơ nhạy cảm |
| **Bản chất dữ liệu** | Có dữ liệu sức khỏe, vị trí, trẻ em, sinh trắc, giao tiếp riêng tư hoặc dữ liệu suy luận không? | Dữ liệu đặc biệt riêng tư hoặc dễ gây hại nếu kết hợp |
| **Hậu quả đối với cá nhân** | Có ảnh hưởng quyền, cơ hội, tài chính, an toàn, danh tiếng hoặc quyền tự quyết không? | Phân loại sai, giám sát, phân biệt đối xử hoặc tiết lộ thông tin |
| **Biện pháp bảo vệ** | Có giảm trường, tổng hợp, tách danh tính, giới hạn truy cập và thời hạn không? | Dùng bản ghi định danh đầy đủ khi số liệu tổng hợp là đủ |
| **Phạm vi và bên nhận** | Có chuyển sang bộ phận/đối tác mới, khu vực mới hoặc mục đích bên nhận khác không? | Mất kiểm soát mục đích hoặc cho phép tái sử dụng rộng |
| **Thời hạn** | Có cần giữ dữ liệu lâu hơn so với mục đích ban đầu không? | Kéo dài không thời hạn chỉ vì có thể tạo thêm giá trị sau này |

Những yếu tố này cần **xem xét đồng thời**, không phải cộng điểm máy móc. Một thay đổi được cho là “rất gần” mục đích ban đầu vẫn có thể gây tác động lớn nếu sử dụng dữ liệu nhạy cảm hoặc ảnh hưởng trẻ em.

### 4.2. Ba mức phân loại phục vụ thảo luận

| Nhóm đánh giá | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| **Trực tiếp nằm trong mục đích đã xác định** | Thao tác là bước cần thiết hoặc đã dự kiến trong quy trình | Áp dụng căn cứ, giới hạn dữ liệu, quyền truy cập, bảo mật và lưu giữ đã xác lập; kiểm tra thao tác cụ thể |
| **Sử dụng tiếp có khả năng tương thích** | Mục đích bổ trợ liên quan, nằm trong kỳ vọng hợp lý, tác động được giảm phù hợp | Ghi nhận đánh giá tương thích, điều kiện xử lý, thông báo/kiểm soát bổ sung khi cần |
| **Mục đích khác biệt hoặc không thể chứng minh tương thích** | Mục đích xa, dữ liệu rất nhạy cảm, bất ngờ, tác động lớn hoặc chia sẻ rộng | Dừng triển khai đến khi đánh giá mục đích mới, căn cứ/điều kiện pháp lý, minh bạch, quyền và biện pháp phù hợp; có trường hợp không được triển khai |

Đây là khung **ra quyết định nội bộ**, không phải ba cấp kết luận pháp lý có giá trị giống nhau ở mọi quốc gia. Các quy định áp dụng có thể yêu cầu điều kiện riêng cho xử lý tiếp, nghiên cứu, lưu trữ vì lợi ích công hoặc thống kê.

### 4.3. Không nên coi một dấu hiệu là “giấy phép”

- **Người dùng đã đồng ý với mục đích A** không mặc nhiên có nghĩa mọi mục đích B đều được cho phép.
- **Dữ liệu được công khai** không có nghĩa tổ chức có thể khai thác vô hạn hoặc lập hồ sơ tùy ý.
- **Mục đích mới có lợi cho doanh nghiệp** không tự chứng minh nhu cầu hoặc tính tương thích.
- **Đã dùng mã bút danh** vẫn cần đánh giá khả năng liên kết người và mục đích.
- **Đã mã hóa và phân quyền** không giải quyết việc bản thân mục đích không phù hợp.
- **Đã cập nhật thông báo** không tự làm hợp pháp hoạt động xử lý thiếu căn cứ hoặc trái nguyên tắc.
- **Có căn cứ xử lý cho mục đích mới** không tự loại bỏ các nghĩa vụ giới hạn mục đích, tối thiểu hóa, minh bạch và bảo vệ khác.

## 5. Quy trình đánh giá tương thích trước khi xử lý tiếp

### 5.1. Sơ đồ quyết định tham khảo

```mermaid
flowchart TD
    A["Đề xuất thao tác hoặc mục đích sử dụng tiếp"] --> B["Ghi mục đích ban đầu, nguồn và điều kiện xử lý"]
    B --> C{"Thao tác nằm trong mục đích đã xác định?"}
    C -- "Có" --> D["Kiểm tra cần thiết, phạm vi, quyền, thời hạn và bảo mật"]
    C -- "Không / chưa rõ" --> E["Đánh giá mối liên hệ, bối cảnh, dữ liệu, tác động và bảo vệ"]
    E --> F{"Có thể chứng minh tương thích?"}
    F -- "Có điều kiện" --> G["Ghi nhận kết luận và điều kiện; rà soát căn cứ, minh bạch, quyền"]
    F -- "Không / không chắc" --> H["Xem xét mục đích và căn cứ xử lý mới; đánh giá tác động"]
    H --> I{"Đáp ứng đầy đủ yêu cầu áp dụng?"}
    I -- "Không" --> J["Không triển khai thao tác"]
    I -- "Có" --> K["Phê duyệt theo quy trình và kiểm soát"]
    D --> L["Triển khai có kiểm soát và giám sát"]
    G --> L
    K --> L
```

Sơ đồ giúp định tuyến quyết định. **Không suy ra** rằng một mục đích bị đánh giá không tương thích luôn có thể “khắc phục” chỉ bằng xin đồng ý mới; phạm vi xử lý được phép phải dựa trên các điều kiện pháp lý và quyền của cá nhân trong trường hợp cụ thể.

### 5.2. Tám bước thực hành

1. **Mô tả đề xuất:** Nêu dữ liệu nguồn, thao tác, mục đích mới, đầu ra, bên nhận, quy mô và thời điểm.
2. **Lập lại bối cảnh ban đầu:** Dữ liệu được thu khi nào, từ ai, với thông báo và căn cứ xử lý gì, trong quan hệ nào?
3. **Phân biệt mục đích và phương tiện:** Một công nghệ mới có thể chỉ thay cách thực hiện mục đích cũ, hoặc có thể tạo mục đích hoàn toàn mới.
4. **Đánh giá tính liên hệ và kỳ vọng:** Việc sử dụng tiếp có gắn chặt với mục đích đầu tiên và có thể được người dùng dự đoán không?
5. **Đánh giá tác động:** Có tăng khả năng giám sát, liên kết, suy luận, chia sẻ, quyết định bất lợi hoặc rủi ro cho nhóm dễ bị tổn thương không?
6. **Thử phương án ít dữ liệu:** Có thể không tạo bản ghi mức cá nhân, chỉ dùng tổng hợp, giảm tần suất, tách danh tính hoặc rút ngắn thời hạn không?
7. **Xác định điều kiện triển khai:** Căn cứ xử lý, thông báo, quản lý lựa chọn, quyền chủ thể, hợp đồng bên nhận, bảo mật, thời hạn và đánh giá tác động khi cần.
8. **Ghi nhận và giám sát:** Người phê duyệt, lý do, phạm vi, hạn hiệu lực, dữ liệu được phép, điểm kiểm soát và thời điểm rà soát.

Không đưa ra kết luận dựa trên một phép so sánh tên mục đích. Hồ sơ phải thể hiện lý do và điều kiện cụ thể, đủ để nhóm sản phẩm và người kiểm tra độc lập hiểu được.

## 6. Đánh giá thao tác xử lý trong từng giai đoạn vòng đời

### 6.1. Thu thập và ghi nhận

**Câu hỏi:** Mục đích nào đòi hỏi trường dữ liệu này, độ chi tiết này và việc lưu ở thời điểm này?

Ví dụ: Ứng dụng đặt hàng cần địa chỉ giao hàng nhưng không mặc nhiên cần vị trí GPS liên tục khi người dùng đóng ứng dụng. Nếu chỉ cần tên người nhận và địa chỉ, thu thêm bản chụp giấy tờ “để sau này xác minh” là một thay đổi đáng kể cần giải thích riêng.

**Kiểm soát:** Mỗi trường trong biểu mẫu/API được gắn với mục đích và điều kiện bắt buộc; thu theo thời điểm cần thiết; kiểm tra dữ liệu kỹ thuật phát sinh qua SDK và log.

### 6.2. Truy cập, tìm kiếm và xem hồ sơ

**Câu hỏi:** Người hoặc dịch vụ truy cập có cần dữ liệu đó để thực hiện nhiệm vụ thuộc mục đích đã xác định không?

Một nhân viên hỗ trợ được xem đơn hàng để giải quyết khiếu nại; nhân viên tiếp thị không tự động được xem lịch sử hỗ trợ riêng tư chỉ vì cả hai thuộc cùng tổ chức.

**Kiểm soát:** Phân quyền theo vai trò, phạm vi bản ghi và mục đích; giới hạn export; kiểm tra quyền phía máy chủ; kiểm toán truy cập phù hợp.

### 6.3. Sử dụng, biến đổi và phân tích

**Câu hỏi:** Phép tính tạo kết quả gì, có mô tả một người hoặc dẫn đến quyết định mới ngoài mục đích đã xác định không?

Đếm tổng số đơn đã hoàn thành trong ngày có thể ít xâm lấn hơn tạo nhãn “nguy cơ gặp khó khăn tài chính” cho từng khách. Dữ liệu dẫn xuất vẫn có thể liên quan đến người được xác định và phải được quản lý.

**Kiểm soát:** Giảm dữ liệu mức cá nhân, giới hạn sự kiện và đặc trưng, ghi nguồn gốc/phép tính, kiểm tra sai số và thời hạn.

### 6.4. Kết hợp với dữ liệu khác

**Câu hỏi:** Nối hai nguồn có tạo ra hồ sơ hoặc suy luận mà người dùng không thể dự đoán hợp lý không?

Ví dụ: nối lịch sử học tập với dữ liệu mạng xã hội để suy luận trạng thái tâm lý làm thay đổi đáng kể khả năng giám sát, cho dù mỗi nguồn dữ liệu riêng rẽ được thu cho mục đích nào đó.

**Kiểm soát:** Phê duyệt các khóa nối dữ liệu, giới hạn khả năng tra chéo, kiểm soát mục đích của bộ dữ liệu kết hợp và đánh giá tác động khi rủi ro tăng.

### 6.5. Chia sẻ và chuyển giao cho bên thứ ba

**Câu hỏi:** Bên nhận có cần đúng tập trường dữ liệu đó để thực hiện mục đích phù hợp không? Họ được phép dùng tiếp cho mục đích riêng không?

Nhà vận chuyển có thể cần thông tin người nhận của đơn đang giao. Việc gửi toàn bộ lịch sử mua sắm, giá trị đơn trong nhiều năm hoặc nhãn hành vi cho nhà vận chuyển không tự động tương thích với mục đích giao hàng.

**Kiểm soát:** Giới hạn trường, vai trò bên nhận, điều kiện sử dụng lại, thời hạn, trách nhiệm xóa/hoàn trả, an toàn thông tin và kiểm soát chuyển tiếp.

### 6.6. Lưu trữ, sao lưu và giữ dữ liệu

**Câu hỏi:** Dữ liệu còn cần cho mục đích nào, với căn cứ giữ và thời hạn nào? Bản sao phục vụ chức năng hay khôi phục?

Ví dụ, backup phục vụ phục hồi sau sự cố có mục đích riêng và cần được quản lý, nhưng không vì có backup mà được dùng bản backup để khai thác quảng cáo. Log bảo mật có thể cần thiết nhưng không nên ghi vô thời hạn thông tin cá nhân ngoài nhu cầu.

**Kiểm soát:** Lịch hết hạn theo loại dữ liệu và mục đích, quyền truy cập theo chức năng, quy tắc đối với bản sao và biện pháp ngăn dữ liệu đã xóa tái xuất hiện khi phục hồi.

### 6.7. Xóa, ẩn danh hoặc hạn chế xử lý

**Câu hỏi:** Khi mục đích hoàn tất, khi có yêu cầu quyền hợp lệ hoặc khi không còn điều kiện xử lý, những dữ liệu nào và hệ thống nào cần cập nhật?

Việc lưu một bản sao ở kho phân tích sau khi dữ liệu nguồn đã hết thời hạn có thể kéo dài việc xử lý ngoài nhu cầu nếu không có mục đích và căn cứ riêng phù hợp.

**Kiểm soát:** Phân loại dữ liệu theo mục đích, bản đồ nguồn–bản sao, truyền sự kiện cập nhật/xóa có xác minh, áp dụng ngoại lệ giữ khi hợp pháp và xử lý dữ liệu dẫn xuất.

## 7. Ma trận thao tác – mục đích

Giả sử hệ thống có ba mục đích đã được đánh giá riêng:

- **P-ORDER:** Xử lý và giao đơn hàng.
- **P-SUPPORT:** Giải quyết yêu cầu hỗ trợ.
- **P-ANALYTICS:** Thống kê hiệu quả vận hành bằng dữ liệu ở mức cần thiết.

Ma trận sau minh họa cách hỏi tính tương thích theo từng thao tác, **không thay cho việc kiểm tra căn cứ và điều kiện pháp lý**.

| Thao tác đề xuất | Mục đích được viện dẫn | Đánh giá sơ bộ | Hành động phù hợp |
| --- | --- | --- | --- |
| Gửi tên và địa chỉ của đơn đang giao cho nhà vận chuyển | P-ORDER | Có quan hệ trực tiếp với việc giao đơn | Giới hạn theo đơn; kiểm soát bên nhận và thời hạn |
| Đọc đơn của khách để giải quyết khiếu nại đã mở | P-SUPPORT | Có quan hệ trực tiếp với yêu cầu hỗ trợ | Cấp quyền theo vụ việc, ghi nhận thao tác phù hợp |
| Tổng hợp số đơn thành công theo ngày | P-ANALYTICS | Có thể phù hợp với mục đích thống kê đã xác định | Ưu tiên thống kê không gắn danh tính; kiểm tra nhóm nhỏ |
| Gửi toàn bộ bảng số điện thoại cho đối tác quảng cáo | P-ORDER | Mục đích khác với việc giao đơn | Không thực hiện nếu chưa có đánh giá và điều kiện xử lý riêng hợp lệ |
| Nối lịch sử mua với dữ liệu vị trí để dự đoán thu nhập | P-ANALYTICS | Vượt xa thống kê vận hành thông thường; tăng nguy cơ suy luận | Đánh giá mục đích mới, tính cần thiết, tác động; cân nhắc bỏ xử lý |
| Giữ nội dung hội thoại hỗ trợ vô thời hạn vì “có thể hữu ích” | P-SUPPORT | Khó chứng minh thời hạn phù hợp | Gắn chính sách lưu giữ theo mục đích/nghĩa vụ, hết hạn |
| Dùng bản backup để khôi phục sau sự cố | Mục đích phục hồi đã được xác định | Có thể cần thiết cho khả năng phục hồi | Giới hạn truy cập và sử dụng; quản lý vòng đời và restore |
| Dùng bản backup để lập danh sách gửi khuyến mại | P-ORDER | Không tự tương thích với giao đơn hoặc phục hồi | Ngăn sử dụng ngoài mục đích; đánh giá riêng nếu có đề xuất mới |

**Vì sao cần ghi “mục đích được viện dẫn”?** Khi một nhóm nói “chúng tôi chỉ chạy câu lệnh SELECT” hoặc “chúng tôi đã có quyền đọc bảng”, câu hỏi quản trị vẫn là **SELECT để đạt kết quả gì và ai sẽ sử dụng kết quả đó**.

## 8. Khi thay đổi phương tiện kỹ thuật nhưng giữ nguyên mục đích

Không phải thay đổi kỹ thuật nào cũng tạo một mục đích mới. Chẳng hạn, chuyển từ cơ sở dữ liệu cũ sang hệ thống mới để tiếp tục quản lý tài khoản có thể vẫn phục vụ cùng mục đích, nhưng vẫn cần rà soát:

- Có thêm nhà cung cấp, người có quyền hoặc khu vực lưu trữ khác không?
- Có phát sinh thêm dữ liệu qua log, công cụ giám sát, SDK hoặc dịch vụ phụ trợ không?
- Thời hạn lưu và bản sao có thay đổi không?
- Có chuyển từ tính toán tại nguồn sang tạo hồ sơ tập trung hay không?
- Công nghệ mới có dùng dữ liệu để huấn luyện sản phẩm của bên nhận hoặc mục đích riêng không?
- Quyền của chủ thể dữ liệu và điều kiện minh bạch có còn được hỗ trợ không?

**Kết luận:** Giữ tên mục đích cũ không tự loại bỏ rủi ro của cách thực hiện mới. Đánh giá mục đích phải đi cùng đánh giá phạm vi thao tác, bên nhận và tác động.

## 9. Tương thích khi sử dụng dữ liệu cho thống kê, nghiên cứu và cải thiện dịch vụ

Nhiều hoạt động xử lý tiếp được đề xuất với các tên như “thống kê”, “nghiên cứu”, “cải thiện chất lượng” hoặc “thử nghiệm mô hình”. Những hoạt động này **có thể hợp lý trong một số điều kiện**, nhưng cần làm rõ:

1. **Đầu ra cụ thể:** Báo cáo số lượng, phân tích nhóm hay dự đoán từng cá nhân?
2. **Mức định danh:** Có cần lưu lịch sử đầy đủ kèm `user_id` hoặc email không?
3. **Khả năng tái nhận diện:** Nhóm thống kê có quá nhỏ, có thể kết hợp với nguồn khác không?
4. **Mục đích sử dụng kết quả:** Chỉ chỉnh sửa giao diện hay quyết định quyền lợi/cơ hội của từng người?
5. **Tác động và bên nhận:** Có phân loại nhạy cảm, chia sẻ cho đối tác, dùng để quảng cáo không?
6. **Điều kiện xử lý:** Có ngoại lệ hoặc quy định riêng dành cho nghiên cứu, lưu trữ, thống kê theo chế độ pháp lý áp dụng không? Biện pháp bảo vệ nào phải có?

Ví dụ, tính số lượt hoàn tất bài học để tìm nội dung khó thường ít xâm lấn hơn việc tạo hồ sơ tâm lý từng học sinh rồi bán nhãn đó cho bên thứ ba. Cả hai đều có thể được gọi là “phân tích dữ liệu”, nhưng **mục đích thực tế và hậu quả** rất khác.

Một số khuôn khổ pháp lý dành cơ chế xử lý tiếp riêng cho nghiên cứu, lưu trữ vì lợi ích công hoặc thống kê khi có điều kiện và biện pháp bảo vệ. Không nên áp dụng cơ chế đó cho mọi hoạt động tự gắn nhãn “research” hoặc “analytics”, cũng không suy ra rằng mọi phép thống kê đều tự động ẩn danh.

## 10. Xử lý dữ liệu phát sinh và suy luận

### 10.1. Mục đích mới có thể ẩn trong đầu ra phát sinh

Từ các sự kiện người dùng, hệ thống tạo:

```text
Bản ghi nguồn: học viên hoàn tất bài lúc 20:30
         ↓
Chỉ số: số ngày hoạt động trong 30 ngày
         ↓
Nhãn: nhóm "ít tương tác"
         ↓
Dự đoán: điểm "nguy cơ bỏ học"
         ↓
Hành động: ưu tiên / từ chối một chương trình hỗ trợ
```

Mỗi bước có thể phục vụ một mục đích khác nhau. Một sự kiện ban đầu được thu để lưu tiến độ không tự động có nghĩa người học đã được thông báo hoặc có điều kiện xử lý phù hợp cho mọi bước lập hồ sơ và quyết định về sau.

### 10.2. Những câu hỏi phải được giải thích

- Dữ liệu phát sinh có còn liên quan đến người xác định hoặc có thể xác định không?
- Có suy luận thông tin nhạy cảm mà cá nhân chưa cung cấp trực tiếp không?
- Độ tin cậy, sai số và khả năng thiên lệch được kiểm tra ra sao?
- Kết quả được sử dụng để gợi ý, hỗ trợ hay quyết định có tác động đáng kể?
- Có đưa sang hệ thống khác, đối tác hoặc mô hình mới ngoài mục đích đã mô tả không?
- Khi dữ liệu nguồn được sửa/xóa, nhãn và điểm dự đoán phụ thuộc được xử lý thế nào?

**Mã hóa, bút danh hóa hoặc chuyển sang embedding không tự loại bỏ yêu cầu giới hạn mục đích.** Một vector, điểm số hay nhãn vẫn có thể giúp suy luận hoặc liên kết một người.

### 10.3. Dùng dữ liệu cá nhân để huấn luyện hoặc cải tiến mô hình

Không nên coi “huấn luyện AI” là tên gọi đủ cụ thể cho mọi trường hợp. Cần xác định **tập đầu vào, việc tiền xử lý, mục tiêu mô hình, nơi gửi, loại đầu ra, khả năng ghi nhớ dữ liệu, người dùng kết quả và thời gian giữ**.

Ví dụ, sử dụng nội dung hội thoại hỗ trợ khách hàng để cải thiện bộ phân loại câu hỏi có thể đặt ra vấn đề khác với xử lý hội thoại chỉ để giải quyết từng yêu cầu hỗ trợ. Nếu chuyển dữ liệu cho nhà cung cấp mô hình, cũng phải đánh giá vai trò bên nhận, việc dùng lại cho mục đích riêng, log, thời hạn và các điều kiện xử lý phù hợp.

## 11. Tương thích mục đích với chia sẻ dữ liệu

### 11.1. Một bên nhận có thể có nhiều mục đích

Một nhà cung cấp tin nhắn có thể nhận số điện thoại để gửi mã xác minh. Nếu bên nhận muốn dùng số điện thoại đó để tạo mạng quảng cáo riêng, đã xuất hiện **mục đích mới**, không còn chỉ là dịch vụ gửi mã.

Việc tích hợp phải xác định ít nhất:

| Nội dung | Câu hỏi cần chốt |
| --- | --- |
| Loại dữ liệu | Trường nào phải chuyển để thực hiện dịch vụ? |
| Mục đích | Mỗi bên xử lý dữ liệu nhằm kết quả gì? |
| Vai trò/trách nhiệm | Bên nào quyết định mục đích, bên nào xử lý theo hướng dẫn? |
| Sử dụng tiếp | Có được kết hợp, phân tích, dùng cho sản phẩm riêng hoặc chia sẻ tiếp không? |
| Truy cập và bảo mật | Nhân sự, hệ thống và nhà thầu phụ nào được truy cập? |
| Địa điểm/khu vực | Dữ liệu được lưu, xử lý hoặc truy cập từ đâu theo cấu hình thực tế? |
| Thời hạn | Khi hoàn tất dịch vụ, dữ liệu được giữ, trả lại, xóa hoặc giảm định danh thế nào? |
| Yêu cầu của cá nhân | Hai bên phối hợp truy cập, sửa, xóa và phản hồi ra sao? |
| Sự cố | Ai phát hiện, thông báo và xử lý khi có rủi ro? |

Đánh giá hợp đồng không thay cho đánh giá dữ liệu thực tế được API gửi đi. Nếu payload chứa họ tên, lịch sử giao dịch và vị trí trong khi đối tác chỉ cần một mã đơn, biện pháp ưu tiên là **giảm payload**.

### 11.2. Trường hợp chia sẻ lại giữa các bộ phận nội bộ

Một nhóm phân tích nội bộ cũng là bên sử dụng dữ liệu cho mục đích cụ thể. Không nên coi tổ chức là “một nơi” rồi cho phép mọi nhóm dùng mọi nguồn dữ liệu.

Ví dụ, đội xử lý khiếu nại cần nội dung cuộc trao đổi để hỗ trợ khách hàng; đội sản phẩm có thể cần thống kê số khiếu nại theo loại; đội quảng cáo không tự nhiên có nhu cầu đọc nguyên văn toàn bộ nội dung hỗ trợ.

Phân quyền, danh mục dữ liệu, kiểm soát xuất và thỏa thuận sử dụng dữ liệu nội bộ giúp ràng buộc mục đích khi không có giao dịch chuyển dữ liệu sang pháp nhân khác.

## 12. Gắn mục đích với trường dữ liệu, vai trò và chính sách

### 12.1. Purpose registry – sổ mục đích xử lý

Một danh mục mục đích nên mô tả ít nhất:

| Thuộc tính | Ý nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| `purpose_id` | Mã ổn định để truy vết mục đích | `PURPOSE-SHIP-01` |
| Tên mục đích | Kết quả nghiệp vụ cụ thể | Giao đơn hàng đang xử lý |
| Chủ sở hữu | Người chịu trách nhiệm đánh giá | Nhóm vận hành đơn hàng |
| Nguồn dữ liệu | Dữ liệu nhận từ đâu | Biểu mẫu người nhận và đơn hàng |
| Trường được phép | Tập tối thiểu cần thiết | Tên, địa chỉ, số liên hệ của đơn |
| Thao tác | Thu, lưu, truy vấn, chuyển, sửa, xóa | Truyền cho nhà vận chuyển, cập nhật trạng thái |
| Vai trò | Đối tượng được phép thao tác | Dịch vụ vận chuyển, người xử lý đơn |
| Bên nhận | Các bên nội bộ và bên ngoài | Nhà vận chuyển phụ trách đơn |
| Căn cứ/điều kiện xử lý | Kết quả đánh giá theo chế độ áp dụng | Tham chiếu hồ sơ phê duyệt |
| Thông báo và lựa chọn | Nội dung/luồng tương ứng | Thông báo tại bước đặt đơn |
| Thời hạn lưu | Điều kiện hết hạn hoặc căn cứ giữ | Theo chính sách đơn hàng đã phê duyệt |
| Xử lý quyền | Quy trình truy cập, sửa, xóa, hạn chế | Tham chiếu quy trình yêu cầu dữ liệu |
| Đánh giá rủi ro | Tác động, kiểm soát, ngày rà soát | Kết quả đánh giá và chủ sở hữu |

Danh mục mục đích nên mô tả **metadata và quy tắc**, không cần sao chép giá trị dữ liệu cá nhân thật vào tài liệu quản trị. Các trường như căn cứ, thời hạn hoặc cơ chế xử lý phải dẫn đến hồ sơ thực tế đã được chấp thuận.

### 12.2. Ma trận mục đích–trường dữ liệu–thao tác

| Trường dữ liệu | Giao đơn | Gửi thông báo giao dịch | Báo cáo số đơn |
| --- | --- | --- | --- |
| Mã đơn hàng | Được dùng cho xử lý đơn | Có thể dùng cho thông báo | Có thể dùng để đếm |
| Tên người nhận | Chỉ khi cần giao | Không mặc định cần | Không cần nếu chỉ đếm |
| Số điện thoại nhận hàng | Chỉ cho liên hệ giao | Chỉ nếu kênh thông báo phù hợp | Không cần nếu chỉ đếm |
| Địa chỉ chi tiết | Khi cần giao đến địa chỉ | Không mặc định cần | Không cần trong báo cáo tổng |
| Trạng thái đơn | Cần để vận hành | Có thể cần nội dung cập nhật | Cần để đếm theo trạng thái |
| Lịch sử vị trí chi tiết | Không mặc định cần | Không mặc định cần | Không cần cho chỉ số đơn thành công |

Bảng mô tả cách suy nghĩ, không phải danh sách bắt buộc đối với mọi doanh nghiệp. Một trường có thể được dùng cho nhiều mục đích, nhưng mỗi mục đích phải có **đánh giá và quyền truy cập riêng**, thay vì vì đã thu một lần nên được phép dùng lại không giới hạn.

## 13. Đưa giới hạn mục đích vào kiến trúc kỹ thuật

### 13.1. Phân quyền dựa trên vai trò và ngữ cảnh mục đích

RBAC (kiểm soát truy cập theo vai trò) trả lời “vai trò nào được dùng chức năng nào?”. Để thực thi mục đích, có thể cần thêm chính sách theo **ngữ cảnh**: loại yêu cầu, bản ghi liên quan, mục đích đã được phê duyệt và tình trạng quyền/lựa chọn của người dùng khi áp dụng.

Ví dụ người phụ trách vận chuyển có thể xem số liên hệ **chỉ với đơn được phân công**, trong thời gian xử lý. Quyền truy cập dữ liệu không nên tự động mở rộng sang những đơn khác hoặc nghiệp vụ quảng cáo.

### 13.2. Ví dụ logic kiểm tra chính sách trong ứng dụng

Đoạn JavaScript sau mô tả nguyên tắc từ chối thao tác khi thiếu mục đích được phê duyệt. Đây là ví dụ khái niệm cho phía máy chủ, **chưa phải hệ thống cấp quyền hoàn chỉnh**:

```javascript
// Mục đích chỉ được phép khi có cấu hình chính sách tương ứng.
const purposePolicy = {
  "SHIP_ORDER": {
    allowedActions: ["read_recipient", "send_to_carrier"],
    allowedFields: ["recipient_name", "recipient_phone", "delivery_address"],
  },
  "ORDER_STATS": {
    allowedActions: ["aggregate_completed_orders"],
    allowedFields: ["order_status", "completed_day"],
  },
};

function isAllowed(request) {
  const policy = purposePolicy[request.purposeId];
  if (!policy) return false;

  const actionAllowed = policy.allowedActions.includes(request.action);
  const fieldsAllowed = request.fields.every((field) =>
    policy.allowedFields.includes(field)
  );

  return actionAllowed && fieldsAllowed;
}

// Ví dụ: thao tác thống kê không được lấy số điện thoại.
isAllowed({
  purposeId: "ORDER_STATS",
  action: "aggregate_completed_orders",
  fields: ["order_status", "recipient_phone"],
}); // false
```

Trong triển khai thực tế, còn phải xác thực người gọi, kiểm tra quyền theo bản ghi và tổ chức, điều kiện pháp lý/lựa chọn của chủ thể dữ liệu, hợp đồng bên nhận, môi trường, kiểm toán và cả rủi ro dữ liệu phát sinh ngoài payload. Việc client tự gửi một chuỗi `purposeId` **không thể là bằng chứng** người gọi được phép chọn bất kỳ mục đích nào.

### 13.3. Kiểm soát trên đường đi của dữ liệu

- **Tại điểm thu thập:** Biểu mẫu/API biết mục đích và chỉ chấp nhận các trường cần thiết.
- **Tại xử lý nghiệp vụ:** Dịch vụ áp dụng quyền truy cập theo bản ghi, vai trò và mục đích.
- **Tại kho phân tích:** Chỉ truyền trường, độ chi tiết và thời hạn cần cho phép đo.
- **Tại bên nhận:** Cấu hình luồng xuất theo mục đích và tập trường đã phê duyệt; không dùng một API export “tất cả” cho mọi nhiệm vụ.
- **Tại log/cache/backup:** Đảm bảo bản sao phục vụ đúng mục tiêu vận hành, được bảo vệ và có vòng đời phù hợp.
- **Tại bước xóa:** Ngừng xử lý khi mục đích/căn cứ không còn và xử lý bản sao, dữ liệu dẫn xuất theo điều kiện áp dụng.

### 13.4. Ghi nhật ký quyết định mà không tạo thêm thu thập quá mức

Nhật ký kiểm toán có thể ghi **ai/role nào, thao tác gì, mục đích được chấp thuận, mã đối tượng hoặc sự kiện, thời điểm và kết quả** ở mức cần thiết. Không nên đưa toàn bộ họ tên, số giấy tờ, nội dung nhạy cảm hoặc payload thô vào log chỉ để chứng minh có một quyết định.

## 14. Khi mục đích thay đổi: minh bạch, lựa chọn và căn cứ xử lý

### 14.1. Kiểm tra lại điều kiện, không chỉ sửa thông báo

Trước khi dùng dữ liệu cho mục đích mới, cần xem xét:

- Mục đích mới có **tương thích** với mục đích cũ trong bối cảnh áp dụng không?
- Căn cứ và các điều kiện xử lý phù hợp là gì? Có yêu cầu cụ thể về đồng ý, thông báo, đại diện, dữ liệu nhạy cảm hoặc chuyển dữ liệu không?
- Thông tin đã cung cấp cho cá nhân có phản ánh mục đích mới và bên nhận mới không?
- Người có dữ liệu có những quyền/lựa chọn nào và có thể thực hiện dễ dàng không?
- Có cần rà soát hợp đồng, đánh giá tác động và cập nhật chính sách kỹ thuật không?

Một văn bản thông báo minh bạch là cần thiết khi áp dụng, nhưng **thông báo không tự thay thế căn cứ xử lý**, cũng không khiến hoạt động vượt mức trở nên phù hợp.

### 14.2. Đồng ý có phạm vi và không phải lựa chọn mặc định cho mọi trường hợp

Tùy quy định, một hoạt động có thể dựa trên các căn cứ xử lý khác nhau. Nếu **đồng ý** là căn cứ phải sử dụng trong tình huống cụ thể, cần xác định ai có quyền đồng ý, mục đích nào được bao phủ, mức độ tự nguyện, cách ghi nhận và khả năng rút lại theo yêu cầu pháp lý tương ứng.

**Ví dụ:** Đồng ý nhận thông báo về đơn hàng (nếu có áp dụng cơ chế đồng ý cụ thể) không tự động bao gồm việc chuyển lịch sử mua hàng cho bên quảng cáo. Không nên gộp hai mục đích vào câu “đồng ý mọi xử lý để nâng cao trải nghiệm” nếu điều này khiến cá nhân không hiểu hoặc không có lựa chọn thực tế.

### 14.3. Đảm bảo không thay đổi mục đích âm thầm

Tình huống thường gặp: một SDK được bổ sung để ghi lỗi nhưng đồng thời gửi các sự kiện người dùng sang nhà cung cấp với mục đích riêng; hoặc nhóm nghiệp vụ dần sử dụng dữ liệu hỗ trợ khách hàng để chấm điểm người dùng. Các thay đổi kiểu này có thể diễn ra ngoài biểu mẫu thu thập.

Cần đưa **đánh giá mục đích** vào các điểm kiểm soát như phê duyệt tính năng mới, tích hợp SDK, tạo dashboard, kết hợp kho, cấp quyền truy cập mới và thay đổi đối tác.

## 15. Thời hạn lưu và xóa theo mục đích

### 15.1. Một bản ghi có thể phục vụ nhiều mục đích với thời hạn khác nhau

Giả sử một đơn hàng ban đầu phục vụ giao hàng; một số thông tin về giao dịch có thể còn cần để giải quyết khiếu nại hoặc đáp ứng nghĩa vụ hợp pháp. Điều đó không đồng nghĩa mọi trường dữ liệu phải tiếp tục được giữ hoặc tiếp tục phục vụ quảng cáo.

Thay vì chỉ có cột `retention_days` chung cho cả tài khoản, có thể quản trị theo **loại dữ liệu + mục đích + căn cứ giữ + hệ thống + hành động khi hết hạn**.

| Loại dữ liệu | Mục đích minh họa | Câu hỏi về thời hạn |
| --- | --- | --- |
| Vị trí người giao tại thời điểm giao | Hỗ trợ hoàn tất đơn đang vận chuyển | Có cần lưu lịch sử chi tiết sau khi đơn hoàn tất không? |
| Nội dung tương tác hỗ trợ | Giải quyết yêu cầu cụ thể | Khi nào vụ việc kết thúc? Có nghĩa vụ giữ nào áp dụng? |
| Số liệu tổng hợp vận hành | Phân tích xu hướng | Có thể dùng thống kê ít định danh và giữ theo kỳ báo cáo không? |
| Nhật ký xác thực | Phát hiện sự cố an toàn | Mốc giữ nào hợp lý với nhu cầu điều tra và rủi ro dữ liệu? |
| Hồ sơ phục vụ nghĩa vụ pháp lý | Đáp ứng nghĩa vụ cụ thể | Trường nào bắt buộc, ai được xem, hết nghĩa vụ thì xử lý ra sao? |

### 15.2. Khi một mục đích chấm dứt

Tùy bối cảnh, có thể cần **ngừng thu thập, ngừng truy cập, ngừng chia sẻ**, sau đó xóa, hết hạn, giảm định danh hoặc giữ theo mục đích/căn cứ còn lại được xác định phù hợp.

Việc một mục đích chấm dứt không nhất thiết cho phép xóa toàn bộ bản ghi ngay lập tức nếu có nghĩa vụ giữ hợp lệ; ngược lại, còn nghĩa vụ giữ một số trường cũng không cho phép toàn bộ phòng ban dùng lại mọi trường cho mục đích mới.

### 15.3. Dữ liệu nguồn, bản sao và dữ liệu dẫn xuất

Cần biết dữ liệu tồn tại ở database chính, replica, cache, kho phân tích, chỉ mục tìm kiếm, log, tệp xuất, bản sao lưu và đối tác. Dữ liệu phát sinh như điểm phân nhóm, dự đoán hoặc embedding cũng có thể liên quan tới cá nhân.

Một yêu cầu xóa hoặc ngừng mục đích xử lý cần được đánh giá trên các nơi phụ thuộc. Với backup không thể xóa chọn lọc tức thời, cần vòng đời hữu hạn phù hợp, bảo vệ bản sao và quy trình ngăn dữ liệu cũ tái xuất hiện ngoài ý muốn sau phục hồi.

## 16. Tương thích mục đích với quyền của chủ thể dữ liệu

Các quy định áp dụng có thể trao cho cá nhân quyền được thông tin, truy cập, chỉnh sửa, yêu cầu xóa, phản đối, hạn chế xử lý hoặc rút lại đồng ý trong những điều kiện nhất định.

Khi đáp ứng yêu cầu, cần biết **dữ liệu nào được xử lý cho mục đích nào**:

- Một yêu cầu phản đối sử dụng dữ liệu cho một mục đích có thể cần ngừng luồng sử dụng/đối tác tương ứng.
- Khi sửa dữ liệu nguồn, các chỉ số dẫn xuất phục vụ mục đích hiện hành có thể cần cập nhật.
- Khi xóa dữ liệu theo yêu cầu hợp lệ, các bản sao và bên nhận liên quan có thể cần được xử lý trong phạm vi áp dụng.
- Khi cá nhân hỏi dữ liệu được dùng làm gì, tổ chức cần mô tả hoạt động xử lý thực tế, bao gồm phân tích và chia sẻ phù hợp.
- Với dữ liệu liên quan nhiều người, trẻ em hoặc người có người đại diện, phải xem xét quyền và lợi ích của những cá nhân khác, cũng như cách xác minh người yêu cầu.

**Lỗi thiết kế thường gặp:** Chỉ lưu một cờ `user_consented = true` cho mọi loại xử lý, không biết người dùng đã đưa ra lựa chọn cho mục đích nào, khi nào hoặc ở phiên bản thông báo nào. Cơ chế phù hợp cần quản lý **phạm vi và trạng thái lựa chọn theo từng mục đích** khi quy định yêu cầu.

## 17. Đánh giá tác động quyền riêng tư khi mục đích thay đổi

**Privacy Impact Assessment (PIA)** giúp xem xét việc xử lý dữ liệu ảnh hưởng đến cá nhân ra sao và cách giảm tác động. Một số chế độ pháp lý yêu cầu hình thức **Data Protection Impact Assessment (DPIA)** hoặc hồ sơ tương ứng trong trường hợp nhất định.

Một thay đổi mục đích đặc biệt cần được rà soát khi:

- Tăng khả năng theo dõi hoặc liên kết hành vi người dùng theo thời gian.
- Tạo nhãn, phân loại hoặc dự đoán nhạy cảm từ dữ liệu thông thường.
- Sử dụng dữ liệu trẻ em, người lao động, bệnh nhân hoặc người khó từ chối dịch vụ.
- Chuyển dữ liệu sang đối tác, khu vực hoặc nền tảng mô hình mới.
- Dùng dữ liệu để đưa ra quyết định ảnh hưởng đáng kể đến quyền, cơ hội, tài chính hay an toàn.
- Kéo dài thời gian giữ hoặc tăng số người có quyền truy cập.
- Kết hợp nhiều nguồn khiến người dùng khó nhận biết việc sử dụng thực tế.

### 17.1. Bảng đánh giá mục đích mới

| Thành phần | Nội dung cần ghi |
| --- | --- |
| Mục đích ban đầu | Dữ liệu được thu hoặc xử lý để làm gì |
| Đề xuất sử dụng tiếp | Kết quả nào sẽ được tạo, ai sẽ dùng |
| Mối liên hệ | Vì sao mục đích mới được cho là liên quan hoặc không liên quan |
| Ngữ cảnh thu thập | Kỳ vọng hợp lý, quan hệ và khả năng lựa chọn của cá nhân |
| Dữ liệu và thao tác | Trường nguồn, phạm vi, tần suất, kết hợp, suy luận, chia sẻ |
| Đối tượng bị ảnh hưởng | Các nhóm người dùng, nhóm dễ bị tổn thương, người liên quan gián tiếp |
| Hậu quả và khả năng sai | Ảnh hưởng khi dự đoán sai, lộ hoặc dùng sai |
| Phương án giảm dữ liệu | Không xử lý, tổng hợp, giảm trường, bút danh hóa, giới hạn thời gian |
| Điều kiện và căn cứ | Đánh giá pháp lý, minh bạch, quyền cá nhân, nhà cung cấp |
| Kết luận và hạn chế | Chấp thuận/phải bổ sung/không triển khai; điều kiện thực thi |
| Trách nhiệm và rà soát | Người phê duyệt, nhóm vận hành, ngày kiểm tra lại |

Không cần gán một mức độ rủi ro cố định cho mọi tình huống. Đánh giá phải căn cứ quy mô, loại dữ liệu, tác động, khả năng xảy ra và các biện pháp kiểm soát thực tế.

### 17.2. Mối liên hệ với threat modeling

**Threat modeling** hỏi ai có thể truy cập, sửa hoặc lấy cắp dữ liệu trái phép. **Đánh giá tương thích mục đích và PIA** hỏi liệu chính hoạt động xử lý do tổ chức dự kiến có phù hợp, cần thiết và tôn trọng quyền cá nhân hay không. Cần cả hai: một pipeline được mã hóa hoàn chỉnh vẫn có thể tạo hồ sơ vượt mục đích.

## 18. Tình huống thực hành: Nền tảng học trực tuyến

### 18.1. Bối cảnh

Một nền tảng học trực tuyến thu email, thông tin đăng ký khóa học, kết quả bài làm và thời điểm hoàn tất bài. Mục đích được công bố là **quản lý tài khoản, cung cấp bài học, hiển thị tiến độ và gửi thông báo về khóa đã đăng ký**. Nhóm sản phẩm đưa ra bốn đề xuất:

1. Tính số lượt hoàn tất theo bài để biết bài nào khó.
2. Tạo “điểm tập trung” theo thời gian di chuột và các cú nhấp từng giây.
3. Chia sẻ lịch sử học theo cá nhân cho đối tác quảng cáo để nhắm mục tiêu.
4. Gửi danh sách học viên cần hỗ trợ cho giảng viên phụ trách khóa học.

### 18.2. Phân tích từng đề xuất

| Đề xuất | Mối liên hệ với mục đích ban đầu | Rủi ro và câu hỏi cần giải quyết | Hướng xử lý minh họa |
| --- | --- | --- | --- |
| Thống kê hoàn tất bài | Có liên hệ với chất lượng nội dung học | Có cần định danh học viên hoặc lịch sử chi tiết không? | Ưu tiên tổng hợp tại nguồn, giới hạn kỳ và nhóm thống kê |
| Điểm “tập trung” từ tương tác dày đặc | Có mục tiêu hỗ trợ học nhưng tạo giám sát/suy luận mới | Độ chính xác, cần thiết, kỳ vọng, tác động và nhóm trẻ em? | Không thu chỉ vì công nghệ cho phép; đánh giá mục đích/PIA, phương án ít xâm lấn |
| Lịch sử học sang quảng cáo | Xa mục đích cung cấp khóa học | Chia sẻ ngoài dự kiến, tác động lập hồ sơ, bên nhận sử dụng tiếp | Không gửi nếu chưa xác định mục đích và điều kiện xử lý riêng phù hợp; cân nhắc bỏ đề xuất |
| Danh sách cần hỗ trợ cho giảng viên | Có thể gắn với việc hỗ trợ học | Ai được xem, dự đoán có chính xác và có gây kỳ thị không? | Giới hạn giảng viên phụ trách, trường dữ liệu và quy trình xem xét |

Các kết luận trên là **định hướng đánh giá**, không khẳng định phép thống kê luôn hợp pháp hoặc việc liên hệ giảng viên luôn được phép. Cần kiểm tra điều kiện xử lý, độ tuổi người học, nội dung thông báo và quy định áp dụng.

### 18.3. Thiết kế hai luồng có cùng dữ liệu nguồn nhưng mục đích khác nhau

```mermaid
flowchart LR
    A["Sự kiện hoàn tất bài học"] --> B["Pipeline thống kê"]
    B --> C["Báo cáo số lượt theo bài / ngày"]
    A -. "Chỉ khi được đánh giá và đáp ứng điều kiện" .-> D["Pipeline phân tích cấp cá nhân"]
    D --> E["Chỉ số phục vụ hỗ trợ theo mục đích đã duyệt"]
    E --> F["Giảng viên được phân công"]
    D -. "Không tự động chuyển" .-> G["Đối tác quảng cáo"]
```

Thiết kế này nhấn mạnh **sự khác biệt giữa kết quả tổng hợp và đầu ra cấp cá nhân**. Hệ thống cần kiểm soát đường dữ liệu, chứ không chỉ đặt nhãn “analytics” cho cả hai pipeline.

### 18.4. Ví dụ giảm payload

Nếu chỉ cần thống kê số lượt hoàn thành theo bài, đầu ra có thể là:

```json
{
  "lesson_code": "LESSON-015",
  "date": "2026-11-30",
  "completed_count": 186
}
```

Không tự động đưa tên, email, mã học viên, vị trí hoặc nội dung bài làm vào báo cáo này. Khi nhóm thống kê quá nhỏ, vẫn cần kiểm tra khả năng suy luận/tái nhận diện từ các bộ lọc. SDK, log, cookie và metadata hạ tầng cũng cần được đánh giá vì chúng có thể xử lý dữ liệu cá nhân ngoài payload hiển thị.

### 18.5. Quyết định quản trị

Nhóm sản phẩm ghi mục đích và giá trị cụ thể; kỹ sư thiết kế luồng giới hạn trường và quyền; nhóm privacy/pháp chế rà soát căn cứ, minh bạch và quyền người học; security kiểm tra đường truyền và truy cập; người vận hành gắn thời hạn và cơ chế cập nhật/xóa. Nếu người học có trẻ em hoặc người phụ thuộc, cần xem thêm ngưỡng tuổi, người đại diện và tác động không cân xứng theo pháp luật áp dụng.

**Bài học:** Một bộ dữ liệu học tập có thể phục vụ nhiều thao tác, nhưng mỗi mục đích dẫn đến **mức dữ liệu, người có quyền và điều kiện xử lý** khác nhau. Không nên áp một giấy phép sử dụng chung cho toàn bộ dữ liệu.

## 19. Tình huống thực hành thứ hai: Dữ liệu đơn hàng và đề xuất tiếp thị

Một ứng dụng bán hàng thu tên, email, số liên hệ, địa chỉ giao và lịch sử đơn. Đội tăng trưởng muốn tạo danh sách “khách có khả năng mua sản phẩm sức khỏe” bằng cách kết hợp mua hàng, tìm kiếm trong ứng dụng và dữ liệu vị trí từ SDK, rồi gửi cho đối tác quảng cáo.

### 19.1. Phân rã yêu cầu thành các thao tác

| Thao tác | Mục đích thực tế | Cần đánh giá |
| --- | --- | --- |
| Đọc lịch sử đơn | Tạo hồ sơ tiếp thị | Khác gì với mục đích giao dịch ban đầu? Có được dự liệu và căn cứ phù hợp không? |
| Kết hợp dữ liệu tìm kiếm | Suy luận sở thích/khả năng mua | Có thông tin nhạy cảm được suy ra không? |
| Thu vị trí từ SDK | Làm giàu hồ sơ và nhắm mục tiêu | Vị trí có cần thiết, đã được minh bạch và quản lý lựa chọn chưa? |
| Tạo nhãn sản phẩm sức khỏe | Phân loại khách cá nhân | Có nguy cơ suy luận sức khỏe, sai số và tác động bất lợi không? |
| Xuất nhãn cho đối tác | Quảng cáo nhắm mục tiêu | Vai trò bên nhận, quyền sử dụng tiếp, thời hạn và bảo vệ? |

Đề xuất này không thể được đánh giá chỉ bằng câu “chúng tôi muốn cải thiện trải nghiệm khách hàng”. **Mục đích quảng cáo, nguồn thông tin và nhãn suy luận phải được xem riêng**. Một số giải pháp ít xâm lấn hơn có thể là gợi ý sản phẩm trong phiên dựa trên nội dung người dùng chủ động đang xem, không tạo hồ sơ dài hạn hoặc chia sẻ sang bên thứ ba khi không cần.

### 19.2. Quyết định mẫu

Nếu không thể chứng minh mục đích, tính cần thiết và điều kiện xử lý phù hợp, nhóm không triển khai việc kết hợp và chuyển dữ liệu. Nếu đề xuất được điều chỉnh để giảm dữ liệu, phải ghi lại điều kiện, cập nhật luồng minh bạch, quyền và hạn lưu, rồi đánh giá lại thay đổi trước khi sử dụng thực tế.

**Điểm cần nhớ:** Có thể thiết kế một tính năng tiếp thị hữu ích mà không cần tận dụng mọi nguồn dữ liệu sẵn có. **Giới hạn mục đích** thúc đẩy chọn phương án đem lại giá trị với phạm vi xử lý ít hơn.

## 20. Phân công trách nhiệm trong tổ chức

| Vai trò | Câu hỏi chịu trách nhiệm chính |
| --- | --- |
| **Sản phẩm/nghiệp vụ** | Đang giải quyết nhu cầu nào? Có cần thao tác và dữ liệu đề xuất không? |
| **Kỹ sư/kiến trúc sư** | Luồng dữ liệu, quyền truy cập, bản sao, đầu ra dẫn xuất và hạn lưu được triển khai thế nào? |
| **Data/Analytics** | Chỉ số hoặc mô hình có thực sự cần mức cá nhân và nguồn dữ liệu đó không? |
| **Privacy/pháp chế/tuân thủ** | Mục đích, tính tương thích, căn cứ xử lý, minh bạch, quyền và tác động được đánh giá thế nào? |
| **Security** | Ai có thể truy cập trái phép hoặc lạm dụng quyền? Biện pháp bảo vệ, giám sát và ứng phó phù hợp không? |
| **Vận hành/hỗ trợ** | Yêu cầu của cá nhân liên quan đến mục đích nào? Có khả năng xử lý ở các kho và bên nhận không? |
| **Đối tác/nhà cung cấp** | Họ nhận dữ liệu để làm gì, được dùng lại đến đâu, giữ và xử lý yêu cầu/sự cố thế nào? |

Nên có một **chủ sở hữu mục đích** và người duyệt khi phạm vi thay đổi. Nếu không phân định trách nhiệm, việc “dùng lại dữ liệu đã có” có thể xảy ra qua quyền đọc cơ sở dữ liệu, file xuất hoặc tích hợp SDK mà không ai đối chiếu với cam kết ban đầu.

## 21. Checklist trước khi chấp thuận một thao tác xử lý

- [ ] Có **mục đích rõ ràng, đủ cụ thể** và chủ sở hữu chịu trách nhiệm.
- [ ] Xác định dữ liệu nguồn, cách thu thập, nội dung thông báo và điều kiện xử lý đã áp dụng.
- [ ] Phân biệt thao tác kỹ thuật được đề xuất với mục đích/đầu ra nghiệp vụ thực sự.
- [ ] Nếu là sử dụng tiếp, đã đánh giá **mối liên hệ giữa mục đích cũ và mới**, bối cảnh, kỳ vọng, loại dữ liệu, hậu quả và biện pháp bảo vệ.
- [ ] Không coi mã hóa, quyền đọc bảng, thông báo mới hoặc nhãn “analytics/research” là bằng chứng tự đủ của tính tương thích.
- [ ] Đã xác định căn cứ và các điều kiện xử lý hợp lệ theo pháp luật áp dụng; quản lý đồng ý/lựa chọn khi cần.
- [ ] Có cách **không thu, giảm trường, giảm độ chi tiết, dùng tổng hợp hoặc xử lý tại nguồn** nếu đáp ứng cùng mục tiêu.
- [ ] Đã rà soát dữ liệu phát sinh, suy luận, khả năng liên kết và tác động tới nhóm người dễ bị tổn thương.
- [ ] Mỗi vai trò và hệ thống có giới hạn thao tác theo mục đích, phạm vi bản ghi và thời gian cần thiết.
- [ ] Việc chia sẻ nội bộ/đối tác đã kiểm tra mục đích của bên nhận, trường tối thiểu, dùng lại, chuyển tiếp và thời hạn.
- [ ] Có thông báo minh bạch phản ánh cách xử lý thực tế và cơ chế quyền/lựa chọn phù hợp.
- [ ] Đã xác định thời hạn lưu theo **mục đích, loại dữ liệu, nơi lưu và nghĩa vụ áp dụng**, kể cả log, backup và dữ liệu dẫn xuất.
- [ ] Có kế hoạch ngừng xử lý, cập nhật hoặc xóa khi mục đích kết thúc hoặc khi phát sinh yêu cầu hợp lệ.
- [ ] Đã xem xét PIA/DPIA hoặc thủ tục tương ứng khi tăng giám sát, lập hồ sơ, chia sẻ hoặc tác động.
- [ ] Kết luận, điều kiện, người phê duyệt, trạng thái triển khai và thời điểm rà soát được ghi nhận.

## 22. Những nhầm lẫn thường gặp

**“Dữ liệu đã nằm trong hệ thống, nên dùng lại cách nào cũng được.”** Không đúng. Phạm vi sử dụng phải theo mục đích, điều kiện xử lý và các biện pháp bảo vệ tương ứng.

**“Cùng một bảng dữ liệu nghĩa là cùng một mục đích.”** Không đúng. Cùng số điện thoại có thể phục vụ giao hàng hoặc quảng cáo; đó là những mục đích khác nhau.

**“Nếu hai mục đích đều có lợi cho công ty thì tương thích.”** Không đúng. Lợi ích kinh doanh không thay cho đánh giá kỳ vọng người dùng, loại dữ liệu và tác động.

**“Cứ đổi tên thành ‘cải thiện dịch vụ’ là phù hợp.”** Không đúng. Cần diễn tả xử lý thật: tính toán gì, ai bị ảnh hưởng, kết quả được dùng cho việc gì.

**“Đồng ý cho mục đích ban đầu bao phủ mọi mục đích trong tương lai.”** Không đúng. Nếu dựa vào đồng ý, phải quản lý phạm vi và điều kiện theo quy định áp dụng.

**“Chỉ cần cập nhật chính sách quyền riêng tư là có thể triển khai.”** Không đúng. Minh bạch là một yêu cầu, còn cần đánh giá căn cứ, tính tương thích, cần thiết và các nghĩa vụ khác.

**“Dữ liệu phát sinh luôn là dữ liệu không còn liên quan cá nhân.”** Không đúng. Nhãn, điểm số hoặc embedding có thể liên hệ người và tiết lộ thông tin mới.

**“Đã mã hóa và phân quyền thì hoạt động xử lý phù hợp privacy.”** Không đúng. Bảo mật kỹ thuật không làm hợp lý một mục đích vượt mức.

**“Xử lý thống kê luôn không cần xem xét mục đích.”** Không đúng. Cần xét mức định danh, đầu ra, mục đích và điều kiện của loại xử lý đó.

**“Chỉ khi chia sẻ ra ngoài mới có mục đích mới.”** Không đúng. Ngay việc phân tích và sử dụng nội bộ để ra quyết định mới đã có thể thay đổi mục đích.

**“Nếu mục đích mới không tương thích, chỉ cần xin đồng ý là đủ.”** Không thể kết luận chung. Phải xem các điều kiện pháp lý, tính tự nguyện, phạm vi và những nguyên tắc áp dụng khác; có trường hợp không thể triển khai.

## 23. Câu hỏi tự kiểm tra

1. Phân biệt mục đích “xử lý đơn hàng” với thao tác “truy vấn số điện thoại” bằng một ví dụ.
2. Một công ty thu email để gửi hóa đơn, rồi muốn dùng email đó để gửi danh sách quảng cáo của đối tác. Những yếu tố nào cần đánh giá?
3. Vì sao việc tạo thống kê số lượt hoàn tất bài khác việc lập nhãn “người học có nguy cơ bỏ học”?
4. Một nhân viên có quyền đọc database hỗ trợ. Vì sao quyền này chưa đủ để xuất dữ liệu phục vụ marketing?
5. Nêu năm yếu tố đánh giá tính tương thích khi dữ liệu được dùng tiếp cho mục đích mới.
6. Một dịch vụ chuyển từ database cũ sang nhà cung cấp cloud mới, không đổi tên mục đích. Cần đánh giá thêm những gì?
7. Khi người dùng rút lại lựa chọn cho một mục đích phụ trợ theo điều kiện áp dụng, vì sao chỉ cập nhật giao diện chưa đủ?
8. Khi tạo điểm dự đoán từ dữ liệu cá nhân, phải xem xét độ tin cậy và quyền của người dùng như thế nào?
9. Vì sao thời hạn lưu cần được xác định theo mục đích và loại dữ liệu thay vì giữ tất cả vô hạn?
10. Trong tình huống học trực tuyến, đề xuất dùng số liệu tổng hợp cho mục đích nào và vì sao?

**Gợi ý trả lời:**

1. Mục đích là lý do nghiệp vụ, truy vấn là hành động; truy vấn số điện thoại để giao đơn khác truy vấn để tiếp thị.
2. Liên hệ mục đích, kỳ vọng lúc thu, căn cứ xử lý, cách thông báo, lựa chọn và điều kiện chia sẻ bên nhận.
3. Đầu ra thống kê theo bài có thể ít định danh; nhãn dự đoán mô tả cá nhân, có sai số và có thể ảnh hưởng cách đối xử.
4. Quyền kỹ thuật chỉ cho biết khả năng truy cập; mục đích, vai trò và phạm vi sử dụng vẫn cần được đánh giá.
5. Liên hệ hai mục đích, bối cảnh/kỳ vọng, bản chất dữ liệu, hậu quả với cá nhân và các biện pháp bảo vệ; cũng xét bên nhận, thời hạn.
6. Vùng lưu, bên nhận, truy cập, log, bản sao, thời hạn, điều kiện chuyển dữ liệu, bảo mật và quyền người dùng.
7. Cần dừng luồng xử lý/đối tác tương ứng khi có yêu cầu hợp lệ, cập nhật chính sách kỹ thuật và xử lý dữ liệu đã thu trong phạm vi áp dụng.
8. Đánh giá nguồn và sai số, không coi dự đoán là dữ kiện chắc chắn, có cách xem xét/giải thích/yêu cầu quyền theo chế độ áp dụng.
9. Mục đích kết thúc thì nhu cầu giữ thay đổi; dữ liệu thừa tăng rủi ro liên kết, dùng sai và lộ thông tin.
10. Thống kê số lượt hoàn tất theo bài để cải thiện nội dung, vì mục tiêu này thường không cần hồ sơ từng học viên.

## 24. Ghi nhớ

- **Mục đích** trả lời *vì sao xử lý*; **thao tác** trả lời *xử lý dữ liệu bằng hành động nào*. Cùng một thao tác có thể phục vụ những mục đích rất khác nhau.
- Khi sử dụng tiếp, đánh giá **mối liên hệ với mục đích ban đầu, bối cảnh và kỳ vọng người dùng, tính chất dữ liệu, hậu quả và biện pháp bảo vệ**. Không kết luận chỉ từ tên chức năng.
- **Tính tương thích không thay thế việc kiểm tra căn cứ xử lý, tính cần thiết, minh bạch, quyền chủ thể, bảo mật, chia sẻ và thời hạn** theo quy định áp dụng.
- **Privacy by Design** yêu cầu gắn mục đích với dữ liệu, vai trò, API, luồng phân tích, bên nhận, log và cơ chế xóa, ngay từ khi thiết kế.
- Khi mục đích thay đổi, hãy **ghi nhận và đánh giá trước**, ưu tiên cách xử lý ít dữ liệu hơn, chỉ triển khai khi đáp ứng đầy đủ điều kiện và rà soát trong suốt vòng đời dữ liệu.
