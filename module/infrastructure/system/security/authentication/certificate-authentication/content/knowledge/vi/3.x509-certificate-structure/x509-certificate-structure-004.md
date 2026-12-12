# Basic Constraints và giới hạn độ dài đường dẫn chứng chỉ

## Mục tiêu

Trong một hạ tầng khóa công khai (PKI), chứng chỉ số không chỉ mang khóa công khai và danh tính. Chứng chỉ còn mô tả vai trò của chủ thể trong chuỗi tin cậy. Một chứng chỉ có thể đại diện cho máy chủ hoặc thiết bị đầu cuối; chứng chỉ khác có thể đại diện cho một CA trung gian. Nếu bên xác thực không phân biệt được hai vai trò này, một chứng chỉ đầu cuối có thể bị sử dụng sai như chứng chỉ CA, hoặc một CA trung gian có thể được chấp nhận để tạo ra chuỗi chứng chỉ sâu hơn phạm vi dự kiến.

Phần mở rộng **Basic Constraints** trong chứng chỉ X.509 giúp xác định chứng chỉ có đại diện cho một CA hay không và, nếu có, giới hạn số CA trung gian được phép xuất hiện phía dưới nó trong một đường dẫn chứng chỉ. Giới hạn này được gọi là **path length constraint** hay **pathLenConstraint**.

Bài học thuộc phạm vi SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: hiểu xác thực bằng chứng chỉ số và các yếu tố liên quan. Nội dung trình bày nguyên tắc bảo mật chung, không phụ thuộc vào ngôn ngữ lập trình hoặc nền tảng triển khai. Sau bài học, bạn có thể:

- Giải thích hai trường **cA** và **pathLenConstraint** trong Basic Constraints.
- Phân biệt chứng chỉ CA với chứng chỉ thực thể cuối.
- Đếm đúng số CA trung gian trong một đường dẫn chứng chỉ.
- Hiểu vì sao chứng chỉ self-issued có quy tắc đếm riêng.
- Phân biệt Basic Constraints với Key Usage và các điều kiện xác minh chuỗi khác.
- Đánh giá cấu trúc CA phân cấp và nhận ra lỗi cấu hình path length.

## 1. Vai trò của Basic Constraints

Một đường dẫn chứng chỉ (certification path) liên kết chứng chỉ của chủ thể cần xác thực với một trust anchor mà bên xác thực chấp nhận. Trong một cấu trúc phổ biến, CA gốc ký chứng chỉ cho CA trung gian; CA trung gian ký chứng chỉ cho máy chủ, thiết bị hoặc người dùng.

Không phải mọi chứng chỉ được CA ký đều cho phép chủ thể tiếp tục ký chứng chỉ khác. Chứng chỉ của máy chủ web, người dùng hoặc thiết bị thông thường là chứng chỉ thực thể cuối (end-entity certificate). Chứng chỉ CA được cấp cho một chủ thể có vai trò phát hành hoặc xác minh các chứng chỉ khác theo chính sách PKI.

Basic Constraints giúp bên xác thực phân biệt hai vai trò này:

- **cA = TRUE**: chứng chỉ được xác định là chứng chỉ CA; khóa công khai của chủ thể có thể được dùng để xác minh chữ ký trên chứng chỉ khác, nếu các điều kiện liên quan khác cũng cho phép.
- **cA = FALSE** hoặc giá trị mặc định FALSE: chứng chỉ không được xác định là chứng chỉ CA.
- **pathLenConstraint**: giới hạn số chứng chỉ CA trung gian không self-issued được phép nằm phía dưới chứng chỉ này trong một đường dẫn hợp lệ.

Basic Constraints là một phần của việc xác minh đường dẫn. Nó không tự chứng minh danh tính người giữ khóa, không tự cấp quyền truy cập vào ứng dụng và không thay thế việc kiểm tra chữ ký, thời hạn, mục đích sử dụng hoặc trạng thái thu hồi.

### Vị trí trong cấu trúc chứng chỉ

Trong X.509, Basic Constraints là một extension của chứng chỉ. Về mặt cấu trúc ASN.1, nội dung extension có dạng khái quát:

~~~text
BasicConstraints ::= SEQUENCE {
    cA                  BOOLEAN DEFAULT FALSE,
    pathLenConstraint   INTEGER (0..MAX) OPTIONAL
}
~~~

Hai thành phần có ý nghĩa khác nhau:

- **cA** xác định vai trò CA của chứng chỉ.
- **pathLenConstraint** giới hạn độ sâu CA trung gian nằm bên dưới chứng chỉ đó trong một đường dẫn.

**pathLenConstraint** chỉ được xuất hiện khi **cA** là TRUE. Nếu không đặt pathLenConstraint, extension này không đặt ra giới hạn độ dài đường dẫn cho CA đó; các giới hạn khác của chính sách và các chứng chỉ trong đường dẫn vẫn có hiệu lực.

### Tính critical của extension

Theo hồ sơ PKIX của RFC 5280, chứng chỉ CA phải chứa Basic Constraints và extension này phải được đánh dấu critical. Điều này yêu cầu bên xác thực xử lý giới hạn CA thay vì âm thầm bỏ qua nó. Nếu một bên xác thực không hiểu một critical extension, chứng chỉ không thể được chấp nhận theo quy tắc xử lý extension critical.

Với chứng chỉ thực thể cuối, Basic Constraints có thể được thể hiện bằng **cA = FALSE** hoặc được lược bỏ theo hồ sơ cấp phát áp dụng. Chính sách của hệ thống và hồ sơ chứng chỉ cần thống nhất cách thể hiện. Không được diễn giải việc thiếu Basic Constraints trên một chứng chỉ đầu cuối thành quyền phát hành chứng chỉ.

## 2. Phân biệt CA và thực thể cuối

Hãy xem một chuỗi đơn giản:

~~~mermaid
flowchart TD
    Root["CA gốc<br/>cA = TRUE"]
    Intermediate["CA trung gian<br/>cA = TRUE"]
    Server["Chứng chỉ máy chủ<br/>cA = FALSE"]
    Root -->|"ký chứng chỉ"| Intermediate
    Intermediate -->|"ký chứng chỉ"| Server
~~~

CA gốc và CA trung gian là các CA trong đường dẫn. Chứng chỉ máy chủ là đích cuối của đường dẫn và không được xem là CA trung gian.

Một chứng chỉ có **cA = TRUE** vẫn cần thỏa mãn các điều kiện khác để được sử dụng làm CA trong đường dẫn. Ví dụ, nếu extension Key Usage được sử dụng, quyền **keyCertSign** phải được cho phép để khóa công khai được dùng xác minh chữ ký trên chứng chỉ. Basic Constraints và Key Usage bổ sung cho nhau:

| Thành phần | Câu hỏi được trả lời |
|---|---|
| Basic Constraints cA | Chủ thể có vai trò CA trong đường dẫn chứng chỉ không? |
| Basic Constraints pathLenConstraint | Có thể có tối đa bao nhiêu CA trung gian không self-issued phía dưới chứng chỉ này? |
| Key Usage keyCertSign | Khóa có được phép xác minh chữ ký trên chứng chỉ khác không? |
| Extended Key Usage | Chứng chỉ được giới hạn cho những mục đích sử dụng nào? |

Nếu Key Usage có mặt nhưng không cho phép **keyCertSign**, khóa không được dùng để xác minh chữ ký chứng chỉ, ngay cả khi Basic Constraints cho biết **cA = TRUE**. Ngược lại, việc có **keyCertSign** không thay thế yêu cầu Basic Constraints xác định chứng chỉ là CA. Các hồ sơ CA thường cấu hình nhất quán cả hai phần mở rộng và đánh dấu critical theo quy định tương ứng.

Không nên suy luận rằng **cA = TRUE** đồng nghĩa chủ thể được phép ký mọi loại dữ liệu hoặc được tin cậy ở mọi hệ thống. Nó chỉ xác định vai trò CA trong ngữ cảnh xác minh chứng chỉ; quyền phát hành thực tế còn phụ thuộc vào chính sách CA, việc quản lý khóa riêng, chuỗi tin cậy và chính sách của bên nhận.

## 3. Hiểu chính xác pathLenConstraint

**pathLenConstraint** là số nguyên không âm. Nó quy định số lượng tối đa các chứng chỉ CA trung gian **không self-issued (non-self-issued)** có thể xuất hiện phía dưới chứng chỉ chứa giới hạn đó trong một đường dẫn chứng chỉ hợp lệ.

Có ba điểm quan trọng khi đếm:

1. Đếm các chứng chỉ CA trung gian nằm bên dưới CA đang xét.
2. Không đếm chứng chỉ đích cuối (thường là chứng chỉ máy chủ, người dùng hoặc thiết bị).
3. Không đếm các chứng chỉ CA trung gian self-issued theo quy tắc của path length constraint.

Giá trị này không phải số lượng chứng chỉ mà CA có thể phát hành trong toàn bộ hệ thống. Nó cũng không phải tổng số chứng chỉ trong chuỗi, không tính chính chứng chỉ đang xét và không giới hạn số chứng chỉ thực thể cuối mà CA có thể phát hành.

### Ý nghĩa các giá trị thường gặp

| Giá trị | Ý nghĩa |
|---|---|
| **pathLenConstraint = 0** | Không cho phép CA trung gian non-self-issued nào nằm bên dưới trong đường dẫn; vẫn có thể có chứng chỉ thực thể cuối được phát hành trực tiếp hoặc qua đường dẫn phù hợp |
| **pathLenConstraint = 1** | Cho phép tối đa một CA trung gian non-self-issued bên dưới |
| **pathLenConstraint = 2** | Cho phép tối đa hai CA trung gian non-self-issued bên dưới |
| Không có pathLenConstraint | Extension không đặt giới hạn độ dài đường dẫn tại CA này; các giới hạn khác vẫn áp dụng |

Các sơ đồ dưới đây giả định CA ở đầu đường dẫn là một chứng chỉ CA được xử lý như một phần của đường dẫn đang xác minh. Trong PKIX, trust anchor thường được cung cấp riêng và không nhất thiết là một chứng chỉ trong đường dẫn. Nếu chứng chỉ gốc chỉ được dùng làm trust anchor bên ngoài đường dẫn, không được mặc định rằng pathLenConstraint bên trong chứng chỉ gốc sẽ được bộ xác minh áp dụng; giới hạn cần được thể hiện và thực thi trong chính sách trust anchor hoặc ở các CA trung gian.

Ví dụ, một CA có **pathLenConstraint = 0** vẫn có thể ký chứng chỉ cho máy chủ hoặc thiết bị đầu cuối. Giá trị 0 không có nghĩa CA không được phát hành chứng chỉ. Nó có nghĩa đường dẫn từ CA này đến chứng chỉ đích không được đi qua thêm một CA trung gian non-self-issued nào.

### Ví dụ 1: path length bằng 0

~~~mermaid
flowchart TD
    Root["CA gốc<br/>pathLen = 0"]
    Leaf["Chứng chỉ máy chủ<br/>cA = FALSE"]
    Root -->|"ký trực tiếp"| Leaf
~~~

Đường dẫn trên không có CA trung gian nằm giữa CA gốc và chứng chỉ máy chủ. Vì vậy, số CA trung gian được đếm là 0 và không vượt quá giới hạn 0.

Nếu thêm một CA trung gian:

~~~mermaid
flowchart TD
    Root["CA gốc<br/>pathLen = 0"]
    SubCA["CA trung gian<br/>cA = TRUE"]
    Leaf["Chứng chỉ máy chủ<br/>cA = FALSE"]
    Root --> SubCA
    SubCA --> Leaf
~~~

Đường dẫn này có một CA trung gian non-self-issued bên dưới CA gốc. Giới hạn 0 của CA gốc bị vượt quá, nên đường dẫn không hợp lệ theo Basic Constraints.

### Ví dụ 2: path length bằng 1

~~~mermaid
flowchart TD
    Root["CA gốc<br/>pathLen = 1"]
    Intermediate["CA trung gian<br/>pathLen = 0"]
    Leaf["Chứng chỉ máy chủ<br/>cA = FALSE"]
    Root --> Intermediate
    Intermediate --> Leaf
~~~

Xét từng CA:

- Từ CA gốc xuống chứng chỉ đích có một CA trung gian non-self-issued: CA trung gian. Số đếm là 1, đúng giới hạn của CA gốc.
- Từ CA trung gian xuống chứng chỉ đích không có CA trung gian nào khác. Số đếm là 0, đúng giới hạn của CA trung gian.

Đường dẫn này thỏa mãn hai giới hạn path length được minh họa.

### Ví dụ 3: đường dẫn có hai tầng CA trung gian

~~~mermaid
flowchart TD
    Root["CA gốc<br/>pathLen = 2"]
    Regional["CA khu vực<br/>pathLen = 1"]
    Department["CA đơn vị<br/>pathLen = 0"]
    Leaf["Chứng chỉ máy chủ<br/>cA = FALSE"]
    Root --> Regional
    Regional --> Department
    Department --> Leaf
~~~

- CA gốc có hai CA trung gian non-self-issued phía dưới: CA khu vực và CA đơn vị. Giới hạn là 2.
- CA khu vực có một CA trung gian phía dưới: CA đơn vị. Giới hạn là 1.
- CA đơn vị không có CA trung gian phía dưới. Giới hạn là 0.

Đường dẫn đáp ứng các giới hạn. Nếu CA gốc chỉ đặt **pathLenConstraint = 1**, đường dẫn này sẽ bị từ chối vì có hai CA trung gian non-self-issued phía dưới CA gốc.

### Giới hạn được kiểm tra trên từng đường dẫn

Một CA có thể phát hành nhiều chứng chỉ cho nhiều CA con trực tiếp. **pathLenConstraint = 1** không có nghĩa CA chỉ được tạo một chứng chỉ CA con trong toàn bộ vòng đời. Nó có nghĩa mỗi đường dẫn hợp lệ đi qua CA đó không được chứa quá một CA trung gian non-self-issued phía dưới.

Ví dụ, CA gốc có thể có nhiều CA khu vực làm con trực tiếp. Mỗi đường dẫn đi qua một CA khu vực rồi đến chứng chỉ thực thể cuối vẫn chỉ có một CA trung gian dưới CA gốc. Nhưng nếu một nhánh có thêm CA cấp đơn vị bên dưới CA khu vực, đường dẫn của nhánh đó có hai CA trung gian và không phù hợp với giới hạn 1 của CA gốc.

## 4. Self-issued và self-signed không giống nhau

Quy tắc đếm của **pathLenConstraint** loại trừ chứng chỉ CA trung gian self-issued. Vì vậy cần hiểu đúng thuật ngữ này.

- **Self-issued:** tên chủ thể (Subject) và tên tổ chức phát hành (Issuer) trong chứng chỉ giống nhau.
- **Self-signed:** chứng chỉ được ký bằng khóa riêng tương ứng với khóa công khai nằm trong chính chứng chỉ đó.

Hai khái niệm thường gặp cùng nhau ở chứng chỉ CA gốc tự ký, nhưng không đồng nghĩa. Một chứng chỉ có Subject bằng Issuer vẫn có thể được ký bởi khóa của một thực thể khác trong một quy trình chuyển đổi hoặc quản lý khóa.

Self-issued certificate có thể xuất hiện trong một số tình huống quản lý CA, chẳng hạn chuyển đổi khóa hoặc duy trì tính liên tục của danh tính CA. Theo quy tắc path length của X.509, chứng chỉ CA trung gian self-issued không được tính vào số CA trung gian bị giới hạn.

Ví dụ minh họa:

~~~mermaid
flowchart TD
    Root["CA gốc<br/>pathLen = 1"]
    Rollover["Chứng chỉ CA self-issued<br/>Subject = Issuer"]
    SubCA["CA trung gian non-self-issued"]
    Leaf["Chứng chỉ thực thể cuối"]
    Root --> Rollover
    Rollover --> SubCA
    SubCA --> Leaf
~~~

Khi tính giới hạn của CA gốc, chứng chỉ self-issued ở giữa không làm tăng số đếm. CA trung gian non-self-issued bên dưới vẫn được tính. Vì vậy số đếm là 1.

Không được coi self-issued là cách tùy ý vượt qua giới hạn. Chứng chỉ vẫn phải có chữ ký hợp lệ, chuỗi tin cậy phù hợp, mục đích sử dụng đúng và thỏa mãn mọi ràng buộc khác. Bên xác thực phải phân biệt Subject/Issuer và kiểm tra đường dẫn theo đúng thuật toán, không dựa vào tên gọi hoặc một trường riêng lẻ.

## 5. Basic Constraints được đánh giá trong quá trình xác minh đường dẫn

Việc xây dựng đường dẫn và việc xác minh đường dẫn là hai công việc liên quan nhưng khác nhau:

- **Path building:** tìm một chuỗi chứng chỉ có thể liên kết chứng chỉ đích với trust anchor được cấu hình.
- **Path validation:** kiểm tra chuỗi đã chọn có đáp ứng các yêu cầu mật mã, thời hạn, mục đích, Basic Constraints, Key Usage, chính sách và các điều kiện khác hay không.

Một chuỗi có chữ ký hợp lệ chưa chắc là chuỗi hợp lệ. Ví dụ, chứng chỉ CA trung gian có thể được CA cấp trên ký đúng, nhưng nếu chứng chỉ đó không được đánh dấu là CA hoặc giới hạn path length bị vượt quá, đường dẫn vẫn phải bị từ chối.

Quá trình xác minh thường xem xét các điều kiện như:

1. Mỗi chữ ký chứng chỉ được xác minh bằng khóa công khai của issuer thích hợp.
2. Chuỗi liên kết đến trust anchor mà bên xác thực chấp nhận.
3. Chứng chỉ còn hiệu lực tại thời điểm kiểm tra theo chính sách.
4. Basic Constraints cho phép các chứng chỉ trung gian giữ vai trò CA.
5. **pathLenConstraint** không bị vượt quá khi đếm các CA trung gian theo quy tắc.
6. Key Usage và Extended Key Usage phù hợp với mục đích xác thực.
7. Các extension critical, chính sách chứng chỉ và ràng buộc tên được xử lý đúng.
8. Trạng thái thu hồi được kiểm tra theo chính sách áp dụng.

Đây là mô tả khái quát. Thuật toán xác minh đường dẫn cụ thể có thêm các bước và quy tắc xử lý tùy tiêu chuẩn, phiên bản và hồ sơ PKI.

### Lưu ý về trust anchor

Trust anchor là điểm tin cậy được bên xác thực cấu hình hoặc chấp nhận từ một nguồn tin cậy. Trong mô hình xác minh đường dẫn của PKIX, trust anchor là đầu vào của quá trình xác minh và không nhất thiết được xử lý như một chứng chỉ thông thường trong đường dẫn.

Vì vậy, không nên giả định rằng **pathLenConstraint** nằm trong chứng chỉ gốc tự ký sẽ luôn được kiểm tra theo cùng cách ở mọi môi trường. Nếu cần giới hạn số tầng CA trong hệ thống, hãy đặt ràng buộc phù hợp trên các chứng chỉ CA trung gian và cấu hình chính sách trust anchor một cách rõ ràng. Hành vi của bộ xác minh cần được kiểm tra trong môi trường vận hành thực tế.

## 6. Basic Constraints kết hợp với Key Usage và chính sách CA

Basic Constraints xác định vai trò CA và giới hạn độ sâu của đường dẫn. Key Usage xác định các hoạt động mật mã được phép đối với khóa trong chứng chỉ. Hai phần mở rộng này phải phù hợp với nhau.

Một chứng chỉ CA thường có các thuộc tính như:

| Thuộc tính | Mục đích |
|---|---|
| **BasicConstraints: cA = TRUE** | Xác định chứng chỉ là chứng chỉ CA |
| **pathLenConstraint** (nếu có) | Giới hạn số CA trung gian non-self-issued phía dưới |
| **KeyUsage: keyCertSign** | Cho phép khóa xác minh chữ ký chứng chỉ |
| **KeyUsage: cRLSign** (nếu cần) | Cho phép khóa xác minh chữ ký danh sách thu hồi chứng chỉ |
| **ExtendedKeyUsage** (nếu được sử dụng) | Giới hạn mục đích chứng chỉ theo hồ sơ áp dụng |

Ví dụ, một chứng chỉ có **cA = TRUE** và **pathLenConstraint = 0** vẫn không thể được dùng để xác minh chữ ký chứng chỉ nếu Key Usage hiện diện nhưng không cho phép **keyCertSign**.

Ngược lại, một chứng chỉ có **keyCertSign** nhưng **cA = FALSE** không trở thành CA hợp lệ chỉ nhờ Key Usage. Bên xác thực phải xem xét cả hai phần mở rộng và áp dụng quy tắc của hồ sơ PKI.

Ngoài ra, CA còn phải thực thi chính sách cấp phát. **pathLenConstraint** không giới hạn số chứng chỉ thực thể cuối mà CA được phép phát hành, không quy định danh tính nào được cấp chứng chỉ và không thay thế kiểm soát vận hành CA. Các giới hạn về tên, chính sách chứng chỉ, thuật toán, mục đích sử dụng và trạng thái thu hồi có thể tiếp tục thu hẹp phạm vi tin cậy.

## 7. Những hiểu lầm phổ biến

**“pathLenConstraint = 0 nghĩa là CA không thể ký chứng chỉ.”** Không đúng. CA vẫn có thể phát hành chứng chỉ thực thể cuối. Giá trị 0 chỉ không cho phép CA trung gian non-self-issued nào nằm bên dưới trong đường dẫn.

**“pathLenConstraint = 1 nghĩa là CA chỉ được phát hành một chứng chỉ CA.”** Không đúng. Nó giới hạn số tầng CA trung gian trên mỗi đường dẫn, không giới hạn số nhánh hoặc tổng số chứng chỉ được phát hành.

**“Đếm tất cả chứng chỉ nằm phía dưới CA.”** Không đúng. Chứng chỉ đích cuối không được tính là CA trung gian; chứng chỉ CA trung gian self-issued cũng không được tính theo quy tắc path length.

**“Không có pathLenConstraint nghĩa là đường dẫn không có giới hạn nào.”** Không đúng. Nó chỉ có nghĩa extension này không đặt giới hạn path length tại chứng chỉ đó. Các ràng buộc khác vẫn áp dụng.

**“cA = TRUE là đủ để ký chứng chỉ.”** Không đúng. Key Usage, chữ ký, chuỗi tin cậy, chính sách CA và các điều kiện xác minh khác vẫn phải phù hợp.

**“Chứng chỉ self-issued luôn là self-signed.”** Không đúng. Self-issued so sánh Subject với Issuer; self-signed nói về khóa dùng để ký. Đây là hai thuộc tính khác nhau.

**“Chỉ cần kiểm tra pathLen trong chứng chỉ gốc.”** Không nên dựa vào giả định này. Trust anchor có cách xử lý riêng trong quá trình xác minh. Hãy cấu hình và kiểm tra giới hạn trên toàn bộ đường dẫn theo chính sách của hệ thống.

**“Chứng chỉ CA hợp lệ có thể cấp quyền truy cập ứng dụng.”** Không đúng. Basic Constraints xác định vai trò trong PKI; ứng dụng vẫn phải ánh xạ danh tính đã xác thực sang chính sách ủy quyền riêng.

## 8. Quy trình review một cấu trúc CA

Khi xem xét một PKI hoặc một chuỗi chứng chỉ, có thể thực hiện theo trình tự sau:

1. Xác định chứng chỉ đích và trust anchor mà bên xác thực dự kiến sử dụng.
2. Liệt kê các chứng chỉ CA trung gian trên từng đường dẫn có thể được chọn.
3. Với từng chứng chỉ CA, kiểm tra Basic Constraints có **cA = TRUE** hay không.
4. Kiểm tra **pathLenConstraint** có được đặt hay không và ghi lại giá trị.
5. Đếm số CA trung gian non-self-issued nằm phía dưới từng CA đang xét.
6. Không tính chứng chỉ đích cuối và không tính CA trung gian self-issued vào số đếm path length.
7. Kiểm tra Key Usage, đặc biệt quyền **keyCertSign** nếu extension được sử dụng.
8. Kiểm tra chữ ký, thời hạn, mục đích sử dụng, chính sách và trạng thái thu hồi.
9. Xác định rõ trust anchor được cấu hình ở đâu và các ràng buộc của nó được thực thi bằng cách nào.
10. Thử xác minh các đường dẫn hợp lệ và không hợp lệ, gồm cả trường hợp vượt path length.

Không nên chỉ xem một chứng chỉ đơn lẻ rồi kết luận cả PKI an toàn. Một chứng chỉ CA có thể được cấu hình đúng nhưng chuỗi phía dưới vẫn sai, hoặc trust store có thể chấp nhận một CA ngoài phạm vi dự kiến.

## 9. Bài tập phân tích đường dẫn

Một PKI có cấu trúc dự kiến:

~~~mermaid
flowchart TD
    Root["Root CA"]
    A["Regional CA A"]
    B["Regional CA B"]
    Dept["Department CA"]
    Device["Device certificate"]
    Server["Server certificate"]
    Root --> A
    Root --> B
    A --> Dept
    Dept --> Device
    B --> Server
~~~

Giả sử:

- Root CA đặt **cA = TRUE**, **pathLenConstraint = 1**.
- Regional CA A đặt **cA = TRUE**, **pathLenConstraint = 0**.
- Regional CA B đặt **cA = TRUE**, **pathLenConstraint = 0**.
- Department CA đặt **cA = TRUE**, **pathLenConstraint = 0**.
- Device certificate và Server certificate là chứng chỉ thực thể cuối với **cA = FALSE**.

Hãy phân tích:

1. Đường dẫn Root CA → Regional CA B → Server certificate có vượt giới hạn của Root CA không?
2. Đường dẫn Root CA → Regional CA A → Department CA → Device certificate có vượt giới hạn của Root CA không?
3. Regional CA A có cho phép Department CA nằm bên dưới với **pathLenConstraint = 0** không?
4. Nếu Regional CA A được đặt **pathLenConstraint = 1**, giới hạn của Root CA còn bị vượt không?
5. Nếu một chứng chỉ CA trung gian self-issued xuất hiện trong đường dẫn, số đếm thay đổi thế nào?
6. Nếu chứng chỉ CA có **cA = TRUE** nhưng Key Usage hiện diện mà không có **keyCertSign**, có thể sử dụng nó để xác minh chữ ký chứng chỉ không?
7. Nếu đường dẫn có chữ ký hợp lệ nhưng path length bị vượt, bên xác thực nên kết luận thế nào?

**Gợi ý tự kiểm tra:**

- Đường dẫn qua Regional CA B có một CA trung gian non-self-issued dưới Root CA, vì vậy không vượt giới hạn 1 của Root CA. Regional CA B không có CA trung gian bên dưới nó.
- Đường dẫn qua Regional CA A và Department CA có hai CA trung gian non-self-issued dưới Root CA, vì vậy vượt giới hạn 1. Regional CA A cũng có một CA trung gian non-self-issued phía dưới, vượt giới hạn 0 của chính nó.
- Thay đổi path length của Regional CA A không làm thay đổi giới hạn 1 của Root CA. Đường dẫn vẫn vượt giới hạn của Root CA.
- CA trung gian self-issued không làm tăng số đếm path length, nhưng vẫn phải thỏa mãn các quy tắc xác minh khác.
- Nếu Key Usage hiện diện nhưng không có **keyCertSign**, khóa không được dùng để xác minh chữ ký trên chứng chỉ.
- Đường dẫn không hợp lệ nếu vi phạm Basic Constraints, dù chữ ký của từng chứng chỉ đều xác minh được.

## 10. Checklist đánh giá Basic Constraints

Trước khi chấp nhận một chuỗi chứng chỉ, hãy kiểm tra:

- [ ] Chứng chỉ nào là CA và chứng chỉ nào là thực thể cuối?
- [ ] Chứng chỉ CA có Basic Constraints với **cA = TRUE** không?
- [ ] Basic Constraints trong chứng chỉ CA có được đánh dấu critical theo hồ sơ áp dụng không?
- [ ] **pathLenConstraint** có xuất hiện chỉ khi **cA = TRUE** không?
- [ ] Giá trị path length có phù hợp với số CA trung gian non-self-issued phía dưới không?
- [ ] Việc đếm có loại trừ chứng chỉ đích cuối và chứng chỉ CA trung gian self-issued không?
- [ ] Self-issued có bị nhầm với self-signed không?
- [ ] Key Usage có cho phép **keyCertSign** khi cần xác minh chữ ký chứng chỉ không?
- [ ] Chuỗi có dẫn đến trust anchor mà bên xác thực thực sự tin cậy không?
- [ ] Chính sách xác minh có xử lý đúng trust anchor và các đường dẫn thay thế không?
- [ ] Chữ ký, thời hạn, EKU, chính sách và trạng thái thu hồi đã được kiểm tra chưa?
- [ ] Ứng dụng có tách việc xác thực chứng chỉ khỏi quyết định cấp quyền không?

Basic Constraints là một ràng buộc quan trọng để duy trì cấu trúc phân cấp của PKI. **cA** xác định vai trò CA; **pathLenConstraint** giới hạn số CA trung gian được phép xuất hiện phía dưới trên từng đường dẫn chứng chỉ. Đếm đúng CA trung gian, hiểu ngoại lệ self-issued và kết hợp Basic Constraints với Key Usage cùng các bước xác minh khác giúp ngăn một chuỗi chứng chỉ vượt quá phạm vi tin cậy mà hệ thống dự định.
