# Hoàn học phí khi lớp bị nhà trường hủy

> **Trọng tâm bài học:** Xác định quyền được điều chỉnh học phí của từng lần đăng ký khi nhà trường hủy lớp học phần, đồng thời bảo vệ phương án học tiếp của người học. **Nguyên tắc cốt lõi:** Giảm nghĩa vụ không đồng nghĩa hoàn tiền; mỗi phần tiền chỉ được xử lý một lần, đúng nguồn, đúng cơ sở và phiên bản chính sách có căn cứ.

## Mục tiêu học tập

- Phân biệt hủy lớp học phần với rút đăng ký, hủy lần thi và dừng một học phần trong chương trình.
- Xác định tập lần đăng ký bị ảnh hưởng bằng quyết định hủy, cơ sở, kỳ và phiên bản chính sách áp dụng.
- Tính riêng giảm nghĩa vụ, giảm công nợ và tiền cần phân xử lý, kể cả miễn giảm và nguồn tài trợ.
- Thiết kế phương án chuyển lớp gắn với chương trình áp dụng cho khóa, kiểm tra điều kiện học và phần tiền còn khả dụng.
- Kiểm chứng điều kiện đóng hồ sơ bằng kết quả học vụ, điều chỉnh nghĩa vụ và đối soát chi trả, kể cả lệnh chưa rõ kết quả.

## 1. Phạm vi và nguyên tắc nghiệp vụ

Trong quản lý đào tạo từ tuyển sinh đến tốt nghiệp, một **lớp học phần bị nhà trường hủy** có thể làm phát sinh đồng thời hai việc: điều chỉnh kế hoạch học của người học và xử lý nghĩa vụ học phí gắn với lần đăng ký vào lớp đó. Hai việc liên quan nhưng không thay thế nhau. Đã gỡ lịch học không có nghĩa là đã hoàn tiền; đã chuyển tiền không có nghĩa là hồ sơ học tập đã được sửa đúng.

Bài này thuộc nghiệp vụ **Hỗ trợ và hoàn phí** trong miền giáo dục `BUSINESS_DOMAIN_EDUCATION`. Trọng tâm là xác định đúng người được xử lý, khoản được điều chỉnh, nguồn nhận tiền và trạng thái hoàn tất khi nguyên nhân xuất phát từ nhà trường. Không dùng quy tắc người học tự rút lớp để mặc nhiên tính phí phạt cho trường hợp trường hủy lớp.

Các quy tắc và số tiền dưới đây là **tình huống đào tạo giả định**, không phải quy định chung của mọi cơ sở hay tư vấn pháp lý. Khi áp dụng thực tế, phải lấy chính sách được cơ sở có thẩm quyền ban hành, đúng phạm vi và phiên bản hiệu lực. Nếu có yêu cầu bắt buộc bên ngoài mà chính sách nội bộ chưa thể hiện, cần chuyển người có thẩm quyền làm rõ, không để hệ thống tự suy diễn.

Một kết quả nghiệp vụ đúng cần trả lời được:

- Lớp nào, thuộc kỳ nào và cơ sở nào đã bị hủy theo quyết định nào?
- Những **lần đăng ký** nào nằm trong phạm vi quyết định, kể cả người chưa đóng tiền?
- Mỗi khoản học phí phải giảm bao nhiêu; đã có bao nhiêu tiền thực thu còn phân bổ cho khoản đó?
- Phần nào được hoàn ra ngoài, phần nào giảm công nợ, phần nào chuyển sang lớp thay thế?
- Tiền thuộc nguồn của ai; ai có quyền nhận lại hoặc quyết định cách sử dụng?
- Người học tiếp tục học, được hỗ trợ đăng ký lớp thay thế hay bị ảnh hưởng tiến độ ra sao?
- Bằng chứng nào cho thấy hồ sơ học vụ và hồ sơ tài chính đã khớp?

## 2. Định danh đúng trước khi tính hoàn

### 2.1. Học phần không phải lớp học phần

| Đối tượng | Ý nghĩa trong nghiệp vụ hủy lớp |
|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, ví dụ Cơ sở dữ liệu, 3 tín chỉ. Học phần vẫn có thể tồn tại dù một lớp bị hủy. |
| Lớp học phần | Một lần tổ chức giảng dạy cụ thể của học phần, có lịch, địa điểm, năng lực phục vụ và mã lớp. Đây là đối tượng thường bị hủy. |
| Kỳ đào tạo | Ngữ cảnh thời gian quản lý đăng ký, học phí và tiến độ. Không dùng riêng mã học phần để tìm toàn bộ khoản phải hoàn qua các kỳ. |
| Lần đăng ký | Quan hệ cụ thể giữa người học và lớp học phần tại một thời điểm, có lịch sử trạng thái, khoản thu và điều chỉnh riêng. |
| Lần thi | Một lượt dự thi/đánh giá được quản lý riêng. Hủy lớp không tự động đồng nghĩa hoàn mọi lệ phí thi hoặc xóa mọi kết quả đã được công nhận. |
| Khoản phải thu | Nghĩa vụ tài chính đã ghi nhận, có thể gồm học phí, phí học liệu, thực hành hoặc khoản khác. Mỗi loại cần căn cứ xử lý riêng. |
| Nguồn thanh toán | Tiền người học, phụ huynh, đơn vị tài trợ hoặc bên khác đã nộp và được phân bổ. Nguồn quyết định cách hoàn, không chỉ quyết định số tiền. |

Một sinh viên có thể đăng ký lại cùng học phần ở kỳ khác. Đợt hủy lớp hiện tại chỉ được xử lý trên những lần đăng ký bị ảnh hưởng. Không lấy “mã sinh viên + mã học phần” làm khóa duy nhất vì có thể hoàn nhầm học phí của lần học lại.

Định danh nghiệp vụ đủ chặt thường gồm:

> Cơ sở chịu trách nhiệm → kỳ → lớp học phần → lần đăng ký → dòng khoản thu → phân bổ tiền/điều chỉnh trước đó.

Mã quyết định hủy, mã hồ sơ hoàn và mã giao dịch chi trả được nối vào chuỗi này để truy vết, không thay thế định danh gốc.

### 2.2. Phạm vi cơ sở và phiên bản chính sách

“Một trường” có thể vận hành nhiều cơ sở, chương trình liên kết hoặc hình thức đào tạo. Địa điểm học tại cơ sở B không đủ để kết luận chính sách tài chính của B áp dụng: hợp đồng đào tạo, đơn vị thu và thẩm quyền ban hành có thể thuộc cơ sở A.

Mỗi hồ sơ cần lưu ít nhất:

- Cơ sở quản lý hợp đồng/nghĩa vụ thu và đơn vị thực hiện chi trả.
- Chương trình, hình thức đào tạo, nhóm người học nếu chúng làm thay đổi chính sách.
- Mã chính sách, phiên bản, khoảng hiệu lực và căn cứ chọn phiên bản.
- Ngày sự kiện dùng để xét hiệu lực theo chính sách: ngày đăng ký, ngày quyết định hủy, ngày công bố hoặc mốc khác đã được quy định.
- Các điều khoản được sử dụng, quyết định ngoại lệ và người phê duyệt nếu có.

Không tự chọn “bản mới nhất”. Ví dụ, chính sách phiên bản 3 có thể chỉ áp dụng cho lượt đăng ký từ một ngày nhất định, còn lớp bị hủy chứa các lượt thuộc phiên bản 2. Có thể phải tách nhóm theo chính sách nếu điều khoản chuyển tiếp yêu cầu. Nếu không xác định được phiên bản, hồ sơ ở trạng thái **chờ xác định căn cứ**, chưa được duyệt số tiền.

## 3. Nhận diện sự kiện hủy đúng bản chất

### 3.1. Những tình huống dễ bị trộn lẫn

| Tình huống | Cách nhận diện | Hướng xử lý cần phân biệt |
|---|---|---|
| Trường hủy toàn bộ lớp vì không đủ điều kiện tổ chức | Có quyết định hủy, không tiếp tục cung cấp lớp đó | Xác định hoàn/giảm nghĩa vụ của tập đăng ký thuộc quyết định |
| Người học tự rút khỏi lớp còn hoạt động | Yêu cầu xuất phát từ người học | Theo quy định rút học phần; không gán nhầm nguyên nhân trường hủy |
| Lớp đổi phòng, đổi giảng viên hoặc đổi lịch | Lớp có thể vẫn được tổ chức | Xem mức thay đổi và quyền lựa chọn theo chính sách; không tự coi mọi thay đổi là hủy |
| Gộp lớp hoặc chuyển sang lớp khác | Dịch vụ đào tạo được tổ chức lại | Ghi nhận lớp đích, sự đồng ý/quyết định hợp lệ và điều chỉnh chênh lệch |
| Dừng sau khi đã giảng dạy một phần | Đã có phần dịch vụ thực hiện, có thể có đánh giá | Cần căn cứ riêng về phần được công nhận, nghĩa vụ thay thế và khoản hoàn |
| Hủy một đợt thi riêng | Lớp có thể đã hoàn tất | Xử lý lịch thi/lệ phí gắn với lần thi; không hoàn toàn bộ học phí một cách tự động |

Nếu người học rút lớp trước ngày quyết định hủy, không tự đưa họ vào hoặc loại họ ra theo trạng thái hiện tại. Cần đối chiếu thời điểm sự kiện, điều khoản hồi tố và phạm vi quyết định. Trường hợp chưa rõ phải được xem xét có ghi nhận, không đổi lý do rút lớp để tạo quyền hoàn.

### 3.2. Quyết định hủy là căn cứ, không phải nút xóa

Quyết định nên chỉ rõ mã lớp, kỳ, cơ sở, lý do, thời điểm có hiệu lực, mức độ thực hiện giảng dạy và hướng xử lý học vụ/tài chính. Người có quyền hủy lớp chưa chắc có quyền phê duyệt chi trả.

Khi quyết định có hiệu lực:

1. Ngăn đăng ký mới và ngăn phát sinh khoản thu tự động không còn phù hợp.
2. Chốt danh sách ảnh hưởng có dấu thời gian; giữ lịch sử để bổ sung sai sót bằng phiên bản.
3. Tách riêng yêu cầu nộp tiền đã phát hành, giao dịch đang xử lý và tiền đã hạch toán.
4. Mở hồ sơ điều chỉnh theo từng lần đăng ký, không xóa khoản thu hoặc biên nhận gốc.
5. Xác định hướng giải quyết học vụ và thông báo cho người học.

Một thanh toán đến muộn sau khi lớp bị khóa vẫn phải được nhận diện và đối soát. “Không còn trong danh sách lớp” không làm cho tiền chuyển đến biến mất hoặc trở thành khoản thu hợp lệ.

## 4. Xác định quyền được xử lý

### 4.1. Tập người học bị ảnh hưởng

Danh sách ban đầu được chốt tại mốc mà chính sách chỉ định, sau đó đối chiếu với lịch sử đăng ký, lịch sử thu và các hồ sơ chuyển lớp/rút lớp đang mở. Cần xét cả:

- Đã đăng ký chính thức, đã nộp đủ.
- Đã đăng ký, mới nộp một phần hoặc chưa nộp.
- Đã được miễn/giảm hoặc có hỗ trợ từ quỹ, nhà tài trợ.
- Đã chuyển lớp nhưng điều chỉnh tiền chưa hoàn tất.
- Đang chờ xác nhận đăng ký hoặc giao dịch ngân hàng chưa đối soát.
- Được thêm vào sau do phát hiện dữ liệu đăng ký bị thiếu.

Người chưa đóng tiền vẫn có thể cần **giảm công nợ**. Chỉ lọc người có số dư thu sẽ bỏ sót nghĩa vụ mà nhà trường không còn được tiếp tục thu theo căn cứ đã xác định.

### 4.2. Kiểm tra theo từng dòng khoản thu

Không nhân một tỷ lệ duy nhất với “tổng hóa đơn” nếu hóa đơn chứa nhiều dịch vụ.

| Dòng khoản thu | Câu hỏi phải làm rõ |
|---|---|
| Học phí lớp học phần | Phần nghĩa vụ nào bị hủy, tính theo tín chỉ, trọn lớp hay thỏa thuận khác? |
| Phí thực hành/học liệu | Đã cung cấp chưa, có phần không thể thu hồi không, điều khoản nào cho phép xử lý? |
| Lệ phí thi | Thu cho lần thi nào, lần thi còn được tổ chức hay sẽ chuyển lịch? |
| Phí dịch vụ độc lập | Có thực sự phụ thuộc lớp bị hủy không? |
| Khoản chậm nộp | Phát sinh từ nghĩa vụ nào; có cần hủy/điều chỉnh theo quyết định không? |

Không mặc định được giữ một khoản phí chỉ vì hệ thống gọi nó là “không hoàn lại”. Phải kiểm tra điều khoản đó có áp dụng cho nguyên nhân **nhà trường hủy** hay chỉ cho người học tự hủy. Ngược lại, không hoàn phí của một dịch vụ độc lập chỉ vì nó nằm cùng chứng từ thu.

## 5. Tách giảm nghĩa vụ khỏi hoàn tiền

### 5.1. Hai lớp kết quả khác nhau

**Điều chỉnh nghĩa vụ** trả lời nhà trường còn được thu bao nhiêu. **Hoàn tiền** trả lời tiền thực thu nào phải được trả lại cho đúng nguồn. Một quyết định miễn giảm hoặc một suất học bổng không phải lúc nào cũng tạo ra tiền để hoàn.

Với một khoản thu đơn giản, đã đối soát và chỉ có một nguồn tiền:

- `N`: nghĩa vụ còn ghi nhận ngay trước đợt điều chỉnh, sau những điều chỉnh hợp lệ trước đó.
- `P`: tiền thực thu ròng đang phân bổ cho nghĩa vụ đó, đã trừ tiền hoàn, chuyển đi và giao dịch bị đảo trước đây.
- `D`: phần giảm nghĩa vụ mới được duyệt do trường hủy, với `0 ≤ D ≤ N`.
- Nghĩa vụ mới: `N_mới = N - D`.
- Công nợ mới: `max(N_mới - P, 0)`.
- Tiền vượt nghĩa vụ mới: `max(P - N_mới, 0)`.

Nếu trước điều chỉnh không có tiền nộp thừa và chưa có lệnh hoàn đang mở, phần giảm công nợ của đợt này là `min(D, max(N - P, 0))`; phần còn lại của `D` tạo ra tiền dư phải phân xử lý. Không gọi toàn bộ `D` là “tiền hoàn”.

Các công thức trên **không thay thế sổ phân bổ**. Nếu đã có tiền nộp thừa từ trước, khoản dư mới tăng thêm do hủy lớp là:

```text
Dư tăng thêm do hủy =
max(P - (N - D), 0) - max(P - N, 0)
```

Khoản dư có sẵn vẫn cần xử lý theo hồ sơ của nó, không được gắn lại nguyên nhân và tạo thêm lệnh trả. Lệnh hoàn đang chờ, tiền chuyển nội bộ đang giữ chỗ và tiền có tranh chấp phải được kiểm tra riêng trước khi xác định số còn có thể chi.

### 5.2. Ba hình thức xử lý không được ghi nhận trùng

1. **Giảm/hủy công nợ:** giảm nghĩa vụ chưa thu; không có dòng tiền trả ra.
2. **Hoàn ra nguồn bên ngoài:** trả tiền đã thu qua kênh phù hợp, có kết quả thanh toán và đối soát.
3. **Chuyển số tiền sang nghĩa vụ khác hoặc số dư chờ sử dụng:** chỉ thực hiện khi có căn cứ và sự lựa chọn/ủy quyền cần thiết; phải ghi rõ đích, thời hạn hoặc cách xử lý tiếp.

Nếu người học chọn nhận lại tiền, không tự đổi sang “tín dụng học phí kỳ sau” để kết thúc hồ sơ. Nếu quy định cho phép chỉ một số phương án, cần nói rõ căn cứ và đường yêu cầu xem xét. Khấu trừ khoản nợ khác cũng không phải hành động mặc định: phải xác minh quyền khấu trừ, phạm vi nguồn tài trợ và thẩm quyền.

### 5.3. Nguồn tài trợ, học bổng và người nhận

Cần phân biệt ít nhất:

- **Miễn/giảm nghĩa vụ:** làm giảm khoản phải thu; không tạo tiền nộp.
- **Học bổng đã giải ngân vào học phí:** có thể có tiền thực hoặc bút toán nội bộ; phải xét điều kiện quỹ và quyền thu hồi.
- **Tài trợ có mục đích:** có thể phải trả cho nhà tài trợ hoặc chuyển sang lớp được phép.
- **Tiền phụ huynh nộp:** người học là người hưởng dịch vụ nhưng chưa chắc là người nhận lại theo quy trình.
- **Khoản vay/chi trả của đối tác:** có thể cần hoàn về đơn vị tài trợ thay vì tài khoản cá nhân.

Không đổi tên nguồn tài trợ thành “tiền của sinh viên” để đơn giản hóa chi trả. Nếu nhiều nguồn đã phân bổ vào cùng nghĩa vụ, quy tắc phân chia, thứ tự hoàn và giới hạn sử dụng phải được xác định rõ. Không suy tỷ lệ hoàn từ tỷ lệ nguồn khi chưa có căn cứ.

## 6. Quy trình từ quyết định hủy đến đóng hồ sơ

Sơ đồ dưới đây tách điểm thiếu căn cứ khỏi điểm chưa rõ kết quả thanh toán; hai trạng thái đều không được coi là đã hoàn tất:

```mermaid
flowchart TD
    A["Quyết định hủy có hiệu lực"] --> B["Khóa phát sinh và chốt tập lần đăng ký"]
    B --> C{"Đủ căn cứ chính sách và nguồn tiền?"}
    C -->|Chưa| D["Chờ xác minh và ghi rõ phần thiếu"]
    D --> C
    C -->|Đủ| E["Tính giảm nghĩa vụ và tiền cần phân xử lý"]
    E --> F["Chốt phương án học vụ và lựa chọn hợp lệ"]
    F --> G["Phê duyệt điều chỉnh và phương án theo nguồn"]
    G --> H["Giữ tiền cho lệnh hoàn hoặc chuyển đích"]
    H --> I{"Kết quả giao dịch đã xác định?"}
    I -->|Chưa| J["Giữ khoản đã dành và đối soát lệnh cũ"]
    J --> I
    I -->|Thất bại chắc chắn| K["Xác minh giải phóng khoản giữ và duyệt thử lại"]
    K --> H
    I -->|Thành công| L["Đối chiếu tiền với hồ sơ học vụ và nghĩa vụ"]
    L --> M{"Đủ bằng chứng và không còn phần chờ?"}
    M -->|Chưa| F
    M -->|Đủ| N["Đóng hồ sơ và thông báo kết quả"]
```

### Bước 1: Xác lập phạm vi và khóa phát sinh sai

Đơn vị đào tạo ban hành hoặc xác nhận quyết định đúng thẩm quyền. Lớp được chuyển trạng thái hủy; lịch, đăng ký mới và yêu cầu thu liên quan được điều chỉnh phù hợp. Danh sách ảnh hưởng được chốt phiên bản, kèm các giao dịch đang đến.

### Bước 2: Đề xuất phương án học vụ

Với từng người học, xác định có lớp thay thế, tương đương học phần hoặc phương án học ở kỳ sau không. Kiểm tra lịch trùng, điều kiện tiên quyết, chỉ tiêu, thời hạn đăng ký và ảnh hưởng tới tốt nghiệp. Có thể cần ngoại lệ đăng ký để người học không mất cơ hội do trường hủy.

Các kiểm tra này phải dùng **chương trình áp dụng cho khóa của người học và phiên bản quy định học vụ của cơ sở**, không lấy chương trình mới nhất làm mặc định. Công nhận tín chỉ hoặc kết quả đã học cần quyết định có thẩm quyền; học lại tạo lần đăng ký mới, không sửa lần cũ thành một lần học khác. Nếu có phúc khảo đang mở, giữ liên kết lần thi và trạng thái phúc khảo, không tự hủy chỉ vì lớp dừng hoạt động. Khi nhiều người tranh suất cuối ở lớp thay thế, chỉ một người được xác nhận suất theo quy tắc phân bổ của cơ sở; người còn lại vào danh sách chờ đúng thứ tự được duyệt. Chỉ chuyển tiền đến nghĩa vụ lớp đích đã được xác nhận, không coi lời hứa giữ chỗ hay vị trí chờ là đăng ký thành công.

Chuyển lớp không phải tạo một bản sao tùy ý: lần đăng ký cũ phải liên kết với lần đăng ký mới và lý do chuyển. Lần thi chưa diễn ra được xử lý theo kế hoạch mới; kết quả đã tồn tại phải có quyết định riêng trước khi sửa hoặc vô hiệu hóa.

### Bước 3: Lập phương án tài chính

Đối chiếu từng dòng khoản thu với chính sách; tính giảm nghĩa vụ, giảm công nợ, tiền dư và cách phân bổ nguồn. Ghi rõ dòng nào không thuộc phạm vi và vì sao. Nếu chưa xác định phần giảng dạy đã thực hiện, nguồn tài trợ hoặc phiên bản chính sách thì tách hồ sơ chờ xử lý, không ước lượng để chi trước.

### Bước 4: Thu nhận lựa chọn và xác minh thông tin

Thông báo phương án, số tiền theo từng hình thức và hạn phản hồi nếu có căn cứ. Xác minh kênh nhận, người thụ hưởng và quyền lựa chọn. Không yêu cầu người học tự “rút lớp” như điều kiện kỹ thuật để được hoàn vì thao tác này có thể làm sai nguyên nhân và áp nhầm tỷ lệ.

Nếu chưa liên hệ được, giữ hồ sơ ở trạng thái phù hợp, tiếp tục xử lý phần không phụ thuộc lựa chọn và không mặc nhiên coi im lặng là đồng ý chuyển tiền.

### Bước 5: Phê duyệt và thực hiện

Người lập phương án, người duyệt nghiệp vụ tài chính và người thực hiện chi trả được phân quyền rõ. Thay đổi số tiền, nguồn nhận hoặc phiên bản căn cứ sau duyệt phải được kiểm tra lại; không chỉnh trực tiếp một lệnh đã gửi.

Thực hiện điều chỉnh khoản phải thu trước hoặc phối hợp theo quy trình được duyệt, sau đó phát lệnh hoàn/chuyển. Lưu liên kết chứng từ gốc, chứng từ điều chỉnh và lệnh thanh toán. Việc lập chứng từ cụ thể tuân theo quy định được cơ sở xác nhận, không xóa hoặc sửa lịch sử thu để số dư “đẹp”.

### Bước 6: Đối soát và thông báo kết quả

Đối chiếu kết quả từ kênh thanh toán với hồ sơ nội bộ. “Đã gửi lệnh” không đồng nghĩa “người nhận đã nhận”. Giao dịch bị từ chối, đang chờ hoặc không rõ kết quả vẫn là khoản cần theo dõi.

Chỉ đóng hồ sơ khi phần học vụ được xử lý theo phạm vi, phần nghĩa vụ đã điều chỉnh, toàn bộ tiền cần phân xử lý đã có đích và chứng cứ, không còn lệnh chi chưa rõ kết quả. Nếu còn khiếu nại độc lập, phải ghi rõ trạng thái, không che nó bằng trạng thái hoàn tất chung.

## 7. Trạng thái và khả năng xử lý lại

Nên quản lý ít nhất ba chiều thay vì một cờ “đã hoàn”:

| Chiều theo dõi | Ví dụ trạng thái |
|---|---|
| Học vụ | Đã xác nhận hủy; chờ chọn lớp thay thế; đã chuyển; đã xử lý kế hoạch học |
| Nghĩa vụ học phí | Chờ xác định căn cứ; đã tính; đã duyệt; đã điều chỉnh |
| Chi trả/chuyển tiền | Không phát sinh chi; chờ thông tin nhận; đã tạo lệnh; đang xử lý; thành công; thất bại; chưa rõ kết quả |

Một hồ sơ có thể **đã giảm công nợ nhưng chờ hoàn tiền**. Một người có thể được chuyển lớp thành công nhưng đang chờ hoàn chênh lệch. Báo cáo cần thể hiện các trạng thái này thay vì kết luận cả đợt đã xong.

### Xử lý lặp và lỗi

- Sự kiện hủy gửi lại không được tạo hồ sơ thứ hai cho cùng phạm vi xử lý. Hồ sơ có khóa nghiệp vụ gắn quyết định/phiên bản, lần đăng ký và phần điều chỉnh.
- Mỗi lệnh chi có định danh riêng; một lần thử lại phải biết lệnh cũ đã thành công, thất bại hay chưa rõ. Không phát lệnh mới chỉ vì hết thời gian chờ.
- Kết quả ngân hàng lặp lại chỉ cập nhật cùng giao dịch, không cộng thêm một lần hoàn.
- Nếu thất bại chắc chắn, giải phóng khoản giữ chỗ đúng quy trình rồi thử lại có liên kết lịch sử.
- Nếu chưa rõ kết quả, giữ số tiền đã dành cho lệnh đó và đối soát; không chuyển kênh chi ngay để “chắc ăn”.
- Khi giao dịch gốc bị ngân hàng đảo hoặc có tranh chấp, đánh giá lại tiền thực thu ròng và các lệnh đang mở để tránh vừa hoàn vừa bị thu hồi tiền gốc.
- Nếu quyết định hủy bị thay đổi sau khi đã hoàn, không xóa giao dịch hoàn hoặc tự thu lại. Cần quyết định nghiệp vụ mới, thông báo và xử lý nghĩa vụ mới theo thẩm quyền.

Ở mức kiểm soát tiền, cùng một phần tiền không được vừa có trong lệnh hoàn đang xử lý, vừa chuyển sang lớp thay thế. Số còn khả dụng phải trừ mọi khoản đã giữ chỗ hợp lệ.

## 8. Sản phẩm mẫu: hồ sơ hoàn học phí khi lớp bị hủy trước khai giảng

### 8.1. Dữ kiện

Cơ sở đào tạo **An Bình**, kỳ **K2027-1**, mở lớp học phần **CSDL-01** của học phần **Cơ sở dữ liệu**, 3 tín chỉ. Học phí niêm yết cho lớp là **3.600.000 đồng**. Trường hủy lớp trước buổi học đầu tiên.

Để hoàn chỉnh hồ sơ mẫu, dùng quyết định giả định **AB-HUY-07/v1**, danh sách ảnh hưởng **DS-07/v1**, khóa **K2026** theo chương trình **CT-K2026/v1**. Các mã này chỉ phục vụ bài học; không đại diện cho hồ sơ hoặc chính sách của một trường có thật.

Theo chính sách giả định **AB-HP-HUY/v2**, áp dụng cho nhóm đăng ký này:

- Trường hủy trước khai giảng thì giảm toàn bộ nghĩa vụ học phí còn lại của lớp.
- Tiền người học đã nộp còn phân bổ được hoàn về nguồn hợp lệ, hoặc chuyển sang lớp thay thế khi có lựa chọn hợp lệ.
- Khoản miễn giảm chưa giải ngân không được đổi thành tiền mặt.
- Tài trợ có mục đích chưa sử dụng phải trả cho bên tài trợ nếu không có chấp thuận chuyển.
- Không thu phí xử lý hoàn trong tình huống này.

Ngoài khoản miễn giảm của An đã phản ánh trong nghĩa vụ ở bảng dưới, không có phí khác, điều chỉnh cũ khác, tiền dư từ trước hoặc lệnh hoàn đang chờ.

| Người học / lần đăng ký | Nghĩa vụ trước hủy | Tiền thực thu còn phân bổ | Ghi chú |
|---|---:|---:|---|
| Lan / DK-L01 | 3.600.000 | 3.600.000 | Tiền tự nộp |
| Minh / DK-M01 | 3.600.000 | 1.400.000 | Còn nợ 2.200.000 |
| Hòa / DK-H01 | 3.600.000 | 0 | Chưa nộp |
| An / DK-A01 | 2.700.000 | 2.700.000 | Đã miễn giảm 900.000 trước khi xác định nghĩa vụ còn lại |
| Bình / DK-B01 | 3.600.000 | 3.600.000 | 1.000.000 tự nộp và 2.600.000 từ quỹ doanh nghiệp |

### 8.2. Kết quả đúng

| Lần đăng ký | Giảm nghĩa vụ mới | Giảm công nợ chưa thu | Tiền cần phân xử lý |
|---|---:|---:|---:|
| DK-L01 | 3.600.000 | 0 | 3.600.000 |
| DK-M01 | 3.600.000 | 2.200.000 | 1.400.000 |
| DK-H01 | 3.600.000 | 3.600.000 | 0 |
| DK-A01 | 2.700.000 | 0 | 2.700.000 |
| DK-B01 | 3.600.000 | 0 | 3.600.000 |
| **Tổng** | **17.100.000** | **5.800.000** | **11.300.000** |

Tổng giảm nghĩa vụ mới là 17.100.000 đồng, **không phải** 18.000.000 đồng theo giá niêm yết nhân năm người. Khoản 900.000 đồng của An đã được miễn giảm trước đó, không được giảm lần nữa và không được chi thành tiền.

Với Bình, nếu không chuyển lớp, 1.000.000 đồng được xử lý về nguồn tự nộp và 2.600.000 đồng về quỹ theo điều kiện tài trợ. Không trả cả 3.600.000 đồng vào tài khoản cá nhân của Bình.

### 8.3. Nếu Lan chọn lớp thay thế

Giả sử Lan chọn lớp **CSDL-02**, học phí 3.300.000 đồng, đủ điều kiện học và có xác nhận hợp lệ cho việc dùng tiền cũ:

1. Giảm nghĩa vụ 3.600.000 đồng của DK-L01.
2. Ghi nhận lần đăng ký mới và nghĩa vụ 3.300.000 đồng của lớp đích.
3. Chuyển 3.300.000 đồng từ khoản tiền đã nộp, có liên kết nguồn và đích.
4. Hoàn chênh lệch 300.000 đồng theo lựa chọn hợp lệ.

Trong toàn đợt, nếu các trường hợp khác giữ nguyên và không ai khác chuyển lớp:

- Tiền chuyển sang lớp đích: **3.300.000 đồng**.
- Tiền hoàn ra ngoài: **8.000.000 đồng**, gồm 11.300.000 trừ 3.300.000.
- Công nợ lớp bị hủy được giảm: **5.800.000 đồng**.

Tổng tiền phân xử lý vẫn là 11.300.000 đồng. Không báo vừa hoàn Lan 3.600.000 đồng vừa chuyển thêm 3.300.000 đồng.

Nếu lớp đích đắt hơn, phần chênh lệch phải được giải thích theo chính sách. Không tự thu thêm khi chưa có căn cứ, cũng không mặc định trường luôn bù chênh lệch. Nếu Lan không có lớp phù hợp, vấn đề tiến độ học vẫn cần được theo dõi dù tiền đã hoàn.

### 8.4. Bộ đầu ra hoàn chỉnh và tiêu chí chấp nhận

Ở nhánh Lan chuyển lớp, hồ sơ mẫu ghi nhận kiểm tra theo CT-K2026/v1: CSDL-02 được phép dùng cho kế hoạch của Lan, Lan đạt điều kiện tiên quyết, không trùng lịch và đã có suất xác nhận. Lần đăng ký mới **DK-L02** liên kết DK-L01; các đăng ký có tiền còn lại chọn hoàn đúng nguồn, còn Hòa chỉ giảm công nợ. Các người học còn lại đã có phương án học tiếp được đơn vị đào tạo ghi nhận. Giả định để kiểm thử kết thúc: mọi điều chỉnh được duyệt đúng AB-HP-HUY/v2, mọi lệnh trong bảng đã được đối soát thành công; không còn khiếu nại mở.

| Hồ sơ thuộc AB-HUY-07/v1 | Giảm nghĩa vụ | Giảm công nợ | Chuyển đích đã xác nhận | Hoàn ra ngoài đã đối soát | Kết quả học vụ và tài chính |
|---|---:|---:|---:|---|---|
| DK-L01 | 3.600.000 | 0 | 3.300.000 vào DK-L02 | 300.000 về nguồn tự nộp | Đăng ký đích thành công; nghĩa vụ cũ bằng 0; đã xử lý hết tiền |
| DK-M01 | 3.600.000 | 2.200.000 | 0 | 1.400.000 về nguồn tự nộp | Lần đăng ký cũ hủy do trường; nghĩa vụ bằng 0; đã ghi phương án học tiếp |
| DK-H01 | 3.600.000 | 3.600.000 | 0 | 0, không tạo lệnh chi | Lần đăng ký cũ hủy do trường; nghĩa vụ bằng 0; đã ghi phương án học tiếp |
| DK-A01 | 2.700.000 | 0 | 0 | 2.700.000 về nguồn tự nộp | Giữ dấu vết miễn giảm 900.000; nghĩa vụ bằng 0; đã ghi phương án học tiếp |
| DK-B01 | 3.600.000 | 0 | 0 | 1.000.000 về nguồn tự nộp; 2.600.000 về quỹ | Đủ bằng chứng cho cả hai nguồn; nghĩa vụ bằng 0; đã ghi phương án học tiếp |
| **Tổng** | **17.100.000** | **5.800.000** | **3.300.000** | **8.000.000** | **Tiền còn phải xử lý: 0** |

Hồ sơ lưu liên kết quyết định, DS-07/v1, chính sách, từng dòng thu, phê duyệt, mã lệnh và chứng từ đối soát theo nguồn. Bảng là đầu ra nghiệp vụ tổng hợp; số tài khoản và chứng từ nhạy cảm nằm trong hồ sơ phân quyền, không chép vào thông báo toàn lớp.

| Mã nghiệm thu | Điều kiện và sự kiện | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Với DK-H01 chưa nộp, khi áp dụng AB-HP-HUY/v2 | Giảm nghĩa vụ và công nợ 3.600.000; không tạo lệnh hoàn vì không có tiền thu |
| AC-02 | Với DK-A01 đã miễn 900.000, khi tính phương án | Chỉ giảm nghĩa vụ hiện hữu 2.700.000; hoàn 2.700.000, không biến miễn giảm thành tiền |
| AC-03 | Với Lan đủ điều kiện và có suất ở CSDL-02, khi duyệt chuyển | Tạo liên kết DK-L01 → DK-L02; chuyển 3.300.000 và dành 300.000 cho hoàn, không hoàn thêm toàn bộ 3.600.000 |
| AC-04 | Với DK-B01 có nguồn tài trợ, khi thực hiện hoàn | Tách 1.000.000 và 2.600.000 theo nguồn được xác minh; thiếu kết quả một nguồn thì chưa đóng hồ sơ |
| AC-05 | Khi quyết định hủy hoặc kết quả ngân hàng được gửi lại | Cập nhật hồ sơ/lệnh đang có; tổng giảm và tổng hoàn không tăng thêm |
| AC-06 | Khi đóng đợt xử lý theo nhánh bảng trên | Có 11.300.000 = 3.300.000 chuyển + 8.000.000 hoàn thành công + 0 còn chờ; đủ bằng chứng học vụ và nghĩa vụ |

**Vì sao chọn thiết kế này:**

1. Chốt theo quyết định, phiên bản danh sách và lần đăng ký để không lẫn lần học lại, lớp cùng mã hoặc người không thuộc phạm vi.
2. Tách giảm nghĩa vụ khỏi tiền đã thu để Hòa không bị bỏ sót công nợ, còn An không được nhận phần miễn giảm chưa từng nộp.
3. Theo dõi tiền theo nguồn và giữ chỗ theo lệnh giúp ngăn hoàn nhầm tài trợ hoặc vừa chuyển lớp vừa hoàn cùng một đồng.
4. Xác nhận điều kiện học và suất trước khi chuyển tiền giúp báo cáo tài chính không che việc đăng ký đích thất bại; đóng hồ sơ cần đủ cả ba chiều trạng thái.

**Nhánh ngoại lệ độc lập của AC-06:** Nếu lệnh 300.000 đồng của Lan chưa rõ kết quả trong khi các khoản khác đã xong, tiền hoàn thành công chỉ là **7.700.000 đồng**, tiền chuyển là **3.300.000 đồng**, tiền còn xử lý là **300.000 đồng**. Tổng vẫn bằng 11.300.000 đồng nhưng DK-L01 và đợt xử lý chưa hoàn tất. Không chi thêm qua kênh khác; giữ khoản dành cho lệnh cũ để đối soát. Nếu Lan mất suất lớp đích trước khi đăng ký được xác nhận thì chưa chuyển 3.300.000 đồng, ghi trạng thái chờ lớp thay thế và thu nhận lại phương án hợp lệ.

## 9. Khi lớp đã học một phần

Không dùng ví dụ “hoàn toàn bộ trước khai giảng” cho lớp đã có hoạt động đào tạo. Hồ sơ cần bổ sung:

- Những nội dung đã dạy, giờ học/thực hành đã thực hiện và cơ sở xác nhận.
- Kết quả đánh giá đã có, khả năng được công nhận khi chuyển lớp.
- Lớp thay thế có tiếp nhận phần đã học hay yêu cầu học lại toàn bộ.
- Phần học phí còn được thu và cách xác định phần giảm theo đúng chính sách.
- Các chi phí gắn với dịch vụ thực tế, điều kiện tài trợ và quyền lựa chọn của người học.

Ví dụ giả định độc lập: nghĩa vụ trước hủy là 4.000.000 đồng; tiền đã nộp 2.500.000 đồng. Căn cứ được duyệt xác định nghĩa vụ còn lại sau hủy là 1.000.000 đồng. Khi đó giảm nghĩa vụ 3.000.000 đồng, xóa phần công nợ 1.500.000 đồng và có 1.500.000 đồng tiền dư cần phân xử lý.

Không lấy “đã học 25% số buổi” để tự suy nghĩa vụ còn lại bằng 25% học phí, trừ khi chính sách thực sự quy định cách tính đó. Phòng thực hành, hoạt động theo đợt, học liệu đã cấp và yêu cầu bảo đảm quyền lợi người học có thể khiến cách chia đơn giản không phù hợp.

## 10. Đối soát và bằng chứng kết thúc

### 10.1. Đối soát theo cả tiền và người học

Báo cáo đợt hủy nên có ba nhóm số:

1. **Phạm vi:** số lần đăng ký bị ảnh hưởng, đã xử lý, đang chờ và lý do chờ.
2. **Nghĩa vụ:** tổng giảm học phí, phần giảm công nợ và các khoản khác có căn cứ riêng.
3. **Tiền:** số phải phân xử lý, đã hoàn thành công, đã chuyển đích, còn chờ, thất bại hoặc chưa rõ kết quả.

Đối với tập hồ sơ đã xác định tiền cần phân xử lý, mỗi đồng chỉ thuộc một ngăn hiện tại:

```text
Tiền cần phân xử lý =
đã hoàn thành công
+ đã chuyển/ghi có hợp lệ theo phương án
+ còn phải xử lý
```

Khoản “còn phải xử lý” cần tách tiền chưa tạo lệnh, tiền đã giữ cho lệnh đang chờ và tiền có lỗi/chưa rõ kết quả. Không cộng lệnh đang chờ vào “đã hoàn thành công”. Nếu dữ liệu hoặc quyết định thay đổi, dùng phiên bản tính toán và điều chỉnh có dấu vết thay vì sửa số tổng cũ.

Ngoài đối chiếu tổng, cần tìm:

- Người bị hủy đăng ký nhưng khoản phải thu vẫn còn.
- Người có tiền đã thu nhưng không có hồ sơ xử lý.
- Một phần tiền xuất hiện ở nhiều lệnh hoặc nhiều lớp đích.
- Hoàn sai nguồn tài trợ hoặc sai người thụ hưởng.
- Hồ sơ tài chính đã xong nhưng đăng ký lớp thay thế chưa thành công.
- Tiền chuyển đến sau mốc chốt chưa được bổ sung.

### 10.2. Bộ bằng chứng tối thiểu

- Quyết định hủy và phiên bản danh sách ảnh hưởng.
- Chính sách/phiên bản áp dụng cùng căn cứ chọn.
- Tính toán theo dòng khoản thu và theo nguồn tiền.
- Liên kết khoản thu, phân bổ, điều chỉnh và chứng từ gốc.
- Lựa chọn/ủy quyền hợp lệ khi có yêu cầu.
- Phê duyệt, lệnh chi, kết quả đối soát và lịch sử xử lý lại.
- Kết quả học vụ: chuyển lớp, kế hoạch học bù hoặc hướng xử lý khác.
- Thông báo đã gửi và việc xử lý khiếu nại còn mở.

Thông tin tài khoản, chứng từ định danh và điều kiện tài trợ chỉ được hiển thị cho vai trò cần dùng. Báo cáo tổng của đợt không nên công khai số tài khoản hoặc lý do hỗ trợ riêng của từng người.

## 11. Thông báo để người học không phải tự đoán

Thông báo lần đầu nên nêu mã lớp, kỳ, quyết định hủy, tác động học vụ và phương án hỗ trợ. Thông báo xử lý tài chính phải phân biệt rõ:

- Số nghĩa vụ được giảm và công nợ còn lại.
- Số tiền thực tế sẽ hoàn, nguồn nhận hoặc số tiền chuyển lớp.
- Việc người học phải xác nhận, nếu có; kênh cung cấp thông tin an toàn.
- Mốc dự kiến xử lý theo chính sách, không hứa ngày nhận tiền khi giao dịch chưa xác định.
- Đầu mối giải quyết chậm hoàn, sai số tiền hoặc khó khăn đăng ký thay thế.

Ví dụ ngắn cho Minh:

> Lớp CSDL-01 kỳ K2027-1 đã bị hủy theo quyết định của cơ sở An Bình. Nghĩa vụ học phí của lần đăng ký DK-M01 được giảm 3.600.000 đồng: xóa công nợ chưa nộp 2.200.000 đồng và xử lý hoàn 1.400.000 đồng đã nộp. Khoản hoàn sẽ được thực hiện về nguồn nhận đã xác minh. Hồ sơ hiện đang chờ xác nhận thông tin nhận; đây chưa phải thông báo tiền đã chuyển thành công.

Nếu tiền của nhà tài trợ phải trả về quỹ, giải thích điều này cho người học thay vì chỉ hiện “số tiền hoàn của bạn: 0”, dễ gây hiểu nhầm mất quyền lợi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Buộc người học bấm tự rút rồi tính tỷ lệ hoàn do rút muộn | Mượn thao tác sẵn có làm đổi nguyên nhân; người học có thể bị áp phí sai | Sai: ghi lý do tự rút. Đúng: giữ quyết định trường hủy và áp đúng điều khoản cho nguyên nhân đó |
| Lấy giá niêm yết nhân số đăng ký làm số phải hoàn | Trộn nghĩa vụ với tiền thu, bỏ miễn giảm và người chưa nộp; tổng chi bị phóng đại | Tính trên từng nghĩa vụ hiện hữu và nguồn thực thu; An chỉ có 2.700.000 được hoàn, Hòa chỉ giảm công nợ |
| Chỉ tìm người đã nộp đủ để mở hồ sơ | Dùng danh sách thanh toán thay cho danh sách ảnh hưởng; người nộp thiếu vẫn bị đòi nợ lớp hủy | Chốt toàn bộ lần đăng ký thuộc quyết định, rồi đối chiếu từng khoản phải thu và tiền đã nộp |
| Hoàn toàn bộ tiền tài trợ vào tài khoản cá nhân người học | Đồng nhất người hưởng dịch vụ với chủ thể có quyền nhận; vi phạm điều kiện quỹ và khó thu hồi | Lưu nguồn, điều kiện và người thụ hưởng; tách tiền tự nộp của Bình khỏi 2.600.000 phải về quỹ |
| Thấy lệnh hết thời gian chờ thì gửi lại qua kênh khác | Hiểu nhầm chưa biết kết quả là thất bại; cùng một khoản có thể bị trả hai lần | Giữ số tiền cho lệnh cũ, đối soát định danh; chỉ thử lại khi thất bại chắc chắn và đã xử lý khoản giữ |
| Chuyển tiền ngay khi người học chọn lớp đích rồi báo xong | Không kiểm tra chương trình khóa, lịch hoặc suất; tiền tới nghĩa vụ đích trong khi đăng ký thất bại | Kiểm tra điều kiện và xác nhận suất trước khi chuyển; nếu tranh suất cuối thì người chưa được xác nhận ở danh sách chờ, tiền chưa chuyển |

## Bài thực hành

Bốn bài dưới đây là **bốn ca độc lập**, không cộng số liệu giữa các bài hoặc vào ca An Bình. Các chính sách nêu trong đề đều là giả định đã được cơ sở tương ứng xác nhận cho đúng tập đăng ký.

### Bài 1 — Tách giảm công nợ khỏi tiền hoàn

Cơ sở **Tây Hà**, kỳ **K2027-1**, hủy lớp **TK-03** trước khai giảng theo **TH-HUY/v1**: giảm toàn bộ nghĩa vụ học phí, hoàn đúng nguồn tự nộp, không thu phí xử lý. Lần đăng ký DK-TH03 có nghĩa vụ 3.000.000 đồng, đã thu ròng 1.200.000 đồng. Không miễn giảm, không tiền dư từ trước, không lệnh mở hoặc phí khác; người học chọn hoàn tiền, không chuyển lớp.

**Đầu ra:** Lập một dòng kết quả gồm giảm nghĩa vụ, giảm công nợ, tiền hoàn và nghĩa vụ sau điều chỉnh; nêu vì sao không được chi 3.000.000 đồng.

### Bài 2 — Tiền dư từ trước và lệnh đang chờ

Cơ sở **Đông Sơn**, kỳ **K2027-2**, hủy lớp **DL-02** theo **DS-HUY/v3**, giảm toàn bộ nghĩa vụ hiện hữu và cho hoàn về nguồn tự nộp. Trước hủy, DK-DS02 có `N = 4.000.000` đồng, `P = 4.500.000` đồng. Phần dư 500.000 đồng đã có hồ sơ riêng **DNC-02**, chưa chi. Không có khoản giảm trước đây hoặc giao dịch bị đảo. Sau hủy, một lệnh hoàn **400.000 đồng thuộc phần dư tăng thêm do hủy** đang chưa rõ kết quả; chưa có lệnh nào khác.

**Đầu ra:** Tính phần dư có sẵn, phần dư tăng thêm do hủy và tổng tiền cần xử lý. Chia tổng đó thành ba ngăn: DNC-02, tiền giữ cho lệnh đang chờ, phần dư mới chưa tạo lệnh. Nêu giới hạn tiền thuộc phần hủy lớp có thể lập lệnh mới mà không đụng vào khoản giữ.

### Bài 3 — Lớp thay thế còn một suất

Cơ sở **Bắc Minh** hủy lớp **TT-01**, kỳ **K2027-1**, theo **BM-HUY/v2**: giảm toàn bộ nghĩa vụ cũ; chỉ chuyển tiền sau khi đăng ký đích thành công; người không có suất có thể chọn hoàn ngay và vẫn được giữ vị trí danh sách chờ nếu xác nhận. Hai người **Hà / DK-Ha01** và **Việt / DK-V01** đều có nghĩa vụ cũ 1.000.000 đồng và đã tự nộp đủ, không điều chỉnh/lệnh mở. Lớp đích **TT-02** giá 1.000.000 đồng còn đúng một suất.

Cả hai thuộc khóa K2026, dùng **CT-K2026/v2** và quy định học vụ **BM-HV/v4**; không trùng lịch và trong hạn đăng ký. Hà có điểm đạt tiên quyết; Việt có quyết định công nhận tín chỉ **CN-V14** đáp ứng đúng điều kiện tương đương trong phiên bản này. Quy tắc giả định là xác nhận suất theo thứ tự chấp nhận hợp lệ tại điểm cập nhật chỉ tiêu; Hà được chấp nhận trước, Việt sau. Việt đã chọn hoàn tiền ngay và giữ danh sách chờ nếu hết suất; không còn vướng xác minh nguồn nhận.

**Đầu ra:** Lập bảng quyết định học vụ và phân bổ 2.000.000 đồng của hai người; nêu kiểm soát ngăn hai người cùng nhận suất cuối. Nếu sau đó có suất trống cho Việt, giải thích vì sao không được dùng lại 1.000.000 đồng đã hoàn thành công để đánh dấu đã thanh toán đăng ký mới.

### Bài 4 — Tổng hợp đợt hủy Nam Sơn

Đây là một ca độc lập, không cộng vào ví dụ An Bình ở trên.

Cơ sở **Nam Sơn** hủy lớp **PTDL-04**, kỳ **K2027-2**, trước khai giảng. Chính sách giả định **NS-HUY/v5** áp dụng cho các đăng ký trong ca này, cho phép giảm toàn bộ nghĩa vụ học phí còn lại, không thu phí xử lý. Tiền có nguồn tài trợ phải trả đúng nguồn nếu không có chấp thuận chuyển. Không có tiền dư trước hủy, khoản phí khác hoặc giao dịch đang tranh chấp.

- Trang, DK-T04: nghĩa vụ 4.800.000 đồng; tự nộp 3.000.000 đồng.
- Đức, DK-D04: học phí niêm yết 4.800.000 đồng, đã được miễn 1.200.000 đồng; nghĩa vụ còn lại 3.600.000 đồng và đã tự nộp đủ.
- Mai, DK-M04: nghĩa vụ 4.800.000 đồng; đã thu đủ, gồm 1.800.000 đồng tự nộp và 3.000.000 đồng tài trợ.
- Trang chọn lớp thay thế giá 2.700.000 đồng. Việc đăng ký và chuyển 2.700.000 đồng từ tiền cũ đã được phê duyệt; Trang chọn nhận lại phần dư.
- Đức và Mai chọn hoàn về đúng nguồn. Quỹ tài trợ của Mai không chấp thuận chuyển.
- Một lệnh hoàn 300.000 đồng cho Trang đã gửi; kênh thanh toán báo chưa rõ kết quả. Chưa có lệnh hoàn cho Đức và Mai.

Hãy xác định:

1. Tổng giảm nghĩa vụ lớp bị hủy, tổng giảm công nợ chưa thu và tổng tiền phải phân xử lý.
2. Tiền chuyển lớp đích và tiền cần hoàn theo từng người/nguồn.
3. Có được gửi thêm lệnh 300.000 đồng cho Trang qua kênh khác không?
4. Đợt này đã đủ điều kiện báo “hoàn tất hoàn phí” chưa?
5. Nếu phát hiện lớp của cơ sở khác có cùng mã PTDL-04, vì sao không được gom chung?

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Giảm nghĩa vụ **3.000.000**, giảm công nợ **1.800.000**, hoàn **1.200.000**, nghĩa vụ mới **0 đồng**. Có 1.800.000 chưa từng thu nên chỉ xóa nghĩa vụ chưa thu, không tạo tiền để trả. Chi 3.000.000 sẽ vượt tiền thực thu 1.800.000 đồng.

**Bài 2.** Dư trước hủy **500.000**; dư sau hủy **4.500.000**; dư tăng thêm do hủy **4.000.000 đồng**. Ba ngăn hiện tại là **500.000 DNC-02 + 400.000 giữ cho lệnh cũ + 3.600.000 phần mới chưa tạo lệnh = 4.500.000 đồng**. Phần tăng thêm có thể lập lệnh mới tối đa 3.600.000 khi đủ phê duyệt, không phải 4.000.000; khoản 400.000 chưa rõ kết quả vẫn được giữ. Không cộng 500.000 lần nữa vào 4.500.000 vì phần dư cũ đã nằm trong tổng này.

**Bài 3.** Cả Hà và Việt đều đạt điều kiện tiên quyết theo đúng phiên bản chương trình, nhưng điều đó không bảo đảm có suất:

| Người học | Học vụ | Giảm nghĩa vụ cũ | Phương án tiền |
|---|---|---:|---|
| Hà | Xác nhận suất TT-02; tạo lần đăng ký đích liên kết DK-Ha01 | 1.000.000 | Chuyển 1.000.000 vào nghĩa vụ đích đã xác nhận |
| Việt | Không cấp suất thứ hai; vào danh sách chờ theo xác nhận | 1.000.000 | Hoàn 1.000.000 theo lựa chọn; không chuyển tiền đến danh sách chờ |

Việc kiểm tra và trừ suất phải tạo một kết quả xác nhận nhất quán: khi Hà nhận suất thì yêu cầu sau thấy chỉ tiêu đã hết. Tổng 2.000.000 được phân **1.000.000 chuyển + 1.000.000 hoàn**, không đồng tiền nào nằm ở cả hai nhánh. Nếu Việt được mời sau khi tiền đã hoàn thành công, cần lần đăng ký và nghĩa vụ mới với nguồn thanh toán mới hợp lệ; chứng từ đã hoàn không còn là tiền khả dụng. Quyết định công nhận tín chỉ chứng minh điều kiện học, không chứng minh đã nộp tiền cho lần đăng ký đích.

**Bài 4.** Đối chiếu theo đúng năm yêu cầu của ca Nam Sơn:

1. Giảm nghĩa vụ: 4.800.000 + 3.600.000 + 4.800.000 = **13.200.000 đồng**. Giảm công nợ chưa thu của Trang: **1.800.000 đồng**. Tổng tiền cần phân xử lý: 3.000.000 + 3.600.000 + 4.800.000 = **11.400.000 đồng**.
2. Chuyển lớp cho Trang: **2.700.000 đồng**. Hoàn Trang: **300.000 đồng**. Hoàn Đức: **3.600.000 đồng**, không cộng khoản miễn 1.200.000 đồng. Mai: **1.800.000 đồng** về nguồn tự nộp, **3.000.000 đồng** về quỹ. Tổng phải hoàn ra ngoài: **8.700.000 đồng**.
3. **Không.** Lệnh cũ chưa rõ kết quả, phải giữ 300.000 đồng cho lệnh đó và đối soát trước khi quyết định thử lại. Đổi kênh ngay có thể trả hai lần.
4. **Chưa.** Phần chi của Trang chưa rõ, Đức và Mai chưa thực hiện. Cần kiểm tra cả kết quả chuyển lớp và điều chỉnh nghĩa vụ, không chỉ việc đã lập phương án.
5. Mã lớp chỉ có ý nghĩa trong phạm vi định danh. Cơ sở, kỳ, quyết định hủy và chính sách khác nhau có thể dẫn đến danh sách và quyền lợi khác nhau. Không gộp chỉ vì cùng chuỗi mã.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hủy một lớp học phần không tự động xóa học phần và mọi lần thi liên quan?
2. Vì sao không được luôn chọn phiên bản chính sách mới nhất tại ngày nhân viên lập hồ sơ hoàn?
3. Khoản miễn giảm nghĩa vụ và học bổng đã giải ngân vào học phí khác nhau thế nào khi xác định nguồn tiền có thể hoàn?
4. Nếu lớp đã dạy một phần, có thể mặc định tỷ lệ số buổi chưa dạy là tỷ lệ tiền phải hoàn không? Vì sao?
5. Tiền chuyển đến sau khi lớp đã khóa cần xử lý thế nào để không bị bỏ ngoài hồ sơ?
6. Vì sao báo cáo tổng có số tiền khớp vẫn có thể chưa đủ để tuyên bố đợt hoàn đã hoàn tất?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Các đối tượng có phạm vi riêng.** Lớp là một lần tổ chức học phần; học phần còn trong chương trình và kết quả/lần thi có lịch sử riêng. Phải có căn cứ học vụ riêng khi xử lý kết quả đã tồn tại, không xóa dây chuyền do hủy lớp.
2. **Ngày áp dụng do điều khoản quy định.** Phiên bản có thể gắn ngày đăng ký, quyết định hủy hoặc điều khoản chuyển tiếp; ngày thao tác không tự quyết định quyền lợi. Thiếu căn cứ thì chờ xác minh thay vì chọn bản mới cho tiện.
3. **Miễn giảm không phải tiền đã nộp.** Nó giảm nghĩa vụ; học bổng đã giải ngân còn phải xác minh có tiền/bút toán nào, điều kiện quỹ và quyền nhận lại. Không quy đổi cả hai thành tiền mặt cho người học chỉ vì cùng được gọi là hỗ trợ.
4. **Không.** Cần căn cứ xác định nghĩa vụ còn được thu, phần đào tạo/kết quả được công nhận và điều kiện dịch vụ; các phần thực hành hoặc học liệu có thể không chia đều theo buổi. Chỉ dùng tỷ lệ khi chính sách áp dụng thực sự quy định như vậy.
5. **Đối soát và bổ sung hồ sơ có phiên bản.** Liên kết giao dịch với nguồn, lần đăng ký và quyết định hủy; xác định tiền còn phân bổ, không xóa giao dịch hoặc coi nó là học phí hợp lệ chỉ vì đã vào tài khoản. Kiểm tra các khoản giữ/lệnh cũ trước khi lập phương án bổ sung.
6. **Khớp tổng chưa chứng minh đúng từng hồ sơ.** Có thể hoàn sai nguồn, còn lệnh chưa rõ, bỏ sót người chưa nộp hoặc đăng ký thay thế thất bại. Cần đối chiếu theo người, nguồn và ba chiều học vụ, nghĩa vụ, chi trả với bằng chứng tương ứng.

</details>

## Checklist nghiệm thu

- [ ] Quyết định hủy có thẩm quyền, phiên bản và phạm vi lớp, cơ sở, kỳ xác định được.
- [ ] Danh sách ảnh hưởng đối chiếu đủ lần đăng ký, kể cả chưa nộp, nộp thiếu và giao dịch đến muộn; bổ sung có dấu vết phiên bản.
- [ ] Mỗi hồ sơ ghi mã/phiên bản chính sách, mốc áp dụng và điều khoản dùng; phần chưa rõ được giữ chờ, không duyệt bằng suy đoán.
- [ ] Tách học phí, phí độc lập và lệ phí gắn với lần thi; mỗi dòng có căn cứ giảm hoặc giữ riêng.
- [ ] Tính giảm nghĩa vụ trên số hiện hữu sau điều chỉnh cũ; kiểm tra riêng giảm công nợ, dư có sẵn và dư mới do hủy.
- [ ] Từng nguồn tiền có người thụ hưởng được xác minh; miễn giảm chưa giải ngân không xuất hiện trong tiền chi.
- [ ] Chuyển lớp được kiểm tra theo chương trình khóa và quy định học vụ đúng phiên bản; có kết quả tiên quyết, lịch, công nhận tín chỉ và suất xác nhận, không chuyển tiền vào vị trí chờ.
- [ ] Lần đăng ký đích liên kết lần cũ; học lại, lần thi và phúc khảo đang mở có hướng xử lý riêng, không bị xóa tự động.
- [ ] Tổng tiền chia thành hoàn thành công, chuyển/ghi có hợp lệ và còn phải xử lý; một phần tiền không nằm đồng thời ở hai ngăn.
- [ ] Lệnh chưa rõ kết quả vẫn giữ tiền và được đối soát; sự kiện hủy hoặc phản hồi ngân hàng lặp không tạo lần chi thứ hai.
- [ ] Phê duyệt, chứng từ và kết quả học vụ đủ để đóng hồ sơ; khiếu nại còn mở được báo rõ, thông báo không tuyên bố đã nhận tiền khi chỉ mới gửi lệnh.
- [ ] Báo cáo toàn đợt không lộ tài khoản/chứng từ cá nhân; người nhận chỉ thấy thông tin thuộc quyền truy cập.

## 13. Những nguyên tắc cần giữ

- Hủy **lớp học phần** không xóa học phần, không tự xóa lần thi và không đồng nhất với người học tự rút.
- Quyền hoàn gắn với cơ sở, phạm vi quyết định, thời điểm và phiên bản chính sách có căn cứ.
- Giảm nghĩa vụ, giảm công nợ và hoàn tiền là những kết quả khác nhau.
- Tiền chỉ được xử lý một lần, đúng nguồn, đúng người nhận và đúng phần còn khả dụng.
- Chuyển lớp phải giải quyết cả lần đăng ký mới lẫn phân bổ tiền, không để một bên “xong” che lỗi bên còn lại.
- Chỉ xác nhận hoàn tất khi đã đối soát kết quả, không dựa vào việc đã bấm gửi lệnh.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thống dùng để đối chiếu **cấu trúc điều khoản khi cơ sở không tiếp tục cung cấp chương trình/lớp và biện pháp bảo vệ người học**. Đây là nguồn tham khảo quốc tế, không phải căn cứ để áp dụng tỷ lệ hoặc quyền hoàn của một trường tại Việt Nam. Khi triển khai, phải lấy bản chính sách và hợp đồng được xác nhận của chính cơ sở, ghi phiên bản/ngày hiệu lực cùng căn cứ pháp lý áp dụng; AB-HP-HUY/v2 và các mã trong bài vẫn hoàn toàn giả định.

1. **Competition and Markets Authority — Higher education: consumer law advice for providers (2023)**. Tra cứu cách mô tả điều khoản dịch vụ giáo dục, thay đổi/hủy cung cấp và biện pháp xử lý quyền lợi người học; không suy ra một tỷ lệ hoàn chung. Cổng chính thức: [GOV.UK](https://www.gov.uk/) (tìm đúng tên tài liệu và bản cập nhật liên quan).
2. **Office for Students — Student protection plans**. Tra cứu phương án bảo vệ người học khi việc học không thể tiếp tục và cách gắn kế hoạch tiếp tục học với chính sách hoàn phí/bồi hoàn của nhà cung cấp. Trang chính thức: [Office for Students](https://www.officeforstudents.org.uk/).
3. **University College London — Student tuition fee policy**. Tra cứu cấu trúc chính sách học phí/hoàn phí tại một cơ sở cụ thể, phạm vi áp dụng và xử lý trường hợp cơ sở không thể cung cấp chương trình; khi sử dụng phải xác định đúng bản theo năm học và hợp đồng tương ứng. Trang chính thức: [UCL](https://www.ucl.ac.uk/).
