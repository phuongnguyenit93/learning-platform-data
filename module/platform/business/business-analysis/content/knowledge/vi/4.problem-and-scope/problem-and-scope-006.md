# Mô hình hóa ranh giới bằng context diagram và ecosystem map

“Cải tiến duyệt phiếu” có thể được hiểu là sửa biểu mẫu, thay hệ thống phân công, thay quyền chấp thuận hoặc thay cả cách thanh toán. Nếu các bên chưa thống nhất ranh giới, một yêu cầu nhỏ có thể kéo theo trách nhiệm chưa được dự kiến, trong khi một trao đổi dữ liệu thiết yếu lại bị bỏ sót.

Context diagram giúp mô tả đối tượng đang phân tích và các bên trao đổi trực tiếp với nó. Ecosystem map giúp nhìn rộng hơn vào các bên, quan hệ và sự phụ thuộc tạo ra dịch vụ. Dùng cùng nhau, hai mô hình làm rõ phần nào đang được thay đổi, phần nào nằm ngoài và những quan hệ nào vẫn phải quan tâm dù chưa có tích hợp trực tiếp.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn và đặt tên ranh giới theo một câu hỏi phân tích cụ thể.
- Vẽ context diagram với các tác nhân ngoài ranh giới cùng luồng vào, luồng ra có ý nghĩa.
- Vẽ ecosystem map để làm rõ các quan hệ giá trị, dữ liệu, trách nhiệm và phụ thuộc.
- Phân biệt ranh giới hệ thống, ranh giới tổ chức và phạm vi thay đổi.
- Dùng mô hình để phát hiện câu hỏi mở về tích hợp, dữ liệu, quyền quyết định và đo lường.

## 1. Ba ranh giới dễ bị nhầm

| Ranh giới | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Ranh giới đối tượng được mô hình hóa | Đang xem hệ thống, dịch vụ hoặc tổ chức nào như một đối tượng? | Dịch vụ tiếp nhận và phân cấp phiếu. |
| Ranh giới tổ chức | Bên nào thuộc đơn vị hoặc tổ chức nào? | Người đề nghị và cấp duyệt có thể cùng tổ chức, đối tác giao nhận thuộc tổ chức khác. |
| Phạm vi thay đổi | Trong đợt này, nhóm được giao thay đổi nội dung nào? | Sửa kiểm tra đầu vào và phân cấp, chưa thay nghiệp vụ giải ngân. |

Một người trong cùng tổ chức vẫn có thể là tác nhân ngoài **ranh giới phần mềm**. Một hệ thống ngoài ranh giới có thể cần thay đổi tích hợp cùng dự án. Ngược lại, một hệ thống nằm trong đối tượng được khảo sát rộng hơn có thể không được thay đổi trong đợt này.

Vì vậy, đường bao quanh một khối không tự chứng minh phạm vi hợp đồng, ngân sách hoặc thẩm quyền. Phải ghi rõ ý nghĩa của đường bao và mô tả phạm vi thay đổi đi kèm.

Nếu chưa chọn được ranh giới, BA nên hỏi: “Chúng ta cần quyết định trách nhiệm xử lý của dịch vụ nào, hay cần hiểu toàn bộ hoạt động từ gửi phiếu đến thanh toán?”. Hai câu hỏi cần hai mức mô hình khác nhau.

## 2. Context diagram: nhìn đối tượng như một hộp

Context diagram, hay sơ đồ ngữ cảnh, thường đặt đối tượng đang phân tích ở trung tâm, mô tả các tác nhân bên ngoài và những trao đổi đi qua ranh giới. Ở mức này, chưa cần chia nhỏ mọi xử lý bên trong.

Nhóm có thể dùng quy ước sơ đồ ngữ cảnh theo luồng dữ liệu hoặc một ký pháp khác phù hợp. Trong bài này, các sơ đồ dùng hộp, tác nhân và mũi tên có nhãn; chúng là sơ đồ minh họa ngữ cảnh, không phải BPMN hoặc sơ đồ UML tuân thủ đầy đủ một ký pháp cụ thể.

### 2.1. Các thành phần cần có

| Thành phần | Điều cần thể hiện | Điểm dễ sai |
|---|---|---|
| Đối tượng trung tâm | Tên cụ thể và loại đối tượng: phần mềm, dịch vụ hay tổ chức. | Gọi “hệ thống” nhưng không rõ bao gồm tiếp nhận, duyệt hay thanh toán. |
| Tác nhân bên ngoài | Người, vai trò, tổ chức hoặc hệ thống trao đổi trực tiếp với đối tượng. | Cho mọi bên liên quan vào sơ đồ dù không có trao đổi trực tiếp. |
| Luồng vào và ra | Nội dung dữ liệu, yêu cầu hoặc kết quả đi qua ranh giới, có chiều rõ. | Dùng nhãn “liên quan”, “xử lý” hoặc đường không nói rõ trao đổi gì. |
| Ghi chú phạm vi | Hiện trạng/đề xuất, giả định, ngoại lệ, mức chi tiết và phần không thuộc đối tượng. | Để người đọc tự hiểu đường bao là toàn bộ phạm vi thay đổi. |
| Câu hỏi mở | Những trao đổi hoặc trách nhiệm chưa được xác nhận. | Vẽ một đường chắc chắn cho một tích hợp mới chỉ được đề nghị. |

Đặt nhãn theo ý nghĩa nghiệp vụ, chẳng hạn “phiếu và thông tin chứng từ”, “kết quả kiểm tra đầu vào”, “công việc được phân”. Tên giao thức và chi tiết trường có thể được ghi ở bảng liên kết khi cần; không làm sơ đồ mức ngữ cảnh trở thành đặc tả API quá sớm.

### 2.2. Sơ đồ không mô tả trình tự

Mũi tên từ người gửi đến dịch vụ và từ dịch vụ đến người duyệt chỉ thể hiện trao đổi, chưa thể hiện bước nào chạy trước hoặc điều kiện nào cho phép chạy. Không được suy ra rằng phiếu nào cũng đến người duyệt chỉ vì sơ đồ có đường đó.

Thứ tự kiểm tra, điều kiện phân nhánh, vòng bổ sung và ngoại lệ cần được mô tả bằng quy trình, bảng quy tắc hoặc mô hình phù hợp khác. Context diagram giúp tìm các giao tiếp; BPMN giúp làm rõ cách công việc diễn ra; bảng quyết định giúp làm rõ lựa chọn theo điều kiện.

## 3. Ecosystem map: nhìn rộng các quan hệ tạo dịch vụ

Ecosystem map, hay bản đồ hệ sinh thái, thể hiện các bên cùng tham gia hoặc ảnh hưởng đến việc tạo và sử dụng giá trị. Nó có thể chứa khách hàng, người dùng, đơn vị vận hành, đối tác, chủ chính sách, hệ thống hỗ trợ và bên hưởng lợi.

Không có một cách vẽ duy nhất bắt buộc cho mọi bản đồ hệ sinh thái. Nhóm cần nói rõ loại quan hệ đang thể hiện, cách đọc chiều và mức chắc chắn của từng đường.

Một quan hệ có thể là:

- Cung cấp hoặc nhận dịch vụ.
- Trao đổi dữ liệu hay chứng từ.
- Thanh toán hoặc trao đổi giá trị kinh tế.
- Xác nhận chính sách, quyền quyết định hoặc trách nhiệm.
- Phụ thuộc năng lực vận hành hay hỗ trợ.

Không nên dùng một mũi tên không nhãn cho tất cả các loại trên. Nếu có nhiều loại, có thể dùng bảng quan hệ hoặc chú giải. Không dựa riêng vào màu vì bản in hoặc người đọc có thể không phân biệt được.

### Khác biệt giữa hai mô hình

| Câu hỏi | Context diagram | Ecosystem map |
|---|---|---|
| Tập trung vào đâu? | Trao đổi qua ranh giới của một đối tượng được chọn. | Các bên và quan hệ trong bối cảnh dịch vụ rộng hơn. |
| Có quan hệ giữa hai bên ngoài đối tượng trung tâm không? | Thường không cần cho mô hình mức ngữ cảnh đang xét. | Có thể thể hiện nếu giúp hiểu giá trị hoặc phụ thuộc. |
| Một bên không có API trực tiếp có thể xuất hiện không? | Có nếu có trao đổi trực tiếp theo kênh khác; không mặc định mọi bên liên quan đều cần có. | Có thể xuất hiện vì có quyền, ảnh hưởng hoặc đóng góp quan trọng. |
| Có thể dùng làm đặc tả giao tiếp chi tiết không? | Chưa đủ; cần làm rõ dữ liệu, điều kiện và trách nhiệm. | Chưa đủ; một đường quan hệ không chứng minh có giao tiếp hệ thống. |
| Có thay thế quy trình được không? | Không mô tả đủ trình tự và điều kiện. | Không mô tả đủ trình tự và điều kiện. |

Hai mô hình không cần có cùng số nút. Khi một bên xuất hiện ở bản đồ hệ sinh thái nhưng không xuất hiện ở sơ đồ ngữ cảnh, BA cần giải thích quan hệ của họ thay vì cố vẽ thêm một tích hợp chưa tồn tại.

## 4. Tình huống: xác định ranh giới dịch vụ phân cấp phiếu

### 4.1. Dữ kiện và giả định mô hình

Quy tắc giả lập của mô-đun, số tiền tính bằng đồng Việt Nam:

1. Trước tiên kiểm tra số tiền phải là **số nguyên dương**.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ **từ 20.000.000 đồng** do giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Để luyện mô hình hóa, bài đặt các giả định kiến trúc sau; đây không phải dữ kiện bắt buộc cho mọi hệ thống:

- Đối tượng trung tâm là **phần mềm tiếp nhận, kiểm tra đầu vào và phân cấp phiếu**, gọi ngắn là dịch vụ phân cấp.
- Phần mềm nhận phiếu và thông tin chứng từ từ người đề nghị, trả kết quả kiểm tra hoặc kết quả phân công.
- Phần mềm phân công công việc đến cấp duyệt thích hợp và nhận dấu mốc bắt đầu xem xét để đo chờ.
- Người có thẩm quyền thực hiện việc xem xét và quyết định nghiệp vụ; phần mềm này không tự chấp thuận khoản chi.
- Mô hình chưa giả định có tích hợp giải ngân, hạch toán hoặc kho chứng từ độc lập. Nếu phát sinh, phải khảo sát và xác nhận thêm.

Các giả định phải được kiểm tra khi chuyển sang bối cảnh thật. Nếu tổ chức chọn một đối tượng trung tâm rộng hơn, sơ đồ và cách phân chia trách nhiệm phải được vẽ lại cho đúng.

### 4.2. Context diagram đề xuất

```mermaid
flowchart LR
    N[Người đề nghị]
    S[Phần mềm tiếp nhận, kiểm tra và phân cấp phiếu]
    T[Trưởng bộ phận]
    G[Giám đốc]
    V[Người theo dõi vận hành]
    N -->|Phiếu, số tiền và thông tin chứng từ| S
    S -->|Kết quả kiểm tra hoặc thông tin phân công| N
    S -->|Công việc duyệt dưới 20 triệu khi đủ điều kiện| T
    T -->|Dấu mốc bắt đầu xem xét| S
    S -->|Công việc duyệt từ 20 triệu khi đủ điều kiện| G
    G -->|Dấu mốc bắt đầu xem xét| S
    V -->|Yêu cầu xem chỉ số theo phạm vi| S
    S -->|Dữ liệu hàng chờ và phân cấp| V
```

Trong sơ đồ, những vai trò xung quanh đều ngoài **ranh giới phần mềm** dù có thể cùng tổ chức. Khối trung tâm là phần mềm, không phải toàn bộ dịch vụ tài chính nội bộ.

Hai đường đến trưởng bộ phận và giám đốc là hai khả năng giao việc theo điều kiện, không có nghĩa một phiếu luôn đi đến cả hai người. Bước kiểm tra số tiền và chứng từ vẫn phải hoàn tất đúng thứ tự trước khi phát sinh phân công.

### 4.3. Làm rõ các luồng bằng bảng

| Mã | Luồng | Điều kiện hoặc ý nghĩa cần xác nhận |
|---|---|---|
| F01 | Người đề nghị gửi phiếu và thông tin chứng từ. | Định danh phiếu, biểu diễn số tiền, danh mục và cách xác nhận chứng từ cần được đặc tả theo phạm vi thật. |
| F02 | Phần mềm trả kết quả đầu vào hoặc phân công. | Số tiền không nguyên dương: báo không hợp lệ; hợp lệ nhưng thiếu chứng từ: trả bổ sung và chưa phân cấp. |
| F03 | Phần mềm giao công việc đến trưởng bộ phận. | Chỉ khi hợp lệ, đủ chứng từ và dưới 20 triệu. |
| F04 | Phần mềm giao công việc đến giám đốc. | Chỉ khi hợp lệ, đủ chứng từ và từ 20 triệu. |
| F05 | Cấp duyệt cung cấp dấu mốc bắt đầu xem xét. | Cần xác định thao tác hoặc sự kiện phản ánh đúng việc bắt đầu, không chỉ mở danh sách. |
| F06 | Người vận hành yêu cầu và xem chỉ số. | Xác định phạm vi dữ liệu, quyền xem và cách xử lý thông tin thiếu. |

Một số câu hỏi chưa được sơ đồ giải quyết: ai thay người duyệt khi vắng; phiếu sửa số tiền sau phân cấp được xử lý thế nào; chứng từ được lưu ở đâu; ai có quyền xem chi tiết. Chúng phải được ghi để khảo sát, không tự bổ sung vào chính sách của tình huống.

Số tiền có phần lẻ không được tự làm tròn. Phiếu 25 triệu thiếu chứng từ chưa được phân giám đốc. Phiếu đúng 20 triệu đủ chứng từ phải đến giám đốc. Các ví dụ này kiểm tra hành vi, còn sơ đồ ngữ cảnh chỉ giúp xác định ai gửi/nhận những thông tin liên quan.

## 5. Mở rộng thành bản đồ hệ sinh thái

Dùng cùng bối cảnh, có thể nhìn rộng hơn phần mềm để thấy các quan hệ vận hành. Sơ đồ sau là minh họa đề xuất; mọi quan hệ cần được xác nhận khi khảo sát thật.

```mermaid
flowchart LR
    N[Người đề nghị]
    O[Người tiếp nhận và hỗ trợ]
    S[Dịch vụ phân cấp phiếu]
    A[Cấp duyệt có thẩm quyền]
    P[Chủ quy trình]
    R[Người theo dõi vận hành]
    K[Đơn vị xử lý thanh toán ở công đoạn sau]
    N -->|Đề nghị xử lý phiếu| S
    S -->|Kết quả đầu vào, phân công| N
    N -->|Câu hỏi, phản ánh khó khăn| O
    O -->|Hướng dẫn chuẩn bị và bổ sung| N
    P -->|Xác nhận chính sách và trách nhiệm| O
    P -->|Xác nhận quy tắc áp dụng| S
    S -->|Phiếu đủ điều kiện theo cấp| A
    A -->|Thực hiện xem xét theo thẩm quyền| S
    S -->|Dữ liệu theo dõi| R
    R -->|Sai lệch, đề xuất điều chỉnh| P
    A -->|Kết quả nghiệp vụ cho công đoạn sau| K
```

Đường “chủ quy trình xác nhận quy tắc áp dụng” mô tả quan hệ trách nhiệm, **không khẳng định** chủ quy trình trực tiếp cấu hình phần mềm hoặc có API gửi chính sách. Đường “cấp duyệt đến đơn vị thanh toán” cho thấy công đoạn sau trong hệ sinh thái, **không khẳng định** dịch vụ phân cấp có tích hợp thanh toán.

Nếu không muốn trộn loại quan hệ trong cùng sơ đồ, nhóm có thể tách thành bản đồ dịch vụ và bảng trách nhiệm. Dù chọn cách nào, người đọc phải biết một đường đang nói về dữ liệu, phục vụ hay quyền quyết định.

### Những điều chỉ nhìn context diagram có thể bỏ sót

- Người đề nghị có thể cần hỗ trợ ngoài phần mềm; cải tiến giao diện chưa chắc giải quyết danh mục chứng từ chưa rõ.
- Chủ quy trình có thể xác nhận chính sách nhưng không sử dụng phần mềm hàng ngày; vẫn cần tham gia quyết định đúng lúc.
- Đơn vị sau phê duyệt cần nhận kết quả theo cách riêng; chưa khảo sát không có nghĩa phần mềm phải tự động giải ngân.
- Có dữ liệu báo cáo chưa đủ tạo cải thiện; cần người xem, giải thích và phản ứng với sai lệch.

Bản đồ hệ sinh thái giúp thấy các phụ thuộc này trước khi chốt phạm vi. Không phải phát hiện quan hệ nào cũng phải đưa quan hệ đó vào đợt thay đổi; cần đánh giá tác động và thỏa thuận rõ phần nào được xử lý.

## 6. Dùng ranh giới để phân định dữ liệu và đo lường

Đối với mỗi trao đổi, BA cần làm rõ ai tạo dữ liệu, ai có quyền xác nhận ý nghĩa, ai lưu và ai xử lý sai lệch. “Cùng có một trường dữ liệu” không có nghĩa hai hệ thống cùng có quyền tự sửa nó.

Trong tình huống, cần dữ liệu để tính:

```text
Thời gian chờ tại cấp duyệt =
  Thời điểm bắt đầu xem xét − Thời điểm được giao vào hàng đợi

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Phiếu đủ điều kiện có số tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính theo lần phân cấp đầu, kể cả khi sau đó đã sửa phân công. Mẫu số bằng 0 thì tỷ lệ chưa xác định. Phiếu chưa đủ điều kiện lọt vào hàng duyệt là lỗi đầu vào cần báo riêng.

Sơ đồ cần giúp xác định nguồn của cấp phân, trạng thái chứng từ và dấu mốc bắt đầu xem xét. Nếu mốc kết thúc nằm ngoài ranh giới nhưng không có luồng hoặc cách ghi nhận, phép đo sẽ thiếu dữ liệu. Không lấy mốc có quyết định để thay tên thành thời gian chờ, vì nó còn gồm thời gian xử lý.

Với phiếu chưa bắt đầu xem xét, báo số lượng và tuổi hàng chờ tại thời điểm chốt; không gán bằng 0. Thời gian người đề nghị chuẩn bị hoặc bổ sung chứng từ nằm ngoài hàng đợi duyệt; nếu muốn đo toàn bộ trải nghiệm cần phạm vi chỉ số rộng hơn và các nguồn tương ứng.

## 7. Ví dụ độc lập: ranh giới nhận sự kiện API giao hàng

Trong tình huống API giao hàng, sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Đối soát theo **mã vận đơn và mã sự kiện**. Bối cảnh này độc lập với duyệt phiếu.

Giả định mô hình: đối tượng trung tâm là bộ phận phần mềm tiếp nhận và đối soát sự kiện giao hàng. Đơn vị vận chuyển cung cấp thông báo và nguồn tra cứu; hệ thống hiển thị trạng thái sử dụng kết quả đã xử lý.

```mermaid
flowchart LR
    D[Đơn vị vận chuyển]
    S[Tiếp nhận và đối soát sự kiện]
    H[Hệ thống hiển thị trạng thái]
    O[Người xử lý ngoại lệ]
    D -->|Thông báo: mã vận đơn, mã sự kiện, nội dung, thời điểm| S
    S -->|Yêu cầu tra cứu theo vận đơn| D
    D -->|Danh sách hoặc kết quả tra cứu sự kiện| S
    S -->|Trạng thái và dấu vết đã đối chiếu| H
    S -->|Sai lệch cần xác minh| O
    O -->|Kết quả xác minh theo thẩm quyền| S
```

Các câu hỏi ranh giới cần trả lời:

- Cặp mã vận đơn và mã sự kiện được nhận, lưu và dùng để nhận diện trùng ở đâu?
- Thời điểm xảy ra và thời điểm nhận có được phân biệt không?
- Bên nào cung cấp nguồn đối soát để xác định sự kiện thiếu ở kênh thông báo?
- Khi hai bản cùng mã có nội dung khác, ai xử lý và bằng chứng nào có giá trị?
- Phần mềm tiếp nhận được phép tự cập nhật trạng thái đến mức nào, khi nào cần người xác minh?
- Ai tiếp tục xử lý nếu tra cứu không thành công hoặc đối tác chưa có kết quả?

Một đường API không chứng minh giao nhận luôn đủ, đúng thứ tự hoặc chỉ một lần. Không cập nhật trạng thái chỉ theo thứ tự nhận; không tự tạo sự kiện chưa có bằng chứng để làm chuỗi trông hoàn chỉnh. Context diagram làm rõ kênh trao đổi và chủ thể; quy tắc xử lý ngoại lệ cùng cơ chế kỹ thuật phải được phân tích tiếp.

## 8. Cách lập và rà soát hai mô hình

1. **Nêu câu hỏi và phạm vi:** hiện trạng hay đề xuất, đối tượng trung tâm là gì, quyết định nào cần hỗ trợ.
2. **Liệt kê các bên:** phân biệt người dùng, hệ thống, chủ chính sách, đối tác và đơn vị sau quy trình.
3. **Tìm trao đổi trực tiếp:** với context diagram, hỏi từng bên gửi gì, nhận gì, theo điều kiện nào.
4. **Tìm quan hệ rộng hơn:** với ecosystem map, bổ sung phục vụ, quyền quyết định, giá trị và phụ thuộc quan trọng.
5. **Ghi giả định và điều chưa rõ:** không biến một ý tưởng tích hợp thành đường đã được xác nhận.
6. **Đối chiếu bằng giao dịch mẫu:** theo một trường hợp bình thường, một lỗi đầu vào và một ngoại lệ qua ranh giới.
7. **Rà soát trách nhiệm:** mỗi đầu ra quan trọng có bên nhận; mỗi dữ liệu quan trọng có nguồn và người xử lý sai lệch.
8. **Liên kết mô hình khác:** chuyển trình tự sang quy trình, điều kiện sang bảng quy tắc, chi tiết giao tiếp sang đặc tả phù hợp.

Mô hình cần tên, phiên bản hoặc ngày cập nhật, trạng thái cùng người rà soát phù hợp. Khi thay ranh giới, cập nhật các bảng luồng và trách nhiệm liên quan; không chỉ kéo một nút sang trong hoặc ngoài khối rồi giữ nguyên mọi kết luận.

Tránh đặt quá nhiều chi tiết vào một sơ đồ. Nếu có hai câu hỏi khác nhau, hai sơ đồ rõ thường dễ dùng hơn một sơ đồ chứa tất cả vai trò, cơ sở dữ liệu, API và bước xử lý.

## 9. Bài thực hành: “duyệt phiếu” có bao gồm thanh toán không?

### Đề bài

Một nhóm đang mô hình hóa **phần mềm tiếp nhận, kiểm tra đầu vào và phân cấp phiếu** theo giả định ở mục 4. Phần mềm này nhận dấu mốc bắt đầu xem xét để đo chờ; không tự chấp thuận khoản chi hoặc thực hiện thanh toán. Quy tắc số tiền, chứng từ và ngưỡng duyệt vẫn nguyên vẹn.

Trong buổi rà soát, nhóm ghi các ý kiến:

- **A:** Người đề nghị gửi phiếu và thông tin chứng từ đến phần mềm.
- **B:** Trưởng bộ phận, giám đốc đều là người trong công ty nên phải đặt bên trong khối phần mềm.
- **C:** Phần mềm chuyển mọi phiếu từ 20 triệu đồng đến giám đốc, sau đó người duyệt kiểm tra chứng từ.
- **D:** Chủ quy trình xác nhận chính sách; chưa có dữ kiện họ dùng phần mềm hoặc gửi chính sách qua giao tiếp trực tiếp.
- **E:** Đơn vị thanh toán nhận kết quả nghiệp vụ ở công đoạn sau; chưa có tích hợp trực tiếp giữa phần mềm phân cấp và đơn vị này trong phạm vi đã giả định.
- **F:** Nhóm cần thời điểm giao vào hàng đợi và bắt đầu xem xét, nhưng sơ đồ nháp chỉ có luồng gửi công việc đến cấp duyệt.
- **G:** Một đường không nhãn nối người đề nghị với đơn vị thanh toán được thêm vào để “nhìn đầy đủ hơn”. Chưa ai xác nhận họ trao đổi gì.

Các phiếu mẫu độc lập để kiểm tra cách hiểu:

| Mã | Số tiền (đồng) | Đủ chứng từ? |
|---|---:|---|
| Q01 | `0` | Có |
| Q02 | `1500.5` | Có |
| Q03 | `25000000` | Không |
| Q04 | `19999999` | Có |
| Q05 | `20000000` | Có |

Dấu chấm ở `1500.5` biểu diễn phần thập phân.

Thực hiện:

1. Viết câu xác định ranh giới phần mềm và phạm vi chưa được giả định tích hợp.
2. Chỉ ra ý kiến nào đúng, ý kiến nào cần sửa hoặc làm rõ.
3. Vẽ context diagram với các luồng tối thiểu cho xử lý phiếu và đo lường.
4. Chọn ít nhất hai bên có thể xuất hiện trong ecosystem map nhưng không cần thêm vào context diagram hiện tại; giải thích quan hệ và câu hỏi mở.
5. Xác định hành vi đúng của Q01–Q05; giải thích vì sao không thể hiện đủ điều đó chỉ bằng các mũi tên ngữ cảnh.
6. Viết ba câu hỏi về trách nhiệm dữ liệu hoặc quyền quyết định cần làm rõ trước thiết kế chi tiết.

Hãy làm trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Câu ranh giới**

“Đối tượng trung tâm là phần mềm nhận phiếu, kiểm tra số tiền và chứng từ, phân cấp đúng ngưỡng, ghi nhận dữ liệu hàng chờ; người duyệt thực hiện việc xem xét theo thẩm quyền. Mô hình này chưa giả định phần mềm tự chấp thuận khoản chi, tích hợp thanh toán hoặc hạch toán.”

Câu này mô tả đối tượng của bài, không kết luận các công đoạn sau không quan trọng. Chúng có thể được khảo sát rộng hơn trong bản đồ hệ sinh thái hoặc một mô hình khác.

**2. Đánh giá ý kiến**

| Ý kiến | Đối chiếu |
|---|---|
| A | Phù hợp với giả định. Cần làm rõ dữ liệu và cách xác nhận chứng từ khi đặc tả. |
| B | Cần sửa: trong cùng tổ chức vẫn ngoài ranh giới phần mềm. |
| C | Sai trình tự: phải kiểm tra số tiền trước; hợp lệ nhưng thiếu chứng từ thì trả bổ sung, chưa phân cấp. |
| D | Phù hợp đưa vào ecosystem map theo quan hệ xác nhận chính sách. Không tự thêm API hoặc giao tiếp trực tiếp với phần mềm. |
| E | Có ý nghĩa ở hệ sinh thái; không tự biến thành luồng tích hợp của phần mềm phân cấp. |
| F | Là khoảng trống: cần thêm nguồn hoặc cách nhận dấu mốc bắt đầu xem xét, xác định ý nghĩa cùng trách nhiệm. |
| G | Chưa đủ căn cứ. Cần hỏi nội dung và mục đích quan hệ; chưa được dùng đường đó để kết luận về giao tiếp hoặc phạm vi. |

**3. Các luồng tối thiểu**

Context diagram có người đề nghị gửi phiếu/thông tin chứng từ và nhận kết quả kiểm tra/phân công; hai cấp duyệt nhận công việc theo điều kiện và cung cấp dấu mốc bắt đầu xem xét; người theo dõi vận hành nhận dữ liệu cần thiết theo quyền đã được xác nhận. Luồng giao việc mang mã phiếu để liên kết với sự kiện xử lý, còn chi tiết trường phải được đặc tả tiếp.

Có thể gộp hai cấp thành tác nhân “cấp duyệt có thẩm quyền” nếu mục đích sơ đồ không cần tách; khi đó bảng quy tắc vẫn phải giữ đúng phân cấp. Không dùng cách gộp để làm mất khác biệt thẩm quyền.

**4. Bên ở hệ sinh thái**

Chủ quy trình có quan hệ xác nhận chính sách, chưa có giao tiếp phần mềm được nêu. Đơn vị thanh toán nhận kết quả ở công đoạn sau, chưa có tích hợp trực tiếp với phần mềm phân cấp trong bài. Có thể vẽ họ trong ecosystem map, ghi đúng loại quan hệ và câu hỏi cần khảo sát, không đưa vào context diagram chỉ để đủ mọi bộ phận.

Nếu khảo sát sau đó chứng minh có một trao đổi trực tiếp cần thiết, cập nhật sơ đồ ngữ cảnh cùng phạm vi và trách nhiệm qua cơ chế thống nhất của nhóm.

**5. Hành vi các phiếu**

Q01 không hợp lệ vì bằng 0; Q02 không hợp lệ vì có phần lẻ; cả hai chưa chọn cấp và không tự làm tròn. Q03 có số tiền hợp lệ nhưng thiếu chứng từ nên trả bổ sung trước khi phân cấp. Q04 đủ điều kiện, dưới 20 triệu nên đến trưởng bộ phận. Q05 đúng 20 triệu, đủ chứng từ nên đến giám đốc.

Sơ đồ ngữ cảnh chỉ cho thấy các khả năng trao đổi. Cần bảng quy tắc hoặc quy trình để thể hiện thứ tự, điều kiện và việc không phát sinh phân công cho Q01–Q03. Một đường đến giám đốc không có nghĩa Q03 được đi qua đường đó.

**6. Câu hỏi trách nhiệm**

Có thể hỏi ai xác nhận tình trạng đủ chứng từ và nguồn nào được dùng; sự kiện nào xác nhận bắt đầu xem xét và ai chịu trách nhiệm nếu thiếu; ai có quyền sửa số tiền hoặc phân công sau khi phiếu đã giao, cách giữ lịch sử và áp dụng quy tắc nào. Những câu hỏi này nối đường trao đổi với ý nghĩa dữ liệu và quyền quyết định, giúp ranh giới trở thành căn cứ thiết kế thay vì chỉ là một hình minh họa.