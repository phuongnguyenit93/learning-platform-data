# Xây dựng acceptance criteria theo hành vi có thể kiểm tra

> **Trọng tâm bài học:** Chuyển yêu cầu sản phẩm thành acceptance criteria có bối cảnh, sự kiện và kết quả quan sát được, bao gồm điểm biên và ngoại lệ quan trọng. **Nguyên tắc cốt lõi:** Thống nhất điều gì phải đúng và cách chứng minh trước khi xây dựng; không đánh đồng việc đạt tiêu chí với việc sản phẩm đã tạo ra giá trị cho người dùng.

## Mục tiêu học tập

Acceptance criteria, hay tiêu chí chấp nhận, giúp một nhóm sản phẩm thống nhất điều gì phải đúng để một phần yêu cầu được xem là đáp ứng. Một tiêu chí tốt mô tả hành vi mà người dùng hoặc hệ thống liên quan có thể quan sát và kiểm tra, thay vì chỉ lặp lại tên tính năng hay chỉ định cách lập trình.

Sau bài học này, bạn có thể:

- Chuyển nhu cầu và quy tắc nghiệp vụ thành những điều kiện chấp nhận rõ ràng.
- Viết tiêu chí cho luồng thành công, dữ liệu không hợp lệ, quyền truy cập và các trạng thái bất thường có rủi ro đáng kể.
- Dùng Given–When–Then hoặc bảng quyết định để giảm mơ hồ.
- Phân biệt tiêu chí chấp nhận với trường hợp kiểm thử, Definition of Done và chỉ số thành công sản phẩm.
- Dùng tiêu chí để trao đổi phạm vi, chia nhỏ backlog và nghiệm thu bằng bằng chứng.

## 1. Acceptance criteria giải quyết vấn đề gì?

Giả sử một mục backlog chỉ ghi: “Cho phép đổi hạn hoàn thành công việc”. Nhóm thiết kế có thể hiểu là đổi ngày trên lịch; kỹ sư có thể cho phép bất kỳ ngày nào; người kiểm thử lại nghĩ rằng công việc đã hoàn thành phải bị khóa. Mọi người đều làm theo một cách hiểu có vẻ hợp lý nhưng không cùng một yêu cầu.

Acceptance criteria làm rõ các ranh giới đó trước khi chúng trở thành lỗi hoặc tranh luận lúc bàn giao.

> Một tiêu chí chấp nhận diễn đạt: trong điều kiện xác định, khi xảy ra một hành động hoặc sự kiện, kết quả nào phải quan sát được để nhóm có thể kết luận đạt hay không đạt.

Ba thuộc tính cốt lõi:

1. **Có ngữ cảnh:** áp dụng cho ai, dữ liệu nào, trạng thái nào.
2. **Có kết quả kiểm tra được:** nhìn thấy, truy xuất hoặc đo được một thay đổi cụ thể.
3. **Có ranh giới:** biết điều gì nằm trong và ngoài yêu cầu.

“Có thể kiểm tra” không đồng nghĩa với “bắt buộc tự động hóa”. Một tiêu chí về khả năng sử dụng bàn phím có thể được kiểm tra thủ công; một quy tắc tính phí có thể được kiểm tra bằng kiểm thử tự động. Điều quan trọng là có cách đưa ra kết luận dựa trên bằng chứng, không chỉ cảm giác.

### Vai trò trong quản lý sản phẩm

Trong quản lý sản phẩm, chuỗi lập luận nên được nối liền:

```mermaid
flowchart TD
    A["Vấn đề người dùng"] --> B["Kết quả mong muốn"]
    B --> C["Phạm vi một mục backlog"]
    C --> D["Tiêu chí chấp nhận"]
    D --> E["Bằng chứng nghiệm thu"]
    E --> F{"Hành vi đạt tiêu chí?"}
    F -->|Chưa đạt| G["Sửa hành vi sai và kiểm tra lại"]
    G --> E
    F -->|Đạt và đủ chuẩn chất lượng| H["Đưa vào sử dụng và đo kết quả"]
    H --> I["Đối chiếu giả thuyết giá trị"]
    I -->|Chưa giải quyết vấn đề| B
```

Tiêu chí chấp nhận nằm ở giữa chuỗi. Chúng giúp nhóm xây đúng phần đã thống nhất, nhưng không chứng minh rằng tính năng đó đáng xây. Một tính năng có thể đạt toàn bộ tiêu chí mà vẫn ít người dùng vì giả thuyết về nhu cầu ban đầu sai.

Ví dụ:

- **Vấn đề:** người dùng khó điều chỉnh kế hoạch khi ngày giao việc thay đổi.
- **Giả thuyết giải pháp:** cho phép người có quyền tự sửa hạn sẽ giảm việc phải nhờ quản trị viên.
- **Tiêu chí chấp nhận:** hạn hợp lệ được lưu và vẫn xuất hiện sau khi tải lại công việc.
- **Chỉ số kết quả:** tỷ lệ yêu cầu nhờ quản trị viên sửa hạn trong nhóm người dùng đủ điều kiện giảm sau ra mắt.

Không thay tiêu chí chấp nhận bằng câu “giảm 20% yêu cầu hỗ trợ”. Đó là mục tiêu cần đánh giá qua dữ liệu sử dụng, không phải điều kiện nghiệm thu riêng của thao tác lưu.

## 2. Phân biệt với các thành phần thường bị trộn lẫn

| Thành phần | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Nhu cầu hoặc vấn đề | Người dùng đang gặp khó khăn gì? | Khi lịch thay đổi, trưởng nhóm phải sửa hạn hộ thành viên. |
| User story | Ai muốn làm gì và để đạt mục đích gì? | Là thành viên được cấp quyền, tôi muốn đổi hạn công việc để tự điều chỉnh kế hoạch. |
| Quy tắc nghiệp vụ | Điều kiện nào luôn phải được tuân thủ trong phạm vi nghiệp vụ? | Chỉ người có quyền chỉnh sửa mới được thay đổi hạn. |
| Acceptance criteria | Với mục backlog này, những hành vi nào phải đúng? | Người chỉ có quyền xem không thể làm thay đổi hạn đã lưu. |
| Test case | Sẽ dùng dữ liệu và các bước nào để kiểm tra? | Đăng nhập tài khoản chỉ xem, mở công việc A, thử sửa và xác minh hạn không đổi. |
| Definition of Done | Chuẩn hoàn thành dùng chung của nhóm là gì? | Được review, có kiểm thử phù hợp, đáp ứng kiểm tra bảo mật và tài liệu theo quy định của nhóm. |
| Chỉ số thành công | Giải pháp có tạo ra kết quả sản phẩm mong muốn không? | Giảm số lần phải nhờ người khác sửa hạn sau bốn tuần. |

Một tiêu chí thường sinh ra nhiều test case. Tiêu chí “không cho lưu ngày không tồn tại” có thể được kiểm tra với ngày 31/04, ngày 29/02 ở năm không nhuận và một số dữ liệu khác. Không cần đưa mọi tổ hợp dữ liệu vào mô tả backlog.

Ngược lại, một test case chỉ thử ngày hôm qua chưa đủ chứng minh toàn bộ tiêu chí “không chấp nhận ngày trong quá khứ”. Nhóm cần chọn các lớp dữ liệu và các điểm biên phù hợp.

Definition of Done không thay thế acceptance criteria. Một thay đổi đã được review và triển khai thành công vẫn có thể sai quy tắc nghiệp vụ; một thay đổi đạt hành vi mong muốn vẫn có thể thiếu những yêu cầu chất lượng dùng chung của nhóm.

Trong Scrum, Definition of Done mô tả trạng thái Increment đáp ứng các thước đo chất lượng cần thiết cho sản phẩm. Tra cứu định nghĩa chính thức tại [Scrum Guide, mục Definition of Done](https://scrumguides.org/scrum-guide.html#commitment-definition-of-done); các ví dụ review và kiểm thử trong bảng là cách minh họa, không phải danh sách bắt buộc chung cho mọi nhóm.

## 3. Công thức chuyển một yêu cầu thành hành vi kiểm tra được

Bắt đầu bằng cấu trúc đơn giản:

> Với **[đối tượng và trạng thái ban đầu]**, khi **[hành động hoặc sự kiện]**, hệ thống phải **[kết quả quan sát được]**, đồng thời **[ràng buộc hoặc điều không được thay đổi]**.

Ví dụ yếu:

> Hệ thống xử lý đổi hạn đúng và thân thiện.

Ví dụ rõ hơn:

> Với công việc đang mở và người dùng có quyền chỉnh sửa, khi lưu một ngày hợp lệ từ hôm nay trở đi, hạn mới phải xuất hiện ở chi tiết công việc và vẫn giữ nguyên sau khi tải lại.

Câu thứ hai có thể được kiểm tra vì đã xác định trạng thái, đối tượng, đầu vào, hành động và kết quả. Tuy nhiên, từ “hôm nay” vẫn cần được định nghĩa theo múi giờ nào. Một câu có cấu trúc tốt vẫn có thể chứa thuật ngữ mơ hồ.

### Sáu câu hỏi để làm rõ một tiêu chí

1. **Ai hoặc thành phần nào hành động?** Phân biệt người sở hữu, thành viên, khách và hệ thống ngoài nếu quyền khác nhau.
2. **Dữ liệu và trạng thái trước đó là gì?** Đã đăng nhập chưa, bản ghi còn tồn tại không, đang mở hay đã hoàn thành?
3. **Sự kiện kích hoạt là gì?** Nhấn lưu, xác nhận thanh toán, đến thời điểm quy định hay nhận kết quả xử lý?
4. **Kết quả nào phải quan sát được?** Giá trị hiển thị, dữ liệu tồn tại sau tải lại, thông báo, tệp xuất hoặc sự kiện trong hệ thống liên quan.
5. **Ranh giới nào thay đổi kết quả?** Số bằng ngưỡng, ngày hôm nay, giới hạn độ dài, quyền vừa bị thu hồi.
6. **Khi không thể hoàn tất thì sao?** Dữ liệu cũ có còn nguyên, người dùng có biết trạng thái, có thể thử lại an toàn không?

Không phải bài nào cũng cần mọi loại tình huống. Hãy ưu tiên theo mức độ ảnh hưởng và khả năng xảy ra. Với thao tác xóa dữ liệu, khôi phục và quyền truy cập thường quan trọng hơn số lượng màu sắc của hộp thoại xác nhận.

### Viết kết quả, không mặc định giải pháp kỹ thuật

| Cách viết thiên về triển khai | Cách viết theo hành vi |
| --- | --- |
| Gọi API cập nhật rồi ghi vào bảng `tasks`. | Sau khi lưu thành công, hạn mới vẫn hiện đúng khi tải lại công việc. |
| Dùng thư viện kiểm tra ngày X. | Ngày không tồn tại bị từ chối và hạn đã lưu không thay đổi. |
| Thêm cột `role` để kiểm tra quyền. | Người không có quyền chỉnh sửa không thể thay đổi hạn. |
| Dùng hàng đợi để tránh tạo hai yêu cầu. | Một lần lưu được xác nhận không làm phát sinh hai thay đổi nghiệp vụ giống nhau. |

Các ràng buộc kỹ thuật có thể cần thiết vì tương thích, bảo mật hoặc vận hành. Khi đó, ghi chúng vào phần ràng buộc và giải thích lý do. Không biến sở thích triển khai thành acceptance criteria nếu người dùng và nghiệp vụ không yêu cầu.

## 4. Given–When–Then và bảng quyết định

### Dùng Given–When–Then cho chuyển trạng thái

- **Given:** bối cảnh và trạng thái ban đầu.
- **When:** một hành động hoặc sự kiện chính.
- **Then:** kết quả quan sát được.
- **And:** bổ sung điều kiện hoặc kết quả cùng loại khi cần.

Cấu trúc bối cảnh–sự kiện–kết quả này được mô tả trong [Cucumber Gherkin Reference](https://cucumber.io/docs/gherkin/reference/). Khối dưới minh họa cách viết hành vi, không phải bộ kiểm thử tự động chạy độc lập; muốn thực thi cần cấu trúc tệp và các step definition tương ứng.

```gherkin
Given công việc đang mở và người dùng có quyền chỉnh sửa
And hạn hiện tại là ngày 25/05/2027
When người dùng lưu hạn hợp lệ là ngày 27/05/2027
Then chi tiết công việc hiển thị hạn 27/05/2027
And khi tải lại công việc, hạn vẫn là 27/05/2027
```

Đừng đưa cả hành trình đăng ký, đăng nhập, tạo nhóm, tạo công việc, sửa hạn và xuất báo cáo vào một kịch bản. Chuỗi quá dài làm khó xác định hành vi nào thất bại và khiến mục backlog bị phình ra.

Given không phải nơi giấu kết quả cần chứng minh. “Given hệ thống đã lưu đúng hạn” sẽ làm mất ý nghĩa kiểm tra thao tác lưu.

### Dùng bảng quyết định khi nhiều điều kiện tạo ra các kết quả khác nhau

Ví dụ các trường hợp độc lập, với những điều kiện không được nêu trong hàng đều được giả định hợp lệ:

| Quyền chỉnh sửa | Trạng thái công việc | Ngày nhập | Kết quả |
| --- | --- | --- | --- |
| Có | Đang mở | Hôm nay hoặc tương lai, có thật | Cho phép lưu. |
| Có | Đang mở | Trước hôm nay | Từ chối, chỉ rõ lỗi ngày. |
| Có | Đang mở | Không tồn tại | Từ chối, chỉ rõ lỗi ngày. |
| Không | Đang mở | Hợp lệ | Không cho thay đổi hạn. |
| Có | Đã hoàn thành | Hợp lệ | Không cho thay đổi hạn. |

Bảng này không tự định nghĩa thông báo nào được ưu tiên khi nhiều lỗi xảy ra cùng lúc. Nếu thứ tự ưu tiên có ảnh hưởng đến trải nghiệm hoặc an toàn, nhóm phải thống nhất thêm. Ví dụ, không trả dữ liệu chi tiết cho người đã mất quyền chỉ để giải thích một lỗi kiểm tra ngày.

Không dùng Given–When–Then như một nghi thức bắt buộc. Với một quy tắc ngắn, một câu rõ ràng có thể tốt hơn ba dòng lặp lại cùng ý. Với tổ hợp điều kiện, bảng thường dễ phát hiện khoảng trống hơn văn xuôi. [Agile Alliance, Given–When–Then](https://agilealliance.org/glossary/given-when-then/) cũng mô tả việc dùng mẫu này để định hướng suy nghĩ mà không phụ thuộc công cụ.

## 5. Sản phẩm mẫu: đổi hạn hoàn thành trong ứng dụng quản lý công việc

### 5.1. Nhu cầu và giới hạn của ví dụ

Tình huống dưới đây là **giả định phục vụ học tập**, không phải quy tắc mặc định cho mọi sản phẩm quản lý công việc.

**Vấn đề:** thành viên có trách nhiệm cập nhật kế hoạch nhưng phải nhờ người khác đổi hạn khi lịch thực hiện thay đổi.

**User story:** Là thành viên có quyền chỉnh sửa công việc, tôi muốn đổi hạn hoàn thành của công việc đang mở để phản ánh kế hoạch mới.

**Phạm vi lần này:** đổi một hạn đang có thành một ngày khác trên trang chi tiết một công việc.

**Ngoài phạm vi:** bỏ hạn hoàn thành, chỉnh sửa hàng loạt, công việc lặp lại, gửi thông báo cho người theo dõi, lịch sử thay đổi và mở lại công việc đã hoàn thành. Những nhu cầu này có thể thành mục backlog riêng; chúng không được âm thầm thêm vào điều kiện nghiệm thu.

### 5.2. Quy ước nghiệp vụ đã thống nhất

- Công việc có hai trạng thái liên quan: đang mở và đã hoàn thành.
- Người dùng có quyền chỉnh sửa hoặc chỉ có quyền xem; quyền có thể thay đổi trong lúc màn hình đang mở.
- Hạn là **ngày theo lịch**, không phải thời điểm có giờ và phút. Ngày đã chọn không tự đổi sang ngày khác theo múi giờ thiết bị.
- “Hôm nay” được xác định theo múi giờ của không gian làm việc tại lúc hệ thống xử lý yêu cầu lưu. Trong ví dụ này, múi giờ đó là `Asia/Ho_Chi_Minh`.
- Chỉ chấp nhận một ngày có thật, từ hôm nay trở đi. Không có giới hạn ngày tương lai khác trong phạm vi ví dụ.
- Màn hình hiển thị ngày theo dạng `dd/MM/yyyy`.
- Khi dữ liệu liên quan đã thay đổi sau lúc mở màn hình, nhóm chọn chính sách không tự ghi đè. Quy định cụ thể được mô tả ở AC-08.

Các quy ước này là điều kiện đầu vào để viết tiêu chí, không phải quyết định mà người viết được tự ý áp đặt lên sản phẩm thật. Nếu chưa có thống nhất về việc cho phép hạn quá khứ hay xử lý xung đột, cần nêu câu hỏi đó trước khi chốt phạm vi.

### 5.3. Bộ tiêu chí chấp nhận

#### AC-01 — Lưu một ngày hợp lệ

**Given** người dùng còn quyền chỉnh sửa và công việc đang mở, ngày hiện tại của không gian làm việc là 20/05/2027, hạn đang lưu là 25/05/2027.

**When** người dùng đổi hạn thành 27/05/2027 và thực hiện lưu, trong điều kiện hệ thống xác nhận lưu thành công.

**Then** chi tiết công việc hiển thị hạn 27/05/2027 và thông báo lưu thành công. Sau khi tải lại công việc, hạn vẫn là 27/05/2027; tiêu đề, người được giao và trạng thái công việc không thay đổi do thao tác này.

Điểm kiểm tra quan trọng là dữ liệu sau tải lại. Chỉ đổi chữ trên màn hình trước khi được xác nhận chưa đủ chứng minh hạn đã được lưu.

#### AC-02 — Chấp nhận đúng điểm biên “hôm nay”

**Given** người dùng có quyền chỉnh sửa, công việc đang mở và ngày hiện tại của không gian làm việc tại lúc xử lý lưu là 20/05/2027.

**When** người dùng lưu hạn 20/05/2027 với các điều kiện khác hợp lệ.

**Then** ngày này được chấp nhận và được lưu như AC-01.

Tiêu chí này loại bỏ cách hiểu nhầm rằng hạn phải *sau* hôm nay. Với quy tắc “từ hôm nay trở đi”, dấu bằng là một phần của yêu cầu.

#### AC-03 — Từ chối ngày trong quá khứ

**Given** người dùng có quyền chỉnh sửa, công việc đang mở, hạn đang lưu là 25/05/2027 và ngày hiện tại của không gian làm việc tại lúc xử lý lưu là 20/05/2027.

**When** người dùng thử lưu hạn 19/05/2027.

**Then** không lưu thay đổi, màn hình chỉ rõ rằng hạn không được trước ngày hiện tại của không gian làm việc, và hạn đã lưu vẫn là 25/05/2027. Người dùng có thể chọn ngày khác mà không phải mở lại công việc.

Nếu màn hình được mở trước nửa đêm nhưng lưu sau nửa đêm của không gian làm việc, quy tắc dùng ngày tại lúc xử lý lưu, không dùng ngày khi màn hình được mở.

#### AC-04 — Từ chối giá trị không phải ngày hợp lệ

**Given** người dùng có quyền chỉnh sửa và công việc đang mở.

**When** người dùng thử lưu ngày không tồn tại, chẳng hạn 31/04/2027, hoặc bỏ trống giá trị hạn.

**Then** không lưu thay đổi, màn hình chỉ rõ cần nhập hoặc chọn một ngày hợp lệ, và hạn đã lưu không đổi.

Nếu giao diện chọn ngày không cho tạo ra ngày không tồn tại, vẫn phải bảo đảm không có thay đổi nghiệp vụ từ đầu vào không hợp lệ qua những đường truy cập được hỗ trợ. Nhóm có thể kiểm tra quy tắc này ở tầng phù hợp, không nhất thiết ép người kiểm thử thao tác một đầu vào mà giao diện không cung cấp.

#### AC-05 — Không cho người chỉ xem thay đổi hạn

**Given** người dùng chỉ có quyền xem công việc.

**When** người dùng mở trang chi tiết.

**Then** người dùng xem được hạn hiện tại nhưng không có thao tác chỉnh sửa khả dụng. Nếu quyền chỉnh sửa bị thu hồi sau khi màn hình sửa đã mở, yêu cầu lưu tiếp theo không làm thay đổi hạn và người dùng nhận được thông báo không còn quyền chỉnh sửa; hệ thống không hiển thị thành công.

Ẩn nút chỉ giải quyết một phần trải nghiệm. Kết quả cần bảo vệ là dữ liệu không bị thay đổi bởi người không có quyền.

#### AC-06 — Khóa sửa đối với công việc đã hoàn thành

**Given** công việc đã hoàn thành và người dùng vẫn có quyền xem.

**When** người dùng mở chi tiết công việc.

**Then** người dùng thấy hạn hiện tại nhưng không có thao tác sửa hạn khả dụng. Nếu công việc chuyển sang hoàn thành sau khi màn hình sửa đã mở, yêu cầu lưu hạn không làm thay đổi hạn và màn hình cho biết cần tải lại vì công việc đã hoàn thành.

Đây không phải lỗi ngày nhập. Thông báo cần giải thích đúng trạng thái khiến thao tác không được phép.

#### AC-07 — Phân biệt thất bại đã xác nhận với kết quả chưa xác định

**Given** người dùng đã nhập một ngày hợp lệ và thực hiện lưu.

**When** hệ thống trả về kết quả xác nhận rằng thay đổi bị từ chối và không được lưu vì lỗi xử lý.

**Then** hạn đã lưu giữ nguyên, không xuất hiện thông báo thành công, ngày người dùng vừa nhập vẫn được giữ để có thể thử lại, và màn hình thông báo việc lưu không thành công.

**Trường hợp khác:** nếu mất kết nối trước khi nhận được xác nhận, màn hình phải báo chưa xác nhận được kết quả và cung cấp cách tải lại để kiểm tra hạn hiện tại, thay vì khẳng định chắc chắn rằng thay đổi chưa được lưu. Khi tải lại thành công, giá trị hiển thị phải phản ánh dữ liệu đã được hệ thống xác nhận.

Hai kết quả này khác nhau: không nhận được phản hồi không đồng nghĩa với chưa có thay đổi. Tách chúng giúp tránh một lời hứa không thể bảo đảm.

#### AC-08 — Không âm thầm ghi đè dữ liệu đã thay đổi

**Given** người dùng A mở màn hình sửa khi hạn là 25/05/2027; trước khi A lưu, người dùng B đã lưu hạn thành 28/05/2027.

**When** A thử lưu hạn 27/05/2027 từ màn hình cũ.

**Then** hệ thống không thay hạn 28/05/2027 bằng 27/05/2027, không báo lưu thành công, và thông báo rằng hạn đã được thay đổi. A có thể tải lại để xem hạn mới, sau đó quyết định chỉnh sửa lại.

Trong ví dụ này, chính sách xung đột áp dụng khi hạn hiện tại khác hạn mà A đã mở; không mở rộng thành khóa mọi thay đổi không liên quan của công việc. Nếu nhóm cần chính sách theo phiên bản bản ghi hoặc theo một điều kiện khác, phải thay quy ước và ví dụ tương ứng.

#### AC-09 — Hủy không tạo thay đổi

**Given** người dùng đã thay giá trị trong màn hình sửa nhưng chưa lưu.

**When** người dùng chọn Hủy.

**Then** màn hình sửa đóng, hạn đã lưu không đổi và không có thông báo lưu thành công. Khi mở sửa lại, giá trị ban đầu là hạn hiện đang được hệ thống lưu, không phải giá trị đã hủy.

### 5.4. Dữ liệu biên dùng để kiểm tra quy tắc ngày

Giả sử ngày xử lý lưu là 20/05/2027, công việc đang mở và quyền hợp lệ:

| Đầu vào | Kỳ vọng | Lý do |
| --- | --- | --- |
| 19/05/2027 | Từ chối | Trước hôm nay một ngày. |
| 20/05/2027 | Chấp nhận | Đúng điểm biên được phép. |
| 21/05/2027 | Chấp nhận | Sau hôm nay một ngày. |
| 31/04/2027 | Từ chối | Tháng 4 không có ngày 31. |
| 29/02/2028 | Chấp nhận | Ngày tồn tại và ở tương lai. |
| Bỏ trống | Từ chối | Bỏ hạn nằm ngoài phạm vi lần này. |

Bảng là tập ví dụ minh họa cho quy tắc, không phải tuyên bố rằng chỉ cần sáu ca là đủ cho mọi cách triển khai. Việc chọn thêm kiểm thử phụ thuộc vào đường nhập liệu, cách xử lý ngày và rủi ro thực tế.

### 5.5. Phân tích thiết kế và phiên nghiệm thu đầu-cuối

Sản phẩm đầu ra của tình huống là một mục backlog gồm user story, phạm vi, các quy ước, AC-01 đến AC-09 và bảng dữ liệu biên. Nhóm có thể dùng nguyên bộ này để thảo luận và lập kế hoạch nghiệm thu, thay vì chỉ nhận một câu “cho phép đổi hạn”. Bốn lựa chọn đáng chú ý:

1. **Tách ngày lịch khỏi thời điểm:** hạn là ngày, còn việc tính “hôm nay” dùng múi giờ không gian làm việc tại lúc xử lý. Nhờ đó việc đổi múi giờ thiết bị không tự đổi hạn, nhưng quy tắc qua nửa đêm vẫn có cách kiểm chứng.
2. **Bảo vệ quyền và trạng thái tại lúc lưu:** AC-05 và AC-06 không chỉ nói ẩn nút. Màn hình cũ không trở thành đường sửa dữ liệu sau khi quyền hoặc trạng thái công việc đã thay đổi.
3. **Không biến mất phản hồi thành thất bại chắc chắn:** AC-07 yêu cầu thông báo đúng mức độ biết được và có đường tải lại. Cách này tránh vừa báo “chưa lưu” trong khi dữ liệu đã đổi, vừa khuyến khích người dùng thử lại mù quáng.
4. **Giới hạn xung đột đúng phạm vi:** AC-08 chỉ kiểm tra hạn đã thay đổi so với lúc mở. Điều này bảo vệ thay đổi mới mà không mặc định mọi cập nhật không liên quan đều phải khóa thao tác sửa hạn.

Một phiên nghiệm thu minh họa với dữ liệu độc lập cho mỗi lượt:

| Lượt | Đầu vào và thao tác | Bằng chứng kỳ vọng và kết luận |
| --- | --- | --- |
| Luồng thành công | Ngày xử lý 20/05/2027; thành viên có quyền mở công việc đang mở, hạn 25/05/2027; lưu 27/05/2027 rồi tải lại. | Có xác nhận thành công, hạn sau tải lại là 27/05/2027, tiêu đề/người được giao/trạng thái không đổi. Đạt AC-01 khi đủ cả các điều kiện đó. |
| Nhánh ngày biên | Khôi phục hạn 25/05/2027; cùng điều kiện quyền và trạng thái, lưu 20/05/2027; lượt khác thử 19/05/2027. | Ngày 20 được lưu; ngày 19 bị từ chối và hạn của lượt đó vẫn là 25. Đối chiếu AC-02 và AC-03, không suy kết quả của lượt trước sang lượt sau. |
| Nhánh xung đột | A mở hạn 25/05/2027; B lưu 28/05/2027; A lưu 27/05/2027, nhận cảnh báo rồi tải lại. | Không có xác nhận thành công cho A; hạn tải lại là 28/05/2027. A có thể sửa lại từ dữ liệu mới. Đạt AC-08 khi không bị ghi đè âm thầm. |

Mỗi dòng trên là **kỳ vọng minh họa**, không phải kết quả chạy thử đã có. Khi dùng thật, người nghiệm thu ghi phiên bản, dữ liệu, kết quả thực tế và bằng chứng; chỉ đánh dấu đạt khi chúng khớp. Các AC chưa xuất hiện trong ba lượt minh họa vẫn cần bằng chứng riêng, nhất là quyền bị thu hồi và kết quả chưa xác định.

## 6. Từ ngữ mơ hồ và cách sửa

| Tiêu chí yếu | Điểm mơ hồ | Cách làm rõ |
| --- | --- | --- |
| Lưu nhanh. | “Nhanh” là bao lâu, đo ở đâu, trong điều kiện nào? | Xác định thời điểm bắt đầu, kết thúc, ngưỡng, mẫu đo và điều kiện kiểm tra. |
| Hiển thị lỗi phù hợp. | Không biết lỗi gì và người dùng có thể làm gì tiếp. | Nêu tình huống lỗi, thông tin phải truyền đạt, dữ liệu giữ lại và bước khôi phục. |
| Hỗ trợ đầy đủ phân quyền. | Không biết các vai trò và hành động bị cấm. | Liệt kê vai trò liên quan và kết quả được phép hoặc bị từ chối. |
| Giao diện trực quan. | Phụ thuộc cảm nhận của người nghiệm thu. | Mô tả tác vụ người dùng phải thực hiện được; nếu đánh giá khả năng sử dụng, chốt phương pháp và đối tượng thử. |
| Hoạt động trên mọi thiết bị. | Không có tập thiết bị hoặc môi trường mục tiêu. | Chỉ rõ những môi trường nằm trong phạm vi hỗ trợ của lần phát hành. |
| Dữ liệu luôn chính xác. | Không có quy tắc đối chiếu. | Nêu nguồn được coi là đúng và tính chất cần giữ, chẳng hạn hạn sau tải lại bằng hạn đã được xác nhận lưu. |

### Khi nào phải ghi nguyên văn câu thông báo?

Nếu nội dung pháp lý, thương hiệu hoặc yêu cầu hỗ trợ bắt buộc dùng chính xác một câu, có thể ghi câu đó hoặc dẫn đến bản nội dung đã được duyệt. Nếu điều cần bảo đảm chỉ là người dùng hiểu nguyên nhân và cách xử lý, nên viết theo ý nghĩa bắt buộc.

Ví dụ “thông báo nêu rằng hạn không được trước ngày hiện tại của không gian làm việc” thường ít giòn hơn việc buộc từng dấu câu, trong khi vẫn kiểm tra được nội dung quan trọng. Không dùng “thông báo phù hợp” để bỏ trống toàn bộ ý nghĩa.

### Khi cần tiêu chí chất lượng có số đo

Một tiêu chí thời gian phản hồi cần nói rõ ít nhất:

- Đo từ hành động nào đến kết quả nào.
- Dùng ngưỡng tuyệt đối hay tỷ lệ phần trăm số lần đo.
- Môi trường, dữ liệu, tải và điều kiện mạng của phép đo.
- Những lần lỗi có được tính hay phải báo riêng.

Ví dụ đề xuất cho một phép kiểm tra trước phát hành:

> Trong bộ thử nghiệm đã được nhóm phê duyệt và gắn với mục backlog, đo từ khi người dùng thực hiện lưu đến khi giao diện hiển thị kết quả xác nhận. Ít nhất 95% thao tác lưu thành công hoàn tất trong 2 giây. Báo riêng tỷ lệ thất bại và số thao tác vượt thời gian chờ; không loại chúng mà không ghi nhận.

Đây chỉ là mẫu cấu trúc. Mục backlog chưa sẵn sàng nếu “bộ thử nghiệm đã phê duyệt” chưa thực sự tồn tại hoặc không truy cập được. Ngưỡng 2 giây không phải chuẩn chung. Nhóm phải thống nhất giá trị dựa trên nhu cầu người dùng, mức rủi ro và khả năng kiểm chứng, rồi chốt đầy đủ điều kiện đo trước khi dùng để nghiệm thu.

## 7. Chọn độ chi tiết theo rủi ro và phạm vi

Không có số lượng tiêu chí lý tưởng cho mọi user story. Ba tiêu chí có thể đủ cho việc đổi một nhãn hiển thị, nhưng thiếu cho thao tác thay đổi quyền truy cập. Ngược lại, ba mươi tiêu chí cho một nút bấm có thể báo hiệu mục backlog chứa quá nhiều hành vi.

### Các dấu hiệu nên chia nhỏ mục backlog

- Tiêu chí phục vụ nhiều nhóm người dùng với các giá trị khác nhau.
- Một nhóm tiêu chí có thể ra mắt và đem lại lợi ích mà không cần nhóm còn lại.
- Các tiêu chí đòi hỏi nhiều quy trình độc lập như chỉnh sửa, thông báo, báo cáo và thanh toán.
- Nhóm không thể mô tả một phiên nghiệm thu ngắn cho toàn bộ mục.
- Rủi ro quan trọng chưa được kiểm chứng khiến phần còn lại phải chờ.

Với ví dụ đổi hạn, gửi thông báo cho người theo dõi có thể là một mục riêng. Nhưng không nên tách “cho đổi hạn” và “kiểm tra quyền đổi hạn” thành hai đợt phát hành khiến đợt đầu cho phép người không có quyền sửa dữ liệu. Chia nhỏ phải giữ được một phần giá trị sử dụng an toàn, không chỉ chia theo lớp kỹ thuật.

### Giữ khác biệt giữa chưa biết và ngoài phạm vi

- **Ngoài phạm vi:** nhóm đã quyết định không hỗ trợ ở lần này, chẳng hạn sửa hàng loạt.
- **Chưa biết:** chưa quyết định có được đổi hạn khi công việc đã hoàn thành hay không.
- **Giả định cần kiểm chứng:** nhóm tin rằng thành viên muốn tự sửa hạn, nhưng chưa có đủ bằng chứng sử dụng.

Không biến “chưa biết” thành một tiêu chí chắc chắn chỉ để mục backlog trông hoàn chỉnh. Ghi câu hỏi, người chịu trách nhiệm giải đáp và điều kiện cần chốt trước khi thực hiện. Nếu có thể làm độc lập phần đã rõ, chia phạm vi để nhóm vẫn tiến lên.

## 8. Cách cùng nhóm xây dựng và sử dụng tiêu chí

### Trước khi cam kết thực hiện

Người quản lý sản phẩm mang đến vấn đề, mục tiêu, phạm vi và các quy tắc đã biết. Thiết kế giúp phát hiện trạng thái giao diện và đường khôi phục. Kỹ sư giúp làm rõ giới hạn, dữ liệu và điều kiện bất đồng bộ. Người kiểm thử tìm đầu vào biên, trường hợp âm và cách chứng minh kết quả.

Có thể thực hiện một buổi trao đổi ngắn theo trình tự:

1. Đọc lại người dùng và giá trị của mục backlog.
2. Nêu một ví dụ thành công bằng dữ liệu cụ thể.
3. Tìm một phản ví dụ và một điểm biên.
4. Nêu những trạng thái có thể thay đổi trong lúc thao tác đang diễn ra.
5. Chốt cách quan sát kết quả và những câu hỏi còn mở.

Câu hỏi hữu ích: **“Có hai cách triển khai đều đọc là đúng tiêu chí nhưng người dùng nhận kết quả khác nhau không?”** Nếu có, cần làm rõ điểm gây khác biệt, không nhất thiết mô tả thêm tất cả chi tiết.

### Trong khi thực hiện

Tiêu chí có thể thay đổi khi nhóm học được điều mới, nhưng không nên sửa âm thầm. Cần chỉ rõ thay đổi nào làm tăng hoặc giảm phạm vi, tác động đến thiết kế, công sức, kiểm thử và kế hoạch ra mắt. Đừng dùng thời điểm nghiệm thu để thêm một yêu cầu mới chưa từng thống nhất rồi gọi đó là lỗi của đội triển khai.

Ngược lại, việc chưa viết hết mọi tình huống không làm mất trách nhiệm bảo vệ dữ liệu, phân quyền hoặc các chuẩn hoàn thành dùng chung. Nếu phát hiện một lỗ hổng nghiêm trọng, nhóm phải xử lý và thống nhất lại phạm vi thay vì đưa một hành vi không an toàn ra mắt chỉ vì “không có trong tiêu chí”.

### Khi nghiệm thu

Tạo bảng truy vết ngắn, không cần sao chép toàn bộ kịch bản kiểm thử vào backlog:

| Tiêu chí | Bằng chứng phù hợp | Kết luận |
| --- | --- | --- |
| AC-01 | Kết quả lưu và dữ liệu sau tải lại trên bản build được nghiệm thu. | Đạt hoặc không đạt. |
| AC-03 | Ca ngày trước hôm nay, thông báo và xác minh dữ liệu không đổi. | Đạt hoặc không đạt. |
| AC-05 | Tài khoản chỉ xem và tình huống quyền bị thu hồi trước khi lưu. | Đạt hoặc không đạt. |
| AC-08 | Hai phiên thao tác với thứ tự lưu đã xác định. | Đạt hoặc không đạt. |

Mỗi bằng chứng nên gắn với phiên bản được kiểm tra và dữ liệu đủ để tái hiện. Video chỉ cho thấy một thông báo thành công không thay thế được bằng chứng dữ liệu đã tồn tại sau khi tải lại.

Nếu không đạt, ghi cụ thể tiêu chí nào, đầu vào và trạng thái thực tế khác kỳ vọng ra sao. Nếu nhóm quyết định thay tiêu chí, hãy ghi quyết định đó minh bạch thay vì đổi kỳ vọng để làm cho kết quả kiểm tra trở thành đạt.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ viết “chọn ngày, lưu, thấy thành công”. | Chỉ hình dung luồng thuận lợi nên bỏ sót quyền, trạng thái khóa và mất phản hồi; có thể nghiệm thu nhầm hành vi làm mất dữ liệu hoặc cho sửa trái quyền. | Thêm tiêu chí cho quyền bị thu hồi, công việc đã hoàn thành và kết quả chưa xác định, như AC-05 đến AC-07; nêu rõ dữ liệu được và không được thay đổi. |
| Ghi vị trí biểu tượng, kích thước hộp thoại 400 px thành toàn bộ tiêu chí. | Nhầm chi tiết giao diện với kết quả; khóa thiết kế nhưng chưa chứng minh hạn được lưu. | Sai: “nhấn bút ở góc phải”. Đúng: “người có quyền sửa được hạn hợp lệ, hạn giữ nguyên sau tải lại”; giữ các ràng buộc giao diện thực sự cần nghiệm thu và để chi tiết còn lại trong thiết kế. |
| Gộp “lưu hạn, gửi email, cập nhật báo cáo tuần, đề xuất phân công bằng AI” trong một tiêu chí. | Trộn nhiều giá trị, phụ thuộc và kiểu lỗi; khó biết phần nào đạt hoặc có thể ra mắt độc lập. | Tách các hành vi để kiểm tra riêng; cân nhắc chia backlog theo phần giá trị an toàn. Không tách kiểm tra quyền khỏi đợt phát hành sửa hạn. |
| Viết “không bị lỗi”, hoặc coi mất phản hồi là chắc chắn chưa lưu. | Không phân biệt lỗi được xác nhận với kết quả chưa biết; người dùng có thể thử lại dựa trên thông tin sai. | Với từ chối đã xác nhận, nêu dữ liệu cũ giữ nguyên và giữ bản nhập; với mất phản hồi, báo chưa xác nhận được kết quả và cung cấp cách tải lại để kiểm tra. |
| Viết “không cho chọn ngày cũ” mà không định nghĩa ngày, đơn vị hay nguồn dữ liệu. | Người viết mặc định cách hiểu của mình; hai thiết bị có thể cho kết quả khác nhau ở điểm biên. | Đúng: “không cho lưu ngày trước ngày hiện tại của không gian làm việc tại lúc xử lý”; bổ sung múi giờ. Với tiền, chốt đơn vị/làm tròn; với số lượng, chốt có tính mục hủy không. |
| Dùng “tăng tỷ lệ giữ chân” làm điều kiện chấp nhận thao tác lưu. | Trộn mục tiêu giá trị với hành vi trước phát hành; không thể kết luận đạt chỉ bằng nghiệm thu tính năng. | Ghi riêng tiêu chí lưu và đọc lại đúng dữ liệu; giữ tỷ lệ giữ chân cùng cách đo, nhóm người dùng và thời gian đánh giá trong kế hoạch sau ra mắt. |

## Bài thực hành

Các bài dưới là những tình huống giả định độc lập. Không mang chính sách của ví dụ đổi hạn hoặc của bài trước sang bài sau nếu đề không quy định.

### Bài 1. Cơ bản: viết tiêu chí đổi tên hiển thị

Một sản phẩm quản lý nhóm muốn cho thành viên đổi tên hiển thị. Các quyết định sau **đã được chốt riêng cho bài tập**:

- Chỉ người dùng đã đăng nhập và tài khoản còn hoạt động mới được đổi tên của chính mình.
- Tên sau khi loại bỏ dấu cách thông thường ở đầu và cuối phải dài từ 2 đến 40 ký tự, tính cả hai đầu mút.
- Độ dài được tính theo cụm ký tự hiển thị mà người dùng nhìn thấy, không theo số byte. Bộ ví dụ dưới đây chỉ dùng ký tự Latin đơn giản và dấu cách để tránh nhập nhằng trong thao tác đếm.
- Tên không được chứa xuống dòng. Dấu cách thông thường bên trong tên được giữ nguyên.
- Tên có thể trùng với tài khoản khác; đây không phải tên đăng nhập.
- Sau khi lưu thành công, tên mới phải xuất hiện trên trang hồ sơ và vẫn giữ nguyên sau tải lại.
- Nếu hệ thống xác nhận từ chối lưu do lỗi xử lý, tên đã lưu không đổi và người dùng không phải nhập lại tên vừa gõ để thử lại.
- Ngoài phạm vi: đổi tên đăng nhập, đổi tên hộ người khác và cập nhật tên trong những tài liệu đã xuất trước đó.

Hãy thực hiện:

1. Viết user story ngắn, không lặp lại toàn bộ quy tắc.
2. Viết tiêu chí cho lưu thành công, chuẩn hóa dấu cách, độ dài biên, dữ liệu không hợp lệ, quyền và lỗi đã xác nhận.
3. Với tiêu chí về độ dài, đưa ra ít nhất bốn test case đại diện cho dưới ngưỡng, đúng ngưỡng thấp, đúng ngưỡng cao và vượt ngưỡng cao.
4. Nêu một câu hỏi còn thiếu mà nhóm cần chốt, không tự bịa câu trả lời.

<details>
<summary>Đáp án gợi ý Bài 1: đổi tên hiển thị</summary>

**User story:** Là thành viên đang hoạt động, tôi muốn đổi tên hiển thị của mình để đồng nghiệp nhận ra tôi theo tên đang sử dụng.

Một bộ tiêu chí có thể được viết như sau:

- **Lưu thành công:** với người dùng đăng nhập, tài khoản hoạt động và tên hợp lệ, sau khi hệ thống xác nhận lưu, trang hồ sơ hiển thị tên mới; tên vẫn đúng sau tải lại.
- **Dấu cách ở hai đầu:** khi lưu `  Linh Tran  `, giá trị được lưu và hiển thị là `Linh Tran`; không tự xóa dấu cách bên trong tên.
- **Ngưỡng độ dài:** việc kiểm tra độ dài áp dụng sau khi loại bỏ dấu cách ở đầu và cuối; tên dài 2 hoặc 40 ký tự được chấp nhận, tên ngắn hơn 2 hoặc dài hơn 40 bị từ chối, tên cũ không đổi và có giải thích giới hạn.
- **Xuống dòng:** tên chứa ký tự xuống dòng bị từ chối và tên cũ không đổi, kể cả khi tổng độ dài còn trong giới hạn.
- **Quyền:** người chưa đăng nhập hoặc tài khoản không còn hoạt động không thể làm thay đổi tên; một người không thể dùng thao tác này để đổi tên tài khoản khác.
- **Lỗi đã xác nhận:** nếu hệ thống xác nhận từ chối lưu do lỗi xử lý, không báo thành công, tên đã lưu giữ nguyên và bản nhập được giữ để người dùng thử lại.

Bảng test case cho độ dài, với các điều kiện khác hợp lệ:

| Dữ liệu kiểm tra | Độ dài sau xử lý | Kết quả |
| --- | --- | --- |
| `A` | 1 | Từ chối. |
| `An` | 2 | Chấp nhận. |
| Ký tự `A` lặp đúng 40 lần | 40 | Chấp nhận. |
| Ký tự `A` lặp đúng 41 lần | 41 | Từ chối. |
| `  An  ` | 2 | Chấp nhận và lưu `An`. |
| Chỉ có dấu cách ở hai đầu, không có nội dung khác | 0 | Từ chối. |

Câu hỏi còn thiếu có giá trị: **Nếu người dùng sửa tên ở hai thiết bị cùng lúc, sản phẩm áp dụng thay đổi cuối cùng hay cảnh báo xung đột?** Dữ kiện bài tập chưa quyết định điều đó. Một câu trả lời đúng phải giữ nó là câu hỏi mở, thay vì tự biến một lựa chọn thành tiêu chí bắt buộc.

Một câu hỏi khác có thể cần chốt trước khi triển khai thực tế là cách xử lý các loại khoảng trắng ngoài dấu cách thông thường. Không được suy ra chính sách cho chúng từ một ví dụ chỉ nói về dấu cách thông thường.

</details>

### Bài 2. Điểm biên: thời hạn dùng mã ưu đãi

**Đầu vào:** cửa hàng cho một tài khoản đang hoạt động dùng mã `HE2027` tối đa một lần. Mã có hiệu lực trong khoảng từ 00:00 ngày 01/06/2027 đến **trước** 00:00 ngày 08/06/2027 theo `Asia/Ho_Chi_Minh`, tính tại lúc hệ thống xử lý yêu cầu áp mã. Trước khi đặt hàng, người dùng được xem lại đơn với mức giảm cố định 50.000 VND. Đơn đủ điều kiện có giá trị hàng từ 300.000 VND trở lên, không tính phí giao hàng; không có mã giảm khác. Mã chỉ được tính là đã dùng sau khi hệ thống xác nhận đặt hàng thành công. Một lượt áp mã bị từ chối không thay đổi đơn hoặc lượt dùng mã. Chưa có quyết định xử lý hai lần đặt hàng đồng thời.

**Đầu ra cần nộp:** viết ba tiêu chí cho điều kiện giá trị đơn, khoảng hiệu lực và việc không tiêu lượt khi bị từ chối. Lập bảng sáu ca với đầu vào chính xác: 299.999/300.000 VND; thời điểm bắt đầu; một giây trước khi kết thúc; đúng thời điểm kết thúc; tài khoản đã dùng mã. Trong từng ca giữ các điều kiện khác hợp lệ và nêu một câu hỏi mở cần chốt, không tự giải quyết chính sách đồng thời.

<details>
<summary>Đáp án gợi ý Bài 2: giá trị đơn và khoảng thời gian</summary>

Ba tiêu chí có thể viết:

1. **Giá trị đơn:** Given tài khoản hoạt động, chưa dùng mã, đang trong hiệu lực và không có mã khác; When áp `HE2027` cho đơn có giá trị hàng từ 300.000 VND; Then bản xem lại thể hiện giảm đúng 50.000 VND. Nếu dưới ngưỡng, từ chối áp mã, giải thích ngưỡng và đơn không đổi. Không cộng phí giao hàng vào giá trị hàng vì đề đã tách hai khoản.
2. **Khoảng hiệu lực:** Given các điều kiện khác hợp lệ; When yêu cầu được xử lý từ 00:00 ngày 01/06 đến trước 00:00 ngày 08/06/2027 theo múi giờ đã nêu; Then mã được áp dụng. Ngoài khoảng đó, từ chối và giữ đơn không đổi. Đầu khoảng có dấu bằng, cuối khoảng không có dấu bằng.
3. **Lượt dùng:** When áp mã bị từ chối, Then số lượt đã dùng giữ nguyên; khi mới áp mã thành công cũng chưa tính là dùng. Chỉ tính lượt sau xác nhận đặt hàng thành công. Tài khoản đã dùng mã bị từ chối áp lại, vì giới hạn gắn với tài khoản chứ không chỉ với đơn.

| Ca | Giá trị hàng | Lúc xử lý tại Asia/Ho_Chi_Minh | Đã dùng mã? | Kết quả áp mã |
| --- | --- | --- | --- | --- |
| 1 | 299.999 VND | 02/06/2027 10:00:00 | Chưa | Từ chối; không tiêu lượt. |
| 2 | 300.000 VND | 02/06/2027 10:00:00 | Chưa | Chấp nhận, giảm 50.000 VND; chưa tiêu lượt ở bước này. |
| 3 | 300.000 VND | 01/06/2027 00:00:00 | Chưa | Chấp nhận vì đúng đầu khoảng. |
| 4 | 300.000 VND | 07/06/2027 23:59:59 | Chưa | Chấp nhận vì chưa tới cuối khoảng. |
| 5 | 300.000 VND | 08/06/2027 00:00:00 | Chưa | Từ chối vì khoảng kết thúc loại trừ mốc này. |
| 6 | 300.000 VND | 02/06/2027 10:00:00 | Rồi | Từ chối vì tài khoản hết lượt. |

Câu hỏi mở: khi hai đơn của cùng tài khoản cùng hoàn tất, quy tắc nào bảo đảm chỉ một đơn được hưởng mã và đơn còn lại được xử lý ra sao? Chưa đủ dữ kiện để viết kết quả bắt buộc cho tình huống này; cần người chịu trách nhiệm nghiệp vụ chốt trước khi nghiệm thu nhánh đồng thời.

</details>

### Bài 3. Ngoại lệ: kết quả lưu chưa xác định

**Đầu vào:** trong ứng dụng ghi chú, người đã đăng nhập chỉ sửa ghi chú do mình sở hữu. Ghi chú G có nội dung đã lưu là `Bản A`; người dùng nhập `Bản B` rồi bấm lưu. Có ba kết quả độc lập: (a) dịch vụ xác nhận thành công; (b) dịch vụ xác nhận từ chối và không ghi dữ liệu; (c) kết nối mất trước khi có kết quả, phía xử lý có thể đã lưu hoặc chưa lưu. Nhóm quyết định giữ bản đang nhập khi chưa thành công, không tự gửi lại ở nhánh (c), cho phép kết nối lại để xem bản đã lưu riêng mà không ghi đè bản đang nhập. Sau khi xem, người dùng tự quyết định tiếp tục sửa hoặc bỏ bản nhập; chính sách gộp nội dung tự động nằm ngoài phạm vi.

**Đầu ra cần nộp:** viết một bảng quyết định ba hàng, mỗi hàng có thông báo trạng thái, nội dung cần giữ, bước tiếp theo và bằng chứng nghiệm thu. Chỉ ra vì sao câu “mất mạng thì dữ liệu đã lưu chắc chắn là Bản A” không hợp lệ. Không chọn hộ kết quả phía xử lý ở nhánh (c).

<details>
<summary>Đáp án gợi ý Bài 3: phân biệt ba kết quả</summary>

| Kết quả | Thông báo và dữ liệu | Bước tiếp theo | Bằng chứng kiểm tra |
| --- | --- | --- | --- |
| (a) Thành công được xác nhận | Báo lưu thành công; bản đã lưu là `Bản B`. | Có thể tiếp tục đọc hoặc chỉnh sửa. | Mở lại ghi chú G vẫn thấy `Bản B`. Chỉ thông báo thành công chưa đủ. |
| (b) Từ chối được xác nhận | Báo lưu thất bại; bản đã lưu vẫn là `Bản A`, bản nhập `Bản B` được giữ. | Người dùng có thể thử lại khi điều kiện cho phép. | Đọc lại bản lưu là `Bản A`; màn hình sửa vẫn còn `Bản B`, không có thông báo thành công. |
| (c) Chưa có kết quả | Báo chưa xác nhận được kết quả; giữ `Bản B` đang nhập, không khẳng định bản đã lưu là A hay B. | Không tự gửi lại; sau kết nối, mở bản đã lưu để đối chiếu mà không thay bản nhập. | Kiểm tra riêng hai khả năng phía xử lý đã lưu B hoặc vẫn còn A. Trong cả hai, bản nhập còn B và bản đọc lại phản ánh đúng dữ liệu đã xác nhận; không có lượt gửi lại tự động. |

Mất kết nối chỉ cho biết thiếu phản hồi, không cho biết phía xử lý đã ghi hay chưa. Khẳng định chắc chắn còn A sẽ sai trong khả năng đã lưu B. Bảng phải giữ sự khác nhau giữa dữ liệu đã xác nhận và bản người dùng đang nhập để họ không mất nội dung hoặc hiểu nhầm kết quả.

</details>

### Bài 4. Tổng hợp: chốt phạm vi một mục backlog an toàn

**Đầu vào:** thành viên muốn tự sửa mô tả công việc để kế hoạch được cập nhật. Chủ sản phẩm chốt đợt đầu chỉ sửa từng công việc đang mở; chỉ thành viên có quyền chỉnh sửa được lưu; mô tả không được chỉ có dấu cách và dài tối đa 500 ký tự Latin đơn giản, tính cả dấu cách; không tự loại bỏ dấu cách. Sau thành công, nội dung giữ nguyên khi tải lại. Khi từ chối do dữ liệu, mất quyền hoặc công việc đã hoàn thành, mô tả đã lưu không đổi. Quyền và trạng thái phải được xét tại lúc xử lý lưu. Không tự gửi lại nếu mất phản hồi; cho tải lại để kiểm tra kết quả. Nhóm đã đồng ý tách email thông báo và báo cáo tuần sang hai mục khác. Chưa chốt cách xử lý hai người cùng sửa một mô tả.

**Đầu ra cần nộp:** lập một mục backlog ngắn gồm user story, phạm vi/ngoài phạm vi, ít nhất năm tiêu chí, hai ca biên về độ dài và bảng truy vết tiêu chí–bằng chứng. Ghi câu hỏi về sửa đồng thời cùng vai trò cần trả lời và thời điểm chốt. Giải thích vì sao không được phát hành phần sửa mô tả trước rồi mới thêm kiểm tra quyền ở đợt sau.

<details>
<summary>Đáp án gợi ý Bài 4: mục backlog và bằng chứng</summary>

**User story:** Là thành viên có quyền sửa, tôi muốn cập nhật mô tả công việc đang mở để đồng đội thấy kế hoạch hiện tại.

**Phạm vi:** sửa mô tả từng công việc, kiểm tra nội dung/quyền/trạng thái và kiểm tra lại kết quả lưu. **Ngoài phạm vi:** email thông báo, báo cáo tuần. **Chưa chốt:** sửa đồng thời; đây là câu hỏi mở, không được lẫn với quyết định loại trừ.

| Mã | Tiêu chí chấp nhận | Bằng chứng dự kiến |
| --- | --- | --- |
| M1 | Với người có quyền, công việc đang mở và mô tả hợp lệ, khi lưu thành công thì chi tiết hiển thị đúng nội dung mới, giữ nguyên dấu cách và vẫn đúng sau tải lại. | Lưu `Ke hoach  moi`, tải lại và đối chiếu cả hai dấu cách ở giữa. |
| M2 | Với các điều kiện khác hợp lệ, nội dung chỉ chứa dấu cách hoặc quá 500 ký tự bị từ chối, mô tả đã lưu không đổi; thông báo nêu điều kiện không hợp lệ. | Thử 3 dấu cách và 501 chữ A ở hai lượt độc lập; kiểm tra dữ liệu cũ và thông báo. |
| M3 | Người không có quyền tại lúc xử lý lưu không thể thay đổi mô tả, kể cả khi màn hình sửa đã được mở trước đó; không báo thành công. | Thu hồi quyền sau khi mở màn hình, gửi lưu và xác minh mô tả không đổi. |
| M4 | Công việc đã hoàn thành tại lúc xử lý lưu không nhận thay đổi mô tả; thông báo nêu trạng thái ngăn việc lưu. | Mở sửa khi còn mở, chuyển công việc sang hoàn thành rồi lưu; đối chiếu mô tả cũ và thông báo. |
| M5 | Khi không nhận được phản hồi, hiển thị chưa xác nhận được kết quả, không tự gửi lại và cho tải lại để xem mô tả đã lưu. Không khẳng định dữ liệu chắc chắn chưa đổi. | Tạo riêng ca đã ghi nhưng mất phản hồi và ca chưa ghi; kiểm tra thông báo, không tự gửi lại và giá trị sau tải lại. |

**Hai ca biên:** 500 chữ A được chấp nhận khi điều kiện khác hợp lệ; 501 chữ A bị từ chối và dữ liệu cũ giữ nguyên. Vì giới hạn bao gồm 500, thử chỉ 499 và 501 sẽ bỏ sót điểm bằng ngưỡng.

**Câu hỏi mở:** hai người cùng mở một mô tả rồi lưu khác nhau thì ghi đè, cảnh báo hay yêu cầu đối chiếu? Chủ sản phẩm chốt chính sách cùng thiết kế, kỹ sư và kiểm thử trước khi nhóm cam kết phạm vi xử lý lưu; sau đó thêm tiêu chí và bằng chứng tương ứng. Bộ năm tiêu chí trên chưa đóng câu hỏi này nên chưa đủ để tự tuyên bố sẵn sàng cho mọi rủi ro.

Không tách quyền sang đợt sau vì phần sửa phát hành trước sẽ cho phép thay đổi trái quyền. Chia nhỏ email và báo cáo giữ được giá trị độc lập; bỏ bảo vệ quyền lại làm phần giá trị đó không còn an toàn.

</details>

## Câu hỏi tự kiểm tra

1. Acceptance criteria khác Definition of Done ở phạm vi áp dụng thế nào? Vì sao cần cả hai?
2. Vì sao một tiêu chí có thể cần nhiều test case, và một ca chạy đúng chưa chứng minh toàn bộ quy tắc?
3. Trong kịch bản kiểm tra lưu hạn, câu “Given hạn mới đã được lưu đúng” mắc lỗi gì?
4. Vì sao quy tắc “từ hôm nay trở đi” vẫn mơ hồ nếu chưa chốt múi giờ và thời điểm xác định hôm nay?
5. Không nhận được phản hồi sau khi lưu có cho phép kết luận dữ liệu chưa đổi không? Người dùng cần biết điều gì thay thế?
6. Nếu mọi acceptance criteria đều đạt nhưng ít người sử dụng tính năng, nhóm nên xem xét lại tầng nào của lập luận sản phẩm?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. **Acceptance criteria** nêu hành vi riêng của mục backlog; **Definition of Done** nêu chuẩn chất lượng dùng chung cho Increment/sản phẩm trong Scrum. Cần cả hai vì đúng hành vi chưa chắc đạt chất lượng, và đạt quy trình chất lượng chưa chắc đáp ứng đúng nhu cầu cụ thể.
2. Một tiêu chí thường bao phủ một lớp điều kiện, còn test case chỉ chọn dữ liệu cụ thể. Ngày hôm qua bị từ chối không chứng minh ngày không tồn tại cũng bị từ chối, nên cần chọn thêm lớp dữ liệu và điểm biên theo rủi ro.
3. Câu đó đặt chính kết quả cần chứng minh vào tiền điều kiện. Hãy dùng Given mô tả hạn cũ, quyền và trạng thái; đặt việc lưu ở When và hạn mới sau xác nhận/tải lại ở Then để kiểm tra không vòng tròn.
4. Hai thiết bị có thể đang ở hai ngày lịch khác nhau, hoặc màn hình mở trước nửa đêm nhưng lưu sau nửa đêm. Chốt nguồn ngày và thời điểm xử lý giúp mọi người áp dụng cùng một ranh giới, không tùy thiết bị hay thời điểm mở màn hình.
5. Không. Yêu cầu có thể đã được xử lý nhưng phản hồi bị mất. Cần báo chưa xác nhận được kết quả và cho cách kiểm tra dữ liệu hiện tại, không thay sự thiếu thông tin bằng kết luận thất bại chắc chắn.
6. Xem lại vấn đề, giả thuyết giải pháp và kết quả mong muốn qua dữ liệu sử dụng, thay vì sửa tiêu chí cho có vẻ đạt. Tiêu chí chứng minh xây đúng phần đã thống nhất; mức sử dụng và kết quả sau ra mắt giúp kiểm chứng phần đó có đáng xây và hữu ích hay không.

</details>

## Checklist nghiệm thu

Dùng khi rà soát bộ tiêu chí của một mục backlog trước khi chốt thực hiện và khi chuẩn bị nghiệm thu:

- [ ] Nối từng nhóm tiêu chí với vấn đề và giá trị đã nêu của mục backlog; loại yêu cầu không có căn cứ phạm vi.
- [ ] Ghi rõ vai trò, trạng thái và dữ liệu ban đầu đủ để người khác tái tạo điều kiện kiểm tra.
- [ ] Viết kết quả quan sát được và điều kiện đạt/không đạt cho từng tiêu chí, không chỉ ghi hành động giao diện.
- [ ] Thay “nhanh”, “đúng”, “phù hợp”, “đầy đủ” bằng điều kiện cụ thể hoặc ghi câu hỏi cần chốt kèm người phụ trách.
- [ ] Có ca tại điểm bằng ngưỡng, ngoài ngưỡng và những trường hợp bị từ chối có rủi ro cao.
- [ ] Chỉ rõ dữ liệu phải giữ nguyên khi từ chối và cách xác minh không có thay đổi trái quyền.
- [ ] Định nghĩa nguồn ngày, múi giờ, thời điểm xét quy tắc, đơn vị và cách tính độ dài khi chúng ảnh hưởng kết quả.
- [ ] Tách thất bại đã xác nhận khỏi chưa biết kết quả; quy định thông báo và đường kiểm tra/khôi phục cho mỗi nhánh.
- [ ] Để lựa chọn kỹ thuật thuần túy ở tài liệu thiết kế; chỉ giữ ràng buộc triển khai trong tiêu chí khi có lý do bắt buộc rõ ràng.
- [ ] Ghi riêng ngoài phạm vi và câu hỏi chưa chốt; mỗi câu hỏi có người chịu trách nhiệm và thời điểm phải trả lời.
- [ ] Ánh xạ từng tiêu chí với bằng chứng nghiệm thu, có phiên bản, đầu vào và kết quả thực tế khi thực hiện kiểm tra.
- [ ] Rà lại bộ tiêu chí cùng Definition of Done và kế hoạch đo sau ra mắt để không dùng một tầng thay cho hai tầng còn lại.

## Kết luận

Acceptance criteria hữu ích nhất khi chúng làm cho các cách hiểu khác nhau gặp nhau trước khi xây dựng. Hãy bắt đầu bằng một ví dụ thành công cụ thể, thêm các điểm biên và rủi ro quan trọng, rồi viết kết quả mà nhóm có thể quan sát và kiểm tra. Dùng tiêu chí để giữ rõ phạm vi và nghiệm thu hành vi; tiếp tục dùng dữ liệu sau ra mắt để biết sản phẩm có thật sự giải quyết đúng vấn đề hay không.

## Tài liệu tham khảo

1. [Cucumber, Gherkin Reference](https://cucumber.io/docs/gherkin/reference/): tra ý nghĩa Given, When, Then, Rule và Scenario; dùng để kiểm tra cấu trúc kịch bản và cách mô tả kết quả quan sát được.
2. [Ken Schwaber và Jeff Sutherland, The 2020 Scrum Guide](https://scrumguides.org/scrum-guide.html): tra các mục Product Backlog và Definition of Done để phân biệt chi tiết của một mục backlog với chuẩn chất lượng của Increment. Scrum Guide không bắt buộc dùng mẫu Given–When–Then.
3. [Agile Alliance, Given–When–Then](https://agilealliance.org/glossary/given-when-then/): tra mẫu bối cảnh, hành động và hệ quả quan sát được khi xây dựng kiểm thử chấp nhận; có thể dùng để thảo luận hành vi dù chưa chọn công cụ tự động hóa.
