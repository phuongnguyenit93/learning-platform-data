# Khái niệm khối trùng lặp và cách công cụ nhận diện

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Duplication đo mức độ các đoạn mã lặp lại trong phạm vi phân tích. Hiểu đúng khái niệm khối trùng lặp và cách công cụ tìm ra chúng giúp nhóm phân biệt bản sao có hại với những cấu trúc giống nhau một cách hợp lý.

Một khối trùng lặp thường được gọi là code clone. Đó là một đoạn mã có nội dung hoặc cấu trúc giống hay gần giống một đoạn mã khác theo tiêu chí của công cụ. Hai khối có thể nằm trong cùng tệp, ở các tệp khác nhau, trong nhiều module hoặc thậm chí ở các repository khác nhau nếu hệ thống có khả năng phân tích phạm vi đó.

Công cụ không nhất thiết hiểu rằng hai đoạn mã đang thực hiện cùng một quy tắc nghiệp vụ. Phần lớn bộ phát hiện duplication tìm các mẫu tương đồng về văn bản, token hoặc cấu trúc cú pháp. Vì vậy, kết quả cần được đọc trong ngữ cảnh: có đoạn lặp thực sự nên gom lại, có đoạn chỉ giống nhau về hình thức, và cũng có logic giống nhau về ý nghĩa nhưng được viết khác đến mức công cụ không nhận ra.

## 1. Khối trùng lặp là gì?

Khối trùng lặp là một vùng mã có nội dung hoặc cấu trúc đủ giống với vùng mã khác để vượt qua tiêu chí phát hiện của công cụ. Hai vùng này có thể được gọi là một cặp clone; khi có nhiều vùng tương đồng, công cụ có thể nhóm chúng thành một clone group.

Ví dụ đơn giản:

~~~typescript
function calculateFirstOrderTotal(subtotal: number, tax: number): number {
  const total = subtotal + tax;
  return Math.round(total * 100) / 100;
}

function calculateSecondOrderTotal(subtotal: number, tax: number): number {
  const total = subtotal + tax;
  return Math.round(total * 100) / 100;
}
~~~

Hai hàm có tên khác nhau nhưng phần thân thực hiện cùng một phép tính. Một công cụ dựa trên token hoặc cấu trúc có thể nhận diện phần thân là một khối trùng lặp.

Tuy nhiên, hai đoạn giống nhau chưa chắc phải được gộp. Có thể chúng cùng dùng một quy tắc tính tiền và nên gọi một hàm dùng chung. Cũng có thể chúng thuộc hai miền nghiệp vụ có quy tắc thay đổi độc lập, khi đó việc gom lại tạo ra phụ thuộc không mong muốn. Công cụ chỉ cung cấp tín hiệu để developer điều tra; quyết định thiết kế cần dựa trên ngữ nghĩa và ranh giới trách nhiệm.

### 1.1. Các hình thức trùng lặp thường gặp

- **Trùng lặp nguyên văn:** một đoạn mã được sao chép gần như nguyên vẹn sang vị trí khác.
- **Trùng lặp sau khi đổi tên:** cấu trúc và câu lệnh giống nhau nhưng tên biến, tên hàm hoặc hằng số đã được đổi.
- **Trùng lặp có chỉnh sửa nhỏ:** hai đoạn có cùng cấu trúc chính nhưng khác một vài câu lệnh hoặc điều kiện.
- **Trùng lặp theo mẫu:** nhiều đoạn lặp lại cùng một cấu trúc xử lý, chỉ thay đổi dữ liệu hoặc tham số.
- **Trùng lặp về ý nghĩa:** các đoạn mã thực hiện cùng một mục đích nhưng được viết bằng cấu trúc hoặc thuật toán khác nhau.

Các dạng đầu thường dễ phát hiện hơn bằng phân tích văn bản hoặc token. Dạng trùng lặp về ý nghĩa khó hơn nhiều và thường cần phân tích sâu, kiến thức miền nghiệp vụ hoặc review của con người.

### 1.2. Code clone và copy-paste

Copy-paste là một cách phổ biến tạo ra code clone: developer sao chép một đoạn mã rồi chỉnh sửa cho vị trí mới. Tuy nhiên, code clone không chỉ đến từ thao tác copy-paste. Hai người có thể độc lập viết các đoạn tương tự vì cùng tuân theo một mẫu, cùng gọi API hoặc cùng triển khai một thuật toán quen thuộc.

Ngược lại, không phải mọi thao tác copy-paste đều tạo ra duplication mà công cụ sẽ báo. Nếu đoạn sao chép đã được thay đổi nhiều, nằm dưới ngưỡng tối thiểu hoặc thuộc phạm vi bị loại trừ, công cụ có thể không phát hiện.

## 2. Các cấp độ tương đồng của code clone

Trong nghiên cứu phát hiện code clone, thường dùng một cách phân loại theo mức độ giống nhau. Tên gọi và ranh giới có thể khác giữa tài liệu hoặc công cụ, nhưng bốn nhóm dưới đây giúp hiểu các kiểu tương đồng phổ biến.

### 2.1. Type 1 — Trùng lặp gần như nguyên văn

Hai khối giống nhau về câu lệnh và cấu trúc; khác biệt chủ yếu có thể là khoảng trắng, xuống dòng hoặc chú thích.

Ví dụ:

~~~javascript
function isEligible(age) {
  if (age >= 18) {
    return true;
  }
  return false;
}
~~~

~~~javascript
function isEligible(age){
    if(age >= 18){
        return true;
    }
    return false;
}
~~~

Nếu công cụ chuẩn hóa định dạng hoặc bỏ qua khoảng trắng và chú thích, hai khối có thể được nhận diện là clone Type 1.

### 2.2. Type 2 — Trùng lặp sau khi thay tên hoặc hằng số

Cấu trúc câu lệnh giống nhau nhưng có khác biệt ở tên định danh, giá trị literal hoặc một số chi tiết bề mặt.

~~~typescript
function calculateNetPrice(price: number, discount: number): number {
  const result = price - discount;
  return Math.max(result, 0);
}
~~~

~~~typescript
function calculateAvailableCredit(balance: number, used: number): number {
  const remaining = balance - used;
  return Math.max(remaining, 0);
}
~~~

Hai hàm có cùng cấu trúc xử lý dù tên biến và ngữ nghĩa nghiệp vụ khác nhau. Công cụ dùng token normalization có thể thay tên định danh bằng một ký hiệu chung và nhận diện tương đồng.

### 2.3. Type 3 — Trùng lặp có chỉnh sửa hoặc thêm bớt câu lệnh

Hai khối giữ phần lớn cấu trúc chung nhưng có thêm, xóa hoặc thay đổi một số câu lệnh.

Ví dụ, hai hàm kiểm tra đơn hàng đều xác thực trạng thái và số tiền, nhưng một hàm còn kiểm tra hạn mức hoàn tiền. Một công cụ có khả năng chịu sai khác có thể nhận diện phần lớn hai khối là tương đồng.

Mức dung sai phụ thuộc thuật toán và cấu hình. Nếu cho phép sai khác quá lớn, kết quả có thể chứa nhiều đoạn chỉ giống nhau một phần nhưng không có giá trị refactor.

### 2.4. Type 4 — Trùng lặp về chức năng hoặc ý nghĩa

Hai đoạn mã thực hiện cùng một chức năng nhưng có thể khác cấu trúc, ngôn ngữ hoặc thuật toán.

Ví dụ, một đoạn dùng vòng lặp để tính tổng, đoạn khác dùng hàm reduce. Cả hai có thể tạo cùng kết quả nhưng không giống nhau về token hoặc cú pháp.

Phát hiện Type 4 khó hơn vì công cụ phải suy luận hành vi hoặc ý nghĩa. Nhiều công cụ đo duplication trong CI chủ yếu tìm clone dựa trên văn bản, token hoặc cấu trúc, chứ không chứng minh hai đoạn mã có cùng ngữ nghĩa. Do đó, đừng kỳ vọng metric duplication thông thường nhận diện mọi logic nghiệp vụ bị lặp.

### 2.5. Bảng so sánh các cấp độ

| Loại clone | Đặc điểm | Mức độ phát hiện thường gặp |
|---|---|---|
| Type 1 | Gần như giống nguyên văn, khác định dạng hoặc chú thích | Dễ |
| Type 2 | Đổi tên biến, hàm hoặc literal nhưng giữ cấu trúc | Khá dễ với token normalization |
| Type 3 | Có thêm, xóa hoặc sửa một số câu lệnh | Phụ thuộc mức dung sai của thuật toán |
| Type 4 | Cùng hành vi hoặc ý nghĩa nhưng cấu trúc khác | Khó, thường cần phân tích ngữ nghĩa |

Đây là mô hình khái niệm, không phải mọi công cụ đều phân loại hoặc báo cáo clone theo đúng bốn nhãn này.

## 3. Vì sao duplication có thể làm tăng chi phí bảo trì?

Trùng lặp trở thành vấn đề khi nhiều bản sao biểu diễn cùng một quy tắc hoặc trách nhiệm nhưng phải được duy trì riêng.

Giả sử logic kiểm tra hạn mức hoàn tiền được sao chép vào ba dịch vụ. Khi chính sách thay đổi, nhóm phải tìm và sửa cả ba nơi. Nếu chỉ cập nhật hai nơi, hành vi giữa các dịch vụ sẽ không còn nhất quán. Test có thể vẫn Passed ở từng dịch vụ nếu bộ test không kiểm tra chính sách mới tại vị trí bị bỏ sót.

Một số tác động thường gặp:

- **Chi phí thay đổi tăng:** cùng một quy tắc phải sửa ở nhiều nơi.
- **Dễ bỏ sót bản sao:** developer không biết còn một vị trí khác cần cập nhật.
- **Hành vi mất nhất quán:** các bản sao dần khác nhau sau nhiều lần chỉnh sửa.
- **Kiểm thử khó duy trì:** nhiều bản sao cần bộ test tương tự.
- **Khó truy vết nguyên nhân:** lỗi có thể chỉ xuất hiện ở một bản sao đã lệch.
- **Tăng kích thước mã:** nhiều câu lệnh lặp làm codebase dài và khó đọc hơn.

Tuy nhiên, duplication không phải lúc nào cũng gây hại. Một số đoạn lặp ngắn, ổn định hoặc thuộc hai miền nghiệp vụ độc lập có thể dễ hiểu hơn một abstraction dùng chung. Mục tiêu không phải xóa mọi đoạn giống nhau, mà là giảm sự lặp lại làm tăng chi phí thay đổi hoặc tạo nguy cơ không nhất quán.

## 4. Công cụ nhận diện khối trùng lặp như thế nào?

Cách triển khai khác nhau giữa các sản phẩm, nhưng quy trình phát hiện thường có các giai đoạn chính: chọn phạm vi, tiền xử lý mã, tạo biểu diễn có thể so sánh, tìm ứng viên, xác minh tương đồng và tổng hợp kết quả.

~~~mermaid
flowchart TD
    A["Source files và cấu hình phạm vi"] --> B["Chọn ngôn ngữ, loại tệp và exclusions"]
    B --> C["Tiền xử lý / chuẩn hóa"]
    C --> D["Tokenize hoặc phân tích cấu trúc"]
    D --> E["Tạo chỉ mục và tìm vùng ứng viên"]
    E --> F["So sánh theo ngưỡng tương đồng"]
    F --> G["Nhóm các clone liên quan"]
    G --> H["Tính duplicated blocks, lines hoặc density"]
    H --> I["Báo cáo vị trí và metric"]
    I --> J["Developer review và quyết định xử lý"]
~~~

### 4.1. Chọn phạm vi phân tích

Trước khi tìm clone, công cụ cần biết những tệp nào thuộc phạm vi:

- Ngôn ngữ và loại tệp được hỗ trợ.
- Thư mục source và module cần phân tích.
- Có so sánh giữa các tệp hay chỉ trong từng tệp không.
- Có phân tích test code không.
- Có loại trừ mã sinh tự động, thư viện vendor, bản build hoặc tệp minified không.
- Có giới hạn phạm vi theo project, branch hoặc New Code không.

Phạm vi quyết định kết quả. Nếu một thư mục source bị loại trừ, duplication trong thư mục đó sẽ không xuất hiện. Nếu công cụ chỉ so sánh trong cùng một module, bản sao nằm ở module khác có thể không được tìm thấy.

Cấu hình exclusions cần có lý do. Loại trừ toàn bộ thư mục chỉ để giảm duplication có thể làm báo cáo trông tốt hơn nhưng che khuất vấn đề thực tế.

### 4.2. Tiền xử lý và chuẩn hóa

Mã nguồn có thể được chuẩn hóa trước khi so sánh để giảm khác biệt không quan trọng. Tùy công cụ, bước này có thể:

- Chuẩn hóa khoảng trắng và xuống dòng.
- Bỏ qua hoặc loại chú thích.
- Chuẩn hóa tên biến hoặc định danh.
- Chuẩn hóa literal như chuỗi và số.
- Bỏ qua một số cấu trúc cú pháp không ảnh hưởng đến phép so sánh.
- Tách mã thành các đơn vị như câu lệnh, token, hàm hoặc khối.

Không phải công cụ nào cũng thực hiện tất cả bước trên. Một số công cụ dùng token, một số dùng cây cú pháp trừu tượng (AST), một số dùng biểu diễn khác. Cách chuẩn hóa càng mạnh thì khả năng tìm ra đoạn tương đồng sau khi đổi tên càng cao, nhưng cũng có nguy cơ coi hai đoạn có ý nghĩa khác nhau là giống nhau.

### 4.3. Token hóa mã nguồn

Tokenization chuyển mã thành chuỗi token đại diện cho từ khóa, định danh, toán tử, dấu phân cách và literal theo cách công cụ quy định.

Ví dụ, đoạn mã:

~~~typescript
const total = price + tax;
return total;
~~~

có thể được biểu diễn khái quát thành:

~~~text
KEYWORD IDENTIFIER OPERATOR IDENTIFIER OPERATOR IDENTIFIER
KEYWORD IDENTIFIER
~~~

Nếu một đoạn khác chỉ đổi tên biến, chuỗi token sau chuẩn hóa có thể vẫn giống nhau. Điều này giúp công cụ nhận diện Type 2 clone dù văn bản không hoàn toàn trùng khớp.

### 4.4. Tạo chỉ mục và tìm vùng ứng viên

So sánh mọi đoạn mã với mọi đoạn mã khác có thể rất tốn thời gian khi repository lớn. Vì vậy, nhiều thuật toán tạo chỉ mục để tìm nhanh các vùng có khả năng tương đồng.

Một số kỹ thuật thường gặp trong phát hiện clone:

- **Hashing:** tạo dấu vân tay cho đoạn token hoặc chuỗi con; các vùng có dấu vân tay giống nhau được đưa vào nhóm ứng viên.
- **N-gram hoặc token window:** chia chuỗi token thành các cửa sổ có độ dài nhất định để tìm các đoạn chia sẻ nhiều token.
- **Suffix tree hoặc suffix array:** hỗ trợ tìm các chuỗi con chung trong dữ liệu lớn.
- **AST-based matching:** so sánh cấu trúc cây cú pháp để giảm phụ thuộc vào định dạng văn bản.
- **Fingerprinting:** tạo định danh ổn định cho một vùng mã để theo dõi phát hiện qua các lần phân tích.

Đây là các hướng kỹ thuật phổ biến, không phải một thuật toán duy nhất được mọi công cụ sử dụng. Sản phẩm có thể kết hợp nhiều kỹ thuật và tối ưu riêng theo ngôn ngữ.

### 4.5. Xác minh ứng viên theo ngưỡng

Sau khi tìm vùng ứng viên, công cụ kiểm tra chúng có đủ giống nhau theo tiêu chí đã định hay không. Các tiêu chí có thể gồm:

- Số token liên tiếp tối thiểu.
- Số câu lệnh hoặc dòng tối thiểu.
- Mức độ sai khác được phép.
- Cấu trúc ngôn ngữ có tương thích không.
- Có khoảng ngắt hoặc câu lệnh khác nhau vượt ngưỡng không.

Ngưỡng giúp tránh báo những đoạn rất ngắn và phổ biến, chẳng hạn một câu lệnh return đơn giản. Ngưỡng cụ thể thường phụ thuộc ngôn ngữ và sản phẩm. Không nên lấy một con số cố định từ công cụ này rồi áp dụng cho công cụ khác.

### 4.6. Nhóm clone và tạo báo cáo

Một vùng mã có thể giống với nhiều vùng khác. Công cụ có thể nhóm các vị trí liên quan thành một clone group để tránh trình bày từng cặp rời rạc.

Báo cáo thường cung cấp:

- Tệp và vị trí của từng khối.
- Các đoạn mã được xem là tương đồng.
- Số khối hoặc số dòng bị tính trùng.
- Tỷ lệ duplication.
- Phạm vi phân tích như toàn project hoặc New Code.
- Liên kết đến chi tiết để developer so sánh hai vùng.

Cách đếm một dòng được lặp ở nhiều vị trí có thể khác nhau giữa nền tảng. Hãy đọc định nghĩa metric trước khi cộng các con số từ báo cáo.

## 5. Công cụ thường bỏ qua hoặc coi là tương đương những gì?

Để nhận diện mã tương đồng, công cụ có thể bỏ qua một số khác biệt bề mặt. Tuy nhiên, quy tắc chính xác phụ thuộc ngôn ngữ và thuật toán.

| Thành phần | Cách xử lý có thể gặp | Lưu ý |
|---|---|---|
| Khoảng trắng và xuống dòng | Bỏ qua hoặc chuẩn hóa | Thường không làm thay đổi ý nghĩa chương trình |
| Chú thích | Có thể bỏ qua | Một số chú thích mang thông tin quan trọng cho người đọc dù không ảnh hưởng thực thi |
| Tên biến hoặc tham số | Có thể chuẩn hóa | Giúp nhận diện đoạn sao chép đã đổi tên |
| Literal | Có thể giữ nguyên hoặc chuẩn hóa | Hai giá trị khác nhau có thể biểu thị quy tắc nghiệp vụ khác nhau |
| Câu lệnh thêm hoặc xóa | Có thể cho phép một mức sai khác | Mức dung sai càng lớn càng cần review ngữ cảnh |
| Cấu trúc cú pháp | Có thể so sánh qua AST | Phụ thuộc parser và ngôn ngữ |
| Hành vi thực tế | Thường không được chứng minh bởi bộ phát hiện clone thông thường | Cần test, phân tích ngữ nghĩa hoặc review |

Ví dụ, hai đoạn đều gọi hàm kiểm tra quyền nhưng truyền các vai trò khác nhau. Nếu công cụ chuẩn hóa literal quá mạnh, chúng có thể bị xem là clone. Tuy nhiên, sự khác biệt về vai trò có thể là yêu cầu nghiệp vụ quan trọng. Developer phải kiểm tra nội dung cụ thể trước khi refactor.

## 6. Những gì công cụ có thể bỏ sót

Không có công cụ duplication nào bảo đảm tìm được mọi dạng lặp lại. Các giới hạn thường gặp:

- Logic giống nhau nhưng viết bằng thuật toán khác.
- Cùng một quy tắc nghiệp vụ được triển khai ở nhiều tầng với tên gọi và cấu trúc khác nhau.
- Đoạn mã đã được chỉnh sửa đủ nhiều để vượt khỏi ngưỡng tương đồng.
- Bản sao nằm ngoài phạm vi repository hoặc module đang phân tích.
- Ngôn ngữ hoặc loại tệp không được hỗ trợ.
- Code clone quá ngắn để đạt ngưỡng báo cáo.
- Các biến thể sinh ra từ template hoặc code generator được xử lý theo quy tắc riêng.

Do đó, duplication bằng 0 không chứng minh dự án không có logic lặp về mặt nghiệp vụ. Nó chỉ cho biết công cụ không ghi nhận clone theo phương pháp, ngưỡng và phạm vi hiện tại.

Ngược lại, một cảnh báo duplication không tự chứng minh rằng đoạn mã cần được gộp. Có thể đó là cấu trúc chuẩn lặp lại, hai miền nghiệp vụ khác nhau hoặc phần mã phải giữ độc lập vì ranh giới bảo mật và triển khai.

## 7. Đọc metric duplication đúng cách

Các nền tảng có thể báo nhiều metric khác nhau. Cần phân biệt khối trùng lặp, cặp clone, số dòng bị tính trùng và tỷ lệ duplication.

### 7.1. Duplicated blocks

Duplicated blocks là số vùng mã được nhận diện là trùng lặp theo tiêu chí của công cụ. Một block có thể có một hoặc nhiều bản sao. Một số công cụ báo số nhóm clone, một số báo số cặp hoặc số vùng; không nên coi các cách đếm này tương đương.

### 7.2. Duplicated lines

Duplicated lines là số dòng được công cụ tính vào phần trùng lặp. Quy tắc đếm có thể khác nhau khi một dòng xuất hiện trong nhiều bản sao hoặc khi các clone chồng lấn.

Hãy dùng định nghĩa của nền tảng thay vì tự suy ra số dòng từ danh sách cặp clone.

### 7.3. Duplication density

Một cách biểu diễn thường gặp:

\[
\text{Duplication Density} =
\frac{\text{Số dòng được tính là trùng lặp}}
{\text{Tổng số dòng đủ điều kiện phân tích}}
\times 100\%
\]

Ví dụ, phạm vi có 1.000 dòng đủ điều kiện và công cụ tính 80 dòng bị trùng lặp:

\[
\frac{80}{1000} \times 100\% = 8\%
\]

Tỷ lệ 8% chỉ có ý nghĩa khi biết phạm vi, cách tính dòng và exclusions. Một công cụ có thể dùng mẫu số hoặc cách đếm khác, nên cần đọc tài liệu metric của sản phẩm.

### 7.4. New Code duplication và overall duplication

- **New Code duplication:** đo trùng lặp trong phần mã được xác định là mới theo baseline.
- **Overall duplication:** đo trên toàn bộ phạm vi codebase được phân tích.

PR có thể không tạo duplication mới nhưng dự án vẫn có tỷ lệ duplication tổng thể cao do nợ kỹ thuật cũ. Ngược lại, overall duplication có thể thấp nhưng một PR mới lại sao chép một khối lớn vào hai nơi.

Nên theo dõi hai phạm vi riêng. Quality gate của PR thường tập trung vào New Code để kiểm soát thay đổi hiện tại, còn dashboard tổng thể giúp lập kế hoạch cải thiện dài hạn.

### 7.5. Không diễn giải metric đơn lẻ

Duplication density thấp không chứng minh thiết kế tốt. Một hệ thống có thể lặp logic nghiệp vụ theo cách khó nhận diện bằng token. Duplication density cao cũng không có nghĩa mọi clone đều nên gộp. Cần xem vị trí, ý nghĩa, tần suất thay đổi và chi phí bảo trì.

## 8. Ví dụ: nhận diện logic tính phí giao hàng bị sao chép

Giả sử hai module có cùng cách tính phụ phí giao hàng cho khu vực xa. Developer sao chép logic từ module đơn hàng sang module đổi hàng.

### Trước khi refactor

~~~typescript
function shippingFeeForOrder(weightKg: number, remoteZone: boolean): number {
  let fee = 12000 + weightKg * 2500;

  if (remoteZone) {
    fee += 15000;
  }

  return Math.round(fee);
}

function shippingFeeForReplacement(weightKg: number, remoteZone: boolean): number {
  let fee = 12000 + weightKg * 2500;

  if (remoteZone) {
    fee += 15000;
  }

  return Math.round(fee);
}
~~~

Công cụ có thể phát hiện phần thân hai hàm là một clone group. Developer cần xác minh hai luồng thực sự dùng cùng chính sách phí và có cùng chu kỳ thay đổi hay không.

### Sau khi xác minh có cùng quy tắc

Có thể tách phần tính toán chung:

~~~typescript
function calculateShippingFee(weightKg: number, remoteZone: boolean): number {
  let fee = 12000 + weightKg * 2500;

  if (remoteZone) {
    fee += 15000;
  }

  return Math.round(fee);
}

function shippingFeeForOrder(weightKg: number, remoteZone: boolean): number {
  return calculateShippingFee(weightKg, remoteZone);
}

function shippingFeeForReplacement(weightKg: number, remoteZone: boolean): number {
  return calculateShippingFee(weightKg, remoteZone);
}
~~~

Cách refactor này có thể phù hợp nếu hai luồng thật sự dùng chung quy tắc và cần thay đổi cùng nhau. Nếu chính sách phí của đơn hàng và đổi hàng sẽ khác nhau trong tương lai, cần xem xét tách chính sách hoặc truyền cấu hình rõ ràng thay vì ép chúng dùng chung.

### 8.1. Test sau refactor

Trước khi gộp, nên có test xác minh kết quả của từng luồng. Sau refactor, chạy lại test để bảo đảm kết quả không đổi.

~~~typescript
describe("calculateShippingFee", () => {
  it("calculates the standard zone fee", () => {
    expect(calculateShippingFee(2, false)).toBe(17000);
  });

  it("adds the remote zone surcharge", () => {
    expect(calculateShippingFee(2, true)).toBe(32000);
  });
});
~~~

Ví dụ test chỉ minh họa cách kiểm tra kết quả. Hệ thống thực tế cần xác nhận đơn vị tiền, quy tắc làm tròn, giới hạn trọng lượng và các trường hợp dữ liệu không hợp lệ.

Sau khi sửa, chạy test và phân tích lại trên đúng commit. Kiểm tra duplication có giảm theo cách công cụ đo không, đồng thời review xem abstraction có rõ nghĩa và không làm tăng coupling.

## 9. Khi nào nên refactor và khi nào nên giữ các đoạn mã riêng?

Không nên refactor tự động mọi cảnh báo. Quyết định nên dựa trên ý nghĩa nghiệp vụ, khả năng thay đổi cùng nhau và chi phí tạo abstraction.

### 9.1. Nên cân nhắc gộp khi

- Các đoạn mã thực hiện cùng một quy tắc nghiệp vụ.
- Chúng có xu hướng thay đổi cùng lúc.
- Có thể đặt tên cho phần dùng chung một cách rõ ràng.
- Việc trích xuất không làm lộ chi tiết nội bộ hoặc tạo phụ thuộc không cần thiết.
- Có test đủ để bảo vệ hành vi trước và sau refactor.
- Việc gộp giúp giảm số nơi phải cập nhật khi chính sách thay đổi.

### 9.2. Có thể giữ riêng khi

- Hai đoạn chỉ giống cấu trúc nhưng thuộc hai miền nghiệp vụ khác nhau.
- Chúng có lý do thay đổi độc lập.
- Abstraction sẽ cần nhiều tham số hoặc cờ điều khiển để phân biệt hành vi.
- Việc chia sẻ tạo coupling giữa các module vốn cần triển khai độc lập.
- Đoạn mã quá nhỏ và ổn định, chi phí trừu tượng hóa lớn hơn lợi ích.
- Ranh giới bảo mật hoặc quyền sở hữu yêu cầu giữ logic độc lập.

### 9.3. Dấu hiệu abstraction chưa tốt

Một lần refactor có thể giảm duplication nhưng tạo thiết kế khó hiểu hơn. Hãy chú ý:

- Hàm dùng chung có quá nhiều tham số hoặc boolean flags.
- Logic nghiệp vụ khác nhau bị gom vào một hàm lớn với nhiều nhánh.
- Tên hàm chung chung, không phản ánh trách nhiệm.
- Module gọi hàm phải hiểu chi tiết nội bộ của module khác.
- Thay đổi một quy tắc buộc nhiều thành phần không liên quan phải sửa.
- Test phải thiết lập quá nhiều trạng thái để kiểm tra một hành vi đơn giản.

Mục tiêu là đặt logic chung ở ranh giới đúng và giữ các quy tắc riêng ở nơi có trách nhiệm rõ ràng.

## 10. Các kỹ thuật giảm duplication thường dùng

### 10.1. Extract function

Đưa một đoạn xử lý có trách nhiệm rõ ràng vào hàm riêng, rồi gọi hàm đó tại các vị trí cần dùng. Kỹ thuật này phù hợp khi các đoạn lặp có cùng ý nghĩa và cùng hợp đồng đầu vào/đầu ra.

### 10.2. Extract module hoặc component

Khi logic dùng chung thuộc một trách nhiệm độc lập và được nhiều thành phần sử dụng, có thể tách thành module hoặc component. Cần quản lý API công khai, quyền sở hữu và vòng đời thay đổi.

### 10.3. Dùng cấu hình hoặc bảng dữ liệu

Nếu các đoạn mã chỉ khác một số giá trị hoặc quy tắc dữ liệu, có thể chuyển phần khác biệt thành cấu hình hoặc bảng dữ liệu. Cách này giúp tránh sao chép toàn bộ nhánh xử lý, nhưng cần xác thực schema và kiểm soát dữ liệu cấu hình.

### 10.4. Dùng strategy hoặc polymorphism

Khi nhiều luồng có cùng quy trình tổng quát nhưng khác một bước nghiệp vụ, strategy hoặc polymorphism có thể biểu diễn phần thay đổi một cách rõ ràng. Không nên dùng pattern chỉ để giảm số dòng; cấu trúc mới cần dễ hiểu hơn cấu trúc cũ.

### 10.5. Dùng template hoặc generator khi mã có quy luật sinh

Nếu nhiều tệp lặp vì được sinh từ cùng một mẫu, hãy cân nhắc cải thiện template hoặc generator. Sửa trực tiếp các bản sinh có thể bị ghi đè ở lần build sau. Cần xác định nguồn chuẩn là template, schema hay mã được sinh.

Không phải mọi duplication đều cần loại bỏ. Các cấu trúc lặp bắt buộc theo framework, giao thức hoặc cấu hình có thể được giữ lại hoặc loại khỏi metric bằng quy tắc có lý do.

## 11. Duplication trong mã nguồn, test và mã sinh tự động

### 11.1. Duplication trong production code

Đây thường là khu vực cần chú ý vì logic lặp có thể làm thay đổi nghiệp vụ không nhất quán. Ưu tiên xem các đoạn xử lý xác thực, tính toán, quyền truy cập, trạng thái và truy cập dữ liệu.

### 11.2. Duplication trong test code

Test có thể lặp cấu trúc setup, dữ liệu và assertion. Một số lặp là chấp nhận được để mỗi test độc lập và dễ đọc. Một số lặp lại có thể được đưa vào fixture, builder hoặc helper.

Cần tránh tạo helper quá tổng quát khiến người đọc khó biết test đang kiểm tra điều gì. Test readability và tính độc lập quan trọng hơn việc loại bỏ mọi dòng lặp.

### 11.3. Mã sinh tự động

Mã sinh tự động có thể có nhiều khối giống nhau vì generator áp dụng cùng template. Nếu developer chỉ sửa file sinh ra, thay đổi có thể bị mất khi chạy generator lại.

Nên xác định:

- Tệp nào là nguồn chuẩn.
- Tệp nào được sinh tự động.
- Công cụ duplication có hỗ trợ exclusions phù hợp không.
- Việc loại trừ có ảnh hưởng đến vùng mã cần kiểm soát không.
- Template hoặc generator có cần cải thiện không.

### 11.4. Mã vendor và thư viện bên thứ ba

Mã bên thứ ba thường không thuộc quyền sửa trực tiếp của nhóm. Nếu được đưa vào phạm vi phân tích, nó có thể làm metric duplication tăng mà không phản ánh chất lượng mã do nhóm sở hữu.

Có thể loại trừ theo cấu hình rõ ràng, nhưng cần bảo đảm các thư mục source nội bộ không bị loại nhầm.

## 12. Duplication trong commit, PR và CI

Phát hiện duplication sớm giúp developer xử lý khi ngữ cảnh thay đổi còn rõ ràng.

Một luồng tích hợp thường gồm:

1. Developer tạo commit hoặc cập nhật PR.
2. CI checkout đúng commit và xác định phạm vi source.
3. Scanner phân tích mã theo quality profile và cấu hình duplication.
4. Công cụ tìm clone trong phạm vi đã chọn.
5. Kết quả được liên kết với project, branch, commit hoặc PR.
6. Dashboard hiển thị khối trùng lặp, vị trí và metric New Code/overall.
7. Quality gate kiểm tra điều kiện duplication nếu dự án có cấu hình.
8. Developer review ngữ nghĩa và quyết định refactor, giữ riêng hoặc ghi nhận ngoại lệ.
9. CI chạy lại sau thay đổi để xác minh.

~~~mermaid
flowchart TD
    A["Commit / PR"] --> B["Checkout đúng revision"]
    B --> C["Scanner chọn source scope"]
    C --> D["Phát hiện clone và tính metric"]
    D --> E["Báo cáo vị trí và nhóm trùng lặp"]
    E --> F{"Có duplication mới vượt chính sách?"}
    F -->|Không| G["Tiếp tục review"]
    F -->|Có| H["Developer so sánh ngữ nghĩa"]
    H --> I{"Có cùng trách nhiệm và lý do thay đổi?"}
    I -->|Có| J["Refactor thành phần dùng chung"]
    I -->|Không| K["Giữ riêng và ghi nhận lý do nếu cần"]
    J --> L["Test và phân tích lại"]
    K --> M["Review quyết định"]
    L --> N["Quality Gate / PR status"]
    M --> N
    G --> N
~~~

### 12.1. Phân biệt duplication mới và duplication cũ

Quality gate của PR có thể tập trung vào duplication trên New Code. Điều này giúp ngăn PR thêm bản sao mới mà không buộc mọi thay đổi phải dọn sạch toàn bộ codebase.

Dashboard overall vẫn cần theo dõi nợ duplication cũ. Nhóm có thể ưu tiên các clone group nằm trong module thường xuyên thay đổi hoặc luồng nghiệp vụ quan trọng.

### 12.2. Bảo đảm đúng revision và scope

Duplication report cần thuộc đúng commit đang review. Nếu scanner phân tích nhầm nhánh, thiếu lịch sử SCM hoặc dùng source path không chính xác, kết quả có thể không phản ánh diff của PR.

Khi metric thay đổi bất thường, kiểm tra:

- Commit SHA và branch metadata.
- Target branch và baseline.
- Source paths và exclusions.
- Phiên bản scanner.
- Loại tệp được hỗ trợ.
- Phạm vi New Code và overall code.

### 12.3. Quality gate không thay thế review thiết kế

Gate có thể kiểm tra duplication density hoặc số khối trùng lặp theo ngưỡng. Nó không thể tự quyết định một abstraction có phù hợp về mặt kiến trúc hay không. Reviewer cần xem các đoạn mã, ý nghĩa nghiệp vụ, quyền sở hữu và khả năng thay đổi độc lập.

## 13. Các nguyên nhân khiến kết quả duplication thay đổi bất thường

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Duplication tăng mạnh sau một thay đổi nhỏ | Formatter viết lại nhiều dòng hoặc diff bị nhiễu | Kiểm tra diff, line ending và commit format |
| Duplication giảm về 0 đột ngột | Source path bị loại trừ hoặc scanner không phân tích tệp | Kiểm tra scope và danh sách tệp đã phân tích |
| Một đoạn mã giống nhau nhưng không được báo | Khối dưới ngưỡng, ngôn ngữ không hỗ trợ hoặc khác biệt vượt dung sai | Kiểm tra giới hạn và loại thuật toán của công cụ |
| Cảnh báo xuất hiện ở mã sinh tự động | Generator tạo nhiều bản sao theo template | Xác định nguồn sinh và chính sách exclusions |
| Hai đoạn nghiệp vụ khác nhau bị báo clone | Chuẩn hóa tên hoặc literal khiến cấu trúc giống nhau | So sánh ngữ nghĩa và các giá trị quan trọng |
| Metric PR khác dashboard branch | New Code baseline hoặc phạm vi branch khác nhau | Đối chiếu baseline, commit và scope |
| Issue duplication chuyển vị trí sau refactor | Clone fingerprint hoặc lịch sử SCM thay đổi | Theo dõi các vị trí cũ/mới và phân tích lại |

Không nên điều chỉnh ngưỡng hoặc tắt rule ngay khi thấy kết quả bất thường. Trước tiên hãy xác định thay đổi đến từ mã, cấu hình, phạm vi hay phiên bản công cụ.

## 14. Checklist đọc và xử lý cảnh báo duplication

Khi công cụ báo một khối trùng lặp, hãy kiểm tra:

- [ ] Phát hiện thuộc đúng project, branch, commit và lần phân tích.
- [ ] Hai hoặc nhiều vị trí được báo đã được mở và so sánh.
- [ ] Đã hiểu công cụ dùng tiêu chí token, dòng hay cấu trúc nào.
- [ ] Khối trùng lặp đủ lớn và có ý nghĩa bảo trì.
- [ ] Các đoạn có cùng quy tắc nghiệp vụ hay chỉ giống hình thức?
- [ ] Chúng có khả năng thay đổi cùng nhau không?
- [ ] Việc trích xuất có tạo coupling hoặc abstraction quá tổng quát không?
- [ ] Test hiện tại có bảo vệ hành vi của các vị trí liên quan không?
- [ ] Mã sinh tự động, vendor hoặc boilerplate có được xử lý đúng không?
- [ ] New Code và overall duplication được phân biệt rõ.
- [ ] Exclusions có lý do và không che khuất source quan trọng.
- [ ] Sau refactor, test và phân tích đã chạy lại trên đúng revision.

## Kết luận

Khối trùng lặp là các vùng mã giống hoặc gần giống nhau theo tiêu chí của công cụ; chúng có thể được tìm bằng so sánh văn bản, token, cấu trúc cú pháp hoặc các kỹ thuật chỉ mục và fingerprint. Các dạng clone từ Type 1 đến Type 3 thường dễ phát hiện hơn clone Type 4 vốn giống nhau về ý nghĩa nhưng khác cách triển khai. Metric duplication giúp nhận biết nơi có khả năng tăng chi phí bảo trì, nhưng không tự quyết định đoạn mã nào nên được gộp. Nhóm cần kiểm tra ngữ nghĩa, trách nhiệm và lý do thay đổi, refactor khi có abstraction rõ ràng, giữ riêng khi các miền nghiệp vụ độc lập, rồi chạy test và phân tích lại trên đúng commit. Khi hiểu phạm vi, ngưỡng và giới hạn của công cụ, developer có thể dùng duplication như bằng chứng để cải thiện thiết kế thay vì tối ưu một tỷ lệ đơn lẻ.
