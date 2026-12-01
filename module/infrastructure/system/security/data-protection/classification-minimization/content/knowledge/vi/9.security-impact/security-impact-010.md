# Aggregate impact: tác động tích lũy khi dữ liệu được gom và kết hợp

## 1. Aggregate impact là gì và tại sao cần đánh giá?

Trong chương **Tác động bảo mật**, câu hỏi quan trọng không chỉ là “một trường dữ liệu bị lộ thì hậu quả thế nào?” mà còn là **“nếu nhiều trường, nhiều bản ghi hoặc nhiều nguồn cùng bị lộ, mức độ hậu quả sẽ thay đổi ra sao?”**.

**Aggregate impact** trong bài này là **tác động tổng hợp hoặc tích lũy** phát sinh từ một tập hợp dữ liệu, một hoạt động kết hợp dữ liệu hoặc một kịch bản ảnh hưởng nhiều tài sản/đối tượng. Tác động ở cấp tập hợp có thể lớn hơn đánh giá riêng lẻ từng thành phần, bởi việc gom dữ liệu làm tăng quy mô, mức chi tiết, khả năng liên kết hoặc giá trị khai thác. Cũng có trường hợp tổng hợp đúng cách làm giảm lượng thông tin nhận diện trong đầu ra.

Ví dụ, ba bảng riêng chứa **mã khách hàng**, **địa chỉ giao nhận** và **lịch sử mua hàng** có thể được bảo vệ và sử dụng trong những quy trình khác nhau. Khi hệ thống phân tích ghép cả ba thành một bảng tập trung, người có quyền truy cập bảng kết quả có thể biết **một người là ai, sống ở đâu và đã mua gì**. Rủi ro phơi lộ tập dữ liệu dẫn xuất không thể hiểu đầy đủ chỉ bằng cách xem mức nhạy cảm của từng cột riêng lẻ.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, đánh giá aggregate impact hỗ trợ **kiểm kê, phân loại dữ liệu, xác định mục đích sử dụng, giới hạn thu thập và chia sẻ**, từ đó lựa chọn masking, kiểm soát truy cập, bảo vệ log/bản sao/dữ liệu thử nghiệm, retention và xóa trong toàn bộ vòng đời.

> **Lưu ý về thuật ngữ:** “Aggregate impact” có thể được dùng để nói về **tác động của dữ liệu khi gom/kết hợp** hoặc **mức tác động chung của nhiều hậu quả bảo mật**. Bài này tập trung vào tác động của tập dữ liệu và luồng xử lý dữ liệu, đồng thời giải thích cách tổng hợp các chiều tác động khi đánh giá rủi ro. Không mặc định có một công thức tính aggregate impact duy nhất cho mọi tổ chức.

### Kết quả cần đạt

Người học có thể:

1. Phân biệt tác động của từng phần tử dữ liệu với tác động ở cấp bộ dữ liệu và hệ thống.
2. Nhận diện các yếu tố làm tăng tác động: quy mô, liên kết định danh, độ chi tiết, tập trung, quyền khai thác và chia sẻ.
3. Phân biệt **gom dữ liệu nguồn** với **tạo kết quả thống kê tổng hợp**; không mặc định tổng hợp luôn an toàn hoặc luôn nguy hiểm.
4. Đánh giá ảnh hưởng đến confidentiality, integrity và availability, nhưng không trộn impact với likelihood.
5. Đề xuất control giảm dữ liệu và phạm vi ảnh hưởng tại data map, API, kho phân tích, log, backup, test và điểm xóa.
6. Lập hồ sơ quyết định, kiểm tra kỹ thuật và quy trình đánh giá lại khi dữ liệu dẫn xuất thay đổi.

## 2. Từ tác động đơn lẻ tới tác động cấp tập hợp

### 2.1. Ba cấp độ phân tích

| Cấp đánh giá | Đơn vị quan sát | Câu hỏi chính | Ví dụ |
| --- | --- | --- | --- |
| **Trường/bản ghi (element/record)** | Một thuộc tính hoặc hồ sơ đơn lẻ. | Nếu thành phần này bị lộ hoặc sửa, hậu quả ra sao? | Một số điện thoại bị xem trái quyền. |
| **Tập dữ liệu (dataset)** | Nhiều bản ghi hoặc nhiều trường đã kết hợp. | Việc nhìn thấy toàn bộ tập có tạo thông tin mới hoặc tăng quy mô ảnh hưởng không? | Tên, điện thoại, địa chỉ và đơn hàng của nhiều khách. |
| **Liên hệ thống (system/ecosystem)** | Nhiều kho, pipeline, đối tác và bản sao. | Nếu một điểm tập trung hoặc quyền dịch vụ bị lạm dụng, phạm vi ảnh hưởng lan tới đâu? | Tài khoản phân tích đọc được nhiều dataset ở nhiều miền nghiệp vụ. |

Đánh giá một trường riêng lẻ là cần thiết nhưng **chưa đủ**. Việc kết hợp có thể tạo ra thông tin mới, mở rộng số cá nhân bị ảnh hưởng hoặc khiến dữ liệu trở nên hữu ích hơn cho hành vi không được phép.

### 2.2. Tổng tác động không phải phép cộng máy móc

Không nên mặc định:

~~~text
impact(A ∪ B) = impact(A) + impact(B)
~~~

Ký hiệu này chỉ minh họa **một giả định sai phổ biến**, không phải công thức đánh giá được đề xuất.

- Hai bảng có nhiều bản ghi trùng nhau: cộng số dòng có thể **đếm trùng** số cá nhân bị ảnh hưởng.
- Hai bảng có thông tin bổ trợ: ghép chúng có thể tạo **hiệu ứng khuếch đại** do nhận diện hoặc suy luận được thông tin mới.
- Hai bản sao giống nhau ở các môi trường khác nhau: nội dung không mới nhưng số nơi phơi lộ và khả năng truy cập có thể tăng.
- Một bảng được biến đổi thành báo cáo thống kê: số trường nhận diện ở đầu ra có thể giảm, song vẫn cần đánh giá nhóm nhỏ và truy vấn lặp.

**Kết luận:** tác động phải được giải thích từ **kịch bản, nội dung, quy mô thực và khả năng khai thác**, không suy ra bằng cách cộng điểm nhạy cảm của các bảng.

## 3. Bốn cơ chế khiến aggregate impact tăng

### 3.1. Tăng quy mô (scale)

Một file chứa hồ sơ liên hệ của một người có phạm vi ảnh hưởng khác một file chứa hàng trăm nghìn người. Số đối tượng bị ảnh hưởng, số người nhận ngoài phạm vi, thời gian dữ liệu còn hiệu lực và khả năng sao chép làm thay đổi hậu quả.

Tuy nhiên **quy mô không phải yếu tố duy nhất**: một secret có đặc quyền cao hoặc một hồ sơ cực kỳ nhạy cảm vẫn có thể có tác động nghiêm trọng dù chỉ gồm một bản ghi.

### 3.2. Liên kết để nhận diện (linkability)

Một tập dữ liệu dùng mã giả có thể ít trực tiếp nhận diện người ở nơi lưu ban đầu. Nhưng nếu người nhận truy cập được bảng ánh xạ hoặc dữ liệu phụ trợ, họ có thể liên kết mã với danh tính.

Ví dụ:

| Nguồn | Trường giả định | Mức thông tin khi xét riêng |
| --- | --- | --- |
| A – Đơn hàng | customer_ref, order_time, category | Thói quen mua theo mã tham chiếu. |
| B – Giao nhận | customer_ref, delivery_address | Địa chỉ gắn với mã tham chiếu. |
| C – Hồ sơ khách | customer_ref, name, phone | Định danh và liên hệ. |
| **A + B + C** | name, phone, address, order_time, category | Một hồ sơ nhận diện kết hợp nơi ở và lịch sử giao dịch. |

**Nhãn đầu ra phải được đánh giá lại**, ngay cả khi từng nguồn đã có nhãn và control riêng. Bút danh hóa, băm hoặc thay tên bằng mã tham chiếu không tự động biến dữ liệu thành ẩn danh.

### 3.3. Tăng độ chi tiết hoặc sức suy luận (inference)

Kết hợp thông tin về thời gian, vị trí, hành vi và thuộc tính khác có thể cho phép suy ra thông tin không nằm trực tiếp trong bất cứ cột nào. Kết quả suy luận cần được đánh giá bằng **bối cảnh thực tế và khả năng liên kết**, không khẳng định chắc chắn sẽ nhận diện được mọi người.

Một thống kê theo tỉnh và tháng có thể ít chi tiết; nếu lại lọc theo một nhóm có rất ít đối tượng, người có thông tin bên ngoài đôi khi có thể suy ra đóng góp của cá nhân.

### 3.4. Tập trung quyền và bề mặt phơi lộ (concentration)

Một kho dữ liệu tập trung làm việc truy vấn thuận tiện hơn nhưng cũng có thể tạo **điểm truy cập rộng**. Khi một tài khoản dịch vụ được phép đọc mọi bộ dữ liệu, sự cố ở tài khoản đó có thể ảnh hưởng nhiều tài sản hơn một dịch vụ chỉ đọc đúng nhóm dữ liệu cần thiết.

Ngoài quyền truy cập, còn cần xét **số bản sao, điểm xuất dữ liệu, backup, môi trường test, log và bên thứ ba**. Gom dữ liệu vào một kho không nhất thiết làm rủi ro tăng nếu cơ chế kiểm soát và phân tách phù hợp, nhưng phải đánh giá thay đổi phạm vi phơi lộ do kiến trúc tạo ra.

## 4. Cần phân biệt hai nghĩa của “aggregation”

Trong thực tiễn, từ *aggregation* thường mô tả hai thao tác khác nhau:

1. **Aggregation theo nghĩa tập hợp/compilation:** thu gom nhiều bản ghi hoặc nhiều nguồn vào một nơi, có thể giữ nguyên thông tin chi tiết.
2. **Aggregation theo nghĩa thống kê:** biến dữ liệu chi tiết thành giá trị như số lượng, tổng, tỷ lệ hoặc trung bình cho một nhóm.

Hai thao tác này có tác động an ninh khác nhau.

| Khía cạnh | Gom dữ liệu chi tiết | Thống kê tổng hợp |
| --- | --- | --- |
| **Đầu ra** | Thường giữ từng người, từng giao dịch hoặc có thể truy hồi dữ liệu gốc. | Thường trả con số cho nhóm/đơn vị/khoảng thời gian. |
| **Tác động khi bị lộ** | Có thể tăng do nhiều bản ghi, nhiều thuộc tính và khả năng liên kết. | Có thể giảm thông tin định danh, nhưng chưa chắc an toàn trước suy luận. |
| **Rủi ro nổi bật** | Join nhiều nguồn, quyền rộng, kho tập trung và xuất hàng loạt. | Nhóm nhỏ, truy vấn lặp, chênh lệch giữa các bộ lọc, thuộc tính hiếm. |
| **Kiểm soát quan trọng** | Giới hạn dữ liệu nhập, quyền theo cột/hàng, phân tách miền, bảo vệ bản sao. | Giới hạn mức chi tiết, kiểm tra nhóm nhỏ, hạn chế truy vấn và chia sẻ đầu ra. |
| **Đánh giá nhãn** | Cần đánh giá độ nhạy cảm sau kết hợp. | Cần đánh giá đầu ra thực tế và khả năng liên kết theo bối cảnh. |

Vì vậy, câu “dữ liệu đã được aggregate” **không đủ** để kết luận giảm nhạy cảm. Phải biết hệ thống đang **gom dữ liệu chi tiết** hay **chỉ công bố thống kê tổng hợp**, có giữ bảng trung gian không, và ai có quyền truy cập vào từng tầng.

## 5. Tác động tổng hợp theo CIA

Aggregate impact không chỉ liên quan đến lộ lọt dữ liệu. Khi nhiều tài sản phụ thuộc nhau, tác động tới **tính bí mật, toàn vẹn và sẵn sàng (CIA)** có thể lan rộng.

| Thuộc tính | Kịch bản cấp tập hợp | Điều cần đánh giá |
| --- | --- | --- |
| **Confidentiality** | Hồ sơ tổng hợp tên, điện thoại, địa chỉ và lịch sử mua bị đọc trái quyền. | Số đối tượng duy nhất, độ nhạy cảm, khả năng suy luận và các kênh chia sẻ tiếp. |
| **Integrity** | Pipeline kết hợp sai khóa khách hàng, gán giao dịch của người này cho người khác. | Quy mô hồ sơ bị sai, hậu quả của quyết định dựa trên dữ liệu sai và khả năng phát hiện/sửa. |
| **Availability** | Kho phân tích hoặc tài khoản truy cập tập trung bị gián đoạn. | Số quy trình phụ thuộc, thời gian gián đoạn có thể chịu được và khả năng dùng nguồn thay thế. |

Không nên **cộng ba chỉ số CIA** theo phép toán không được định nghĩa. Một tổ chức có thể xây điểm tổng hợp riêng, chẳng hạn lấy mức cao nhất có căn cứ, dùng ma trận trọng số hoặc tiêu chí ưu tiên đặc biệt; phương pháp cần được **định nghĩa, hiệu chuẩn và phê duyệt**. Báo cáo phải giữ lại đánh giá riêng theo từng thuộc tính để không mất dấu nguyên nhân.

### Impact không đồng nghĩa risk

- **Impact:** mức hậu quả trong một kịch bản xác định.
- **Likelihood:** khả năng kịch bản đó xảy ra.
- **Risk:** kết quả đánh giá tổng thể theo phương pháp tổ chức, có thể xét likelihood, impact và các yếu tố khác.
- **Controls:** cơ chế làm giảm xác suất, khả năng khai thác, phạm vi dữ liệu bị lộ hoặc hậu quả.

Ví dụ, việc một hệ thống được bảo vệ tốt **không làm cho thông tin khách hàng tự trở nên kém nhạy cảm**. Phải ghi cả tác động tiềm tàng và hiệu quả control, không dùng điểm rủi ro còn lại để tự động hạ nhãn dữ liệu.

## 6. Quy trình đánh giá aggregate impact có thể lặp lại

### Bước 1 — Xác định tài sản và phiên bản

Chọn đúng tài sản được đánh giá: bảng nguồn, bảng join, dataset dẫn xuất, báo cáo, tệp xuất hay nhóm tài sản chung quyền truy cập. Ghi thời điểm, owner và ranh giới: có gồm bản sao, lịch sử, tệp trung gian và dữ liệu đối tác không?

### Bước 2 — Ghi mục đích và luồng xử lý

Vẽ từ nguồn đến điểm xử lý, nơi lưu và người nhận. Làm rõ **vì sao cần ghép dữ liệu**, dữ liệu nào đi qua từng điểm, ai xem kết quả và giữ trong bao lâu.

### Bước 3 — Mô tả kịch bản tác động

Ví dụ: “Một tài khoản phân tích bị lộ quyền, từ đó đọc được bảng đã ghép gồm thông tin liên hệ và giao dịch của các khách hàng thuộc năm gần đây”. Tách kịch bản này khỏi trường hợp một người được phân quyền hợp lệ chỉ xem báo cáo tổng số theo tỉnh.

### Bước 4 — Đánh giá các cơ chế khuếch đại

Xem số bản ghi **duy nhất**, khả năng nhận diện, dữ liệu nhạy cảm khi ghép, sức suy luận, số nguồn, phạm vi quyền của người nhận, thời hạn tồn tại và khả năng nhân bản.

### Bước 5 — Xác định tác động theo CIA và nhóm đối tượng

Đánh giá hậu quả tới cá nhân, tổ chức, đối tác, tính toàn vẹn của quyết định và quy trình phụ thuộc. Không suy đoán mức phạt hoặc nghĩa vụ pháp lý cụ thể khi chưa thẩm định bối cảnh.

### Bước 6 — Đề xuất phân loại và yêu cầu xử lý

Đối chiếu chính sách phân loại nội bộ. Nếu đầu ra kết hợp có độ nhạy cảm cao hơn từng nguồn, cần xem lại nhãn, quyền, mục đích, phạm vi chia sẻ và lịch retention; không chỉ đổi màu nhãn trong catalog.

### Bước 7 — Giảm dữ liệu và áp dụng control

Ưu tiên **không gom dữ liệu không cần**, giới hạn phép join, dùng tổng hợp sớm, giảm thời gian giữ, kiểm soát quyền truy cập và bảo vệ bản sao. Chọn control theo rủi ro và điều kiện thực tế.

### Bước 8 — Kiểm chứng và đặt trigger xem lại

Soát API contract, schema, truy vấn, bảng tạm, dữ liệu đầu ra, quyền và log. Rà soát lại khi thêm nguồn join, thêm trường, thay mục đích, tăng quy mô, đổi bên nhận hoặc tạo đường export mới.

~~~mermaid
flowchart TD
    A["Inventory nguồn và dữ liệu dẫn xuất"] --> B["Data map: nơi gom, join, lưu và chia sẻ"]
    B --> C["Mô tả kịch bản ảnh hưởng và ranh giới"]
    C --> D["Đánh giá quy mô, liên kết, suy luận, quyền"]
    D --> E["Impact theo CIA và đối tượng bị ảnh hưởng"]
    E --> F["Phân loại đầu ra theo chính sách"]
    F --> G["Tối thiểu hóa và thiết kế control"]
    G --> H["Kiểm tra hành vi thực tế, lưu bằng chứng"]
    H --> I{"Nguồn, mục đích, bên nhận hoặc quy mô đổi?"}
    I -- "Có" --> B
    I -- "Không" --> J["Rà soát định kỳ"]
    J --> I
~~~

## 7. Mẫu phương pháp chấm mức tác động minh họa

Tổ chức có thể xây thang **Low / Moderate / High / Critical** hoặc thang khác. Sau đây chỉ là **mô hình để thực hành ra quyết định có giải thích**, không phải chuẩn bắt buộc hay ngưỡng pháp lý.

| Mức | Kết quả đánh giá định tính | Ví dụ giả định |
| --- | --- | --- |
| **Low** | Hậu quả tiết lộ hoặc sai lệch hạn chế, ít thông tin có thể bị khai thác theo kịch bản. | Thống kê đã công bố hợp lệ, không nhận diện cá nhân và không có yêu cầu bí mật đặc biệt. |
| **Moderate** | Hậu quả hữu hình nhưng có phạm vi giới hạn và có thể khắc phục theo quy trình thường. | Một bộ tài liệu nội bộ thông thường kết hợp với thông tin hoạt động chưa công bố. |
| **High** | Có thể tác động đáng kể tới nhiều cá nhân, hoạt động kinh doanh hoặc nghĩa vụ bảo mật. | Tập thông tin liên hệ kết hợp địa chỉ và lịch sử giao dịch của số lượng lớn khách hàng. |
| **Critical** | Hậu quả có thể đặc biệt nghiêm trọng, lan rộng hoặc khó đảo ngược. | Tập dữ liệu cực kỳ nhạy cảm ở quy mô lớn hoặc secret đặc quyền cho phép truy cập nhiều tài sản quan trọng. |

### Đừng suy mức tổng hợp bằng cộng điểm

Giả sử bảng A được gắn “Moderate” và bảng B cũng “Moderate”. Không thể kết luận A+B bằng “Moderate + Moderate = High”. Cần đánh giá **thông tin mới** do join sinh ra, quyền truy cập và các bên bị ảnh hưởng.

Ngược lại, nếu A chứa secret có quyền cao thì một dataset nhỏ chỉ gồm A cũng có thể mang impact nghiêm trọng. Một công thức điểm số không được hiệu chuẩn có thể che mất điều này.

Nếu tổ chức sử dụng **ma trận trọng số**, hãy công bố cách gán điểm, giới hạn và quy tắc xử lý trường hợp hiếm hoặc hậu quả đặc biệt lớn. Điểm nên đi kèm **giải thích bằng ngôn ngữ và chứng cứ**, không chỉ một con số.

### Không đếm trùng khi tổng hợp quy mô

Ví dụ A có 8.000 dòng và B có 6.000 dòng; nếu 4.000 khách hàng xuất hiện ở cả hai, tổng số khách hàng khác nhau **không phải 14.000**. Phân biệt số dòng, số định danh duy nhất, số bản ghi bị phơi lộ và số chủ thể có thể bị ảnh hưởng. Dữ liệu trùng lặp vẫn có thể làm tăng độ chi tiết hoặc tạo bản sao, nhưng không nên dùng phép cộng thô để ước tính số người.

## 8. Ví dụ thực tế: ghép dữ liệu để phân tích giao hàng

Giả sử một doanh nghiệp bán hàng có ba nguồn:

| Tài sản | Nội dung chính | Use case ban đầu |
| --- | --- | --- |
| **Customer Profile** | customer_ref, tên, email, số điện thoại. | Quản lý hồ sơ và liên hệ phục vụ tài khoản. |
| **Delivery** | customer_ref, địa chỉ, tỉnh, mốc giao, trạng thái. | Thực hiện và hỗ trợ giao đơn. |
| **Orders** | customer_ref, danh mục hàng, ngày đặt, giá trị đơn. | Quản lý giao dịch và đối soát. |

Nhóm phân tích muốn trả lời câu hỏi **“Tỷ lệ giao đúng hạn theo tỉnh và tháng là bao nhiêu?”**. Một thiết kế đơn giản nhưng rủi ro là sao chép ba bảng nguyên dạng, join theo customer_ref và cho toàn bộ nhóm phân tích đọc kết quả.

### 8.1. Kịch bản tác động của bảng join

Nếu tài khoản của kho phân tích bị truy cập trái phép, bảng dẫn xuất có thể làm lộ đồng thời **danh tính, địa điểm, thời gian, loại hàng mua và tình trạng giao hàng**. Việc kết hợp khiến người nhận biết nhiều hơn so với chỉ nhìn bảng trạng thái giao hàng.

Đánh giá không nên chỉ ghi “3 bảng Confidential”. Phải xác định:

- Bao nhiêu khách hàng **duy nhất** xuất hiện trong tập join?
- Những trường nào có thể liên kết với người hoặc địa chỉ cụ thể?
- Kho có bảng trung gian chứa dữ liệu chi tiết hay chỉ kết quả tổng hợp?
- Ai được quyền đọc, xuất, sao chép hoặc tạo dashboard từ dữ liệu đã join?
- Những bản sao nào xuất hiện trong bảng tạm, log, job, staging, backup?
- Khi nào dữ liệu trung gian hết mục đích và được xử lý?

### 8.2. Thiết kế tối thiểu hóa dựa trên câu hỏi nghiệp vụ

Với mục tiêu tính tỷ lệ đúng hạn theo tỉnh và tháng, trong nhiều kiến trúc chỉ cần **tỉnh, mốc thời gian, trạng thái/điều kiện đúng hạn và số đếm**. Nếu các trường đó đã tồn tại trong luồng giao nhận, có thể không cần join sang hồ sơ khách hàng hoặc lịch sử mua.

~~~sql
-- Giả định bảng delivery_events đã chứa tỉnh và cờ đúng hạn.
-- SQL minh họa, cần kiểm tra định nghĩa chỉ số trong hệ thống thực.
SELECT
    delivery_province,
    delivery_month,
    COUNT(*) AS total_deliveries,
    SUM(CASE WHEN on_time_flag = 1 THEN 1 ELSE 0 END)
      AS on_time_deliveries
FROM delivery_events
WHERE delivery_month BETWEEN :from_month AND :to_month
GROUP BY delivery_province, delivery_month;
~~~

Đầu ra có thể là:

~~~json
{
  "province": "Tinh A",
  "month": "2026-11",
  "total_deliveries": 420,
  "on_time_deliveries": 386
}
~~~

**Điều kiện quan trọng:** truy vấn chỉ phù hợp khi mỗi dòng đại diện đúng đơn vị cần đếm. Nếu một đơn có nhiều sự kiện giao, phải chuẩn hóa/loại trùng theo định nghĩa nghiệp vụ để tránh đếm sai. Data minimization không cho phép làm sai tính toàn vẹn của chỉ số.

### 8.3. Thống kê đầu ra vẫn phải đánh giá

Nếu một tỉnh/tháng chỉ có một đơn hoặc kết quả có thể lọc nhiều lần để cô lập một người, người nhận có thể suy luận về thông tin cá nhân. Cần đánh giá mức chi tiết báo cáo, các bộ lọc, các nguồn công khai có thể đối chiếu và quyền tải xuống.

Biện pháp có thể cân nhắc: gộp nhóm nhỏ, giới hạn lát cắt, không hiển thị tổ hợp quá hiếm, xem xét rủi ro từ truy vấn chênh lệch và hạn chế xuất dữ liệu. Các ngưỡng tối thiểu, kỹ thuật thống kê hoặc quyền kiểm tra phải được thiết kế theo dữ liệu và chính sách cụ thể; **không có một ngưỡng nhóm nhỏ phổ quát bảo đảm ẩn danh**.

### 8.4. So sánh trước/sau

| Khía cạnh | Sao chép và join toàn bộ | Tổng hợp sớm với dữ liệu cần thiết |
| --- | --- | --- |
| **Dữ liệu về khách hàng ở kho phân tích** | Có thể chứa tên, liên hệ, địa chỉ, giao dịch và lịch sử. | Có thể không cần các trường nhận diện cho chỉ số này. |
| **Khả năng liên kết** | Cao hơn do nhiều thuộc tính chi tiết cùng xuất hiện. | Thường giảm, nhưng vẫn cần đánh giá nhóm nhỏ và bộ lọc. |
| **Phạm vi quyền** | Người đọc bảng join có thể xem nhiều loại dữ liệu. | Người xem báo cáo chỉ được xem chỉ số cần thiết. |
| **Số bản sao nhạy cảm** | Bản trung gian, bảng join, export và log có thể nhân dữ liệu. | Hạn chế bảng trung gian và kiểm soát retention. |
| **Tính hữu ích** | Có nhiều khả năng phân tích ngoài mục tiêu nhưng dễ vượt mục đích. | Đáp ứng rõ câu hỏi nghiệp vụ và dễ xác minh phạm vi hơn. |

Giảm dữ liệu giúp giảm **khối lượng thông tin có thể lộ** ở đích; không khẳng định rủi ro bằng không hoặc việc xử lý đã tự động đáp ứng mọi điều kiện pháp lý.

## 9. Aggregate impact từ quyền truy cập và chuỗi phụ thuộc

Một tình huống khác xảy ra khi các dịch vụ chia sẻ **một danh tính kỹ thuật hoặc quyền truy cập rất rộng**. Dù dữ liệu chưa được ghép thành bảng, một tài khoản có thể đọc nhiều nguồn.

~~~mermaid
flowchart LR
    C["Danh tính phân tích có quyền rộng"] --> A[("Customer Profile")]
    C --> B[("Delivery")]
    C --> D[("Orders")]
    A --> J["Join / reporting workspace"]
    B --> J
    D --> J
    J --> E["Bảng dẫn xuất"]
    E --> F["Dashboard / export"]
    E -. "Bản sao" .-> G[("Backup / snapshot")]
    J -. "Dữ liệu tạm" .-> H[("Temporary store")]
~~~

Trong kịch bản này, aggregate impact phụ thuộc cả **blast radius** (phạm vi ảnh hưởng khi một danh tính hoặc thành phần bị lạm dụng) và **mức độ nhạy cảm của dữ liệu mà quyền đó bao phủ**.

Biện pháp quan trọng gồm:

1. **Phân quyền theo nhiệm vụ và dataset:** tách quyền đọc nguồn chứa định danh khỏi quyền xem số liệu tổng hợp.
2. **Danh tính dịch vụ riêng:** không mặc định dùng cùng một tài khoản có quyền toàn bộ kho cho mọi pipeline.
3. **Kiểm soát cột, hàng và xuất dữ liệu:** giới hạn bảng/cột được truy vấn, trường trong API và quyền download.
4. **Theo dõi biến đổi và lineage:** biết output được tạo từ nguồn nào, với mục đích và quyền nào.
5. **Quản lý bản sao và retention:** kiểm soát bảng tạm, snapshot, backup, dữ liệu staging và tệp export.
6. **Giám sát hành vi bất thường:** thiết kế cảnh báo truy vấn/khối lượng xuất đáng chú ý theo nhu cầu và rủi ro.

**Không chỉ bảo vệ nơi lưu cuối:** quyền truy cập trên công cụ ETL, notebook, môi trường phát triển và hệ thống logging có thể tạo ra đường vòng đến dữ liệu nguồn.

## 10. Gắn aggregate impact với phân loại và data map

### 10.1. Phân loại ở nhiều cấp

Tổ chức có thể gắn nhãn theo:

- **Trường:** số điện thoại, địa chỉ, mã đơn, secret.
- **Bảng hoặc dataset:** tập các cột và bản ghi cùng ngữ cảnh.
- **Output dẫn xuất:** kết quả join, tổng hợp, mô hình hoặc dashboard.
- **Tệp export và bản sao:** file tải xuống, bản gửi đối tác, backup hoặc test.

Một cách quản trị thực tế là **kế thừa nhãn bảo vệ của nguồn làm mặc định thận trọng**, sau đó đánh giá lại dựa trên cấu trúc đầu ra và khả năng liên kết. Không hạ nhãn chỉ vì đã bỏ cột tên hoặc thay bằng mã; không giữ nhãn cao một cách máy móc khi đầu ra đã được đánh giá và phê duyệt có phạm vi công bố khác.

### 10.2. Metadata quan trọng

| Thuộc tính inventory/data map | Mục đích |
| --- | --- |
| **asset_id / derived_asset_id** | Phân biệt nguồn và tài sản dẫn xuất. |
| **source_assets / transformations** | Ghi lineage, phép join, lọc, làm giàu hoặc tổng hợp. |
| **business_purpose / owner** | Xác định nhu cầu và vai trò chịu trách nhiệm. |
| **fields / granularity / row_scope** | Ghi phạm vi dữ liệu đầu vào và đầu ra. |
| **classification / rationale** | Ghi nhãn và lý do sau khi đánh giá tập hợp. |
| **impact_scenario / impact_rating** | Ghi kịch bản, giả định và mức tác động. |
| **recipients / access_policy** | Người, nhóm, dịch vụ và bên thứ ba được phép dùng. |
| **retention / copies / deletion_points** | Theo dõi dữ liệu trung gian, log, export, backup, test và thời điểm xử lý. |
| **evidence / reviewed_at / triggers** | Kiểm tra và thời điểm đánh giá lại. |

### 10.3. Hồ sơ đánh giá minh họa

~~~yaml
# Ví dụ metadata quản trị, không tự thực thi quyền hoặc chứng minh tuân thủ.
assessment_id: aggregate-impact-orders-01
derived_asset_id: analytics.delivery_performance
business_owner: delivery_analytics
source_assets:
  - order.delivery_events
  - order.customer_profiles
purpose: delivery_performance_by_province_and_month
transformation:
  initially_proposed: join_raw_sources
  selected: aggregate_from_required_delivery_fields
data_scope:
  fields:
    - delivery_province
    - delivery_month
    - on_time_flag
  rows: reporting_period_only
  output_granularity: province_month
impact_scenario:
  event: unauthorized_export_of_output
  evaluated_questions:
    - presence_of_personal_identifiers
    - small_group_inference
    - joinability_with_external_data
    - extent_of_exposed_records
impact:
  scale: illustrative_low_moderate_high_critical
  rating: requires_review_of_actual_output
classification:
  source_label: confidential
  output_label: pending_owner_review
controls:
  - least_privilege_dataset_access
  - no_unneeded_identifiers_in_analytics
  - small_group_and_query_review
  - controlled_exports
  - logs_without_raw_personal_data
retention:
  source_schedule_ref: approved_order_schedule
  derived_schedule_ref: approved_analytics_schedule
review_triggers:
  - new_join_source
  - more_granular_reporting
  - new_external_recipient
  - larger_export_scope
evidence:
  - input_output_schema_review
  - data_lineage_review
  - access_and_export_tests
  - retention_job_results
~~~

**Đọc ví dụ đúng cách:** đây là bản ghi đánh giá dự kiến, không phải policy engine. Các nhãn “pending” hay “requires_review” cố ý thể hiện thông tin chưa được phê duyệt; không được tự gán output “Public” chỉ vì có phép GROUP BY.

## 11. Control giảm tác động tích lũy trên toàn vòng đời

### 11.1. Trước khi thu thập

Xác định use case cụ thể và loại bỏ trường không cần. Nếu sản phẩm chỉ cần báo cáo theo tỉnh, không cần mặc định thu thêm địa chỉ cụ thể hoặc trường định danh cho mục đích báo cáo. Mọi yêu cầu thu thập mới nên được data owner đánh giá với các bên chuyên trách khi cần.

### 11.2. Khi lưu và kết hợp

Giữ các miền dữ liệu tách biệt ở mức phù hợp; đặt giới hạn quyền truy vấn, cột và hàng. Chỉ thực hiện join cần thiết; quản lý bảng ánh xạ, định danh giả và bảng tạm. Cần kiểm tra tính toàn vẹn của khóa join: join sai không chỉ làm sai kết quả mà còn có thể tiết lộ thông tin về người khác trong bản ghi đầu ra.

### 11.3. Khi xuất dữ liệu hoặc hiển thị

Chỉ trả DTO hoặc báo cáo phù hợp mục đích, giới hạn độ chi tiết, số bản ghi, bộ lọc và quyền export. Masking giúp giảm phơi lộ trên giao diện, nhưng **không tương đương xóa trường khỏi database**. Phải kiểm tra cả API, truy vấn, file export và log.

### 11.4. Khi chuyển cho đối tác

Kiểm tra bên nhận, điều kiện sử dụng, phạm vi trường/bản ghi, khả năng chia sẻ tiếp và thời hạn giữ. Bên nhận thống kê không mặc nhiên cần dữ liệu chi tiết. Với dữ liệu cá nhân hoặc dữ liệu có nghĩa vụ đặc thù, quy trình phê duyệt/căn cứ xử lý phải được thẩm định theo quy định áp dụng.

### 11.5. Với log, tracing, queue và bảng tạm

Quan sát hệ thống cần đủ để khắc phục lỗi nhưng tránh tạo tập dữ liệu nhạy cảm mới. Log đầy đủ request body, queue chết chứa nhiều bản sao payload, notebook lưu kết quả truy vấn hoặc bảng tạm không được dọn có thể làm tăng aggregate impact. Chỉ ghi metadata cần thiết; kiểm soát quyền, retention và cơ chế xóa.

### 11.6. Với backup và dữ liệu kiểm thử

Backup có thể chứa toàn bộ tập dẫn xuất, kể cả khi nơi lưu chính đã giảm dữ liệu. Môi trường staging/test ưu tiên dữ liệu tổng hợp nhân tạo; nếu sử dụng dữ liệu đã khử định danh, cần đánh giá khả năng tái nhận diện và quyền truy cập. Không sao chép secret hoặc dữ liệu sản xuất thô mà không có nhu cầu/phê duyệt phù hợp.

### 11.7. Khi hết mục đích

Đặt retention dựa trên nhu cầu xử lý, nghĩa vụ áp dụng và chính sách đã phê duyệt. Áp dụng cho dữ liệu nguồn, dữ liệu dẫn xuất, cache, bảng tạm, export, log và backup theo cơ chế tương ứng. Với bản sao lưu không thể xóa ngay từng bản ghi, cần quy trình xử lý khi khôi phục và lịch giữ phù hợp.

## 12. Kiểm thử aggregate impact và các khoảng trống thực thi

| Yêu cầu | Bài kiểm tra thực hành | Dấu hiệu đạt |
| --- | --- | --- |
| Không gom dữ liệu ngoài mục đích. | Soát schema đầu vào và truy vấn của pipeline phân tích. | Không còn cột hoặc nguồn join không cần cho báo cáo đã phê duyệt. |
| Truy cập tập dẫn xuất đúng quyền. | Dùng tài khoản dịch vụ/nhân viên khác nhiệm vụ thử truy vấn. | Không xem được trường, bảng hoặc bản ghi ngoài quyền. |
| Giới hạn khả năng xuất hàng loạt. | Thử export bằng vai trò thông thường, kiểm tra số trường và bản ghi. | Bị chặn hoặc chỉ nhận dữ liệu trong phạm vi được cấp. |
| Không nhầm số dòng với số cá nhân. | Đối chiếu số bản ghi và định danh duy nhất trong dữ liệu giả. | Báo cáo quy mô ảnh hưởng không đếm trùng tùy tiện. |
| Output tổng hợp đã được rà soát. | Thử nhóm nhỏ, bộ lọc chồng lấp và truy vấn so sánh trên dữ liệu giả. | Có giới hạn/đánh giá với trường hợp có thể suy ra cá nhân. |
| Log không lưu dữ liệu chi tiết. | Đưa chuỗi đánh dấu vào dữ liệu thử, kiểm tra log/tracing/queue lỗi. | Không tìm thấy giá trị nhạy cảm ngoài phạm vi cho phép. |
| Bản sao test và backup phù hợp chính sách. | Kiểm tra nguồn seed, quyền đọc, cấu hình giữ và kịch bản restore. | Không có bản sao tồn tại không rõ trách nhiệm hoặc không rõ lịch xử lý. |
| Thêm nguồn join kích hoạt xem lại. | Mô phỏng thay đổi pipeline/schema. | Có yêu cầu đánh giá impact và phân loại đầu ra trước khi mở rộng quyền. |

### Cần đo điều gì?

Có thể theo dõi **số dataset dẫn xuất thiếu owner**, **số tập join chưa rà soát mức nhạy cảm**, **số tài khoản có quyền đọc chéo nhiều miền**, **số export chứa trường không cần**, **số bản sao không có retention**, và **tỷ lệ thay đổi pipeline được đánh giá lại**.

Chỉ số là phương tiện phát hiện vấn đề, **không phải bằng chứng tuyệt đối rằng dữ liệu không thể bị tái nhận diện hoặc hệ thống không có rủi ro**.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Cộng điểm tác động của các bảng. | Đếm trùng hoặc bỏ sót hiệu ứng liên kết. | Đánh giá kịch bản cấp tập hợp và lý do hậu quả. |
| Tưởng mỗi trường đều “không nhạy cảm” nên tập kết hợp an toàn. | Bỏ qua khả năng suy luận và nhận diện lại. | Đánh giá tổ hợp dữ liệu, quyền, nguồn phụ trợ. |
| Tưởng GROUP BY luôn tạo dữ liệu ẩn danh. | Lộ thông tin từ nhóm nhỏ hoặc lọc lặp. | Đánh giá đầu ra, mức chi tiết và truy vấn theo ngữ cảnh. |
| Coi điểm rủi ro thấp là nhãn dữ liệu thấp. | Hạ mức bảo vệ dù tác động tiềm tàng còn cao. | Ghi impact, likelihood, control và phân loại riêng. |
| Chỉ xem số dòng. | Bỏ qua số cá nhân duy nhất, nội dung đặc biệt nhạy cảm hoặc secret. | Ghi quy mô và chất lượng dữ liệu, giảm đếm trùng. |
| Chỉ đánh giá kho phân tích cuối. | Bảng tạm, log, retry, export, test và backup có thể chứa dữ liệu gốc. | Lập data map đầy đủ và kiểm chứng từng điểm. |
| Chia sẻ bảng gốc “để linh hoạt phân tích sau”. | Tăng phạm vi dùng ngoài mục đích ban đầu. | Xác định câu hỏi nghiệp vụ, chỉ cấp dữ liệu cần, mở rộng có kiểm soát. |
| Giả định masking hiển thị đã đủ. | API và database vẫn trả dữ liệu chi tiết. | Kiểm soát projection, row-scope và quyền ở tầng tin cậy. |
| Tự động lấy nhãn của một nguồn làm nhãn cuối. | Bỏ qua đầu ra tăng nhạy cảm hoặc đã được giảm chi tiết. | Đánh giá và phê duyệt nhãn dữ liệu dẫn xuất. |
| Không cập nhật khi đổi nguồn/đối tác. | Hồ sơ impact và quyền không còn phản ánh thực tế. | Gắn rà soát vào quy trình thay đổi và định kỳ. |

## 14. Bài tập thực hành: hai thiết kế cho một hệ thống tuyển dụng

**Bối cảnh.** Một hệ thống tuyển dụng có các tài sản:

- **Applications:** mã ứng viên, vị trí ứng tuyển, thời điểm nộp và trạng thái.
- **Candidate Contacts:** mã ứng viên, tên, email và điện thoại.
- **Interviews:** mã ứng viên, lịch phỏng vấn và đánh giá chuyên môn.
- **Reports:** tổng số hồ sơ theo vị trí và trạng thái theo tháng.

Nhóm phân tích muốn đánh giá thời gian tuyển dụng và đề xuất gom toàn bộ dữ liệu vào một bảng chung cho mọi nhân viên có quyền xem dashboard. Nhóm vận hành cũng muốn sao chép bảng này sang staging để kiểm thử.

### Yêu cầu

1. Phân biệt **tác động của một bản ghi ứng viên** với **tác động của bảng đã kết hợp**. Chỉ ra ít nhất ba yếu tố có thể làm tăng hậu quả khi bảng chung bị lộ.
2. Viết kịch bản mất tính bí mật có tài sản, loại trường, người nhận trái phép, phạm vi và điều kiện cần đánh giá.
3. Đề xuất các trường tối thiểu cho báo cáo **thời gian tuyển dụng theo vị trí và tháng**. Có cần dữ liệu liên hệ và nội dung đánh giá phỏng vấn trong báo cáo tổng hợp không?
4. Xét rủi ro nhận diện từ thống kê khi một vị trí chỉ có rất ít ứng viên. Đề xuất hai biện pháp giảm khả năng suy luận.
5. Thiết kế sơ đồ xử lý có nguồn, biến đổi, đầu ra, log, backup và staging; xác định owner và nơi cần đánh giá lại nhãn.
6. Đề xuất ít nhất năm phép kiểm tra về quyền, payload, dữ liệu thử nghiệm, bản sao và retention.
7. Nếu một nguồn được mở rộng với trường đặc biệt nhạy cảm, mô tả điều kiện kích hoạt tái đánh giá aggregate impact trước khi triển khai.

### Gợi ý lời giải

Bảng join có thể liên kết định danh với vị trí ứng tuyển, lịch và đánh giá, làm tăng khả năng ảnh hưởng tới riêng tư, danh tiếng và sự công bằng đối với ứng viên khi bị truy cập trái phép. Phải xem **số ứng viên duy nhất**, người nhận và nội dung thực tế; không mặc định một mức tác động giống nhau cho mọi tập dữ liệu tuyển dụng.

Báo cáo thời gian tuyển dụng có thể chỉ cần **mã ứng viên hoặc đơn vị đếm phù hợp, mốc thời gian, vị trí và trạng thái** tại tầng xử lý tin cậy, rồi tạo đầu ra tổng hợp. Nếu mục tiêu không yêu cầu liên hệ hoặc đánh giá chi tiết thì không nên chuyển các trường đó tới kho báo cáo. Nhóm quá nhỏ cần được đánh giá khả năng suy ra cá nhân, đồng thời giới hạn bộ lọc và quyền export. Staging nên dùng dữ liệu sinh nhân tạo hoặc dữ liệu đã được khử định danh và đánh giá phù hợp; tránh sao chép nguyên bảng có đánh giá riêng tư.

Bài kiểm tra đại diện: tài khoản không có quyền xem hồ sơ thử truy cập API dữ liệu chi tiết; soát schema của dashboard; thử nhóm nhỏ và bộ lọc giao nhau; tìm chuỗi đánh dấu của dữ liệu giả trong log/tracing; kiểm tra quyền và lịch giữ của bản sao; xác nhận thay đổi nguồn join tạo yêu cầu đánh giá nhãn và mục đích.

## 15. Checklist đánh giá aggregate impact

Trước khi phê duyệt việc gom, kết hợp hoặc chia sẻ dữ liệu dẫn xuất, hãy tự trả lời:

1. **Tập dữ liệu nào đang được đánh giá?** Đã phân biệt nguồn, bảng join, báo cáo và bản sao chưa?
2. **Mục đích cụ thể là gì?** Có cần toàn bộ trường, bản ghi và nguồn như đề xuất không?
3. **Có xuất hiện thông tin mới khi liên kết?** Định danh, địa chỉ, lịch sử và thuộc tính nào trở nên suy luận được?
4. **Đã xác định phạm vi thật?** Số dòng khác số cá nhân duy nhất; có dữ liệu trùng hay bản ghi nhiều phiên bản?
5. **Kịch bản tác động có rõ không?** Ai tiếp cận trái quyền, qua điểm nào, với dữ liệu và hậu quả gì?
6. **Đã đánh giá CIA và rủi ro riêng?** Có tránh cộng điểm, tránh lẫn impact với likelihood?
7. **Nhãn đầu ra đã được owner xem lại?** Có căn cứ khi tăng hoặc giảm mức phân loại không?
8. **Có thể tối thiểu hóa ở nguồn hay trước khi truyền không?** Có dùng thống kê đủ đáp ứng nhu cầu thay cho dữ liệu chi tiết?
9. **Có kiểm soát nhóm nhỏ và truy vấn suy luận không?** Đã xem khả năng kết hợp với thông tin bên ngoài?
10. **Data map có đủ điểm phụ không?** Có log, queue, bảng tạm, file xuất, backup, staging/test và các bên nhận?
11. **Retention và xóa có theo từng bản sao không?** Có bằng chứng xử lý, ngoại lệ hợp lệ và quy trình phục hồi?
12. **Có kế hoạch kiểm chứng và rà soát lại không?** Ai chịu trách nhiệm khi thêm trường, thêm nguồn, tăng quy mô hoặc thay mục đích?

**Aggregate impact yêu cầu đánh giá dữ liệu trong mối quan hệ và bối cảnh sử dụng, thay vì chỉ xét từng trường hoặc cộng điểm riêng lẻ.** Việc gom và liên kết có thể làm tăng khả năng nhận diện, quy mô hậu quả và phạm vi quyền; ngược lại, tổng hợp thống kê được thiết kế cẩn thận có thể giảm dữ liệu cần phơi lộ. Kết quả đánh giá phải dẫn tới **phân loại đúng tài sản dẫn xuất, giới hạn dữ liệu và người nhận, control ở mọi điểm xử lý, retention/xóa có trách nhiệm và bằng chứng kiểm chứng** trong toàn bộ vòng đời.
