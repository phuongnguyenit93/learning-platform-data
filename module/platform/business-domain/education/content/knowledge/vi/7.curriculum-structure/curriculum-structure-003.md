# Học phần bắt buộc và nhóm học phần tự chọn

> **Trọng tâm bài học:** Đánh giá học phần bắt buộc và nhóm tự chọn bằng yêu cầu của chương trình áp dụng cho đúng sinh viên, không chỉ bằng tổng tín chỉ đã đạt. **Nguyên tắc cốt lõi:** Mỗi kết quả phải có căn cứ sử dụng và phương án phân bổ không tính trùng theo phiên bản chính sách của cơ sở đào tạo.

## Mục tiêu học tập

Trong quản lý đào tạo, câu hỏi “sinh viên đã học đủ tín chỉ chưa?” chưa đủ để kết luận họ hoàn thành chương trình. Hai sinh viên cùng có 120 tín chỉ tích lũy có thể nhận kết quả khác nhau: một người thiếu học phần bắt buộc, người kia chưa đáp ứng nhánh tự chọn mà chương trình yêu cầu.

Bài học tập trung vào cách phân tích **yêu cầu học phần trong cấu trúc chương trình**, xác định kết quả nào được dùng để đáp ứng yêu cầu nào và giải thích phần còn thiếu. Đây là một phần của nghiệp vụ từ xây dựng chương trình, mở lớp và đăng ký học phần đến quản lý kết quả, công nhận tín chỉ và xét tốt nghiệp. Các kỹ thuật BA nền tảng không được trình bày lại.

Sau bài học, người học có thể:

- Phân biệt học phần bắt buộc, học phần thuộc nhóm tự chọn và học phần học thêm ngoài chương trình.
- Mô tả điều kiện của nhóm tự chọn theo tín chỉ, số học phần, nhóm con và danh mục hợp lệ.
- Đánh giá việc hoàn thành theo chương trình áp dụng cho đúng khóa và đúng sinh viên.
- Xử lý học lại, học phần thay thế, phúc khảo, công nhận tín chỉ và phân bổ kết quả bị trùng giữa các nhóm.
- Tách kết luận về cấu trúc chương trình khỏi điều kiện đăng ký, khả năng còn chỗ và điều kiện tốt nghiệp khác.

**Phạm vi chính sách:** Toàn bộ tên cơ sở, mã học phần và con số minh họa dưới đây là dữ liệu giả định của **Cơ sở Đào tạo Minh Hải, ký hiệu MH**. Chúng không mô tả quy định chung của các trường hoặc quy định pháp luật. Khi áp dụng thực tế, phải thay bằng quyết định chương trình và quy định học vụ của cơ sở đào tạo, có mã phiên bản, phạm vi áp dụng và hiệu lực rõ ràng.

## 2. Các đối tượng không được gộp chung

| Đối tượng | Ý nghĩa trong bài toán | Ví dụ tại MH |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục đào tạo, có mã, phiên bản nội dung và số tín chỉ | DS301, Phân tích dữ liệu, 3 tín chỉ |
| Yêu cầu chương trình | Điều kiện một sinh viên phải đáp ứng trong một phiên bản chương trình | Hoàn thành nhóm TC-CM tối thiểu 9 tín chỉ |
| Nhóm học phần tự chọn | Một yêu cầu lựa chọn từ danh mục xác định, có thể có nhóm con | TC-CM gồm các học phần AI và dữ liệu |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, có lịch, sức chứa và kỳ học | DS301-L02 thuộc kỳ 2027-1 |
| Kỳ học | Khoảng thời gian đào tạo được cơ sở xác định | Kỳ 2027-1 |
| Lần đăng ký | Quan hệ đăng ký của một sinh viên với một lớp học phần, có trạng thái riêng | Đăng ký DS301-L02, sau đó rút học phần |
| Lần thi | Một lần đánh giá theo quy định của học phần và cơ sở | Thi kết thúc học phần lần 1 |
| Kết quả được chấp nhận | Kết quả sau khi áp dụng quy định về thi, điểm, học lại, phúc khảo hoặc công nhận | DS301 được công nhận đạt theo quyết định CN-028 |

Một học phần có thể mở nhiều lớp trong một kỳ hoặc được mở ở nhiều kỳ. Sinh viên có thể có nhiều lần đăng ký và nhiều lần thi liên quan đến cùng học phần. **Không được lấy số lớp đã học, số lần đăng ký hay số lần thi để nhân số tín chỉ hoàn thành.**

Việc một học phần nằm trong danh mục tự chọn cũng không có nghĩa trường sẽ mở lớp cho học phần đó ở mọi kỳ. Cấu trúc chương trình và kế hoạch tổ chức giảng dạy là hai lớp thông tin cần liên kết nhưng không đồng nhất.

## 3. Học phần bắt buộc và yêu cầu tự chọn

### 3.1. Học phần bắt buộc

Học phần bắt buộc là học phần mà chương trình yêu cầu người học hoàn thành, trừ khi có căn cứ thay thế, miễn hoặc công nhận được cơ sở cho phép.

Ví dụ, yêu cầu BB-CSDL của chương trình có thể được đáp ứng bằng:

- Kết quả đạt học phần CSDL đúng phiên bản được chấp nhận.
- Kết quả của học phần thay thế được quyết định có thẩm quyền cho phép.
- Quyết định công nhận tín chỉ quy đổi vào CSDL, với phạm vi đáp ứng yêu cầu đó.

Không được tự suy ra rằng “học phần có tên gần giống” hoặc “học phần nhiều tín chỉ hơn” thì thay thế được. Tương tự, miễn tham gia giảng dạy chưa chắc đồng nghĩa được ghi nhận tín chỉ hoàn thành. Ý nghĩa của từng loại quyết định phải được xác định tại MH hoặc cơ sở thực tế đang phân tích.

### 3.2. Nhóm tự chọn vẫn có thể là một yêu cầu bắt buộc

Sinh viên có quyền chọn thành viên trong nhóm, nhưng nghĩa vụ hoàn thành nhóm vẫn bắt buộc nếu chương trình quy định.

Ví dụ:

> Hoàn thành ít nhất 9 tín chỉ trong danh mục TC-CM, trong đó ít nhất 3 tín chỉ ở nhánh AI và ít nhất 3 tín chỉ ở nhánh dữ liệu.

Sinh viên không nhất thiết phải học mọi học phần trong danh mục. Tuy nhiên, có đủ 9 tín chỉ từ nhánh AI nhưng không có tín chỉ ở nhánh dữ liệu vẫn chưa đạt nhóm.

Cần phân biệt ba ý nghĩa dễ bị trộn:

| Loại | Quyền lựa chọn | Nghĩa vụ hoàn thành |
|---|---|---|
| Học phần bắt buộc | Không tự đổi sang học phần khác | Phải đáp ứng yêu cầu cụ thể hoặc có quyết định hợp lệ |
| Nhóm tự chọn bắt buộc | Chọn trong danh mục và giới hạn của nhóm | Phải đạt điều kiện của nhóm |
| Học phần học thêm | Có thể học nếu được phép đăng ký | Không tự động làm giảm phần thiếu của chương trình |

“Tự chọn tự do” cũng cần có định nghĩa của cơ sở. Nó có thể là lựa chọn trong một danh mục rộng đã phê duyệt, không nhất thiết là bất kỳ học phần nào trong toàn trường.

### 3.3. Phân loại phụ thuộc vị trí trong chương trình

Tính bắt buộc hoặc tự chọn nên gắn với **quan hệ giữa học phần và yêu cầu chương trình**, không chỉ gắn cố định vào danh mục học phần.

DS301 có thể là học phần bắt buộc của ngành A, thành viên nhóm tự chọn của ngành B và không thuộc chương trình ngành C. Cùng một mã học phần không đủ để kết luận nó có vai trò gì đối với một sinh viên cụ thể.

## 4. Mô tả đủ điều kiện của nhóm tự chọn

Câu mô tả “chọn 3 môn” thường thiếu dữ kiện để tính tự động. Người phân tích phải xác định rõ các chiều sau.

| Chiều điều kiện | Nội dung cần làm rõ | Ví dụ minh họa |
|---|---|---|
| Đơn vị đo | Tín chỉ, số học phần hoặc đồng thời cả hai | Tối thiểu 9 tín chỉ và tối thiểu 3 học phần |
| Cận yêu cầu | Tối thiểu, tối đa hay chính xác | Ít nhất 9 khác với đúng 9 |
| Danh mục | Mã và phiên bản học phần được chấp nhận | DS301 phiên bản 2026 hoặc bản thay thế được phê duyệt |
| Nhóm con | Có phải đạt từng nhánh không | Ít nhất 3 tín chỉ AI và 3 tín chỉ dữ liệu |
| Quan hệ nhóm | Phải đạt tất cả hay chọn một nhánh | Đạt cả AI và dữ liệu khác với chọn AI hoặc dữ liệu |
| Điều kiện đạt | Loại kết quả, điểm hoặc quyết định nào được dùng | Điểm cuối cùng đạt; công nhận tín chỉ đã duyệt |
| Tính trùng | Một kết quả có thể phân bổ vào những đâu | Không dùng cùng 3 tín chỉ cho hai nhóm ngang cấp |
| Tín chỉ vượt | Phần vượt được xử lý thế nào | Lưu kết quả nhưng chỉ phân bổ phần cần cho cấu trúc đang xét |
| Thay thế | Có chấp nhận kết quả ngoài danh mục gốc không | Chỉ theo bảng thay thế có hiệu lực |
| Thời điểm | Danh mục và chính sách nào có hiệu lực | Theo chương trình khóa K2026 và chính sách áp dụng cho khóa |

Nếu mỗi học phần đều 3 tín chỉ, “3 học phần” và “9 tín chỉ” có vẻ tương đương. Khi danh mục có học phần 2, 3 và 4 tín chỉ, chúng không còn tương đương. Không tự đổi đơn vị để tiện xử lý.

Một học phần 4 tín chỉ cũng không mặc nhiên được tách thành các phần 1, 2 hoặc 3 tín chỉ để lấp nhiều yêu cầu. Việc tách hoặc quy đổi phải có quy tắc riêng. Nếu nhóm yêu cầu chính xác một tổng tín chỉ, cần kiểm tra xem danh mục có tổ hợp hợp lệ hay không ngay lúc phê duyệt chương trình.

### Phân biệt cộng dồn theo tầng với tính trùng

Một học phần đã phân bổ vào nhánh AI có thể đồng thời góp vào tổng của nhóm cha TC-CM. Đây là tổng hợp cùng một kết quả theo tầng.

Ngược lại, dùng cùng 3 tín chỉ để vừa đáp ứng nhóm TC-CM vừa đáp ứng nhóm TC-TD ngang cấp, rồi ghi tổng chương trình tăng thêm 6 tín chỉ, là tính trùng nếu chính sách không cho phép.

Tương tự, nếu một học phần nằm trong cả hai danh mục nhánh AI và dữ liệu, việc nó có được dùng làm bằng chứng cho cả hai điều kiện nhánh hay phải chọn một nhánh là một **quy tắc phải khai báo**, không phải kết luận suy ra từ việc tên học phần xuất hiện hai lần.

## 5. Chốt chương trình và chính sách trước khi tính

### 5.1. Các lớp phiên bản cần truy vết

Một lần đánh giá phải xác định được ít nhất:

1. **Cơ sở đào tạo:** MH, đơn vị ban hành và phạm vi quyền quyết định.
2. **Chương trình:** ngành, trình độ, hình thức đào tạo hoặc phạm vi khác có liên quan.
3. **Phiên bản chương trình:** danh mục bắt buộc, nhóm tự chọn và cấu trúc yêu cầu.
4. **Khóa áp dụng:** khóa tuyển sinh hoặc đối tượng chuyển tiếp được quyết định áp dụng.
5. **Chương trình gắn với sinh viên:** bao gồm chuyển ngành, bảo lưu rồi quay lại hoặc điều chỉnh được duyệt.
6. **Phiên bản chính sách học vụ:** cách chấp nhận kết quả, học lại, phúc khảo, công nhận và chống tính trùng.
7. **Quyết định cá biệt:** thay thế, công nhận hoặc ngoại lệ có thẩm quyền.
8. **Mốc đánh giá và dữ liệu kết quả:** lần đánh giá dùng những quyết định đã có hiệu lực nào.

Không mặc định rằng phiên bản mới nhất trên hệ thống là phiên bản phải dùng cho mọi sinh viên. Ngược lại, cũng không mặc định mọi quy định đều bị đóng băng theo năm nhập học. Có chính sách áp dụng theo khóa, có thay đổi áp dụng từ một thời điểm cho nhiều khóa, có quy định chuyển tiếp. Cần đọc đúng phạm vi trong quyết định của cơ sở.

### 5.2. Ví dụ thay đổi danh mục

Giả sử MH ban hành:

- CT-CNTT-K2026-v1: DS302 được chọn cho TC-CM hoặc TC-TD theo quy tắc chống tính trùng.
- CT-CNTT-K2027-v1: DS302 chỉ thuộc TC-CM.
- HV-MH-2026.1: chính sách học vụ dùng cho tình huống trong bài.
- Một quyết định chuyển tiếp, nếu có, phải xác định rõ sinh viên K2026 nào chuyển sang cấu trúc mới và cách bảo toàn kết quả cũ.

Sinh viên K2026 không tự mất quyền dùng DS302 cho TC-TD chỉ vì màn hình danh mục hiện đang hiển thị chương trình K2027. Mọi thay đổi ràng buộc chương trình cần có căn cứ, phạm vi và lịch sử áp dụng.

## 6. Tình huống xuyên suốt: một phần cấu trúc chương trình tại MH

Để tập trung vào bắt buộc và tự chọn, bài chỉ xét **một phần chương trình gồm 25 tín chỉ**, không phải toàn bộ điều kiện tốt nghiệp.

Bối cảnh:

- Cơ sở: MH, dữ liệu giả định.
- Chương trình: CT-CNTT-K2026-v1, áp dụng cho khóa K2026.
- Chính sách: HV-MH-2026.1, giả định được phê duyệt và có hiệu lực với đối tượng này.
- Kết quả học tại MH được dùng khi điểm học phần cuối cùng đã được xác nhận và đạt từ 5,0/10.
- Kết quả công nhận chỉ được dùng khi quyết định có hiệu lực và nêu rõ yêu cầu đích.
- Một học phần đã hoàn thành chỉ được tính tín chỉ một lần trong phần cấu trúc này, kể cả khi học lại.
- Không tách tín chỉ của một học phần để phân bổ nhiều nhóm.
- Một kết quả chỉ được chọn một nhóm ngang cấp; trong TC-CM, nó chỉ làm bằng chứng cho một nhánh con. Tín chỉ nhánh vẫn được cộng vào tổng TC-CM.

### 6.1. Khối bắt buộc

| Mã yêu cầu | Học phần | Tín chỉ yêu cầu |
|---|---|---:|
| BB-NMLT | NMLT, Nhập môn lập trình | 3 |
| BB-CTDL | CTDL, Cấu trúc dữ liệu | 4 |
| BB-CSDL | CSDL, Cơ sở dữ liệu | 3 |
| BB-CNPM | CNPM, Công nghệ phần mềm | 3 |
| **Tổng** | **Phải đạt cả bốn yêu cầu** | **13** |

### 6.2. Hai nhóm tự chọn ngang cấp

| Nhóm | Điều kiện hoàn thành | Danh mục |
|---|---|---|
| TC-CM, tự chọn chuyên môn | Ít nhất 9 tín chỉ; trong đó ít nhất 3 tín chỉ AI và ít nhất 3 tín chỉ dữ liệu | AI301, AI302, DS301, DS302 |
| TC-TD, tự chọn tự do theo danh mục | Ít nhất 3 tín chỉ | UX301, EN301, DS302 |

Mỗi học phần tự chọn trong ví dụ có 3 tín chỉ.

Trong TC-CM:

- Nhánh AI chấp nhận AI301, AI302 hoặc DS302.
- Nhánh dữ liệu chấp nhận DS301 hoặc DS302.
- Một học phần còn lại có thể đóng góp vào tổng 9 tín chỉ, dù hai mức tối thiểu nhánh đã đủ.
- DS302 xuất hiện ở nhiều vị trí nhưng không được nhân tín chỉ. Nếu dùng DS302 cho TC-TD, kết quả đó không còn khả dụng cho TC-CM trong cùng phương án phân bổ.

Điều kiện của phần cấu trúc đang xét là: **đạt bốn yêu cầu bắt buộc, đạt TC-CM và đạt TC-TD, không tính trùng**. Tổng tối thiểu là 13 + 9 + 3 = 25 tín chỉ hợp lệ.

## 7. Đánh giá từ kết quả đến yêu cầu

### 7.1. Không tính trực tiếp từ danh sách điểm thô

Quy trình đánh giá nên đi theo chuỗi:

**Chương trình áp dụng → kết quả đủ điều kiện → chuẩn hóa học lại/công nhận → đối chiếu bắt buộc → phân bổ tự chọn → giải thích kết quả.**

```mermaid
flowchart TD
    A["Chốt cơ sở, khóa và chương trình áp dụng"] --> B["Chốt chính sách và mốc đánh giá"]
    B --> C["Lọc kết quả cuối cùng và quyết định có hiệu lực"]
    C --> D["Chuẩn hóa học lại, công nhận và thay thế"]
    D --> E["Đối chiếu từng yêu cầu bắt buộc"]
    E --> F["Tìm phân bổ tự chọn không tính trùng"]
    F --> G{"Tất cả yêu cầu trong phạm vi đều đạt?"}
    G -->|Có| H["Kết luận hoàn thành phần cấu trúc"]
    G -->|Không| I["Nêu yêu cầu thiếu và lý do"]
    H --> J["Lưu kết luận, phân bổ và bằng chứng"]
    I --> J
```

Sơ đồ chỉ đánh giá cấu trúc chương trình; kiểm tra lớp mở, tiên quyết, lịch và sức chứa vẫn là nghiệp vụ đăng ký riêng. Nếu chưa tìm được phương án phân bổ, cần phân biệt thiếu kết quả thật với việc chọn nhầm vị trí cho một kết quả linh hoạt như DS302.

Các bước nghiệp vụ:

1. Xác nhận sinh viên thuộc CT-CNTT-K2026-v1 và xác định chính sách, quyết định cá biệt có hiệu lực.
2. Lấy kết quả cuối cùng đủ điều kiện tại mốc đánh giá; tách các kết quả đang học, đã rút, chưa xác nhận hoặc đang chờ quyết định.
3. Áp dụng quy tắc học lại, công nhận, thay thế và tương đương để xác định từng đơn vị kết quả được phép sử dụng.
4. Đối chiếu từng học phần bắt buộc. Thiếu BB-CSDL phải báo đúng yêu cầu này, không chỉ báo “thiếu 3 tín chỉ”.
5. Xác định tất cả vị trí hợp lệ mà mỗi kết quả tự chọn có thể đáp ứng.
6. Tìm phương án phân bổ đồng thời thỏa tổng nhóm, nhóm con và quy tắc không tính trùng.
7. Trả kết luận, phương án phân bổ, phần thiếu và những kết quả chưa được dùng kèm lý do.
8. Lưu căn cứ của lần đánh giá để có thể giải thích khi điểm hoặc chính sách thay đổi.

Quy tắc chọn điểm để tính trung bình và quy tắc chọn kết quả để công nhận tín chỉ là hai vấn đề riêng. Một kết quả công nhận có thể đáp ứng yêu cầu chương trình nhưng không được đưa vào điểm trung bình nếu chính sách quy định như vậy.

### 7.2. Dữ liệu đầu ra cần giải thích được

| Nội dung | Ví dụ |
|---|---|
| Căn cứ áp dụng | CT-CNTT-K2026-v1; HV-MH-2026.1 |
| Mốc dữ liệu | Lần đánh giá DG-014, dùng các kết quả đã xác nhận trước mốc chốt |
| Bắt buộc đã đạt | BB-NMLT, BB-CTDL, BB-CSDL, BB-CNPM |
| Phân bổ tự chọn | AI301 vào AI; DS301 vào dữ liệu; DS302 bổ sung tổng TC-CM |
| Phần thiếu | TC-TD thiếu 3 tín chỉ |
| Kết quả chưa được tính | EN301 đang học, chưa có kết quả cuối cùng |
| Căn cứ ngoại lệ | Mã quyết định công nhận hoặc thay thế, nếu có |
| Kết luận có phạm vi | Chưa hoàn thành phần cấu trúc 25 tín chỉ đang xét |

Một thông báo “chưa đủ điều kiện” không chỉ ra chỗ thiếu sẽ gây khó cho cả sinh viên và cán bộ đào tạo. Cần cho thấy thiếu do chưa đạt điểm, sai danh mục, thiếu nhánh hay do kết quả đã phân bổ sang nhóm khác.

### 7.3. Không dùng cách phân bổ tham lam gây thiếu giả

Giả sử sinh viên đã đạt AI301, AI302, DS301 và DS302, tổng cộng 12 tín chỉ tự chọn.

Một phương án không tốt:

- TC-CM nhận AI301, AI302, DS302, đủ 9 tín chỉ.
- DS301 còn lại không thuộc TC-TD.
- Hệ thống báo thiếu TC-TD.

Tuy nhiên, có phương án hợp lệ:

| Kết quả | Phân bổ | Đóng góp |
|---|---|---|
| AI301 | TC-CM, nhánh AI | 3 tín chỉ |
| DS301 | TC-CM, nhánh dữ liệu | 3 tín chỉ |
| AI302 | TC-CM, phần còn lại | 3 tín chỉ |
| DS302 | TC-TD | 3 tín chỉ |

Như vậy, hai nhóm đều đạt. Kết quả đánh giá phải dựa trên khả năng đáp ứng đồng thời các yêu cầu, không chỉ dựa vào thứ tự đọc danh sách điểm.

Nếu cơ sở cho phép sinh viên tự chốt phân bổ và hạn chế thay đổi sau khi xét, cần mô tả thêm quyền sửa, trạng thái chốt và cách xử lý khi kết quả bị thu hồi. Không tự bổ sung điều kiện này vào ví dụ MH khi chưa có chính sách.

## 8. Hai hồ sơ minh họa độc lập

### 8.1. Có đủ tín chỉ chuyên môn nhưng thiếu nhóm tự do

Sinh viên MH26017 có:

- Bốn học phần bắt buộc đều đạt: 13 tín chỉ.
- AI301, DS301 và DS302 đều đạt: 9 tín chỉ.
- Chưa có kết quả đạt UX301 hoặc EN301.
- Không có quyết định ngoại lệ.

Phương án phân bổ khả thi nhất vẫn chưa làm hai nhóm cùng đạt:

- Dùng cả AI301, DS301, DS302 cho TC-CM thì TC-CM đủ 9, TC-TD thiếu 3.
- Chuyển DS302 sang TC-TD thì TC-TD đủ 3, TC-CM chỉ còn 6 và thiếu 3.
- Không được ghi DS302 ở cả hai nhóm để tuyên bố đã có 25 tín chỉ.

Kết luận: Có 22 tín chỉ không trùng đủ điều kiện trong phần chương trình này, nhưng chưa hoàn thành cấu trúc. Cán bộ tư vấn có thể đưa ra hai hướng học bổ sung, tùy lớp được mở và điều kiện đăng ký:

1. Đạt UX301 hoặc EN301 rồi giữ ba học phần hiện có ở TC-CM.
2. Đạt thêm AI302 cho TC-CM rồi phân bổ DS302 sang TC-TD.

Đây là các phương án về chương trình, chưa phải cam kết được đăng ký.

Nếu sinh viên sau đó đạt EN301 theo đúng chính sách, TC-CM nhận 9 tín chỉ hiện có và TC-TD nhận EN301 3 tín chỉ. Phần cấu trúc 25 tín chỉ hoàn thành.

### 8.2. Đủ tổng nhưng thiếu học phần bắt buộc

Một sinh viên khác có:

- NMLT, CTDL, CNPM đều đạt: 10 tín chỉ.
- CSDL chưa đạt.
- AI301, AI302, DS301, DS302 và UX301 đều đạt: 15 tín chỉ tự chọn.

Tổng số tín chỉ đạt là 25. Dù vậy, BB-CSDL còn thiếu 3 tín chỉ. Tín chỉ tự chọn dư không được tự đổi thành CSDL.

Có thể phân bổ 9 tín chỉ cho TC-CM và 3 cho TC-TD; 3 tín chỉ còn lại là kết quả vượt nhu cầu của phần cấu trúc này. Hồ sơ vẫn chưa hoàn thành vì BB-CSDL chưa được đáp ứng.

Hai hồ sơ minh họa là hai ca độc lập, không cộng dồn kết quả của chúng.

## 9. Các biến động học vụ ảnh hưởng đến cách tính

### 9.1. Học lại và học phần tự chọn không đạt

Nếu DS301 không đạt ở lần đăng ký thứ nhất rồi đạt ở lần đăng ký thứ hai:

- Giữ lịch sử hai lần đăng ký và các lần thi theo chính sách.
- Sau khi áp dụng quy định kết quả, chỉ có 3 tín chỉ DS301 được dùng cho cấu trúc.
- Không cộng 3 tín chỉ cho mỗi lần đăng ký hoặc mỗi lần thi.
- Việc chọn điểm tính trung bình phải theo quy định riêng của HV-MH-2026.1, không suy ra từ quy tắc tín chỉ.

Nếu AI301 không đạt nhưng sinh viên đã đạt đủ nhóm bằng AI302, DS301 và DS302, điều kiện nhóm có thể đạt theo cấu trúc đã nêu. Tuy nhiên, việc sinh viên có nghĩa vụ học lại AI301 vì đăng ký trước đó hay không là câu hỏi chính sách khác. Bài này không giả định cứ tự chọn không đạt thì được bỏ mọi nghĩa vụ liên quan.

Với học phần bắt buộc, không được lấy việc đạt một học phần tự chọn bất kỳ để xóa phần thiếu. Chỉ kết quả hoặc quyết định đáp ứng đúng BB tương ứng mới được dùng.

### 9.2. Phúc khảo

Tình huống riêng tại MH:

- DS301 có điểm cuối cùng đã xác nhận là 4,5.
- Sinh viên nộp đơn phúc khảo.
- Theo HV-MH-2026.1 trong ví dụ này, khi chưa có quyết định thay đổi có hiệu lực, kết quả 4,5 vẫn là kết quả được dùng để đánh giá.
- Khi quyết định nâng điểm cuối cùng lên 5,5 có hiệu lực, DS301 trở thành kết quả đạt và hệ thống phải tính lại các yêu cầu liên quan.

Không cộng cả kết quả trước và sau phúc khảo. Cần giữ liên kết điều chỉnh, quyết định và thời điểm hiệu lực để tái hiện được tại sao lần đánh giá trước thiếu còn lần sau đủ.

Nếu quyết định phúc khảo đến sau mốc chốt một đợt xét, phải xác định chính sách về xét bổ sung hoặc mở lại hồ sơ. Không tự áp dụng kết quả mới vào một quyết định đã chốt mà không có quy trình cho phép.

### 9.3. Công nhận tín chỉ

Giả sử một học phần ngoài MH có 4 tín chỉ được quyết định CN-028 công nhận tương đương DS301 **3 tín chỉ** trong CT-CNTT-K2026-v1.

Khi đó:

- Lưu bằng chứng nguồn 4 tín chỉ và quyết định công nhận.
- Dùng 3 tín chỉ ở yêu cầu đích theo quyết định, không tự chuyển thành 4 tín chỉ TC-CM.
- Không đồng thời cộng học phần nguồn và DS301 như hai kết quả độc lập.
- Kiểm tra quyết định cho phép đáp ứng nhánh dữ liệu, đáp ứng điều kiện tiên quyết và tham gia điểm trung bình đến đâu. Các phạm vi này không mặc nhiên giống nhau.
- Nếu quyết định bị thu hồi hoặc sửa, phải đánh giá lại những nhóm và điều kiện đã dựa trên nó.

Kết quả “đã nộp hồ sơ công nhận” không phải kết quả “đã được công nhận”.

### 9.4. Học phần thay thế hoặc ngừng mở lớp

Nếu CSDL cũ ngừng tổ chức, cơ sở có thể ban hành bảng thay thế. Quy tắc cần nêu rõ:

- Thay thế một-một, nhiều-một hay phải hoàn thành một tổ hợp.
- Tín chỉ được ghi nhận tại yêu cầu đích.
- Khóa và chương trình được áp dụng.
- Điều kiện về kết quả, thời điểm hoàn thành hoặc quyết định phê duyệt.
- Cách xử lý sinh viên đã đạt một phần tổ hợp.

Một học phần mới có số tín chỉ tương đương không đủ làm căn cứ thay thế. Việc trường chưa mở được lớp bắt buộc là vấn đề kế hoạch giảng dạy cần xử lý; nó không tự chuyển học phần đó thành tự chọn.

### 9.5. Rút, hủy và kết quả đang học

Trạng thái đăng ký, kết quả học và phân bổ chương trình cần được tách biệt:

| Tình trạng | Có coi là đã hoàn thành yêu cầu không? |
|---|---|
| Đăng ký thành công, chưa học xong | Chưa |
| Trong danh sách chờ | Chưa |
| Rút hoặc hủy trước khi có kết quả đủ điều kiện | Không có tín chỉ hoàn thành từ đăng ký đó |
| Đã thi nhưng điểm chưa xác nhận | Chưa theo chính sách ví dụ MH |
| Kết quả đạt cuối cùng hợp lệ | Có thể dùng nếu đúng danh mục và phân bổ |
| Công nhận đã phê duyệt, có hiệu lực | Theo phạm vi quyết định |
| Điểm đã bị thay thế hoặc quyết định đã bị thu hồi | Không dùng như kết quả hiện hành độc lập |

Hệ thống có thể hiển thị “dự kiến hoàn thành nếu đạt các học phần đang học”, nhưng phải tách khỏi kết luận hoàn thành đã xác nhận.

## 10. Liên kết với mở lớp và đăng ký học phần

Cấu trúc chương trình giúp trả lời học phần nào có thể làm giảm phần thiếu. Khả năng đăng ký còn phải kiểm tra điều kiện tổ chức đào tạo tại đúng kỳ.

Trong tình huống MH, giả định thêm các quy tắc đăng ký của HV-MH-2026.1:

- AI301 cần CTDL đã đạt trước thời điểm kiểm tra.
- DS301 cần CSDL đã đạt; quyết định công nhận chỉ thỏa điều kiện này nếu được ghi rõ.
- Không cho phép hai đăng ký chính thức có lịch học giao nhau.
- Trạng thái danh sách chờ không chiếm suất chính thức; khi chuyển sang chính thức phải kiểm tra lại điều kiện.

### 10.1. Đúng nhóm nhưng thiếu tiên quyết

AI301 thuộc TC-CM không có nghĩa mọi sinh viên thiếu TC-CM đều được đăng ký AI301. Nếu CTDL chưa đạt, hệ thống phải báo thiếu tiên quyết dù học phần có ích cho cấu trúc.

Thông báo nên tách hai ý: “AI301 có thể đáp ứng nhánh AI” và “hiện chưa đủ điều kiện đăng ký vì CTDL chưa đạt”.

### 10.2. Trùng lịch giữa hai lớp học phần

Hai học phần không trùng nhau về nội dung vẫn có thể có lớp trùng lịch. Ví dụ trong kỳ 2027-1:

- AI301-L01: thứ Hai, 07:00–09:00.
- DS301-L02: thứ Hai, 08:00–10:00.

Theo quy tắc MH đã nêu, không thể xác nhận đồng thời cả hai lớp này. Nếu có lớp AI301-L03 ở lịch khác, cần kiểm tra lớp cụ thể đó. Không đánh dấu hai học phần “luôn xung đột” chỉ vì một cặp lớp trùng lịch.

### 10.3. Tranh suất cuối

Hai sinh viên cùng chọn DS301-L02 khi lớp chỉ còn một chỗ. Cả hai có thể đều đúng chương trình, đủ tiên quyết và không trùng lịch. Hệ thống vẫn chỉ được xác nhận một người cho suất đó.

Quy tắc nghiệp vụ cần xác định:

- Thời điểm nào một yêu cầu được coi là chiếm chỗ.
- Thứ tự hoặc mức ưu tiên nhận suất theo chính sách của cơ sở.
- Cách xử lý yêu cầu gửi lặp và việc trả lại chỗ khi hủy.
- Người không có suất bị từ chối hay được đưa vào danh sách chờ.

Đánh giá chương trình không thể dùng để hợp thức hóa việc vượt sức chứa. Việc sinh viên thiếu học phần bắt buộc có tạo ưu tiên hay không cũng phải được quy định, không tự suy ra.

### 10.4. Danh sách chờ và việc kiểm tra lại

Một sinh viên vào danh sách chờ DS301-L02 khi đủ điều kiện. Trong lúc chờ, họ có thể đăng ký lớp khác gây trùng lịch, thay đổi tình trạng học vụ hoặc đã lấy được một lớp DS301 khác.

Khi có chỗ, phải kiểm tra lại điều kiện theo chính sách hiệu lực tại bước xác nhận. Không biến trạng thái chờ thành kết quả đã học, và không tính 3 tín chỉ DS301 vào phần đã hoàn thành chỉ vì sinh viên đứng đầu hàng chờ.

Nếu chính sách có giữ chỗ có thời hạn hoặc yêu cầu sinh viên xác nhận, cần mô tả trạng thái và thời hạn đó riêng. Bài không giả định MH luôn dùng một cơ chế cụ thể.

## 11. Các thông tin nghiệp vụ cần có

Không cần ép một mô hình dữ liệu vật lý duy nhất, nhưng phải biểu diễn được các thông tin sau:

| Nhóm thông tin | Thành phần thiết yếu |
|---|---|
| Chương trình áp dụng | Cơ sở, mã chương trình, phiên bản, khóa/đối tượng, căn cứ gắn với sinh viên |
| Yêu cầu bắt buộc | Mã yêu cầu, học phần/phiên bản được chấp nhận, tín chỉ, căn cứ thay thế |
| Nhóm tự chọn | Mã nhóm, nhóm cha, quan hệ giữa các nhánh, cận tín chỉ/số học phần |
| Thành viên nhóm | Học phần/phiên bản, phạm vi áp dụng, hiệu lực, nhánh được đáp ứng |
| Kết quả học tập | Sinh viên, học phần, lần đăng ký, kết quả cuối cùng, trạng thái, lịch sử điều chỉnh |
| Thi và phúc khảo | Lần thi, quyết định điều chỉnh, liên kết kết quả bị thay thế |
| Công nhận/thay thế | Nguồn, yêu cầu đích, tín chỉ được nhận, phạm vi sử dụng, người có thẩm quyền |
| Phân bổ | Kết quả nào đáp ứng yêu cầu nào, số tín chỉ hợp lệ, căn cứ không tính trùng |
| Lần đánh giá | Mốc dữ liệu, phiên bản chính sách, phương án phân bổ, kết luận, phần thiếu và giải thích |

Những câu hỏi cần chốt với đơn vị đào tạo:

- Một học phần có thể thuộc nhiều nhóm ở bước lập chương trình, nhưng có thể được dùng đồng thời ở bước xét hay không?
- Nhóm có mức tối thiểu tín chỉ, số học phần hay cả hai? Phần vượt được hiển thị và sử dụng thế nào?
- Sinh viên chọn một chuyên hướng rồi bị ràng buộc theo chuyên hướng, hay được phối hợp các nhánh?
- Khi điểm thay đổi, hệ thống tự tính lại hay phải mở một đợt đánh giá mới?
- Quyết định công nhận đáp ứng cấu trúc, tiên quyết và điểm trung bình khác nhau ra sao?
- Ai có quyền phê duyệt ngoại lệ, ngoại lệ áp dụng cho một sinh viên hay cả một khóa?
- Mốc chốt nào quyết định kết quả được dùng trong một đợt xét?
- Khi chuyển ngành hoặc đổi chương trình, cần giữ phương án phân bổ cũ để giải thích những quyết định trước đó thế nào?

Một ngoại lệ không nên chỉ tồn tại dưới dạng cán bộ sửa trạng thái “đã đạt”. Cần có quyết định và phạm vi để các lần đánh giá sau không vô tình làm mất hoặc mở rộng ngoại lệ.

## 12. Ca kiểm chứng nghiệp vụ

Các ca dưới đây dùng chương trình và chính sách MH đã định nghĩa. Những điều kiện không nhắc đến được giả định đã thỏa; mỗi dòng là một ca độc lập.

| Ca | Dữ kiện | Kết quả mong đợi |
|---|---|---|
| Đủ cả cấu trúc | BB đủ 13; AI301, DS301, DS302 và EN301 đều đạt | TC-CM 9, TC-TD 3; hoàn thành phần cấu trúc 25 tín chỉ |
| Đủ tổng nhưng thiếu BB | BB thiếu CSDL; tự chọn đạt 15 | Không hoàn thành; nêu BB-CSDL thiếu 3, không bù bằng tự chọn dư |
| Thiếu nhánh dữ liệu | Dùng AI301 và AI302 cho TC-CM; DS302 được phân bổ TC-TD | TC-CM chưa đạt cả tổng lẫn nhánh dữ liệu; không dùng lại DS302 |
| Một học phần có nhiều vị trí | Chỉ đạt AI301, DS301, DS302 ở tự chọn | Không thể làm cả TC-CM và TC-TD cùng đủ |
| Cần đổi phương án phân bổ | Đạt AI301, AI302, DS301, DS302 | Có phương án đạt hai nhóm, với DS302 vào TC-TD |
| Học lại cùng học phần | DS301 có một lần không đạt, một lần đạt | Tín chỉ DS301 tối đa được dùng trong cấu trúc này là 3 |
| Phúc khảo chưa có quyết định | DS301 đang có kết quả cuối 4,5 và đơn phúc khảo đang xử lý | Chưa tính DS301 là đạt |
| Phúc khảo đã có hiệu lực | Điểm DS301 được đổi thành 5,5 bằng quyết định có hiệu lực | Tính lại các yêu cầu liên quan, không cộng hai kết quả |
| Công nhận khác số tín chỉ nguồn | Học phần nguồn 4 tín chỉ được công nhận thành DS301 3 tín chỉ | Dùng 3 tín chỉ đích, không cộng thêm 4 tín chỉ nguồn |
| Khác khóa áp dụng | Sinh viên K2026 dùng DS302 cho TC-TD; danh mục K2027 không còn cho phép | Đánh giá theo chương trình ràng buộc K2026, trừ khi có quyết định chuyển tiếp |
| Đúng nhóm, thiếu tiên quyết | Đăng ký AI301 khi CTDL chưa đạt | Không xác nhận đăng ký theo chính sách ví dụ |
| Trùng lịch | Xin đồng thời AI301-L01 và DS301-L02 có lịch giao nhau | Không xác nhận đồng thời hai đăng ký chính thức |
| Hai người tranh một chỗ | Hai yêu cầu hợp lệ cho một suất còn lại | Không quá một đăng ký được xác nhận cho suất đó |
| Đang chờ thì phát sinh xung đột | Sinh viên được gọi từ danh sách chờ nhưng đã có lớp trùng lịch | Kiểm tra lại; chưa xác nhận nếu xung đột chưa được xử lý |
| Chỉ có kế hoạch dự kiến | Đã đăng ký EN301, chưa có kết quả | Không dùng EN301 để kết luận hoàn thành đã xác nhận |

Không biến bảng này thành quy định mặc định cho mọi cơ sở. Nếu chính sách thực tế khác, phải đổi cả điều kiện ca và kết quả mong đợi theo cùng một phiên bản.

## Sản phẩm mẫu: đánh giá hồ sơ MH26042

### Đầu vào và yêu cầu đánh giá

Vẫn dùng CT-CNTT-K2026-v1 và HV-MH-2026.1 của MH.

Sinh viên MH26042 có:

| Học phần hoặc hồ sơ | Dữ kiện |
|---|---|
| NMLT | Lần đăng ký đầu không đạt, lần sau có kết quả cuối cùng đạt |
| CTDL | Đạt |
| CSDL | Đạt |
| CNPM | Kết quả cuối cùng hiện hành 4,5; đang chờ phúc khảo |
| AI301 | Đạt |
| AI302 | Đạt |
| DS301 | Quyết định công nhận CN-042 đã có hiệu lực, quy đổi 3 tín chỉ vào DS301 và được phép đáp ứng nhánh dữ liệu |
| DS302 | Đạt |
| UX301, EN301 | Chưa có kết quả đạt |

Yêu cầu:

1. Xác định phần bắt buộc đã đạt, còn thiếu và số tín chỉ được dùng.
2. Tìm một phương án hoàn thành hai nhóm tự chọn, không tính trùng.
3. Kết luận sinh viên đã hoàn thành phần cấu trúc 25 tín chỉ hay chưa.
4. Nếu phúc khảo CNPM tạo kết quả cuối cùng 5,5 có hiệu lực trước mốc chốt xét, kết luận nào thay đổi?
5. Nêu hai việc không được suy ra chỉ từ kết luận hoàn thành phần cấu trúc này.

Đầu ra phải đủ cho cán bộ đào tạo giải thích kết luận hiện tại và tái hiện sự thay đổi khi phúc khảo có hiệu lực. Đây là một hồ sơ mẫu đầu-cuối, không cộng dữ kiện của hai hồ sơ ở mục 8 vào hồ sơ này.

### Kết quả đầu ra hoàn chỉnh

**1. Khối bắt buộc:** NMLT 3 + CTDL 4 + CSDL 3 = 10 tín chỉ đã đáp ứng. NMLT không được tính hai lần. CNPM hiện chưa đạt, nên BB-CNPM thiếu 3 tín chỉ. Đơn phúc khảo chưa thay kết quả hiện hành.

**2. Tự chọn:** Có thể phân bổ AI301 vào nhánh AI, DS301 được công nhận vào nhánh dữ liệu và AI302 vào phần còn lại của TC-CM, tổng 9 tín chỉ. DS302 được phân bổ riêng vào TC-TD, đạt 3 tín chỉ. Quyết định CN-042 trong đề đã đủ phạm vi dùng cho nhánh dữ liệu.

**3. Kết luận hiện tại:** Có 10 tín chỉ bắt buộc và 12 tín chỉ tự chọn đáp ứng, tổng 22 tín chỉ không trùng. Chưa hoàn thành vì thiếu BB-CNPM. Hai nhóm tự chọn đã đạt.

**4. Sau quyết định phúc khảo:** Nếu CNPM 5,5 trở thành kết quả cuối cùng có hiệu lực trước mốc chốt theo đề, BB-CNPM được đáp ứng thêm 3 tín chỉ. Tổng phần cấu trúc là 25 và tất cả yêu cầu trong phạm vi bài đã đạt. Cần lưu lần đánh giá mới và căn cứ thay đổi, không cộng CNPM trước và sau phúc khảo.

**5. Giới hạn kết luận:** Chưa thể kết luận sinh viên đã đủ mọi điều kiện tốt nghiệp, vì bài không xét toàn bộ chương trình, học phí hoặc các nghĩa vụ khác. Cũng không thể suy ra sinh viên được đăng ký bất kỳ lớp tiếp theo nào; đăng ký còn phụ thuộc tiên quyết, lịch, sức chứa và chính sách học vụ tại thời điểm đó.

Phiếu kết quả bàn giao cho cán bộ đào tạo:

| Trường | Lần đánh giá DG-042-A | Lần đánh giá DG-042-B sau phúc khảo |
|---|---|---|
| Sinh viên và phạm vi | MH26042; phần cấu trúc 25 tín chỉ | Giữ nguyên sinh viên và phạm vi |
| Căn cứ | MH; K2026; CT-CNTT-K2026-v1; HV-MH-2026.1 | Cùng phiên bản chương trình và chính sách |
| Mốc dữ liệu | Trước quyết định phúc khảo CNPM có hiệu lực | Sau quyết định phúc khảo có hiệu lực, trước mốc chốt xét theo đề |
| Bắt buộc | BB-NMLT 3, BB-CTDL 4, BB-CSDL 3; thiếu BB-CNPM 3 | Đạt cả bốn yêu cầu, 13 tín chỉ |
| TC-CM | AI301 → AI; DS301 theo CN-042 → dữ liệu; AI302 → phần còn lại; tổng 9 | Không đổi; tổng 9 |
| TC-TD | DS302 → TC-TD; tổng 3 | Không đổi; tổng 3 |
| Tổng tín chỉ được phân bổ không trùng | 22 | 25 |
| Kết luận | Chưa hoàn thành; thiếu BB-CNPM | Hoàn thành phần cấu trúc đang xét |
| Giải thích thay đổi | CNPM 4,5 là kết quả hiện hành; đơn phúc khảo chưa tạo tín chỉ | CNPM 5,5 thay kết quả cũ; không cộng cả hai phiên bản điểm |

Khi dùng phiếu trong hệ thống thực, phải lưu mã quyết định phúc khảo và dấu thời gian có hiệu lực lấy từ hồ sơ thật; đề chỉ cho điều kiện trước/sau nên không tự đặt số quyết định hoặc ngày tháng.

Ba tiêu chí nghiệm thu kết quả mẫu:

- **Cho trước** dữ liệu tại DG-042-A, **khi** đánh giá MH26042, **thì** trả thiếu đúng BB-CNPM 3 tín chỉ, không báo thiếu tự chọn và không kết luận đủ tốt nghiệp.
- **Cho trước** CN-042 có hiệu lực và đủ phạm vi nhánh dữ liệu, **khi** phân bổ DS301, **thì** dùng đúng 3 tín chỉ đích, không cộng thêm học phần nguồn hoặc số lần đăng ký.
- **Cho trước** quyết định phúc khảo CNPM có hiệu lực trước mốc chốt theo đề, **khi** đánh giá lại, **thì** tạo kết quả DG-042-B đủ 25 tín chỉ và giữ được DG-042-A để giải thích lịch sử.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Tách yêu cầu khỏi số dư tín chỉ:** Phiếu ghi từng BB và từng nhóm, vì 22 tín chỉ hiện tại thiếu đúng CNPM, không phải thiếu bất kỳ học phần 3 tín chỉ nào.
2. **Giữ DS302 cho vị trí khó thay thế:** Phân bổ AI301, AI302, DS301 vào TC-CM để DS302 đáp ứng TC-TD. Chọn DS302 vào TC-CM trước có thể tạo thiếu giả dù tồn tại phương án đạt.
3. **Chuẩn hóa trước, phân bổ sau:** NMLT chỉ đóng góp một lần và DS301 dùng căn cứ CN-042. Điều này tránh nhân tín chỉ theo lần đăng ký hoặc cộng cả nguồn và đích công nhận.
4. **Lưu lần đánh giá thay vì sửa mất lịch sử:** Hai phiếu có cùng phạm vi nhưng mốc dữ liệu khác nhau; thay đổi điểm có thể giải thích được mà không sửa kết luận cũ như thể nó luôn sai.

**Ngoại lệ:** Nếu phúc khảo CNPM chỉ có hiệu lực sau mốc chốt, không tự chuyển kết quả của đợt đã chốt thành hoàn thành. Giữ kết luận tại mốc cũ; xác minh quy trình xét bổ sung hoặc mở lại của MH và thẩm quyền thực hiện. Một bản tính với dữ liệu mới có thể phục vụ tư vấn nhưng không thay thế quyết định của đợt cũ khi chưa có căn cứ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đủ tổng 25 là đánh dấu hoàn thành | Chỉ kiểm tra tổng, bỏ BB-CSDL; sinh viên thiếu học phần cốt lõi vẫn được xác nhận | Sai: dùng tự chọn dư bù CSDL. Đúng: kiểm từng BB và từng nhóm; trả thiếu BB-CSDL 3 dù tổng đã là 25 |
| DS302 xuất hiện hai danh mục nên cộng 6 tín chỉ | Trộn tư cách thành viên với quyền dùng kết quả; tạo tín chỉ không có thật | Lưu một kết quả DS302 3 tín chỉ, chọn TC-CM hoặc TC-TD; nhánh chỉ cộng lên nhóm cha, không cộng lại sang nhóm ngang cấp |
| Gắn cờ bắt buộc cố định trên học phần | Không xét quan hệ chương trình; áp yêu cầu ngành/khóa khác lên sinh viên | Gắn vai trò vào yêu cầu thuộc CT-CNTT-K2026-v1 và sinh viên; kiểm quyết định chuyển tiếp trước khi đổi danh mục |
| Cộng mọi lần thi và lần học lại | Dùng lịch sử giao dịch làm kết quả tích lũy; DS301 có thể bị nhân tín chỉ | Chuẩn hóa theo HV-MH-2026.1 trước khi phân bổ; giữ lịch sử nhưng chỉ dùng một đơn vị kết quả DS301 3 tín chỉ |
| Nhận 4 tín chỉ nguồn thành 4 tín chỉ DS301 | Nhầm hồ sơ nguồn với phạm vi quyết định; tổng nhóm bị tăng sai | Dùng 3 tín chỉ đích theo quyết định công nhận; kiểm riêng quyền đáp ứng nhánh dữ liệu, tiên quyết và điểm trung bình |
| Có đơn phúc khảo là tạm coi đạt | Bỏ trạng thái và hiệu lực quyết định; kết luận thay đổi khi chưa có căn cứ | Giữ CNPM 4,5 hiện hành; chỉ đánh giá lại theo kết quả 5,5 đã có hiệu lực và đúng quy trình mốc chốt |
| Điền nhóm theo thứ tự danh sách rồi báo thiếu | Phân bổ tham lam bỏ phương án dùng DS302 cho TC-TD | Với AI301, AI302, DS301, DS302 đã đạt, thử đồng thời các ràng buộc; xuất phương án đạt hai nhóm thay vì yêu cầu học thêm không cần thiết |
| Đúng nhóm hoặc đứng đầu danh sách chờ là đăng ký chắc chắn | Trộn cấu trúc với lớp cụ thể; có thể vượt sức chứa hoặc xác nhận trùng lịch | Kiểm lại tiên quyết, lịch và chỗ tại bước xác nhận; không tính tín chỉ hoàn thành từ đăng ký hay chờ |

## Bài thực hành

Mỗi bài dưới đây là một ca độc lập tại MH, dùng CT-CNTT-K2026-v1 và HV-MH-2026.1 cùng danh mục ở mục 6, không cộng kết quả giữa các bài.

### Bài 1. Phân loại kết quả cơ bản

Sinh viên MH26101 đạt NMLT, CTDL, CNPM và năm học phần AI301, AI302, DS301, DS302, UX301. CSDL chưa đạt; không có công nhận hay ngoại lệ. Mọi kết quả đạt đều đã xác nhận tại mốc xét.

Yêu cầu: Lập bảng bắt buộc đã đạt/còn thiếu; chọn một phân bổ TC-CM, TC-TD hợp lệ; tính tổng tín chỉ đã đạt và tổng tín chỉ phân bổ trong phương án chọn; giải thích vì sao đủ tổng không đồng nghĩa hoàn thành.

### Bài 2. Kiểm tra nhánh và vị trí dùng chung

Sinh viên MH26102 đạt đủ BB 13 tín chỉ và chỉ có AI301, AI302, DS302 ở tự chọn. Không có công nhận. Cán bộ đang phân bổ DS302 vào TC-TD, AI301 và AI302 vào TC-CM.

Yêu cầu: Chỉ ra phần thiếu của phương án hiện tại; thử chuyển DS302 sang TC-CM; kết luận có phương án nào hoàn thành cả hai nhóm không. Đề xuất một học phần bổ sung để hoàn thành, nêu rõ đây mới là hướng tư vấn, chưa phải xác nhận đăng ký.

### Bài 3. Hiệu lực kết quả và công nhận

Sinh viên MH26103 đã đạt đủ BB; đạt AI301, AI302, DS302. DS301 có điểm cuối cùng 4,5 và đơn phúc khảo chưa giải quyết. Tại mốc M1, hồ sơ công nhận từ học phần ngoài MH 4 tín chỉ sang DS301 3 tín chỉ cũng đang chờ duyệt. Tại M2 trước mốc chốt, quyết định công nhận có hiệu lực, cho phép DS301 đáp ứng cấu trúc và nhánh dữ liệu nhưng không tham gia điểm trung bình, không làm bằng chứng tiên quyết. Không có quyết định phúc khảo mới ở M2.

Yêu cầu: Lập kết luận cấu trúc tại M1 và M2; phân bổ đủ nếu có thể; nêu số tín chỉ DS301 được dùng và bốn thông tin cần giữ để giải thích thay đổi. Có được dùng quyết định này để chứng minh DS301 đã đạt cho một học phần kế tiếp yêu cầu tiên quyết DS301 không?

### Bài 4. Thiết kế tư vấn gắn với đăng ký thực tế

Sinh viên MH26104 thuộc K2026, đủ BB và có AI301, AI302, DS301 đạt; còn thiếu TC-TD 3 tín chỉ. Danh mục K2027 mới nhất không cho DS302 vào TC-TD nhưng sinh viên chưa có quyết định chuyển chương trình. Kỳ 2027-1 mở DS302-L01 thứ Hai 08:00–10:00, còn một suất, và EN301-L01 thứ Ba 08:00–10:00, còn hai suất. Sinh viên có đăng ký chính thức lớp X thứ Hai 07:00–09:00. Giả định riêng cho bài: tiên quyết cả hai lớp đã đạt; lớp hết chỗ cho phép vào danh sách chờ, thứ tự theo thời điểm yêu cầu hợp lệ được ghi nhận; đăng ký gửi lặp cùng mã yêu cầu không tạo thêm suất. MH26105 đủ điều kiện và đang tranh suất cuối DS302-L01. MH26104 vẫn giữ lớp X khi được gọi từ danh sách chờ.

Yêu cầu: Viết ít nhất bốn tiêu chí Cho trước–Khi–Thì bao phủ đúng chương trình, trùng lịch, một suất cuối, gửi lặp và kiểm tra lại khi rời danh sách chờ. Đề xuất hướng đăng ký khả thi cho MH26104 và phân biệt đăng ký thành công với hoàn thành TC-TD.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** BB đạt NMLT 3 + CTDL 4 + CNPM 3 = 10; thiếu BB-CSDL 3. Có thể dùng AI301 → AI, DS301 → dữ liệu, AI302 → phần còn lại của TC-CM (9); UX301 → TC-TD (3), DS302 3 để ngoài phương án. Tổng kết quả đã đạt là 10 + 15 = 25; phương án này phân bổ 22 tín chỉ. Vẫn chưa hoàn thành vì không có kết quả hoặc quyết định đáp ứng BB-CSDL. Nếu chọn phân bổ vượt tối thiểu theo quy tắc được cơ sở cho phép thì vẫn phải giữ kết luận thiếu CSDL, không dùng số tổng để xóa yêu cầu đó.

**Bài 2:** Phương án hiện tại có TC-TD 3, TC-CM 6 và thiếu cả tổng 3 lẫn nhánh dữ liệu 3; AI301 và AI302 không đáp ứng nhánh dữ liệu. Chuyển DS302 vào nhánh dữ liệu của TC-CM làm TC-CM đủ 9 nhưng TC-TD về 0. Không thể hoàn thành cả hai với 9 tín chỉ tự chọn vì hai nhóm cần ít nhất 12 không trùng. Một phương án bổ sung là EN301: giữ DS302 ở nhánh dữ liệu của TC-CM và dùng EN301 cho TC-TD. Muốn đăng ký EN301 vẫn phải kiểm lớp mở, điều kiện và chỗ tại kỳ thực tế.

**Bài 3:** M1 chưa có DS301 đủ điều kiện; dùng AI301, AI302, DS302 cho TC-CM thì thiếu TC-TD, hoặc giữ DS302 cho TC-TD thì TC-CM thiếu tổng và nhánh dữ liệu. M1 chưa hoàn thành. M2 dùng AI301 → AI, DS301 công nhận → dữ liệu, AI302 → phần còn lại TC-CM (9), DS302 → TC-TD (3); cùng BB 13 thành 25 và hoàn thành phần cấu trúc. DS301 chỉ đóng góp 3 tín chỉ đích, không cộng 4 tín chỉ nguồn hay kết quả 4,5. Bằng chứng cần giữ gồm hồ sơ nguồn, quyết định/phạm vi công nhận, thời điểm hiệu lực so với mốc xét và phương án/kết luận từng lần đánh giá. Không dùng quyết định này chứng minh tiên quyết DS301 vì phạm vi đề đã loại trừ, dù nó đủ dùng cho cấu trúc; cũng không đưa vào điểm trung bình.

**Bài 4:** Một bộ tiêu chí chấp nhận được:

1. **Cho trước** MH26104 vẫn gắn CT-CNTT-K2026-v1, **khi** tư vấn DS302, **thì** nhận DS302 là phương án TC-TD theo K2026; không lấy danh mục K2027 để từ chối khi chưa có quyết định chuyển tiếp.
2. **Cho trước** lớp X đang chính thức, **khi** MH26104 xin DS302-L01, **thì** chưa xác nhận do lịch giao nhau; đúng nhóm không bỏ qua trùng lịch.
3. **Cho trước** DS302-L01 còn đúng một suất và có hai yêu cầu đều hợp lệ tại bước xét suất, **khi** cấp chỗ, **thì** chỉ một yêu cầu nhận suất theo thứ tự đã nêu; yêu cầu còn lại được chờ theo chính sách. MH26104 hiện chưa thỏa giả thiết hai yêu cầu hợp lệ vì còn xung đột lớp X, không được coi là đối thủ đủ điều kiện chỉ vì còn thiếu TC-TD.
4. **Cho trước** cùng mã yêu cầu đã ghi nhận, **khi** gửi lặp, **thì** trả trạng thái của yêu cầu đó, không tạo đăng ký, vị trí chờ hay suất thứ hai.
5. **Cho trước** MH26104 có hồ sơ chờ và sau đó được gọi, **khi** xác nhận sang chính thức, **thì** kiểm lại tiên quyết, lịch, trạng thái học vụ và chỗ; nếu vẫn giữ lớp X thì chưa xác nhận. Đề không xác định việc yêu cầu đang trùng lịch có được vào hàng chờ hay không, nên không tự cam kết quyền vào chờ từ đầu.

EN301-L01 là hướng khả thi theo dữ kiện: đúng danh mục TC-TD, không trùng lớp X, đã đủ tiên quyết và còn chỗ tại thời điểm mô tả; vẫn cần xác nhận chỗ thực tế khi xử lý. Đăng ký EN301 thành công chỉ tạo kế hoạch, chưa làm TC-TD đạt. Chỉ sau khi có kết quả đạt hợp lệ mới phân bổ 3 tín chỉ và kết luận lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên “nhóm tự chọn” không có nghĩa sinh viên được bỏ qua nhóm đó?
2. Khi nào cùng một kết quả góp vào nhóm con và nhóm cha mà không phải nhân tín chỉ?
3. Vì sao lưu một cờ “bắt buộc” trên danh mục học phần không đủ cho việc xét theo từng sinh viên?
4. Nếu thuật toán hiện tại báo thiếu TC-TD, cần kiểm tra điều gì trước khi tư vấn học thêm?
5. Vì sao một quyết định công nhận đáp ứng cấu trúc chưa chắc đáp ứng tiên quyết hoặc điểm trung bình?
6. Nếu quyết định thay điểm có hiệu lực sau đợt xét đã chốt, vì sao không nên ghi đè kết luận cũ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chương trình có thể bắt buộc hoàn thành nhóm, chỉ cho chọn thành viên. Quyền chọn học phần không xóa nghĩa vụ đạt tổng, nhánh và danh mục đã quy định.
2. Khi đó là tổng hợp theo tầng của cùng phần tín chỉ, như AI301 3 tín chỉ ở nhánh AI đóng góp đúng 3 vào TC-CM. Tổng chương trình không được tăng thêm 3 chỉ vì hiển thị ở cả hai tầng.
3. Vai trò thuộc quan hệ giữa học phần và yêu cầu của chương trình áp dụng; cùng DS301 có thể bắt buộc ở ngành A nhưng tự chọn ở ngành B. Phải truy chương trình, khóa và quyết định áp dụng của sinh viên.
4. Kiểm tra có phương án phân bổ đồng thời khác hay không, nhất là kết quả có nhiều vị trí như DS302. Một cách gán tham lam có thể tạo thiếu giả dù đủ kết quả.
5. Quyết định có phạm vi sử dụng riêng: có thể chỉ công nhận tín chỉ vào yêu cầu đích nhưng không công nhận làm tiên quyết hay đưa điểm vào trung bình. Mở rộng phạm vi sẽ tạo kết luận không có căn cứ.
6. Kết luận cũ phản ánh mốc dữ liệu và quy trình của đợt xét. Cần lưu lịch sử và thực hiện xét bổ sung/mở lại theo chính sách, thay vì làm mất bằng chứng vì sao quyết định cũ đã được ban hành.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận đúng cơ sở, khóa và chương trình gắn với sinh viên; không lấy mặc định phiên bản mới nhất.
- [ ] Ghi mã chính sách học vụ, phạm vi áp dụng và mốc dữ liệu cho mỗi lần đánh giá.
- [ ] Đối chiếu từng yêu cầu BB, nêu đúng mã thiếu, không bù bằng tự chọn dư khi chưa có quyết định hợp lệ.
- [ ] Kiểm tổng tín chỉ, nhánh con, danh mục và cận yêu cầu của từng nhóm tự chọn.
- [ ] Kiểm DS302 hoặc kết quả dùng chung chỉ phân bổ một nhóm ngang cấp theo quy tắc MH.
- [ ] Kiểm phương án đồng thời trước khi kết luận thiếu; có ca đủ AI301, AI302, DS301, DS302 để phát hiện thiếu giả.
- [ ] Chuẩn hóa học lại và nhiều lần thi để không nhân tín chỉ; giữ được lịch sử kết quả nguồn.
- [ ] Chỉ dùng công nhận/phúc khảo có hiệu lực tại mốc xét và đúng phạm vi; không cộng cả nguồn/đích hoặc điểm cũ/mới.
- [ ] Tách đăng ký, danh sách chờ, kết quả chưa xác nhận và dự kiến ra khỏi tín chỉ hoàn thành.
- [ ] Kiểm riêng tiên quyết, lịch lớp, một suất cuối và điều kiện khi chuyển từ chờ sang chính thức.
- [ ] Xuất phương án phân bổ, kết luận và lý do phần thiếu; lưu căn cứ để tái hiện sau thay đổi chính sách hoặc điểm.
- [ ] Ghi rõ hoàn thành phần cấu trúc 25 tín chỉ không đồng nghĩa đủ mọi điều kiện tốt nghiệp.

## Ghi nhớ

- Học phần bắt buộc cần được đáp ứng đúng yêu cầu; tín chỉ tự chọn dư không tự thay thế.
- Nhóm tự chọn là một tập điều kiện có danh mục và giới hạn, không chỉ là tổng tín chỉ.
- Vai trò bắt buộc hoặc tự chọn phụ thuộc chương trình áp dụng cho người học.
- Một học phần có thể có nhiều vị trí hợp lệ, nhưng cách phân bổ phải tuân thủ quy tắc chống tính trùng.
- Phân bổ vào nhánh rồi cộng lên nhóm cha là tổng hợp theo tầng; cộng lại cùng tín chỉ vào hai nhóm ngang cấp là một vấn đề khác.
- Học lại, nhiều lần thi, phúc khảo và công nhận không được làm nhân tín chỉ.
- Mọi kết luận cần truy vết được cơ sở đào tạo, chương trình theo khóa, phiên bản chính sách và quyết định có hiệu lực.
- Đạt cấu trúc chương trình, đủ điều kiện đăng ký và đủ điều kiện tốt nghiệp là ba kết luận có phạm vi khác nhau.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu khung chương trình và quản lý tín chỉ, không thay thế quyết định chương trình/học vụ của cơ sở. Ví dụ MH là giả định; mức 5,0/10, quy tắc phân bổ và danh mục trong bài không được suy thành quy định chung từ các tài liệu này. Khi triển khai, đối chiếu hiệu lực, văn bản sửa đổi và quy định cụ thể áp dụng cho đối tượng đang xét.

1. **Bộ Giáo dục và Đào tạo, Thông tư 17/2021/TT-BGDĐT về chuẩn chương trình đào tạo; xây dựng, thẩm định và ban hành chương trình đào tạo các trình độ của giáo dục đại học.** Tra cứu yêu cầu cấu trúc, nội dung và việc ban hành chương trình; tìm theo số văn bản tại [cổng Bộ GDĐT](https://moet.gov.vn/).
2. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học.** Tra cứu khung quản lý chương trình, tổ chức đào tạo, đánh giá kết quả và công nhận kết quả học tập; đối chiếu với quy chế của cơ sở tại [cổng Bộ GDĐT](https://moet.gov.vn/).
3. **European Commission, ECTS Users’ Guide 2015.** Tra cứu course catalogue, cấu phần chương trình, tích lũy/chuyển đổi tín chỉ và công nhận kết quả học tập tại [cổng Giáo dục của Ủy ban châu Âu](https://education.ec.europa.eu/). Dùng để so sánh mô hình mô tả, không quy đổi tín chỉ ECTS sang tín chỉ tại MH nếu chưa có quyết định của cơ sở.
