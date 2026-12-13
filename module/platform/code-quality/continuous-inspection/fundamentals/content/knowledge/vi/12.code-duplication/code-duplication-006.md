# Khi nên trích xuất dùng chung và khi nên giữ độc lập

Trong quá trình phát triển phần mềm, nhóm thường gặp những đoạn mã giống nhau ở nhiều nơi. Một số đoạn lặp lại thực hiện cùng một quy tắc nghiệp vụ và có thể được gom thành thành phần dùng chung. Một số đoạn chỉ giống nhau về cú pháp nhưng đại diện cho những khái niệm khác nhau; cố gắng hợp nhất chúng có thể tạo ra abstraction khó hiểu và làm các module phụ thuộc chặt hơn.

Vì vậy, phát hiện duplication (mã trùng lặp) không có nghĩa mọi đoạn giống nhau đều phải được trích xuất. Quyết định phù hợp cần cân nhắc ý nghĩa nghiệp vụ, khả năng thay đổi cùng nhau, mức độ ổn định, trách nhiệm của thành phần, chi phí bảo trì và rủi ro tạo phụ thuộc. Trong đánh giá chất lượng mã liên tục, chỉ số duplication là tín hiệu để tìm khu vực cần xem xét; người phát triển và reviewer cần xác định giải pháp phù hợp với ngữ cảnh.

## 1. Mã trùng lặp là gì?

**Code duplication** là tình trạng cùng một phần logic, cấu trúc hoặc kiến thức được biểu diễn lặp lại ở nhiều vị trí trong codebase. Mã trùng có thể xuất hiện dưới nhiều dạng:

- **Trùng lặp nguyên văn (exact duplication):** nhiều đoạn có nội dung gần như giống hệt nhau.
- **Trùng lặp cấu trúc (structural duplication):** cú pháp hoặc luồng xử lý giống nhau nhưng tên biến, giá trị hoặc một vài câu lệnh khác nhau.
- **Trùng lặp logic/tri thức (semantic duplication):** cùng một quy tắc nghiệp vụ được cài đặt riêng ở nhiều nơi, dù mã nguồn không giống hệt nhau.
- **Trùng lặp dữ liệu hoặc cấu hình:** cùng một giá trị, danh sách hoặc chính sách được khai báo ở nhiều file và có nguy cơ lệch nhau.

Công cụ phân tích tĩnh thường nhận diện exact hoặc structural duplication dựa trên token, dòng lệnh hoặc block mã. Semantic duplication khó tự động phát hiện hơn vì hai đoạn mã có thể dùng cú pháp rất khác nhau nhưng thực hiện cùng một quy tắc. Ngược lại, hai đoạn có cú pháp giống nhau chưa chắc cùng ý nghĩa.

Ví dụ, hai hàm cùng có vòng lặp và câu lệnh `if` có thể đang xử lý hai quy tắc nghiệp vụ khác nhau. Một công cụ có thể báo chúng là duplicated block; quyết định hợp nhất vẫn cần người hiểu miền nghiệp vụ đánh giá.

## 2. Vì sao duplication có thể làm tăng chi phí bảo trì?

Khi cùng một quy tắc được cài đặt ở nhiều nơi, mỗi lần quy tắc thay đổi có thể yêu cầu cập nhật nhiều bản sao. Nếu một vị trí được sửa mà vị trí khác bị bỏ sót, hành vi của hệ thống có thể không nhất quán.

Các hệ quả thường gặp:

- **Sửa lỗi không đồng bộ:** bug được khắc phục ở một bản sao nhưng vẫn tồn tại ở nơi khác.
- **Quy tắc nghiệp vụ bị lệch:** các module xử lý cùng một chính sách theo cách khác nhau sau nhiều lần cập nhật.
- **Tăng công sức review:** reviewer phải xác định nhiều đoạn tương tự có được cập nhật đầy đủ không.
- **Tăng diện tích kiểm thử:** cùng logic phải được xác minh ở nhiều vị trí hoặc nhiều module.
- **Khó hiểu nguồn chân lý:** người phát triển không biết bản triển khai nào là chuẩn khi cần thay đổi.
- **Tăng rủi ro hồi quy:** các bản sao có thể dần khác nhau và tạo hành vi khó dự đoán.

Tuy nhiên, không phải mọi duplication đều gây hại. Một đoạn ngắn, ổn định và ít thay đổi có thể rẻ hơn việc tạo một abstraction dùng chung. Một số phần lặp có chủ ý để giữ ranh giới module độc lập hoặc để mỗi nhóm có thể phát triển theo vòng đời riêng. Mục tiêu là giảm duplication gây ra chi phí thay đổi, không phải làm số dòng giống nhau bằng không.

## 3. Công cụ đo duplication cho biết điều gì?

Analyzer thường chia mã thành các block hoặc chuỗi token, sau đó tìm các phần có mức tương đồng vượt ngưỡng. Tùy công cụ, báo cáo có thể cho biết:

- Các file hoặc vị trí chứa block trùng.
- Số dòng được xem là duplicated lines.
- Số block trùng lặp.
- Tỷ lệ duplication trên toàn dự án hoặc trên mã mới.
- Nhóm ngôn ngữ, module hoặc phạm vi mã có duplication cao.

Một cách diễn giải tỷ lệ đơn giản là:

\[
\text{Duplication rate} = \frac{\text{Số dòng được nhận diện là trùng lặp}}{\text{Tổng số dòng thuộc phạm vi đo}} \times 100\%
\]

Đây là cách hiểu khái quát. Công cụ thực tế có thể tính theo block, token, câu lệnh hoặc quy tắc riêng; mẫu số cũng có thể loại trừ comment, dòng trống, mã sinh tự động hoặc một số loại file. Vì vậy, cần đọc định nghĩa metric của nền tảng trước khi so sánh số liệu.

### Duplication trên mã mới và toàn dự án

- **Overall duplication** cho biết mức trùng lặp trong phạm vi codebase được phân tích. Nó giúp tìm nợ kỹ thuật tích lũy và khu vực cần cải thiện dài hạn.
- **New-code duplication** tập trung vào phần mã mới theo baseline hoặc diff. Nó giúp tránh việc PR mới tiếp tục thêm bản sao logic, trong khi vẫn cho phép xử lý duplication cũ theo kế hoạch.

Hai số liệu bổ sung cho nhau. Một PR có thể không thêm duplication mới nhưng codebase vẫn có tỷ lệ duplication tổng thể cao. Ngược lại, overall duplication có thể gần như không đổi dù một PR nhỏ tạo ra block trùng mới. Cần xem cả phạm vi, vị trí và lịch sử thay đổi thay vì chỉ nhìn phần trăm.

### Giới hạn của báo cáo tự động

Công cụ có thể bỏ sót semantic duplication hoặc báo các đoạn giống nhau nhưng có chủ ý. Một số trường hợp dễ tạo cảnh báo như:

- Các cấu trúc khởi tạo hoặc mapping được sinh theo mẫu.
- Các migration hoặc test case có bố cục lặp lại.
- Các đoạn switch/case hoặc khai báo schema có hình thức tương tự.
- Những thuật toán giống cú pháp nhưng có quy tắc nghiệp vụ khác nhau.

Do đó, finding duplication là điểm bắt đầu cho việc xem xét, không phải yêu cầu tự động trích xuất thành một hàm hoặc thư viện chung.

## 4. Khi nào nên trích xuất thành phần dùng chung?

Trích xuất (extract) một đoạn mã thành hàm, lớp, module hoặc thư viện dùng chung thường phù hợp khi các bản sao thực sự biểu diễn cùng một khái niệm và có khả năng thay đổi cùng nhau.

Các dấu hiệu tích cực gồm:

1. **Cùng ý nghĩa nghiệp vụ:** các vị trí thực hiện cùng một quy tắc hoặc cùng một phép biến đổi, không chỉ giống hình thức.
2. **Cùng lý do thay đổi:** khi chính sách thay đổi, các vị trí thường cần được cập nhật đồng thời.
3. **Hợp đồng ổn định:** có thể xác định đầu vào, đầu ra và hành vi dùng chung mà không cần nhiều cờ hoặc tham số đặc biệt.
4. **Ranh giới rõ ràng:** thành phần mới có trách nhiệm tập trung và tên gọi phản ánh đúng ý nghĩa.
5. **Có nhiều người gọi phù hợp:** các caller thật sự cần cùng hành vi, không phải chỉ có cơ hội tái sử dụng cú pháp.
6. **Chi phí bảo trì giảm:** sửa một nơi giúp giảm lỗi lệch quy tắc mà không làm tăng phụ thuộc quá mức.
7. **Có thể kiểm thử độc lập:** hành vi dùng chung có test rõ và các caller có thể kiểm tra phần tích hợp của mình.

Một câu hỏi hữu ích là: “Nếu quy tắc này thay đổi, các vị trí có thường cần thay đổi cùng nhau không?” Nếu câu trả lời là có và cùng một chủ sở hữu nghiệp vụ, đó là dấu hiệu tốt cho việc trích xuất.

### Ví dụ: dùng chung quy tắc chuẩn hóa email

Giả sử hai luồng đăng ký và mời thành viên đều cần chuẩn hóa địa chỉ email theo cùng một quy tắc đã thống nhất. Ban đầu, mỗi nơi có một bản sao:

```javascript
function normalizeEmailForSignup(email) {
  return email.trim().toLowerCase();
}

function normalizeEmailForInvite(email) {
  return email.trim().toLowerCase();
}
```

Nếu cả hai luồng phải tuân theo cùng một quy tắc, có thể trích xuất thành hàm dùng chung:

```javascript
function normalizeEmail(email) {
  return email.trim().toLowerCase();
}

function signup(email) {
  const normalizedEmail = normalizeEmail(email);
  // Tiếp tục xử lý đăng ký...
}

function inviteMember(email) {
  const normalizedEmail = normalizeEmail(email);
  // Tiếp tục xử lý lời mời...
}
```

Lợi ích ở đây không chỉ là giảm vài dòng trùng. Cả hai luồng cùng sử dụng một định nghĩa chuẩn hóa, có thể kiểm thử một lần ở mức hàm và kiểm thử tích hợp ở từng luồng. Nếu quy tắc thay đổi theo chính sách chung, nhóm có một điểm để cập nhật.

Trước khi hợp nhất, vẫn cần xác minh quy tắc thực tế của hệ thống email. Ví dụ này giả định nhóm đã quyết định rằng việc trim và chuyển chữ thường là hành vi chung phù hợp; không nên áp dụng máy móc cho mọi hệ thống định danh email.

## 5. Khi nào nên giữ các đoạn mã độc lập?

Giữ mã độc lập có thể là lựa chọn tốt khi các đoạn mã giống nhau về cú pháp nhưng khác nhau về ý nghĩa, vòng đời hoặc quyền sở hữu.

Các dấu hiệu nên giữ độc lập:

- **Khác quy tắc nghiệp vụ:** các đoạn mã có thể trông giống nhau nhưng xử lý những chính sách khác nhau.
- **Khác tốc độ thay đổi:** một quy tắc thay đổi thường xuyên, quy tắc còn lại ổn định hoặc thuộc roadmap khác.
- **Khác chủ sở hữu:** các nhóm cần quyền tự quyết và triển khai độc lập.
- **Khác ranh giới miền nghiệp vụ:** đưa chúng vào một abstraction sẽ làm lộ khái niệm của module này sang module khác.
- **Abstraction cần nhiều nhánh đặc biệt:** hàm dùng chung phải có nhiều boolean flag, callback hoặc tham số tùy chọn để phục vụ các caller khác nhau.
- **Tạo phụ thuộc không cần thiết:** các module độc lập phải import một thư viện lớn hoặc phụ thuộc vào tầng không phù hợp.
- **Chi phí hiểu abstraction cao hơn chi phí lặp:** người đọc phải hiểu thêm một lớp gián tiếp nhưng không giảm được thay đổi thực tế.

### Ví dụ: hai cách tính phí giao hàng

Hai module có thể có công thức gần giống nhau:

```javascript
function calculateRetailShipping(weight, distance) {
  return weight * 0.5 + distance * 0.2;
}

function calculateMedicalShipping(weight, distance) {
  return weight * 0.5 + distance * 0.2;
}
```

Nhìn vào mã, hai công thức hiện tại giống nhau. Nhưng phí giao hàng bán lẻ và vận chuyển y tế có thể thuộc hai chính sách khác nhau. Phí y tế có thể được thay đổi bởi quy định bảo quản, chuỗi lạnh hoặc hợp đồng chuyên biệt; phí bán lẻ có thể thay đổi theo chiến dịch thương mại.

Nếu hai quy tắc có chủ sở hữu và vòng đời khác nhau, giữ hai hàm riêng có thể giúp chúng thay đổi độc lập. Nếu sau này nghiệp vụ xác nhận cả hai cùng một chính sách phí và sẽ luôn thay đổi đồng bộ, khi đó mới có cơ sở để trích xuất. Quyết định dựa trên ý nghĩa và cách thay đổi, không chỉ dựa trên việc hai biểu thức đang giống nhau.

## 6. Đánh giá chi phí của abstraction

Trích xuất mã dùng chung làm giảm một loại chi phí nhưng có thể tạo ra chi phí khác. Trước khi hợp nhất, cần cân nhắc ít nhất bốn khía cạnh:

### Cohesion (tính gắn kết)

Một thành phần có cohesion cao khi các chức năng bên trong cùng phục vụ một trách nhiệm hoặc một khái niệm rõ ràng. Hàm dùng chung nên có mục đích tập trung. Nếu một module tiện ích chứa nhiều hàm không liên quan chỉ vì chúng được tái sử dụng, cohesion có thể thấp và module khó quản lý.

### Coupling (mức phụ thuộc)

Trích xuất một hàm vào package chung có thể làm nhiều module phụ thuộc vào package đó. Nếu package thay đổi thường xuyên, nhiều caller có thể phải cập nhật cùng lúc. Một abstraction dùng chung nên có hợp đồng nhỏ, ổn định và phụ thuộc theo đúng hướng kiến trúc.

### Change coupling (mức thay đổi cùng nhau)

Nếu nhiều vị trí thường được sửa trong cùng một PR để duy trì một quy tắc, đó là dấu hiệu có thể gom trách nhiệm. Nếu chúng thường thay đổi riêng biệt, việc buộc chúng dùng chung có thể làm tăng xung đột và làm chậm triển khai.

### Cognitive load (tải nhận thức)

Một abstraction tốt giúp người đọc hiểu ý định mà không phải lặp lại chi tiết. Một abstraction quá tổng quát lại buộc người đọc lần theo nhiều lớp, tham số và nhánh cấu hình để hiểu một hành vi đơn giản.

Có thể dùng bảng cân nhắc sau:

| Tiêu chí | Nghiêng về trích xuất | Nghiêng về giữ độc lập |
|---|---|---|
| Ý nghĩa | Cùng khái niệm, cùng quy tắc | Khác ngữ nghĩa hoặc chính sách |
| Lịch sử thay đổi | Thường thay đổi cùng nhau | Thường thay đổi riêng |
| API | Hợp đồng nhỏ và rõ | Cần nhiều flag hoặc ngoại lệ |
| Cohesion | Thành phần mới có trách nhiệm tập trung | Phải gom các trách nhiệm không liên quan |
| Coupling | Phụ thuộc ổn định và hợp lý | Tạo phụ thuộc xuyên miền không cần thiết |
| Ownership | Cùng chủ sở hữu hoặc chính sách | Nhóm/miền nghiệp vụ cần độc lập |
| Bảo trì | Một lần sửa cập nhật đúng mọi caller | Một thay đổi có thể gây ảnh hưởng không mong muốn cho caller khác |

## 7. Tránh trích xuất quá sớm và abstraction quá tổng quát

Một số nhóm áp dụng nguyên tắc “Don't Repeat Yourself” (DRY) theo cách quá cứng nhắc, coi mọi dòng giống nhau đều phải gom lại. DRY hướng tới việc tránh lặp lại cùng một kiến thức hoặc quy tắc, nhưng không yêu cầu xóa mọi sự giống nhau về văn bản.

### Trích xuất khi chưa hiểu điểm chung

Hai đoạn mã có thể giống nhau ở thời điểm hiện tại nhưng sẽ phát triển theo các hướng khác nhau. Nếu tạo abstraction quá sớm, API chung thường phải mở rộng liên tục để đáp ứng các ngoại lệ. Kết quả là một hàm nhiều tham số và nhiều nhánh khó hiểu.

### Lạm dụng tham số boolean

Ví dụ về abstraction có dấu hiệu quá tổng quát:

```javascript
function calculateFee(amount, isMedical, isInternational, usePromotion) {
  // Nhiều nhánh để phục vụ các chính sách khác nhau...
}
```

Nếu mỗi cờ đại diện cho một chính sách độc lập, hàm có thể đang gom nhiều khái niệm không cùng trách nhiệm. Thay vì thêm cờ liên tục, hãy xem liệu các chính sách có nên nằm trong module riêng hoặc dùng interface có ý nghĩa rõ hơn không.

### Tạo một “common” hoặc “utils” quá lớn

Một thư viện chung có thể trở thành nơi chứa mọi đoạn mã được tái sử dụng, không có ranh giới trách nhiệm. Theo thời gian, mọi module phụ thuộc vào nó và một thay đổi nhỏ có thể tạo ảnh hưởng rộng. Nên tổ chức thành phần dùng chung theo khái niệm nghiệp vụ hoặc năng lực kỹ thuật có liên quan, với API nhỏ và chủ sở hữu rõ.

### Nguyên tắc ba lần lặp chỉ là heuristic

Một số nhóm dùng quy tắc kinh nghiệm “lặp lại vài lần rồi mới trích xuất” để tránh abstraction quá sớm. Đây không phải con số bắt buộc. Một quy tắc bảo mật quan trọng có thể cần một nguồn triển khai chuẩn ngay từ lần đầu; ngược lại, ba đoạn mã giống cú pháp nhưng khác nghiệp vụ vẫn có thể nên giữ độc lập. Hãy dùng số lần lặp như tín hiệu để xem xét, không dùng như tiêu chí quyết định duy nhất.

## 8. Quy trình quyết định và refactor an toàn

Khi analyzer báo duplicated block hoặc reviewer nhận thấy logic lặp, có thể áp dụng quy trình sau:

```mermaid
flowchart TD
    A[Nhận diện đoạn mã lặp] --> B[So sánh ngữ nghĩa và quy tắc nghiệp vụ]
    B --> C{Có cùng khái niệm và lý do thay đổi?}
    C -- Không --> D[Giữ độc lập và ghi nhận lý do]
    C -- Có --> E[Đánh giá cohesion, coupling và ownership]
    E --> F{Abstraction có API rõ và ổn định?}
    F -- Không --> D
    F -- Có --> G[Viết/kiểm tra test đặc trưng]
    G --> H[Trích xuất phần chung tối thiểu]
    H --> I[Cập nhật caller và chạy test]
    I --> J[Kiểm tra hành vi và metric duplication]
    J --> K[Review và hợp nhất]
```

### Các bước thực hiện

1. **Xác định các vị trí lặp:** đọc finding, mở tất cả block liên quan và kiểm tra chúng có thực sự cùng mục đích không.
2. **Tìm lịch sử thay đổi:** xem các vị trí đã thay đổi cùng nhau hay độc lập trong các PR trước; trao đổi với chủ sở hữu mã nếu cần.
3. **Xác định hợp đồng chung:** mô tả đầu vào, đầu ra, lỗi, side effect và các bất biến mà mọi caller cần tuân theo.
4. **Kiểm tra abstraction:** xác nhận thành phần mới có tên rõ, cohesion tốt, phụ thuộc hợp lý và không cần nhiều cờ ngoại lệ.
5. **Bảo vệ hành vi hiện tại:** bổ sung hoặc chạy characterization test để ghi nhận hành vi của từng caller trước khi thay đổi.
6. **Trích xuất phần chung tối thiểu:** đưa đúng logic chung vào hàm/module mới; giữ phần riêng ở caller.
7. **Chạy kiểm thử:** chạy unit, integration và regression test phù hợp; kiểm tra cả caller có hành vi riêng.
8. **Đánh giá lại:** xem diff, complexity, duplication, coverage và tác động phụ thuộc.
9. **Review:** nhờ reviewer và code owner xác nhận ranh giới abstraction phù hợp với kiến trúc và miền nghiệp vụ.

Refactor nên giữ nguyên hành vi quan sát được nếu mục tiêu PR chỉ là giảm duplication. Nếu đồng thời thay đổi logic nghiệp vụ, hãy tách hai loại thay đổi hoặc giải thích rõ để reviewer đánh giá rủi ro.

## 9. Xử lý finding duplication trong commit, PR và CI

Trong quy trình đánh giá liên tục, công cụ có thể phát hiện duplicated block và hiển thị vị trí trên dashboard hoặc PR. Nhóm nên xử lý theo phạm vi:

- **Trên mã mới:** xem xét sớm vì phần lặp vừa được thêm và có thể tránh trước khi trở thành nợ kỹ thuật.
- **Trên mã cũ:** ưu tiên khu vực thường xuyên thay đổi, có lỗi lặp lại hoặc gây khó khăn rõ rệt cho bảo trì.
- **Mã sinh tự động hoặc mẫu có chủ ý:** kiểm tra phạm vi loại trừ và chính sách của dự án trước khi thay đổi.
- **Các đoạn giống cú pháp nhưng khác ý nghĩa:** ghi nhận lý do giữ độc lập nếu finding cần được giải thích hoặc miễn trừ.

Quality gate có thể đặt ngưỡng duplication trên mã mới, nhưng ngưỡng phải dựa trên dữ liệu dự án và định nghĩa metric của công cụ. Không nên chặn mọi PR chỉ vì overall duplication của codebase legacy cao. Cũng không nên giảm metric bằng cách di chuyển mã sang thư mục bị loại trừ hoặc tạo abstraction không phù hợp.

Khi finding được xem là không cần trích xuất, reviewer có thể ghi lại lý do dựa trên khác biệt ngữ nghĩa, ownership hoặc vòng đời thay đổi. Nếu công cụ liên tục báo các mẫu có chủ ý, người quản lý quy tắc có thể xem xét cấu hình hoặc loại trừ hẹp theo chính sách, với bằng chứng và chủ sở hữu.

### Thông tin nên có trong PR

- Finding duplication liên quan và vị trí các block.
- Mô tả quy tắc hoặc khái niệm mà các block thực hiện.
- Lý do chọn trích xuất hoặc giữ độc lập.
- Ảnh hưởng tới API, phụ thuộc và các caller.
- Test đã chạy để chứng minh hành vi không thay đổi.
- Kết quả phân tích lại và metric duplication sau refactor.

## 10. Ví dụ lựa chọn theo ngữ cảnh

| Tình huống | Quyết định có thể phù hợp | Lý do |
|---|---|---|
| Hai endpoint cùng dùng một quy tắc kiểm tra định dạng mã khách hàng và quy tắc luôn thay đổi cùng nhau | Trích xuất validator dùng chung | Cùng ý nghĩa nghiệp vụ, một nguồn quy tắc giúp tránh lệch |
| Hai module có vòng lặp giống nhau nhưng một module tính thuế, module kia tính phí bảo hiểm | Giữ độc lập hoặc chỉ chia sẻ primitive kỹ thuật thực sự chung | Ngữ nghĩa, chính sách và chủ sở hữu khác nhau |
| Nhiều service lặp logic retry giống nhau, cùng tiêu chuẩn timeout và backoff | Cân nhắc thư viện retry dùng chung | Cùng hợp đồng vận hành và có thể kiểm thử tập trung |
| Các test có cấu trúc arrange/act/assert giống nhau nhưng xác minh hành vi khác nhau | Dùng helper test nhỏ nếu làm rõ test | Tránh boilerplate mà không che khuất ý nghĩa từng test |
| Nhiều migration có cùng hình thức nhưng thay đổi schema theo từng phiên bản | Thường giữ độc lập | Lịch sử migration phải phản ánh từng thay đổi cụ thể và không nên gom tùy tiện |
| Hai màn hình có cùng cách định dạng ngày theo một chính sách hiển thị | Có thể trích xuất formatter dùng chung | Cùng quy tắc hiển thị và cần nhất quán |
| Hai nhóm có mã giống nhau nhưng phát hành độc lập và chính sách sẽ sớm tách | Cân nhắc giữ riêng hoặc chia sẻ một primitive ổn định | Tránh coupling khiến một nhóm bị khóa theo lịch của nhóm khác |

Các lựa chọn trên phụ thuộc vào thiết kế thực tế. Có trường hợp chỉ nên chia sẻ một primitive nhỏ, còn orchestration và chính sách nghiệp vụ vẫn thuộc từng module.

## 11. Theo dõi kết quả sau cải tiến

Sau khi refactor, không nên chỉ kiểm tra tỷ lệ duplication giảm. Cần xác nhận thay đổi có thực sự làm code dễ bảo trì hơn.

Các bằng chứng hữu ích:

- **Duplication:** số block hoặc tỷ lệ trùng giảm trong phạm vi dự kiến.
- **Complexity:** logic được tách có làm giảm complexity ở những hàm cần thiết không, hay chỉ chuyển độ phức tạp sang abstraction mới?
- **Coverage:** test bao phủ hành vi chung và các caller quan trọng tới đâu?
- **Change coupling:** các vị trí trước đây phải sửa đồng thời có được cập nhật tập trung hơn không?
- **Coupling/cohesion:** thành phần mới có trách nhiệm rõ và không tạo phụ thuộc rộng không?
- **Review effort:** PR sau này có dễ hiểu và ít phải kiểm tra nhiều bản sao hơn không?
- **Regression:** hành vi của từng caller có được giữ đúng không?

Một lần refactor có thể làm tỷ lệ duplication toàn dự án giảm ít vì các block nhỏ hơn ngưỡng công cụ nhận diện. Điều đó không có nghĩa thay đổi thất bại. Tương tự, metric giảm mạnh không chứng minh abstraction mới tốt. Cần đánh giá bằng cấu trúc, test và chi phí thay đổi trong những lần phát triển tiếp theo.

## 12. Checklist quyết định trích xuất hay giữ độc lập

- [ ] Đã đọc đầy đủ các block được công cụ đánh dấu, không quyết định chỉ từ phần trăm duplication.
- [ ] Các đoạn mã có cùng ý nghĩa và cùng quy tắc nghiệp vụ không?
- [ ] Chúng có thường thay đổi cùng nhau và có cùng chủ sở hữu không?
- [ ] Có thể định nghĩa API chung nhỏ, ổn định và dễ hiểu không?
- [ ] Thành phần mới có cohesion cao và coupling hợp lý không?
- [ ] Việc dùng chung có cần nhiều boolean flag, callback hoặc nhánh đặc biệt không?
- [ ] Giữ độc lập có giúp các miền nghiệp vụ hoặc nhóm phát triển thay đổi an toàn hơn không?
- [ ] Có test bảo vệ hành vi hiện tại của mọi caller liên quan không?
- [ ] Refactor chỉ thay đổi cấu trúc hay đồng thời thay đổi logic nghiệp vụ?
- [ ] Sau thay đổi đã chạy test, xem diff và phân tích lại duplication/complexity/coverage chưa?
- [ ] Nếu giữ độc lập, lý do về ngữ nghĩa, ownership hoặc vòng đời thay đổi đã được giải thích khi cần chưa?

## Kết luận

Trích xuất mã dùng chung phù hợp khi các đoạn lặp cùng biểu diễn một khái niệm, cùng lý do thay đổi và có thể được bao bọc bằng một hợp đồng ổn định, gắn kết. Giữ mã độc lập phù hợp khi các đoạn chỉ giống hình thức nhưng khác ý nghĩa, chủ sở hữu, vòng đời hoặc cần phát triển riêng. Chỉ số duplication giúp phát hiện nơi cần xem xét; quyết định cuối cùng cần cân bằng lợi ích giảm lặp với chi phí abstraction, cohesion, coupling và khả năng kiểm thử. Khi nhóm dùng bằng chứng từ Git history, test, review và metric trong commit, PR và CI, việc giảm duplication sẽ cải thiện khả năng bảo trì thay vì chỉ làm đẹp một con số.
