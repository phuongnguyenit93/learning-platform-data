# Nhiều đề nghị vay của cùng một khách hàng

Một khách hàng có thể đồng thời đề nghị nhiều khoản vay vì có các nhu cầu khác nhau, chẳng hạn vay mua nhà, vay bổ sung vốn kinh doanh hoặc vay tiêu dùng. Ngân hàng phải quản lý từng hồ sơ riêng để theo dõi mục đích vay, số tiền, tài sản bảo đảm, điều kiện phê duyệt và lịch giải ngân; đồng thời phải nhìn được tổng nghĩa vụ của cùng khách hàng để đánh giá khả năng trả nợ và giới hạn cấp tín dụng.

**Nhiều hồ sơ của cùng một khách hàng không mặc nhiên là hồ sơ trùng.** Một hồ sơ được gửi lại do timeout hoặc thao tác lặp phải được nhận diện là cùng một yêu cầu. Hai đề nghị vay riêng, có nhu cầu, mục đích, xác nhận và mã hồ sơ riêng, có thể được thẩm định và phê duyệt độc lập. Tuy nhiên, việc phê duyệt từng hồ sơ phải dựa trên tổng dư nợ, nghĩa vụ trả nợ, hạn mức, tài sản bảo đảm và các cam kết tín dụng liên quan của khách hàng.

Bài này tập trung vào nghiệp vụ nhiều đề nghị vay của cùng một khách hàng: nhận diện hồ sơ, phân biệt retry và nhu cầu vay độc lập, hợp nhất thông tin tín dụng, kiểm soát hạn mức và tài sản bảo đảm, xử lý phê duyệt song song, giải ngân, biến động dư nợ và đối soát. Không coi số hồ sơ là số khách hàng, cũng không cộng toàn bộ số tiền đề nghị thành dư nợ thực tế khi chưa có quyết định cấp tín dụng và giải ngân.

## 1. Phân biệt khách hàng, hồ sơ vay và khoản vay

Một khách hàng có thể có nhiều hồ sơ đề nghị vay và sau khi được phê duyệt có thể có nhiều hợp đồng hoặc tài khoản khoản vay. Các đối tượng này cần được liên kết nhưng không được dùng thay thế nhau.

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Khách hàng | Chủ thể có quan hệ tín dụng với ngân hàng, được nhận diện bằng hồ sơ khách hàng/CIF và giấy tờ định danh. | Khách hàng Nguyễn A có một mã khách hàng. |
| Đề nghị vay/hồ sơ vay | Một yêu cầu cấp tín dụng có mục đích, số tiền, thời hạn và bộ hồ sơ riêng. | Hồ sơ vay mua nhà và hồ sơ vay vốn kinh doanh. |
| Phương án vay | Cách sử dụng vốn, nguồn trả nợ và dòng tiền dự kiến cho một nhu cầu. | Mua căn hộ, bổ sung vốn lưu động. |
| Quyết định cấp tín dụng | Kết quả phê duyệt số tiền, điều kiện, thời hạn và giới hạn được cấp. | Phê duyệt tối đa 2 tỷ đồng trong 15 năm. |
| Hợp đồng tín dụng | Cam kết pháp lý giữa ngân hàng và bên vay theo quyết định đã phê duyệt. | Hợp đồng vay mua nhà. |
| Khoản vay/tài khoản khoản vay | Nghĩa vụ nợ đã phát sinh khi giải ngân, dùng để theo dõi gốc, lãi, phí và lịch trả nợ. | Tài khoản khoản vay 01 và khoản vay 02. |
| Lần giải ngân | Một lần ngân hàng thực hiện cấp tiền theo hợp đồng và điều kiện giải ngân. | Giải ngân đợt 1 cho nhà cung cấp. |

Một khách hàng có thể có một mã khách hàng nhưng nhiều hồ sơ, nhiều quyết định phê duyệt, nhiều hợp đồng và nhiều tài khoản khoản vay. Hồ sơ đề nghị chưa phải dư nợ. Quyết định phê duyệt chưa chắc đã tạo dư nợ gốc. Dư nợ phát sinh khi khoản vay được giải ngân và ghi sổ theo quy định.

### 1.1. Một khách hàng có thể có nhiều vai trò

Trong các hồ sơ khác nhau, cùng một cá nhân có thể là người vay chính, đồng vay, người bảo lãnh hoặc chủ tài sản bảo đảm. Vai trò phải được ghi nhận theo từng hồ sơ. Không mặc định nghĩa vụ của người bảo lãnh là dư nợ trực tiếp của họ, nhưng phải xem xét cam kết bảo lãnh và rủi ro nghĩa vụ tiềm tàng theo chính sách ngân hàng.

### 1.2. Nhận diện đúng cùng một khách hàng

Hồ sơ phải liên kết về đúng khách hàng dựa trên dữ liệu định danh và quy tắc hợp nhất hồ sơ của ngân hàng. Các trường thường cần kiểm tra gồm:

- Mã khách hàng/CIF.
- Giấy tờ định danh hoặc mã số pháp lý của tổ chức.
- Tên, ngày sinh/ngày thành lập và thông tin xác minh khác.
- Địa chỉ, thông tin liên hệ và dữ liệu KYC.
- Vai trò trong từng khoản vay: người vay, đồng vay, bảo lãnh, chủ tài sản.
- Nhóm khách hàng có liên quan nếu quy tắc cấp tín dụng yêu cầu tổng hợp theo nhóm.

Không gộp hai người chỉ vì trùng tên hoặc số điện thoại. Ngược lại, không để một khách hàng có nhiều CIF chưa được hợp nhất khiến các khoản vay hiện hữu bị bỏ sót khi thẩm định.

## 2. Vì sao một khách hàng nộp nhiều đề nghị vay

Các hồ sơ có thể phát sinh từ nhu cầu độc lập hoặc do gửi lặp. Ngân hàng phải xác định bản chất trước khi xử lý.

| Tình huống | Dấu hiệu | Cách xử lý |
|---|---|---|
| Nhu cầu vay độc lập | Mục đích, phương án, nguồn trả nợ hoặc thời điểm sử dụng vốn khác nhau. | Tạo hồ sơ riêng và thẩm định từng nhu cầu; đồng thời đánh giá tổng nghĩa vụ. |
| Hai khoản vay cho hai tài sản khác nhau | Hai hợp đồng mua bán/tài sản và bộ chứng từ riêng. | Xử lý hai hồ sơ; kiểm tra tổng hạn mức và tài sản bảo đảm. |
| Vay theo nhiều giai đoạn | Một phương án có nhiều đợt rút vốn trong một hạn mức đã duyệt. | Quản lý theo một hạn mức/hợp đồng và nhiều lần giải ngân nếu cấu trúc sản phẩm quy định như vậy. |
| Gửi lại cùng yêu cầu do timeout | Cùng mã hồ sơ gốc, cùng nội dung và cùng xác nhận. | Tra cứu hồ sơ gốc; không tạo hồ sơ mới. |
| Khách hàng bấm gửi nhiều lần nhưng mỗi lần tạo mã khác | Nội dung giống nhau, cùng mục đích/chứng từ và không có xác nhận riêng rõ ràng. | Đưa vào kiểm tra trùng; xác minh ý định trước khi coi là nhiều nhu cầu độc lập. |
| Hồ sơ mới thay thế hồ sơ cũ | Khách hàng thay đổi số tiền, kỳ hạn hoặc tài sản và xác nhận phiên bản mới. | Quản lý quan hệ thay thế/phiên bản; đóng hoặc rút hồ sơ cũ theo quy trình. |
| Vay bổ sung sau khi đã có khoản vay | Có nhu cầu vốn mới, nguồn trả nợ và đề nghị riêng. | Thẩm định khoản mới cùng tổng dư nợ, nghĩa vụ và tài sản bảo đảm hiện tại. |

### 2.1. Không gộp chỉ vì nội dung giống nhau

Hai đề nghị vay có thể cùng số tiền và cùng sản phẩm nhưng phục vụ hai mục đích khác nhau. Chỉ dựa vào số tiền, ngày nộp hoặc loại khoản vay để gộp sẽ làm mất nhu cầu hợp lệ. Cần xem mã hồ sơ, xác nhận khách hàng, mục đích, chứng từ và quan hệ giữa các phương án.

### 2.2. Không tách hồ sơ để né giới hạn

Ngược lại, một nhu cầu vay không được chia thành nhiều hồ sơ để né hạn mức phê duyệt, giới hạn sản phẩm, thẩm quyền cấp tín dụng hoặc yêu cầu kiểm soát. Nếu nhiều hồ sơ cùng phục vụ một phương án và một nghĩa vụ, phải xem xét tổng thể và áp dụng quy tắc gộp phù hợp.

## 3. Mã định danh và quan hệ giữa các hồ sơ

Mỗi hồ sơ đề nghị vay cần có mã riêng. Mã lần truyền hoặc mã phiên thao tác có thể khác nhau, nhưng phải liên kết về hồ sơ gốc nếu là retry.

| Mã/dữ liệu | Phạm vi | Mục đích |
|---|---|---|
| Mã khách hàng/CIF | Khách hàng | Tổng hợp các quan hệ và nghĩa vụ tín dụng. |
| Mã hồ sơ vay | Một đề nghị vay | Theo dõi quá trình thẩm định, phê duyệt và từ chối. |
| Mã lần gửi/yêu cầu | Một lần truyền hồ sơ | Nhận diện các lần gửi lại cùng hồ sơ. |
| Mã phương án vay | Một nhu cầu/phương án | Liên kết nhiều hồ sơ hoặc khoản vay thuộc cùng phương án nếu có. |
| Mã quyết định phê duyệt | Một quyết định cấp tín dụng | Theo dõi điều kiện, số tiền và thẩm quyền phê duyệt. |
| Mã hạn mức/facility | Một hạn mức được cấp | Theo dõi số đã sử dụng, chưa sử dụng và còn khả dụng. |
| Mã hợp đồng | Một cam kết tín dụng | Xác định nghĩa vụ pháp lý và điều kiện giải ngân. |
| Mã khoản vay | Một khoản nợ đã phát sinh | Theo dõi dư nợ gốc, lãi, phí và lịch trả. |
| Mã tài sản bảo đảm | Một tài sản | Theo dõi giá trị, tình trạng pháp lý và phân bổ bảo đảm. |

Một hồ sơ vay có thể được sửa trước khi phê duyệt. Cần lưu phiên bản nội dung, người thay đổi, thời điểm và xác nhận của khách hàng. Nếu thay đổi số tiền, mục đích, kỳ hạn, người vay hoặc tài sản bảo đảm sau khi phê duyệt, ngân hàng phải xác định có cần thẩm định/phê duyệt lại hay không.

### 3.1. Mối quan hệ hồ sơ thay thế và hồ sơ bổ sung

- **Hồ sơ thay thế:** hồ sơ mới thay cho đề nghị cũ; phải có quan hệ thay thế và trạng thái hồ sơ cũ rõ ràng.
- **Hồ sơ bổ sung:** đề nghị mới để cấp thêm vốn hoặc đáp ứng nhu cầu khác; tồn tại song song nếu được chấp thuận.
- **Hồ sơ cùng phương án:** nhiều hồ sơ/đợt có thể phục vụ một dự án; tổng vốn, tiến độ và nguồn trả nợ phải được xem xét cùng nhau.
- **Hồ sơ độc lập:** có phương án, chứng từ và nguồn trả nợ riêng; vẫn phải tổng hợp rủi ro ở cấp khách hàng.

## 4. Quy trình xử lý nhiều hồ sơ của cùng khách hàng

~~~mermaid
flowchart TD
    A[Khách hàng gửi đề nghị vay] --> B[Nhận diện khách hàng và mã hồ sơ]
    B --> C{Cùng hồ sơ đã tồn tại?}
    C -->|Có, cùng nội dung| D[Tra cứu hồ sơ gốc và trả trạng thái]
    C -->|Không| E[Tạo hồ sơ đề nghị mới]
    E --> F[Liên kết CIF và các vai trò liên quan]
    F --> G[Tổng hợp khoản vay, cam kết và tài sản bảo đảm]
    G --> H[Thẩm định từng phương án]
    H --> I[Đánh giá tổng nghĩa vụ và khả năng trả nợ]
    I --> J[Phê duyệt theo hạn mức và thẩm quyền]
    J --> K[Hoàn tất hợp đồng và điều kiện giải ngân]
    K --> L[Giải ngân và mở khoản vay]
    L --> M[Cập nhật dư nợ và hạn mức đã sử dụng]
    D --> N[Đối chiếu trạng thái hồ sơ]
    M --> N
~~~

Mỗi hồ sơ có trạng thái riêng, nhưng dữ liệu đánh giá rủi ro cần được cập nhật ở cấp khách hàng. Khi hồ sơ A được giải ngân trong lúc hồ sơ B đang thẩm định, người thẩm định B phải sử dụng thông tin dư nợ và hạn mức mới nhất, không dùng dữ liệu tại thời điểm B được nộp nếu đã có thay đổi trọng yếu.

## 5. Tổng hợp nghĩa vụ tín dụng của khách hàng

Đánh giá một hồ sơ riêng có thể cho kết quả đạt, nhưng tổng các khoản vay và cam kết của khách hàng có thể vượt khả năng trả nợ hoặc giới hạn cấp tín dụng. Vì vậy, ngân hàng cần tổng hợp tối thiểu:

- Dư nợ gốc hiện tại ở ngân hàng.
- Lãi và khoản phải trả đến hạn.
- Khoản vay đã phê duyệt nhưng chưa giải ngân.
- Hạn mức tín dụng còn có thể rút.
- Nghĩa vụ bảo lãnh, LC hoặc cam kết khác nếu thuộc phạm vi đánh giá.
- Khoản vay tại tổ chức tín dụng khác theo dữ liệu được phép sử dụng.
- Nghĩa vụ đồng vay/bảo lãnh theo chính sách.
- Khoản vay quá hạn, cơ cấu nợ hoặc có dấu hiệu suy giảm chất lượng.

Cần phân biệt dư nợ đã phát sinh với cam kết chưa giải ngân. Mức độ tính vào tổng rủi ro/hạn mức có thể khác theo chính sách và quy định áp dụng. Không cộng toàn bộ số tiền khách hàng đề nghị vào dư nợ hiện hữu, nhưng cũng không bỏ qua các cam kết đã được phê duyệt có thể phát sinh giải ngân.

### 5.1. Các lớp số liệu tín dụng

| Chỉ tiêu | Ý nghĩa | Có phải dư nợ gốc đã giải ngân? |
|---|---|---|
| Số tiền đề nghị | Nhu cầu khách hàng yêu cầu ngân hàng cấp. | Không. |
| Số tiền được phê duyệt | Mức cấp tín dụng tối đa theo quyết định. | Chưa chắc. |
| Hạn mức đã cam kết/chưa giải ngân | Phần ngân hàng có nghĩa vụ cho rút nếu đủ điều kiện. | Không phải dư nợ gốc, nhưng là cam kết cần quản lý. |
| Số tiền đã giải ngân | Tiền ngân hàng đã cấp theo hợp đồng. | Có, phát sinh dư nợ theo ghi sổ. |
| Dư nợ gốc hiện tại | Phần gốc chưa được hoàn trả. | Có. |
| Hạn mức còn khả dụng | Phần còn được rút sau khi trừ phần đã sử dụng/giữ chỗ theo quy tắc facility. | Không. |
| Nghĩa vụ trả nợ kỳ tới | Gốc, lãi và phí đến hạn. | Là dòng tiền phải trả, không phải toàn bộ dư nợ. |

### 5.2. Ví dụ tổng hợp trước và sau giải ngân

Khách hàng A có khoản vay hiện hữu và hai đề nghị mới:

| Khoản | Trạng thái | Số tiền | Ý nghĩa khi đánh giá |
|---|---|---:|---|
| Khoản vay cũ | Đang trả nợ | 400 triệu VND dư gốc | Dư nợ hiện hữu. |
| Hồ sơ A | Đang thẩm định | Đề nghị 700 triệu VND | Nhu cầu chưa được phê duyệt. |
| Hồ sơ B | Đã phê duyệt, chưa giải ngân | 300 triệu VND | Cam kết theo quyết định/hợp đồng nếu điều kiện có hiệu lực. |

Không được báo tổng dư nợ gốc là 1,4 tỷ đồng. Dư nợ gốc đã phát sinh hiện là 400 triệu đồng. Tuy nhiên, hồ sơ B có thể tạo cam kết 300 triệu đồng cần tính vào mức độ rủi ro/hạn mức theo chính sách. Hồ sơ A vẫn là nhu cầu đề nghị, chưa phải khoản cấp tín dụng.

Nếu hồ sơ B giải ngân đủ 300 triệu đồng, dư nợ gốc sẽ tăng lên 700 triệu đồng trước khi tính các khoản trả nợ/điều chỉnh. Hồ sơ A phải được cập nhật lại trên cơ sở tổng nghĩa vụ mới.

## 6. Đánh giá khả năng trả nợ khi có nhiều đề nghị

Khả năng trả nợ phải được đánh giá theo tổng nghĩa vụ, không chỉ theo từng khoản vay riêng. Ngân hàng cần xem thu nhập có thể xác minh, chi phí sinh hoạt, nghĩa vụ hiện tại, khoản trả nợ dự kiến và biến động dòng tiền.

### 6.1. Tổng hợp nghĩa vụ trả nợ định kỳ

Ví dụ giả định:

- Thu nhập ròng được ngân hàng chấp nhận: 50 triệu VND/tháng.
- Ngưỡng tỷ lệ nghĩa vụ trả nợ/thu nhập dùng trong ví dụ: 40%.
- Khoản vay hiện hữu phải trả: 6 triệu VND/tháng.
- Hồ sơ vay A dự kiến phải trả: 9 triệu VND/tháng.
- Hồ sơ vay B dự kiến phải trả: 8 triệu VND/tháng.

Ngưỡng nghĩa vụ trả nợ tối đa theo giả định:

50 triệu × 40% = 20 triệu VND/tháng.

Nếu phê duyệt cả A và B cùng khoản vay hiện hữu, tổng nghĩa vụ dự kiến là:

6 + 9 + 8 = 23 triệu VND/tháng.

Tỷ lệ nghĩa vụ trả nợ/thu nhập là 23/50 = 46%, cao hơn ngưỡng giả định 40%. Dù từng hồ sơ có thể đạt khi xem riêng, tổng thể không đạt theo giả định này. Ngân hàng có thể giảm số tiền, kéo dài kỳ hạn nếu phù hợp, yêu cầu nguồn trả nợ bổ sung có thể chứng minh hoặc từ chối một hồ sơ. Không được phê duyệt hai hồ sơ dựa trên cùng một phần thu nhập như thể đó là hai nguồn độc lập.

Ngưỡng 40% chỉ là giả định minh họa; ngân hàng áp dụng chính sách, sản phẩm và quy định có hiệu lực.

### 6.2. Nguồn thu nhập dùng chung

Nếu khách hàng dùng cùng một hợp đồng lao động, dòng tiền kinh doanh hoặc tài sản cho thuê để chứng minh nguồn trả nợ ở nhiều hồ sơ, phải tổng hợp một lần và phân bổ cho các nghĩa vụ. Không ghi nhận cùng một dòng tiền hai lần để làm cho cả hai hồ sơ cùng đạt.

### 6.3. Thu nhập biến động và dòng tiền theo mùa

Với khách hàng kinh doanh, thu nhập có thể theo mùa vụ hoặc chu kỳ thu tiền. Cần xem dòng tiền ròng, thời điểm thu và nghĩa vụ đến hạn của tất cả khoản vay. Hai khoản vay có thể cùng đến hạn trong một giai đoạn thấp điểm; đánh giá riêng từng khoản có thể bỏ sót rủi ro thiếu hụt dòng tiền.

## 7. Hạn mức cấp tín dụng và số tiền được phép giải ngân

Hạn mức phải được quản lý ở đúng cấp: khách hàng, nhóm khách hàng liên quan, sản phẩm, khoản vay hoặc facility theo chính sách.

| Thành phần | Cách hiểu |
|---|---|
| Hạn mức khách hàng | Mức tổng cấp tín dụng tối đa được phép cho khách hàng theo chính sách. |
| Hạn mức nhóm liên quan | Mức giới hạn áp dụng cho nhóm khách hàng có quan hệ cần tổng hợp. |
| Hạn mức sản phẩm | Giới hạn theo sản phẩm vay, mục đích hoặc phân khúc. |
| Hạn mức facility | Mức cam kết trong một hợp đồng/hạn mức có thể rút nhiều lần. |
| Số tiền được phê duyệt | Mức được phép cấp theo quyết định cụ thể. |
| Số tiền đã giải ngân | Phần hạn mức đã sử dụng và tạo dư nợ. |
| Số tiền đang giữ cho giải ngân | Phần đã phân bổ cho lệnh giải ngân đang xử lý, nếu sản phẩm có cơ chế này. |
| Hạn mức còn khả dụng | Phần có thể giải ngân tiếp sau khi trừ các khoản đã sử dụng/đặt chỗ. |

### 7.1. Ví dụ nhiều hồ sơ cùng tiêu thụ hạn mức khách hàng

Giả sử chính sách nội bộ cho khách hàng A tổng hạn mức 1 tỷ VND. Khách hàng có:

- Khoản vay hiện hữu còn dư nợ 400 triệu.
- Hồ sơ B đã phê duyệt và giải ngân 300 triệu.
- Hồ sơ C đang được đề nghị 500 triệu.

Nếu giới hạn được tính trên dư nợ và cam kết theo chính sách giả định, phần đã sử dụng/đã cam kết có thể là 700 triệu; phần còn có thể xem xét là 300 triệu. Không thể phê duyệt thêm toàn bộ 500 triệu chỉ vì hồ sơ C chưa có khoản vay riêng. Cần xem hồ sơ B còn cam kết chưa giải ngân không và quy tắc tính hạn mức cụ thể.

### 7.2. Không nhầm hạn mức được duyệt với tiền đã giải ngân

Quyết định phê duyệt 500 triệu không làm tài khoản khách hàng tăng 500 triệu và cũng chưa làm dư nợ gốc tăng nếu chưa giải ngân. Khi giải ngân từng đợt, dư nợ tăng theo số tiền thực tế được cấp. Phần chưa rút vẫn là hạn mức chưa sử dụng/cam kết theo điều khoản.

### 7.3. Hồ sơ song song phải cập nhật hạn mức theo thời gian thực nghiệp vụ

Nếu hai hồ sơ được phê duyệt gần nhau, ngân hàng phải kiểm tra tổng hạn mức trước khi phát hành quyết định cuối. Nếu một khoản được giải ngân trước khi khoản kia giải ngân, hạn mức còn lại phải cập nhật để lệnh sau không sử dụng số liệu cũ.

## 8. Tài sản bảo đảm dùng cho nhiều hồ sơ

Một tài sản có thể được đề xuất bảo đảm cho nhiều nghĩa vụ nếu pháp luật, hồ sơ pháp lý, hợp đồng và chính sách ngân hàng cho phép. Tuy nhiên, không được tính toàn bộ giá trị tài sản cho từng hồ sơ như thể mỗi hồ sơ có một tài sản riêng.

### 8.1. Thông tin cần tổng hợp

- Mã tài sản và chủ sở hữu.
- Giá trị định giá, ngày định giá và đơn vị định giá.
- Tình trạng pháp lý, quyền sở hữu và khả năng xử lý.
- Nghĩa vụ đã được bảo đảm.
- Thứ tự ưu tiên/đăng ký bảo đảm.
- Giá trị được phân bổ cho từng khoản vay.
- Tỷ lệ cho vay trên giá trị tài sản (LTV) theo chính sách.
- Phần giá trị còn có thể sử dụng để bảo đảm.
- Điều kiện bảo hiểm, kiểm tra và định giá lại.

### 8.2. Ví dụ một tài sản bảo đảm cho hai khoản vay

Tài sản nhà ở được định giá 3 tỷ VND. Theo giả định chính sách, giá trị được tính sau tỷ lệ khấu trừ là 2,1 tỷ VND. Khách hàng muốn dùng tài sản này cho hai khoản vay:

| Hồ sơ | Nhu cầu vay | Giá trị tài sản phân bổ |
|---|---:|---:|
| Vay mua nhà/cải tạo | 1,2 tỷ VND | 1,4 tỷ VND |
| Vay bổ sung vốn | 800 triệu VND | 700 triệu VND |
| Tổng | 2 tỷ VND | 2,1 tỷ VND |

Tổng giá trị phân bổ bằng 2,1 tỷ VND, không thể tiếp tục dùng toàn bộ 2,1 tỷ cho một hồ sơ thứ ba. Nếu một hồ sơ được giải ngân hoặc thay đổi hạn mức, phải cập nhật phần tài sản đã phân bổ và phần còn khả dụng.

Ví dụ này không xác định thứ tự ưu tiên pháp lý hoặc tỷ lệ bảo đảm cho mọi sản phẩm. Ngân hàng phải áp dụng hồ sơ đăng ký giao dịch bảo đảm, hợp đồng và quy định có hiệu lực.

### 8.3. Một tài sản không đồng nghĩa một nghĩa vụ

Nếu tài sản bảo đảm chung cho nhiều khoản vay, cần xác định hợp đồng bảo đảm bao phủ những nghĩa vụ nào, giới hạn giá trị, thứ tự ưu tiên và cách giải chấp khi một khoản được tất toán. Không tự động giải chấp toàn bộ tài sản khi một trong nhiều khoản vay được trả hết.

## 9. Thẩm định và phê duyệt nhiều hồ sơ

Mỗi hồ sơ cần có kết quả thẩm định riêng, nhưng quyết định phải đặt trong bức tranh tín dụng tổng thể của khách hàng.

| Nội dung | Đánh giá theo hồ sơ | Đánh giá tổng khách hàng |
|---|---|---|
| Mục đích vay | Có hợp pháp, phù hợp sản phẩm và chứng từ không? | Các mục đích có xung đột hoặc cùng tài trợ một chi phí không? |
| Nhu cầu vốn | Số tiền cần cho phương án này là bao nhiêu? | Tổng nhu cầu có bị tính trùng giữa các hồ sơ không? |
| Nguồn trả nợ | Dòng tiền của phương án này có đủ không? | Nguồn thu có bị dùng lặp cho nhiều khoản vay không? |
| Lịch trả nợ | Nghĩa vụ kỳ này là bao nhiêu? | Các kỳ trả nợ có dồn vào cùng thời điểm không? |
| Tài sản bảo đảm | Tài sản nào bảo đảm cho hồ sơ này? | Tài sản đã phân bổ cho khoản vay nào khác? |
| Hạn mức | Hồ sơ có nằm trong hạn mức sản phẩm không? | Tổng cấp tín dụng có vượt giới hạn khách hàng/nhóm liên quan không? |
| Rủi ro | Rủi ro riêng của phương án là gì? | Tương quan rủi ro giữa các khoản vay có làm tăng tổn thất không? |
| Phê duyệt | Ai có quyền duyệt khoản này? | Tổng hạn mức hoặc ngoại lệ có làm thay đổi cấp phê duyệt không? |

### 9.1. Cấp phê duyệt theo tổng mức

Một khoản vay nhỏ có thể thuộc thẩm quyền cấp thấp nếu xét riêng. Nhưng khi cộng với các khoản hiện hữu hoặc hồ sơ cùng đợt, tổng mức cấp tín dụng có thể vượt ngưỡng và cần cấp phê duyệt cao hơn. Phải áp dụng quy tắc tổng hợp theo chính sách, không tách hồ sơ để né thẩm quyền.

### 9.2. Phê duyệt có điều kiện

Quyết định có thể nêu điều kiện như bổ sung chứng từ, đăng ký tài sản bảo đảm, trả bớt khoản vay cũ hoặc hoàn tất bảo hiểm. Các điều kiện này phải gắn với hồ sơ/đợt giải ngân liên quan. Không giải ngân hồ sơ A chỉ vì hồ sơ B đã hoàn tất điều kiện nếu quyết định A còn điều kiện riêng.

### 9.3. Thay đổi sau phê duyệt

Nếu khách hàng thay đổi số tiền, mục đích, kỳ hạn, người đồng vay, tài sản hoặc nguồn trả nợ, ngân hàng phải đánh giá mức độ thay đổi. Thay đổi trọng yếu có thể cần thẩm định lại và phê duyệt lại. Không dùng quyết định đã duyệt cho một phương án khác.

## 10. Xử lý nhiều hồ sơ được thẩm định song song

Nhiều đơn vị có thể xử lý hồ sơ của cùng khách hàng cùng lúc. Mỗi đơn vị phải thấy các khoản vay và cam kết có liên quan để tránh phê duyệt trên dữ liệu cũ.

### 10.1. Dữ liệu phải được làm mới trước quyết định

Trước khi trình hoặc phát hành quyết định, cần cập nhật:

- Dư nợ và tình trạng trả nợ hiện tại.
- Hồ sơ mới được tiếp nhận sau thời điểm bắt đầu thẩm định.
- Quyết định phê duyệt mới và hạn mức còn lại.
- Lệnh giải ngân đang chờ hoặc đã hoàn tất.
- Tài sản bảo đảm đã phân bổ/thay đổi.
- Nghĩa vụ tại tổ chức tín dụng khác theo dữ liệu được phép truy vấn.
- Thay đổi thu nhập, việc làm, dòng tiền hoặc tình trạng pháp lý.

Nếu có sự kiện trọng yếu giữa lúc thẩm định và lúc phê duyệt, phải đánh giá lại. Không tiếp tục dùng bản chụp số liệu cũ nếu khách hàng vừa giải ngân một khoản vay lớn.

### 10.2. Hai quyết định cùng lúc

Nếu hai hồ sơ A và B cùng trình phê duyệt, mỗi hồ sơ có thể đạt khi xem riêng. Trước khi cả hai quyết định được phát hành, phải kiểm tra tổng hạn mức và tổng nghĩa vụ. Nếu chỉ một trong hai được chấp thuận theo hạn mức còn lại, phải ghi rõ hồ sơ nào được duyệt và lý do hồ sơ kia bị điều chỉnh/từ chối.

### 10.3. Một hồ sơ được giải ngân trong khi hồ sơ khác đang chờ

Hồ sơ đang chờ phải nhận được thay đổi dư nợ/hạn mức. Nếu khoản giải ngân mới làm giảm khả năng trả nợ hoặc làm tài sản bảo đảm không còn đủ, hồ sơ chờ cần được đánh giá lại trước khi quyết định hoặc giải ngân.

## 11. Giải ngân nhiều khoản vay cho cùng khách hàng

Giải ngân là thời điểm phát sinh dư nợ gốc. Phải kiểm tra riêng từng hợp đồng, điều kiện tiên quyết và số tiền còn được giải ngân.

| Kiểm tra trước giải ngân | Nội dung |
|---|---|
| Hợp đồng | Đã ký đúng chủ thể, đúng hạn mức và điều kiện chưa? |
| Điều kiện tiên quyết | Tài sản bảo đảm, bảo hiểm, vốn tự có và chứng từ đã hoàn tất chưa? |
| Mục đích | Chứng từ thanh toán có phù hợp mục đích vay không? |
| Số tiền | Không vượt số được duyệt và số còn khả dụng của facility. |
| Nguồn nhận | Tài khoản khách hàng/nhà cung cấp/người bán có đúng hợp đồng không? |
| Hạn mức tổng | Sau giải ngân, tổng cấp tín dụng có nằm trong giới hạn không? |
| Nghĩa vụ khác | Có khoản vay khác vừa quá hạn hoặc thay đổi trọng yếu không? |
| Phê duyệt | Đã có cấp duyệt cho thay đổi hoặc ngoại lệ nếu phát sinh chưa? |

### 11.1. Ví dụ hai khoản vay được giải ngân

Khách hàng A có hai hợp đồng:

- Khoản vay 1: 600 triệu VND để thanh toán mua nhà.
- Khoản vay 2: 200 triệu VND để bổ sung vốn kinh doanh.

Khi giải ngân đủ cả hai, dư nợ gốc tăng 800 triệu VND, mỗi khoản được theo dõi bằng mã khoản vay riêng. Nếu giải ngân khoản 1 trước, hồ sơ khoản 2 phải kiểm tra lại tổng hạn mức và khả năng trả nợ nếu có điều kiện yêu cầu cập nhật trước giải ngân.

### 11.2. Giải ngân từng phần

Nếu một hợp đồng cho phép giải ngân theo tiến độ, mỗi lần rút vốn cần mã lần giải ngân, ngày giá trị, số tiền và chứng từ riêng. Tổng số đã giải ngân cộng số đang được giữ cho lệnh giải ngân không được vượt hạn mức hợp đồng.

### 11.3. Không giải ngân hai lần do retry

Nếu lệnh giải ngân bị timeout sau khi ngân hàng đã ghi sổ hoặc đã chuyển tiền cho nhà cung cấp, lần gửi lại phải tra cứu mã lệnh gốc và trả trạng thái hiện hữu. Không tạo lệnh chi mới hoặc tăng dư nợ lần hai cho cùng đợt giải ngân.

## 12. Bút toán và biến động dư nợ

Ở giai đoạn nhận hồ sơ, thông thường chưa phát sinh bút toán cho vay. Phê duyệt có thể tạo cam kết theo dõi ngoài bảng hoặc cơ chế quản lý hạn mức tùy chính sách kế toán. Dư nợ gốc phát sinh khi giải ngân được ghi sổ.

### 12.1. Khi tiếp nhận đề nghị vay

| Sự kiện | Tác động số dư/dư nợ |
|---|---|
| Tạo hồ sơ | Không ghi tăng tiền gửi khách hàng và không ghi tăng dư nợ. |
| Thẩm định | Không phát sinh dư nợ gốc; có thể phát sinh phí thẩm định nếu sản phẩm quy định. |
| Phê duyệt | Ghi nhận quyết định/hạn mức cam kết theo quy định; chưa mặc nhiên ghi nhận dư nợ đã giải ngân. |
| Ký hợp đồng | Phát sinh nghĩa vụ cam kết theo điều khoản; chưa phải dư nợ gốc nếu chưa giải ngân. |
| Giải ngân | Ghi tăng khoản cho vay và ghi Có tiền vào tài khoản nhận hoặc ghi nhận dòng tiền chi trả. |

### 12.2. Bút toán giải ngân minh họa

Ngân hàng giải ngân 600 triệu VND vào tài khoản tiền gửi của khách hàng:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng – khoản vay 1 | 600.000.000 |  |
| Tiền gửi khách hàng |  | 600.000.000 |

Nếu tiền được chuyển thẳng cho người bán/nhà cung cấp, tài khoản Có có thể là tiền thanh toán hoặc tài khoản liên quan thay vì tiền gửi khách hàng. Cần theo dõi đúng người nhận và chứng từ giải ngân.

Khi giải ngân khoản vay thứ hai 200 triệu VND, ghi nhận một bút toán riêng gắn với mã khoản vay 2. Tổng dư nợ gốc tăng 800 triệu VND; không gộp hai khoản vào một mã khoản vay nếu hợp đồng và lịch trả nợ khác nhau.

### 12.3. Thu nợ và giảm dư nợ

Khi khách trả gốc 20 triệu VND cho khoản vay 1:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng/tiền nhận trả nợ | 20.000.000 |  |
| Cho vay khách hàng – khoản vay 1 |  | 20.000.000 |

Tiền lãi và phí được hạch toán riêng theo chính sách. Việc khách trả nợ khoản vay 1 không tự động làm giảm dư nợ khoản vay 2. Mỗi khoản có lịch trả, lãi suất, phí và trạng thái riêng.

### 12.4. Phân biệt dư nợ, lãi phải thu và phí

Báo cáo tổng nghĩa vụ khách hàng nên tách:

- Dư nợ gốc.
- Lãi trong hạn đã phát sinh/chưa thu.
- Lãi quá hạn hoặc khoản phạt theo quy định.
- Phí đến hạn/chưa thu.
- Cam kết chưa giải ngân.
- Khoản phải thu khác có liên quan.

Không cộng phí/lãi vào dư nợ gốc nếu chưa có căn cứ vốn hóa hoặc cơ cấu theo chính sách và quy định.

## 13. Phí hồ sơ và chi phí liên quan

Một khách hàng có nhiều hồ sơ có thể phát sinh phí theo từng hồ sơ, theo khoản vay, theo tài sản hoặc theo dịch vụ. Cần xác định phí nào thu một lần và phí nào thu riêng.

| Loại phí/chi phí | Cách xem xét |
|---|---|
| Phí thẩm định hồ sơ | Theo biểu phí và sự kiện tiếp nhận/thẩm định; không thu lặp do retry cùng hồ sơ. |
| Phí định giá tài sản | Có thể theo từng tài sản hoặc lần định giá; nếu dùng chung tài sản, không tự thu hai lần cho cùng một dịch vụ định giá nếu không có căn cứ. |
| Phí công chứng/đăng ký bảo đảm | Theo chứng từ và nghĩa vụ thực tế; có thể liên quan nhiều hợp đồng. |
| Phí cam kết/hạn mức | Theo facility và thời gian cam kết nếu sản phẩm quy định. |
| Phí giải ngân | Theo từng lần hoặc khoản giải ngân theo biểu phí. |
| Phí trả nợ trước hạn | Theo khoản vay và điều kiện hợp đồng. |
| Phí quản lý khoản vay | Theo sản phẩm và kỳ thu; không tính theo số hồ sơ nếu điều khoản không quy định. |

Nếu một hồ sơ bị rút trước khi thẩm định, phí có thể khác hồ sơ đã thẩm định hoặc đã định giá. Cần lưu sự kiện thu phí và bên chịu phí, không chỉ lưu tổng phí theo khách hàng.

## 14. Tình huống thực hành: hai đề nghị vay của một khách hàng

Khách hàng A đã có khoản vay mua xe, đồng thời gửi hai đề nghị mới. Dữ kiện giả định:

| Thông tin | Giá trị |
|---|---:|
| Mã khách hàng | CIF-001 |
| Dư nợ gốc khoản vay mua xe | 300 triệu VND |
| Nghĩa vụ trả khoản vay mua xe | 5 triệu VND/tháng |
| Thu nhập ròng được chấp nhận | 45 triệu VND/tháng |
| Ngưỡng nghĩa vụ trả nợ/thu nhập giả định | 40% |
| Hồ sơ A – vay mua nhà | Đề nghị 1,2 tỷ VND; trả dự kiến 15 triệu/tháng |
| Hồ sơ B – vay vốn kinh doanh | Đề nghị 500 triệu VND; trả dự kiến 8 triệu/tháng |
| Hạn mức tổng giả định cho khách hàng | 1,5 tỷ VND |
| Tài sản bảo đảm | Một căn nhà được định giá 2,4 tỷ VND; giá trị được chấp nhận sau khấu trừ là 1,68 tỷ VND |

### 14.1. Câu hỏi cần xử lý

1. Hai hồ sơ A và B có phải cùng một yêu cầu bị gửi lại hay là hai nhu cầu vay riêng?
2. Tổng nghĩa vụ trả nợ/tháng nếu duyệt cả hai là bao nhiêu?
3. Tỷ lệ nghĩa vụ trả nợ/thu nhập có vượt ngưỡng giả định không?
4. Tổng dư nợ và hạn mức cam kết sau khi phê duyệt/giải ngân từng hồ sơ là bao nhiêu?
5. Căn nhà có thể bảo đảm cho cả hai khoản vay không, và cần phân bổ giá trị thế nào?
6. Nếu hồ sơ A giải ngân trước khi hồ sơ B được phê duyệt, B phải cập nhật dữ liệu nào?
7. Nếu yêu cầu giải ngân hồ sơ A bị gửi lại sau timeout, ngân hàng cần kiểm tra gì trước khi thực hiện tiếp?

### 14.2. Tự đối chiếu kết quả

Nếu duyệt cả hai, nghĩa vụ trả nợ dự kiến là:

5 + 15 + 8 = 28 triệu VND/tháng.

Ngưỡng theo giả định là:

45 × 40% = 18 triệu VND/tháng.

Tỷ lệ tổng nghĩa vụ là 28/45, xấp xỉ 62,2%, vượt ngưỡng giả định. Vì vậy, không thể kết luận cả hai hồ sơ đều đủ điều kiện chỉ từ kết quả thẩm định riêng. Cần điều chỉnh phương án, giảm số tiền, xem xét nguồn trả nợ bổ sung hợp lệ hoặc từ chối theo chính sách.

Dư nợ gốc hiện hữu là 300 triệu VND. Hai khoản đề nghị 1,2 tỷ và 500 triệu chưa phải dư nợ. Nếu cả hai được phê duyệt nhưng chưa giải ngân, cần báo cáo riêng hạn mức/cam kết theo chính sách. Nếu giải ngân đủ cả hai, dư nợ gốc sẽ tăng thêm 1,7 tỷ VND, thành 2 tỷ VND trước các khoản trả nợ.

Tài sản có giá trị được chấp nhận 1,68 tỷ VND. Không được phân bổ 1,68 tỷ cho từng hồ sơ. Nếu tổng nghĩa vụ cần bảo đảm vượt giá trị có thể phân bổ, phải có tài sản bổ sung hoặc điều chỉnh số tiền/điều kiện. Cách phân bổ và thứ tự ưu tiên phải theo hợp đồng và đăng ký bảo đảm thực tế.

## 15. Phân biệt retry hồ sơ với nhiều đề nghị vay hợp lệ

Đây là kiểm soát quan trọng khi khách hàng gửi hồ sơ qua ứng dụng, quầy hoặc kênh đối tác.

**Retry cùng hồ sơ** là cùng một đề nghị đã được khách hàng xác nhận, gửi lại do mất kết nối, timeout hoặc không nhận được phản hồi. Ngân hàng phải tra cứu hồ sơ gốc, giữ nguyên nội dung và trả trạng thái hiện tại. Không tạo mã hồ sơ, phí thẩm định, lượt tra cứu tín dụng hoặc quyết định mới chỉ vì lần truyền lại.

**Nhiều đề nghị vay hợp lệ** là các nhu cầu riêng, mỗi nhu cầu có mã hồ sơ và xác nhận riêng. Mỗi hồ sơ có thể có bộ chứng từ, phương án, thẩm định và quyết định riêng. Tổng nghĩa vụ và hạn mức vẫn phải được đánh giá chung.

| Tình huống | Dấu hiệu | Xử lý |
|---|---|---|
| Cùng hồ sơ gửi lại do timeout | Cùng mã hồ sơ gốc, nội dung và phiên bản xác nhận. | Trả trạng thái hồ sơ gốc; không tạo hồ sơ hoặc phí mới. |
| Cùng mã hồ sơ nhưng số tiền thay đổi | Cùng định danh, nội dung kinh tế khác. | Từ chối xung đột hoặc yêu cầu quy trình sửa hồ sơ có xác nhận. |
| Hai hồ sơ có mã riêng và mục đích riêng | Hai xác nhận và chứng từ/nhu cầu riêng. | Thẩm định độc lập, tổng hợp rủi ro ở cấp khách hàng. |
| Hồ sơ mới thay thế hồ sơ cũ | Có yêu cầu thay thế và xác nhận của khách hàng. | Liên kết hồ sơ cũ, đóng/rút hồ sơ cũ theo quy trình. |
| Hai hồ sơ cùng một hóa đơn hoặc hợp đồng mua bán | Có nguy cơ tài trợ trùng một nghĩa vụ. | Kiểm tra chứng từ và số tiền đã được tài trợ; chỉ cấp phần chưa được tài trợ nếu đủ điều kiện. |
| Hai hồ sơ dùng chung tài sản bảo đảm | Cùng mã tài sản. | Kiểm tra giá trị còn lại, thứ tự ưu tiên và phân bổ bảo đảm. |
| Hai hồ sơ giải ngân đồng thời | Cùng khách hàng và hạn mức tổng. | Cập nhật hạn mức/dư nợ theo thứ tự; không để cả hai dùng cùng phần hạn mức còn lại. |

### 15.1. Ví dụ retry cùng hồ sơ

Khách hàng A nộp hồ sơ vay 500 triệu VND với mã APP-2026-00081. Ứng dụng không nhận được phản hồi và gửi lại hai lần. Cả ba lần truyền phải liên kết với mã hồ sơ gốc. Ngân hàng chỉ có một hồ sơ thẩm định, một bộ phí theo biểu phí và một luồng phê duyệt.

### 15.2. Ví dụ hai hồ sơ độc lập

Khách hàng A nộp hồ sơ APP-2026-00081 để vay mua nhà và APP-2026-00082 để vay vốn kinh doanh. Hai hồ sơ có xác nhận riêng, chứng từ riêng và nguồn trả nợ riêng. Ngân hàng xử lý riêng từng hồ sơ nhưng tổng hợp khoản vay hiện hữu, nghĩa vụ trả nợ, hạn mức và tài sản bảo đảm trước khi ra quyết định.

### 15.3. Một hồ sơ được gửi lại với mã kỹ thuật mới

Nếu kênh tạo mã yêu cầu mới mỗi lần retry, ngân hàng cần sử dụng mã chỉ thị gốc hoặc dữ liệu liên kết đã được thống nhất để tra cứu. Không dựa vào mã lần truyền mới để tạo hồ sơ mới. Nếu không đủ bằng chứng xác định là retry hay yêu cầu mới, cần chuyển xác minh thay vì tự động gộp hoặc tự động tạo khoản vay.

## 16. Xử lý thay đổi, rút và từ chối hồ sơ

Mỗi hồ sơ cần có trạng thái và lịch sử riêng. Việc rút hoặc từ chối một hồ sơ không tự động làm thay đổi hồ sơ khác.

| Sự kiện | Xử lý ở hồ sơ liên quan | Ảnh hưởng hồ sơ khác |
|---|---|---|
| Khách rút hồ sơ A | Đóng A theo lý do và thời điểm rút. | B vẫn tiếp tục nếu độc lập; cập nhật tổng nhu cầu/hạn mức nếu A từng có cam kết. |
| Hồ sơ A bị từ chối | Lưu lý do và ngày quyết định. | B được thẩm định riêng; thông tin rủi ro liên quan vẫn cần xem xét. |
| Hồ sơ A được phê duyệt có điều kiện | Theo dõi điều kiện của A. | Không tự coi B đã đáp ứng điều kiện tương tự. |
| Hồ sơ B thay thế A | Ghi quan hệ thay thế và trạng thái đóng/rút A. | Không để hai hồ sơ cùng tiêu thụ hạn mức cho cùng phương án. |
| Khách thay đổi thu nhập hoặc tình trạng nợ | Cập nhật dữ liệu khách hàng. | Đánh giá lại các hồ sơ đang thẩm định và quyết định chưa giải ngân nếu thay đổi trọng yếu. |
| Khoản vay hiện hữu quá hạn | Cập nhật trạng thái quan hệ tín dụng. | Xem xét ảnh hưởng theo chính sách đối với các hồ sơ mới và cam kết chưa giải ngân. |

### 16.1. Hồ sơ bị từ chối rồi nộp lại

Nếu khách hàng nộp lại sau khi bị từ chối, cần xác định đây là đề nghị mới hay yêu cầu xem xét lại. Hồ sơ mới phải nêu thay đổi về mục đích, nguồn trả nợ, tài sản, số tiền hoặc dữ liệu đã khắc phục. Không xóa quyết định từ chối cũ để tạo lịch sử như thể hồ sơ chưa từng được đánh giá.

### 16.2. Rút một hồ sơ không xóa nghĩa vụ khoản vay khác

Khách hàng có thể rút hồ sơ B trong khi khoản vay A đã giải ngân. Việc rút B không làm giảm dư nợ A và không giải phóng tài sản bảo đảm đang bảo đảm cho A trừ khi có thủ tục giải chấp hợp lệ.

## 17. Tải cao, độ trễ và tính đúng của số dư tín dụng

Nhiều hồ sơ của cùng khách hàng có thể được tạo, phê duyệt và giải ngân đồng thời. Ngân hàng phải bảo đảm tổng hạn mức và dư nợ không bị vượt do các đơn vị dùng dữ liệu cũ.

### 17.1. Nhiều hồ sơ được phê duyệt đồng thời

Nếu hai hồ sơ cùng khách hàng cùng được trình duyệt, mỗi hồ sơ không được chỉ nhìn hạn mức còn lại trước khi hồ sơ kia được phê duyệt. Cần cập nhật tổng hạn mức đã cấp/cam kết và áp dụng cấp phê duyệt theo tổng mức nếu chính sách yêu cầu.

### 17.2. Hai lệnh giải ngân đồng thời

Giả sử facility còn 500 triệu VND khả dụng. Hai lệnh giải ngân riêng, mỗi lệnh 350 triệu VND, đến đồng thời. Tổng yêu cầu 700 triệu vượt phần còn lại. Ngân hàng chỉ được thực hiện theo thứ tự và điều kiện đã quy định; không để cả hai lệnh cùng sử dụng số dư hạn mức cũ 500 triệu.

Nếu hai lệnh là hai lần giải ngân hợp lệ nhưng cùng thuộc một facility, cần kiểm tra số đã giải ngân, số đang chờ và phần còn lại. Nếu hai lệnh là retry của cùng một lần giải ngân, chỉ một lần được ghi nhận.

### 17.3. Dữ liệu tín dụng phải được cập nhật đúng mốc

Các mốc cần theo dõi gồm:

- Tiếp nhận hồ sơ mới.
- Phê duyệt hạn mức.
- Ký hợp đồng.
- Hoàn tất điều kiện tiên quyết.
- Đặt chỗ cho lệnh giải ngân.
- Giải ngân thành công.
- Thu nợ gốc/lãi.
- Cơ cấu, gia hạn hoặc chuyển nhóm nợ.
- Tất toán và giải chấp.

Mỗi mốc có thể làm thay đổi chỉ tiêu khác nhau. Ví dụ phê duyệt làm tăng cam kết theo chính sách, giải ngân làm tăng dư nợ gốc, thu gốc làm giảm dư nợ, còn thu lãi không làm giảm gốc.

### 17.4. Độ trễ và SLA

Cần xác định SLA cho:

- Tra cứu tổng quan quan hệ tín dụng của khách hàng.
- Cập nhật hồ sơ mới vào danh sách đang thẩm định.
- Cập nhật quyết định phê duyệt và hạn mức.
- Cập nhật lệnh giải ngân và dư nợ.
- Cập nhật khoản trả nợ và tình trạng quá hạn.
- Đồng bộ tài sản bảo đảm và phần giá trị còn khả dụng.
- Đối soát khoản vay và tài khoản tiền gửi.

Theo dõi P95/P99 cho tra cứu khách hàng, thời gian cập nhật dư nợ/hạn mức, số hồ sơ chờ cập nhật, số lần vượt hạn mức, giải ngân trùng và khoản vay chưa khớp sổ. SLA hiển thị hồ sơ không thay thế thời điểm ghi sổ tài chính.

## 18. Đối soát nhiều hồ sơ và khoản vay của cùng khách hàng

Đối soát cần nối từ hồ sơ đề nghị đến quyết định, hợp đồng, giải ngân và sổ khoản vay.

| Nguồn | Dữ liệu cần đối chiếu | Mục tiêu |
|---|---|---|
| Hồ sơ khách hàng/CIF | Định danh và vai trò trong từng hồ sơ. | Không bỏ sót khoản vay do trùng hoặc sai CIF. |
| Hồ sơ đề nghị | Mã hồ sơ, số tiền, mục đích, phiên bản và trạng thái. | Phân biệt hồ sơ độc lập, thay thế và retry. |
| Quyết định phê duyệt | Số tiền, hạn mức, điều kiện, thời hạn và cấp duyệt. | Xác định số được cấp hợp lệ. |
| Hợp đồng tín dụng | Bên vay, tài sản, mục đích, lịch trả và điều kiện giải ngân. | Xác định nghĩa vụ pháp lý. |
| Lệnh giải ngân | Mã lần giải ngân, số tiền, người nhận, ngày giá trị. | Xác định tiền đã cấp thực tế. |
| Sổ khoản vay | Dư nợ gốc, lãi, phí, ngày đến hạn và trạng thái. | Xác định nghĩa vụ còn lại. |
| Sổ tiền gửi/thanh toán | Dòng tiền ghi Có khi giải ngân, ghi Nợ khi trả nợ. | Đối chiếu dòng tiền khách hàng. |
| Hồ sơ tài sản bảo đảm | Giá trị, phân bổ, thứ tự ưu tiên và tình trạng pháp lý. | Không dùng trùng giá trị bảo đảm. |
| Báo cáo hạn mức | Đã cấp, cam kết, đã sử dụng và còn khả dụng. | Kiểm soát tổng cấp tín dụng. |

### 18.1. Đối soát số tiền đề nghị với số tiền thực tế

Không dùng số tiền đề nghị để đối soát dư nợ. Cần lần theo:

- Số tiền đề nghị.
- Số tiền phê duyệt.
- Số tiền ký hợp đồng.
- Số tiền được phép giải ngân.
- Số tiền đã giải ngân từng lần.
- Số gốc đã trả.
- Dư nợ gốc còn lại.

Nếu khách đề nghị 1 tỷ, được duyệt 800 triệu, ký hợp đồng 800 triệu và giải ngân 500 triệu, dư nợ gốc phát sinh từ khoản này là 500 triệu trước các khoản trả nợ. Phần 300 triệu còn lại là hạn mức chưa giải ngân nếu hợp đồng còn hiệu lực.

### 18.2. Đối soát tổng nghĩa vụ

Tổng nghĩa vụ trả nợ kỳ tới phải cộng các khoản đến hạn của mọi khoản vay có liên quan. Cần tránh:

- Bỏ sót khoản vay do khách có nhiều CIF.
- Cộng lặp một khoản vay do hồ sơ bị gửi lại.
- Coi toàn bộ hạn mức chưa giải ngân là dư nợ gốc.
- Bỏ qua cam kết chưa giải ngân khi chính sách yêu cầu tính vào giới hạn.
- Dùng cùng một nguồn thu nhập hoặc tài sản bảo đảm cho nhiều hồ sơ mà không phân bổ.
- Không cập nhật khoản vay vừa giải ngân khi hồ sơ khác đang chờ duyệt.

## 19. Ngoại lệ nghiệp vụ và cách xử lý

| Ngoại lệ | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Một khách hàng có nhiều CIF | Hồ sơ vay không tổng hợp đủ khoản hiện hữu. | Xác minh và hợp nhất quan hệ theo quy tắc; cập nhật đánh giá tín dụng. |
| Cùng hồ sơ bị tạo nhiều mã | Nội dung và xác nhận giống nhau, có dấu hiệu retry. | Liên kết mã lần truyền về hồ sơ gốc; đóng bản ghi trùng theo quy trình. |
| Hai hồ sơ cùng một hóa đơn | Cùng chứng từ được dùng để đề nghị tài trợ nhiều lần. | Xác minh số tiền đã tài trợ và phần nghĩa vụ còn lại. |
| Một tài sản bảo đảm cho nhiều khoản vay | Giá trị tài sản bị tính lặp. | Kiểm tra hợp đồng bảo đảm, thứ tự ưu tiên và phân bổ giá trị. |
| Hai hồ sơ cùng dùng một nguồn thu nhập | Khả năng trả nợ bị đánh giá cao hơn thực tế. | Tổng hợp nghĩa vụ và nguồn thu một lần; tính lại tỷ lệ trả nợ. |
| Hồ sơ A giải ngân khi hồ sơ B đang chờ | Dữ liệu B đã cũ. | Làm mới dư nợ, hạn mức và tài sản trước khi quyết định/giải ngân B. |
| Hai khoản được phê duyệt vượt tổng hạn mức | Quyết định riêng không kiểm tra tổng thể. | Dừng phát hành/giải ngân phần vượt; trình cấp có thẩm quyền điều chỉnh. |
| Hai lệnh giải ngân cùng vượt phần còn lại | Cả hai cùng dùng hạn mức cũ. | Tra cứu trạng thái, xác định lệnh hợp lệ và xử lý phần vượt theo hợp đồng. |
| Retry lệnh giải ngân sau timeout | Có nguy cơ tăng dư nợ hoặc chuyển tiền hai lần. | Tra cứu mã lệnh gốc và bút toán; không tạo lệnh mới. |
| Hồ sơ bị rút nhưng đã có cam kết | Trạng thái hồ sơ đã đóng nhưng facility còn hiệu lực. | Xác định quyền hủy cam kết và giải phóng hạn mức theo hợp đồng. |
| Khách hàng quá hạn khoản vay cũ | Hồ sơ mới vẫn được xử lý bằng dữ liệu cũ. | Cập nhật tình trạng nợ và đánh giá ảnh hưởng theo chính sách. |
| Tài sản đã giải chấp ở hồ sơ này nhưng còn bảo đảm hồ sơ khác | Giải chấp toàn bộ nhầm lẫn. | Chỉ giải chấp phần nghĩa vụ/tài sản được phép; kiểm tra các bảo đảm còn hiệu lực. |
| Khoản vay được tất toán nhưng phí/lãi còn phải thu | Hồ sơ bị đóng quá sớm. | Đối chiếu toàn bộ nghĩa vụ trước khi đóng quan hệ khoản vay. |

## 20. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra việc quản lý nhiều đề nghị vay của cùng khách hàng. Hạn mức, ngưỡng trả nợ, phí và SLA cụ thể lấy theo chính sách sản phẩm và quy định áp dụng.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Một khách hàng nộp hai đề nghị vay có mục đích riêng. | Tạo hai mã hồ sơ; liên kết cùng CIF; thẩm định riêng và tổng hợp rủi ro chung. |
| AC-02 | Cùng một hồ sơ được gửi lại sau timeout. | Các lần truyền liên kết một mã hồ sơ gốc; không tạo hồ sơ/phí/lượt thẩm định trùng. |
| AC-03 | Cùng mã hồ sơ nhưng thay đổi số tiền hoặc mục đích. | Từ chối xung đột hoặc yêu cầu phiên bản sửa có xác nhận; không âm thầm thay nội dung. |
| AC-04 | Hai hồ sơ có cùng số tiền và sản phẩm nhưng chứng từ riêng. | Không tự gộp; xác minh nhu cầu và xử lý riêng nếu hợp lệ. |
| AC-05 | Hai hồ sơ cùng một hóa đơn hoặc hợp đồng mua bán. | Phát hiện nguy cơ tài trợ trùng; chỉ cấp phần nghĩa vụ chưa được tài trợ nếu đủ điều kiện. |
| AC-06 | Một khách hàng có nhiều CIF hoặc hồ sơ định danh trùng. | Xác minh và tổng hợp quan hệ tín dụng theo quy tắc; không bỏ sót dư nợ hiện hữu. |
| AC-07 | Một khách hàng là người vay trong hồ sơ này và bảo lãnh trong hồ sơ khác. | Lưu đúng vai trò; tính nghĩa vụ theo chính sách, không gán nhầm dư nợ trực tiếp. |
| AC-08 | Hồ sơ A và B được thẩm định song song. | Cả hai nhìn thấy dữ liệu tín dụng liên quan và cập nhật trọng yếu trước quyết định. |
| AC-09 | Khoản vay hiện hữu phát sinh quá hạn khi hồ sơ mới đang thẩm định. | Hồ sơ mới được cập nhật tình trạng và đánh giá lại theo chính sách. |
| AC-10 | Hai hồ sơ dùng chung một nguồn thu nhập. | Nguồn thu được tính một lần; tổng nghĩa vụ trả nợ được đánh giá chung. |
| AC-11 | Tổng nghĩa vụ trả nợ vượt ngưỡng chính sách. | Không phê duyệt cả hai theo kết quả riêng lẻ; điều chỉnh hoặc từ chối theo thẩm quyền. |
| AC-12 | Hai hồ sơ cùng dùng một tài sản bảo đảm. | Giá trị tài sản được phân bổ; không tính trùng toàn bộ giá trị cho từng khoản. |
| AC-13 | Tài sản đã bảo đảm khoản vay khác. | Kiểm tra nghĩa vụ, thứ tự ưu tiên và phần giá trị còn khả dụng trước khi nhận bảo đảm mới. |
| AC-14 | Tổng đề nghị vượt hạn mức khách hàng. | Tổng hợp theo chính sách; trình đúng cấp phê duyệt hoặc điều chỉnh số tiền. |
| AC-15 | Hồ sơ được phê duyệt nhưng chưa giải ngân. | Theo dõi hạn mức/cam kết riêng; không ghi tăng dư nợ gốc. |
| AC-16 | Hai khoản vay được giải ngân riêng. | Mỗi khoản có mã khoản vay và bút toán riêng; tổng dư nợ tăng theo số tiền thực giải ngân. |
| AC-17 | Một facility được giải ngân nhiều lần. | Tổng giải ngân không vượt hạn mức; mỗi lần có mã và chứng từ riêng. |
| AC-18 | Hai lệnh giải ngân đồng thời vượt hạn mức còn lại. | Chỉ thực hiện theo thứ tự/điều kiện được quy định; không vượt phần hạn mức khả dụng. |
| AC-19 | Lệnh giải ngân bị gửi lại sau timeout. | Tra cứu trạng thái gốc; không chuyển tiền hoặc ghi tăng dư nợ lần hai. |
| AC-20 | Hồ sơ A bị rút, hồ sơ B vẫn đang thẩm định. | Đóng A đúng trạng thái; B tiếp tục độc lập và cập nhật phần hạn mức liên quan. |
| AC-21 | Hồ sơ mới thay thế hồ sơ cũ. | Lưu quan hệ thay thế; hồ sơ cũ không tiếp tục tiêu thụ hạn mức cho cùng phương án. |
| AC-22 | Khách hàng trả nợ khoản vay 1. | Giảm dư nợ khoản vay 1 theo số gốc trả; không tự giảm dư nợ khoản vay 2. |
| AC-23 | Một khoản vay tất toán nhưng còn khoản vay khác cùng tài sản bảo đảm. | Chỉ giải chấp theo phạm vi nghĩa vụ được phép; bảo đảm còn lại vẫn được theo dõi. |
| AC-24 | Phí thẩm định/định giá phát sinh ở nhiều hồ sơ. | Thu theo sự kiện và biểu phí; retry cùng hồ sơ không thu lặp. |
| AC-25 | Đối soát tổng quan khách hàng cuối ngày. | Dư nợ, cam kết, hạn mức, giải ngân, trả nợ và tài sản bảo đảm khớp theo từng hồ sơ/khoản vay. |
| AC-26 | Tải cao với nhiều hồ sơ và lệnh giải ngân đồng thời. | Dữ liệu tổng hợp cập nhật trong SLA; không vượt hạn mức, không ghi trùng; P95/P99 đạt ngưỡng đã thống nhất. |

Một ca nghiệm thu phải lưu mã khách hàng, mã hồ sơ, mã lần gửi, mã quyết định, mã hợp đồng, mã facility, mã khoản vay, số tiền đề nghị/phê duyệt/giải ngân, dư nợ, nghĩa vụ trả nợ, tài sản bảo đảm và kết quả đối soát. Không chấp nhận kết luận “hai hồ sơ trùng” chỉ dựa vào cùng tên hoặc cùng số tiền; cũng không chấp nhận kết luận “hai hồ sơ độc lập” nếu cùng tài trợ một hóa đơn hoặc cùng sử dụng một nghĩa vụ mà chưa được xác minh.

## 21. Checklist rà soát nhiều đề nghị vay của cùng khách hàng

- Các hồ sơ có cùng CIF và định danh khách hàng đã được xác minh chưa?
- Mỗi hồ sơ có mã riêng và nội dung được khách hàng xác nhận không?
- Có lần gửi lại cùng hồ sơ do timeout hoặc mất phản hồi không?
- Hai hồ sơ là nhu cầu riêng, hồ sơ thay thế hay cùng tài trợ một nghĩa vụ?
- Có hóa đơn, hợp đồng mua bán hoặc chứng từ bị dùng lặp không?
- Vai trò người vay, đồng vay, bảo lãnh và chủ tài sản có được ghi riêng không?
- Tổng dư nợ gốc hiện hữu là bao nhiêu?
- Có hạn mức đã phê duyệt/chưa giải ngân hoặc lệnh giải ngân đang chờ không?
- Tổng nghĩa vụ trả nợ kỳ tới của tất cả khoản vay là bao nhiêu?
- Nguồn thu nhập có bị tính lặp cho nhiều hồ sơ không?
- Tài sản bảo đảm đã được phân bổ cho khoản vay nào và còn giá trị khả dụng bao nhiêu?
- Tổng hạn mức khách hàng/nhóm liên quan có bị vượt không?
- Cấp phê duyệt có đúng theo tổng mức và ngoại lệ không?
- Các điều kiện tiên quyết của từng hợp đồng đã hoàn tất chưa?
- Lệnh giải ngân có đang chờ hoặc đã ghi sổ trước đó không?
- Số tiền thực giải ngân có khớp hợp đồng, người nhận và chứng từ không?
- Dư nợ gốc, lãi, phí và hạn mức còn lại có được theo dõi riêng từng khoản không?
- Khi một khoản vay tất toán, tài sản bảo đảm còn liên quan khoản khác không?
- Đối soát cuối ngày có giải thích được mọi thay đổi ở cấp hồ sơ, khoản vay và khách hàng không?

Ngân hàng quản lý đúng nhiều đề nghị vay khi mỗi nhu cầu có hồ sơ và quyết định riêng, còn toàn bộ dư nợ, cam kết, nghĩa vụ trả nợ và tài sản bảo đảm được tổng hợp ở cấp khách hàng theo chính sách. Gửi lại cùng một hồ sơ không tạo thêm hồ sơ, phí hoặc lần giải ngân; hai đề nghị độc lập vẫn được xem xét riêng nếu có căn cứ riêng. Chỉ số dư nợ gốc thực giải ngân mới phản ánh khoản vay đã phát sinh, trong khi hạn mức được duyệt/chưa giải ngân phải được theo dõi như cam kết. Đối soát theo mã hồ sơ, hợp đồng, khoản vay và từng lần giải ngân giúp ngân hàng giải thích được tổng nghĩa vụ và ngăn cấp tín dụng vượt giới hạn.

