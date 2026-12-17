# Phí cơ bản, phí quyền lợi bổ trợ và phụ phí rủi ro

> Một số tiền trên báo giá chỉ có ý nghĩa khi biết nó thuộc sản phẩm nào, bảo vệ ai, được tính cho khoảng thời gian nào và đã bao gồm kết quả thẩm định hay chưa. Người phân tích nghiệp vụ phải tách được các thành phần phí mà không cộng trùng, đồng thời không suy rằng đóng thêm phí làm mọi quyền lợi hoặc mọi sự kiện đều được mở rộng.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt phí của sản phẩm chính, phí của từng sản phẩm hoặc quyền lợi bổ trợ và phần tăng phí do quyết định thẩm định.
- Nhận diện trường hợp phụ phí đã nằm trong con số hiển thị, thay vì tự cộng thêm lần nữa.
- Mô tả căn cứ, người được bảo hiểm, thời gian, trạng thái và phiên bản của từng dòng phí trong báo giá.
- Đối chiếu phí quy năm với số tiền đến hạn theo kỳ, không tự chia một con số năm cho 12 hoặc cho 4.
- Theo dấu thay đổi từ báo giá tiêu chuẩn đến kết quả chấp thuận, sửa đổi hợp đồng, khoản phải thu và khoản đã nhận.
- Kiểm thử một tình huống có thay đổi quyền lợi, hồ sơ bổ sung, yêu cầu trùng và nhiều hồ sơ cùng sử dụng một hạn mức mà không nhầm sổ phí với sổ chi trả.

Bài học phục vụ phân tích nghiệp vụ bảo hiểm, không hướng dẫn định phí chuyên môn hay tư vấn mua bảo hiểm cho một cá nhân. Tất cả mã sản phẩm, con người, mức phí, tỷ lệ, ngày tháng và công thức trong các ca tính toán dưới đây đều là giả định tự chứa. Không dùng các con số này để báo giá sản phẩm đang bán.

## 1. Ba thành phần phí trả lời ba câu hỏi khác nhau

### 1.1. Phí cơ bản: phải đọc định nghĩa của chính sản phẩm

Trong phạm vi bài này, **phí cơ bản** chỉ khoản phí của sản phẩm chính theo cấu hình đã chọn, trước phần tăng phí do thẩm định nếu bảng phân rã tách phần đó riêng. Cách dùng này được ghi rõ để thực hành; hệ thống thật phải theo thuật ngữ trong quy tắc, bảng minh họa, giấy chứng nhận và tài liệu nghiệp vụ của sản phẩm.

Không mặc nhiên đồng nhất các khái niệm sau:

| Nhãn nhìn thấy | Có thể đang nói về | Câu hỏi phải xác minh |
|---|---|---|
| Phí cơ bản | Khoản phí của sản phẩm chính theo định nghĩa hợp đồng | Có bao gồm phần tăng phí do thẩm định không? Là quy năm hay theo kỳ? |
| Phí tiêu chuẩn | Giá theo giả định hoặc nhóm rủi ro tiêu chuẩn đã xác định | Đã có quyết định thẩm định cho người này chưa? |
| Tổng phí hợp đồng | Tổng một tập khoản phí thuộc phạm vi được chọn | Có tính các sản phẩm bổ trợ, phụ phí, điều chỉnh và kỳ tương ứng chưa? |
| Phí bảo hiểm rủi ro | Một khoản có định nghĩa riêng trong sản phẩm, có thể được khấu trừ định kỳ từ giá trị tài khoản | Đây là khoản khấu trừ nội bộ hay khoản tăng thêm phải thu từ khách hàng? |
| Phí đóng thêm | Khoản đóng ngoài phần cơ bản theo cơ chế của sản phẩm | Có phải tiền mua quyền lợi bổ trợ hoặc phụ phí thẩm định không? |
| Phí ban đầu, phí quản lý | Khoản phí hoặc chi phí được quy định riêng | Khấu trừ từ khoản tiền nào? Có thật sự phải cộng vào thông báo thu tiền không? |

Ví dụ thực tế về nhu cầu phân biệt thuật ngữ: quy tắc AIA Bình An Thịnh Vượng bản **V102026** tách phí cơ bản, phí đóng thêm, phí bảo hiểm rủi ro và các khoản khấu trừ. Điều 25 cùng Phụ lục 2 cho thấy một khoản khấu trừ từ tài khoản không đồng nghĩa với một dòng phụ phí phải cộng lần nữa vào báo giá. Đây là minh họa của một sản phẩm cụ thể, không phải mô hình chung cho mọi hợp đồng. [Nguồn: Quy tắc AIA Bình An Thịnh Vượng, V102026](https://www.aia.com.vn/content/dam/vn-wise/san-pham/san-pham-phan-phoi-qua-doi-tac-ngan-hang/vpbank/bhlkc-binh-an-thinh-vuong/3010-27-quy-tac-dieu-khoan-bhlkc-binh-an-thinh-vuong.pdf.coredownload.inline.pdf).

Vì vậy, trước khi xây một trường tên `base_premium`, người phân tích phải có một câu định nghĩa được chủ sở hữu sản phẩm xác nhận. Một nhãn tiếng Anh giống nhau ở hai nguồn không bảo đảm chúng có cùng nội hàm.

### 1.2. Phí quyền lợi bổ trợ: gắn với phần bảo vệ nào và với ai?

Một hợp đồng có thể đi kèm sản phẩm bổ trợ hoặc các quyền lợi được cấu hình riêng. Phần phí cần truy nguyên đến đúng đối tượng đã tham gia, không chỉ đến tên khách hàng hoặc số hợp đồng.

Những câu hỏi tối thiểu:

- Quyền lợi này có được tham gia thật không, hay mới được đưa vào phương án tư vấn?
- Nó thuộc người được bảo hiểm nào?
- Phí đã nằm trong gói hay được thu tách riêng?
- Có điều kiện kết hợp với sản phẩm chính hoặc quyền lợi khác không?
- Thời hạn bảo vệ, thời hạn đóng phí và ngày kết thúc có giống sản phẩm chính không?
- Phí đang minh họa, đang chờ thẩm định hay đã được chấp thuận?
- Có cơ chế thay đổi theo tuổi, kỳ tái tục hoặc cấu hình được xác nhận không?

Không tạo một dòng phí bổ trợ chỉ vì thấy một quyền lợi có tên trên bảng. Một quyền lợi tích hợp có thể không có khoản thu riêng. Ngược lại, hai người cùng tham gia một quyền lợi có thể cần hai dòng vì người, tuổi, cấu hình hoặc kết quả thẩm định khác nhau.

Trong tài liệu AIA nêu trên, Điều 15 mô tả việc tham gia sản phẩm bán kèm và yêu cầu chấp thuận, kèm phần phí tương ứng. Điều này hỗ trợ cách phân tích **quyền lợi được đề nghị** khác **quyền lợi đã có hiệu lực**, không cho phép tự áp điều kiện của sản phẩm đó sang sản phẩm khác. [Nguồn: Quy tắc AIA Bình An Thịnh Vượng, Điều 15](https://www.aia.com.vn/content/dam/vn-wise/san-pham/san-pham-phan-phoi-qua-doi-tac-ngan-hang/vpbank/bhlkc-binh-an-thinh-vuong/3010-27-quy-tac-dieu-khoan-bhlkc-binh-an-thinh-vuong.pdf.coredownload.inline.pdf).

### 1.3. Phụ phí rủi ro: kết quả của một quy tắc đã được quyết định

Trong bài, **phụ phí rủi ro** là phần tăng phí gắn với kết quả thẩm định và đúng phạm vi được chấp thuận. Nó không phải phí chuyển khoản, phí quản lý, khoản khấu trừ khi bồi thường hay tỷ lệ đồng chi trả của khách hàng.

NAIC mô tả thẩm định là quá trình đánh giá rủi ro và xác định mức giá phù hợp; thông tin hồ sơ được dùng để phân nhóm rủi ro. Nguồn này giải thích quan hệ giữa thẩm định và phí trong bối cảnh Hoa Kỳ, không cung cấp tỷ lệ cho một người hoặc thay thế quyết định thẩm định tại Việt Nam. [Nguồn: NAIC — Accelerated Underwriting](https://content.naic.org/insurance-topics/accelerated-underwriting).

Với nghiệp vụ hệ thống, cần giữ được:

| Thuộc tính | Ý nghĩa phân tích |
|---|---|
| Đối tượng chịu phụ phí | Người nào, sản phẩm hoặc quyền lợi nào |
| Căn cứ đã được chấp thuận | Mã quyết định, điều kiện, người hoặc đơn vị có thẩm quyền |
| Cách biểu diễn | Khoản tuyệt đối, tỷ lệ trên cơ sở xác định hoặc cơ chế khác được cung cấp |
| Cơ sở tính | Chính xác dòng phí, số tiền hoặc đơn vị mà quy tắc dùng |
| Thời gian | Từ khi nào, đến khi nào, có đánh giá lại theo điều kiện nào |
| Quan hệ với số hiển thị | Đã bao gồm hay chưa bao gồm phụ phí |
| Trạng thái | Dự tính, đề nghị có điều kiện, đã được chấp thuận hoặc không áp dụng |

Không suy một tỷ lệ từ tình trạng sức khỏe, nghề nghiệp hoặc phát biểu của tư vấn viên. Nếu chưa có kết quả chính thức, đầu ra đúng là báo giá có giả định rõ ràng hoặc trạng thái chờ, không phải tự đặt phụ phí để làm cho phép cộng có kết quả.

## 2. Phân rã tổng phí mà không cộng trùng

### 2.1. Công thức chỉ dùng sau khi khóa nội hàm các dòng

Với một cấu hình giả định có các dòng tách rời, cùng đồng tiền, cùng khoảng tính và chưa bao gồm nhau:

```text
Tổng phí quy năm đã chấp thuận
  = Phí tiêu chuẩn sản phẩm chính
  + Tổng phí tiêu chuẩn các bổ trợ đã tham gia
  + Tổng phụ phí được thu riêng và đã được chấp thuận
```

Công thức chưa bao gồm thuế, giảm phí, phí giao dịch hoặc điều chỉnh khác. Nếu sản phẩm thật có các khoản đó, phải xác định căn cứ và thứ tự áp dụng trước khi mở rộng công thức; không mặc định chúng bằng một tỷ lệ bất kỳ.

Ví dụ một dòng ghi 14,4 triệu **đã gồm** phí tiêu chuẩn 12 triệu và phụ phí 2,4 triệu. Có hai cách trình bày hợp lệ nếu nguồn đã xác nhận:

| Cách hiển thị | Các số được cộng vào tổng | Thông tin giải thích |
|---|---|---|
| Tách dòng | 12 + 2,4 | Phí tiêu chuẩn và phần phụ phí riêng |
| Gộp dòng | 14,4 | Phụ phí 2,4 chỉ là phân rã giải thích của 14,4 |

Cộng `14,4 + 2,4` là sai, vì cùng phần phụ phí đã được tính hai lần. Bảng giao diện có thể hiển thị cả ba số, nhưng phải phân biệt dòng **đóng góp vào tổng** với dòng **giải thích thành phần**.

### 2.2. Phần trăm phải có mẫu số nghiệp vụ

Hai quy tắc cùng ghi “20%” có thể khác nhau hoàn toàn:

- 20% của phí tiêu chuẩn **sản phẩm chính**.
- 20% của phí tiêu chuẩn **một quyền lợi bổ trợ**.
- 20% của một tập dòng được chỉ định, không bao gồm các dòng còn lại.
- 20% chỉ dùng ở một giai đoạn hoặc một lớp bảo vệ.

Không áp 20% lên tổng hợp đồng nếu quyết định chỉ áp lên sản phẩm chính. Cũng không áp tiếp lên một dòng đã chứa phụ phí.

Các cơ chế khác, nếu được cung cấp, cần đặc tả riêng. Chẳng hạn phụ phí là một khoản trên đơn vị số tiền bảo hiểm thì phải giữ đúng đơn vị và số lượng đơn vị; không chuyển sang tỷ lệ trên phí chỉ vì giao diện chỉ có ô phần trăm. Bài học không tự xác định hay đề xuất cách định phí đó.

### 2.3. Không cộng phí theo người thụ hưởng

Phí có thể được tính theo người được bảo hiểm hoặc đối tượng bảo vệ tùy sản phẩm. Không nhân phí chỉ vì có nhiều người thụ hưởng, trừ khi tài liệu thực sự quy định một yếu tố định phí liên quan.

Cần phân biệt:

- **Bên mua bảo hiểm:** chủ thể giao kết và thực hiện nghĩa vụ liên quan theo hợp đồng.
- **Người được bảo hiểm:** người hoặc tư cách được gắn với rủi ro, quyền lợi đang xét.
- **Người thụ hưởng:** người được xác định cho quyền lợi thích hợp theo hợp đồng.
- **Người thực hiện chuyển tiền:** có thể đóng thay, nhưng không vì vậy tự thành bên mua hay người thụ hưởng.
- **Người nhận thanh toán quyền lợi:** phải xác minh theo chính quyền lợi và hồ sơ; không tự lấy từ tài khoản từng nộp phí.

Một người có thể đồng thời mang nhiều vai trò. Mô hình vẫn phải tách vai trò để không biến quan hệ trùng người trong một ví dụ thành quy tắc chung.

## 3. Phí quy năm, số tiền đến hạn và khoản đã nhận là ba góc nhìn

### 3.1. Cùng một phương án, nhiều tổng phục vụ mục đích khác nhau

| Số tổng | Dùng để trả lời | Không nên dùng thay cho |
|---|---|---|
| Phí tiêu chuẩn quy năm | Phương án theo giả định ban đầu có mức giá nào? | Tổng đã chấp thuận sau thẩm định |
| Phí đã chấp thuận quy năm | Giá quy năm của cấu hình và quyết định này là bao nhiêu? | Số tiền đến hạn của một kỳ |
| Tổng phải đóng theo lịch trong năm | Cộng các nghĩa vụ đến hạn của lịch được chọn | Giá quy năm ở một ngày bất kỳ |
| Số tiền đến hạn hiện tại | Kỳ này phải hoàn tất nghĩa vụ nào? | Toàn bộ phí của thời hạn bảo hiểm |
| Tiền đã nhận | Dòng tiền đã về và được ghi nhận ra sao? | Bằng chứng đã phân bổ đủ vào mọi nghĩa vụ |
| Tiền còn phải thu | Khoản đến hạn sau phân bổ, điều chỉnh đã xác nhận | Kết luận tự động về hiệu lực bảo hiểm |

Mỗi tổng cần nhãn, đơn vị, thời gian và nguồn. Không ghi một trường chung `total_premium` rồi dùng cùng nó cho báo giá, thông báo thu và màn hình đối soát.

Bảng minh họa Phú – Trường An của Prudential có trình bày tổng theo các định kỳ và ghi giả định phí theo tình trạng sức khỏe tiêu chuẩn. Nó minh họa việc phải đọc giả định và nhãn kỳ trong chính tài liệu; không nên dùng một số được trích rời hoặc chia đều để suy lịch phải đóng. Đây là tài liệu minh họa có ngày lập năm 2023, không phải báo giá hiện hành cho người học. [Nguồn: Prudential — Bảng minh họa Phú – Trường An](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/tai-lieu-bieu-mau/phu-truong-an-bang-minh-hoa-sp.pdf).

### 3.2. Không tự chia phí năm thành phí tháng

Định kỳ có thể có bảng, hệ số và cách làm tròn riêng. Phải lấy quy tắc được cung cấp, không suy:

```text
Phí tháng = Phí năm / 12
Phí quý = Phí năm / 4
```

Hai phép chia chỉ đúng nếu sản phẩm thực sự xác nhận cơ chế đó. Ngoài ra, một bổ trợ có thể không hỗ trợ cùng định kỳ, có ngày tái tục khác hoặc kết thúc trước sản phẩm chính. Khi đó cần lập lịch từng thành phần trước khi cộng số phải thu tại cùng ngày.

Ở giao diện so sánh phương án, có thể hiển thị phí quy năm để thống nhất nền so sánh. Nhưng phải ghi thêm số tiền và tổng lịch đóng thực tế của định kỳ được chọn; không gọi tổng quy năm là tổng dòng tiền năm khi chúng khác nhau.

### 3.3. Sửa đổi giữa kỳ cần một quy tắc điều chỉnh riêng

Nếu quyền lợi thay đổi giữa năm, chưa đủ dữ kiện để tính phần phí tăng chỉ từ mức phí năm mới và mức phí năm cũ. Cần chốt:

1. Thay đổi đã được chấp thuận chưa?
2. Ngày hiệu lực nào và phần bảo vệ nào bị tác động?
3. Cơ sở phân bổ phần thời gian còn lại là gì?
4. Có tối thiểu, làm tròn, khoản hoàn hoặc quy tắc không hoàn nào không?
5. Điều chỉnh tác động kỳ đang mở hay kỳ đến hạn tiếp theo?
6. Phụ phí cũ đi theo quyền lợi tăng, được đánh giá lại hay có quyết định mới?

Nếu đề bài quy định hệ số thời gian 0,5 thì có thể dùng 0,5. Với hợp đồng thật, không tự quy “nửa năm luôn bằng 50%”, và không suy hoàn phí tỷ lệ thời gian chỉ vì hệ thống cần một số âm.

## 4. Theo dấu từ báo giá đến quyết định và lịch sử hợp đồng

### 4.1. Báo giá tiêu chuẩn chưa phải kết quả cuối cùng

Một luồng phù hợp cho phân tích có thể gồm:

```mermaid
flowchart TD
    A["Chọn người và cấu hình bảo vệ"] --> B["Chọn phiên bản biểu phí và định kỳ"]
    B --> C["Tính báo giá theo giả định tiêu chuẩn"]
    C --> D["Tiếp nhận và thẩm định hồ sơ"]
    D --> E{"Đã có quyết định đủ căn cứ?"}
    E -->|"Chưa"| F["Giữ dự tính và nêu phần còn chờ"]
    F --> D
    E -->|"Có"| G["Áp phụ phí đúng người và quyền lợi"]
    G --> H["Phân rã tổng và lập lịch phải đóng"]
    H --> I["Xác nhận điều kiện và phát hành đúng cấu hình"]
    I --> J["Theo dõi nghĩa vụ và phân bổ tiền nhận"]
    J --> K["Lưu phiên bản cho phục vụ và xét sự kiện"]
```

Tên trạng thái trong hệ thống thật có thể khác. Điều quan trọng là không đánh đồng ba kết quả:

- Tính được một số dự kiến.
- Có quyết định nhận bảo hiểm với điều kiện cụ thể.
- Hợp đồng hoặc quyền lợi đã có hiệu lực theo bộ điều kiện được xác minh.

Chỉ nhận được tiền hoặc có một bản PDF báo giá không tự chứng minh tất cả quyền lợi đã có hiệu lực.

### 4.2. Một dòng phí cần đủ dữ liệu để tái dựng

Mẫu bản ghi phân tích dưới đây là thiết kế giả định, không phải schema bắt buộc:

| Nhóm dữ liệu | Nội dung cần giữ |
|---|---|
| Nhận diện | Mã báo giá, phiên bản báo giá, hợp đồng hoặc đề nghị liên quan |
| Người và quyền lợi | Người được bảo hiểm, sản phẩm, bổ trợ, lớp bảo vệ, số tiền hoặc hạng |
| Nền định phí | Biểu phí, phiên bản, quy ước tuổi, giả định đầu vào đã dùng |
| Thành phần | Phí tiêu chuẩn, phụ phí tách riêng, phí đã gồm phụ phí, quan hệ bao gồm |
| Quy tắc tính | Cơ sở, tỷ lệ hoặc khoản được cung cấp, đơn vị, định kỳ, làm tròn |
| Thẩm định | Quyết định áp dụng, trạng thái, phạm vi và thời gian của điều kiện |
| Thời gian | Ngày tính, ngày chấp thuận, ngày hiệu lực, kỳ phí, thời điểm ghi nhận |
| Kết quả | Tổng quy năm, số tiền đến hạn, lịch phải thu và các điều chỉnh |
| Chứng cứ | Nguồn quy tắc, người xác nhận, bản phát hành và lịch sử thay thế |

Không cần phát tán dữ liệu sức khỏe nhạy cảm sang mọi màn hình phí. Nhiều chức năng chỉ cần mã quyết định, phần tiền và phạm vi áp dụng. Quyền xem lý do chi tiết phải được phân công phù hợp; nhu cầu giải thích tổng phí không đồng nghĩa với quyền đọc toàn bộ hồ sơ thẩm định.

### 4.3. Giữ hai sổ nghiệp vụ riêng

**Sổ phí** theo dõi nghĩa vụ phải đóng, điều chỉnh, tiền nhận và phân bổ tiền. **Sổ quyền lợi/hạn mức** theo dõi khoản được duyệt, đang giữ chỗ, đã chi và khả dụng theo phạm vi của sản phẩm.

Không có phép chuyển tự động:

```text
Phụ phí tăng 25%  => Hạn mức tăng 25%
Phí bổ trợ đã đóng => Mọi chi phí y tế đều được trả
Phí kỳ mới đã nhận => Sự kiện cũ dùng điều khoản mới
```

Cả ba suy luận đều thiếu căn cứ. Quyền lợi có thể đổi cùng giao dịch thay đổi phí, nhưng phải có quy tắc và mốc hiệu lực riêng được chấp thuận.

## 5. Ví dụ hoàn chỉnh: từ 18 triệu dự tính đến 21,4 triệu đã chấp thuận

### 5.1. Dữ kiện và các giả định khép kín

Tình huống hoàn toàn giả định, đơn vị tiền là **triệu đồng** trừ khi ghi khác. Sản phẩm chính và các bổ trợ không có tài khoản đầu tư. Bài không có thuế, giảm phí, phí quản lý cộng thêm hoặc khoản thanh toán dịch vụ riêng.

Các chủ thể:

- Minh là bên mua và người thực hiện nghĩa vụ phí của hợp đồng `H-27`.
- Lan là người được bảo hiểm cho sản phẩm chính và tất cả bổ trợ trong ví dụ.
- Thu được chỉ định cho quyền lợi tử vong của sản phẩm chính.
- Quyền lợi hoàn trả điều trị MED trả cho Lan; người nhận thay cần hồ sơ hợp lệ được xác minh. Thu không tự nhận khoản MED chỉ vì có tên ở quyền lợi tử vong.

Báo giá tiêu chuẩn `Q-01` được lập ngày 10/12/2026. Cấu hình cho năm bảo hiểm từ 01/01/2027 đến hết 31/12/2027 gồm:

| Mã dòng | Thành phần phí tiêu chuẩn quy năm | Mức phí | Phạm vi |
|---|---|---:|---|
| B-STD | Sản phẩm chính | 12 | Bảo vệ chính cho Lan |
| ACC-STD | Bổ trợ tai nạn ACC | 1,2 | Lan |
| MED-STD | Bổ trợ điều trị MED | 4 | Lan, hạng M1 |
| HOSP-STD | Bổ trợ trợ cấp nằm viện HOSP | 0,8 | Lan |

`Q-01` ghi rõ phí tiêu chuẩn, chưa có quyết định thẩm định cuối cùng. Tất cả các bổ trợ trong bảng đều được đề nghị tham gia; không có quyền lợi chưa chọn bị tự cộng phí.

Ngày 20/12/2026, quyết định `UW-01` được chấp thuận theo dữ kiện giả định:

- Phụ phí sản phẩm chính bằng **20% của 12**, thu riêng trên bảng phân rã.
- Phụ phí MED bằng **25% của 4**, thu riêng trên bảng phân rã.
- ACC và HOSP không có phụ phí trong quyết định này.
- Không có quy tắc nhân phụ phí này lên toàn bộ hợp đồng hoặc lên phụ phí khác.
- Các phụ phí có cùng khoảng tính quy năm với dòng liên quan trong năm đang xét.
- Hai bên hoàn tất các điều kiện của hồ sơ; hợp đồng có hiệu lực từ 01/01/2027 theo giả định.

Không nêu bệnh hay tự lập tiêu chuẩn y khoa để suy ra hai tỷ lệ. Đề bài đã cung cấp chúng như một quyết định định phí hợp lệ cần được hệ thống sử dụng.

### 5.2. Tính và giải thích bản đã chấp thuận

```text
Tổng phí tiêu chuẩn quy năm
  = 12 + 1,2 + 4 + 0,8
  = 18

Phụ phí sản phẩm chính = 12 x 20% = 2,4
Phụ phí MED            = 4 x 25%  = 1
Tổng phụ phí          = 2,4 + 1  = 3,4

Tổng đã chấp thuận quy năm = 18 + 3,4 = 21,4
```

Bảng bàn giao của báo giá `Q-02`:

| Thành phần | Tiêu chuẩn | Phụ phí riêng | Tổng đã chấp thuận | Nguồn |
|---|---:|---:|---:|---|
| Sản phẩm chính | 12 | 2,4 | 14,4 | Biểu giả định + UW-01 |
| ACC | 1,2 | 0 | 1,2 | Biểu giả định + UW-01 |
| MED | 4 | 1 | 5 | Biểu giả định + UW-01 |
| HOSP | 0,8 | 0 | 0,8 | Biểu giả định + UW-01 |
| **Tổng** | **18** | **3,4** | **21,4** | Cùng người, đồng tiền và năm tính |

Nếu giao diện hiển thị cột tổng từng thành phần thì cộng `14,4 + 1,2 + 5 + 0,8`. Không cộng tiếp 3,4 lần nữa. Phụ phí đã được thể hiện ở cột giải thích nhưng chỉ đóng góp một lần vào tổng.

Một phép áp sai 20% lên 18 sẽ tạo phụ phí 3,6 thay vì 2,4 cho sản phẩm chính. Một phép áp sai 25% lên tổng sau phụ phí sẽ sai cả cơ sở lẫn phạm vi. Hai lỗi phải được chặn ở bước xác định dòng cơ sở, không chỉ ở màn hình kiểm tổng cuối.

### 5.3. Hai lựa chọn định kỳ là hai nhánh so sánh độc lập

Sản phẩm giả định có hai lựa chọn, áp cùng hệ số cho mọi dòng đã chấp thuận trong ca này:

| Lựa chọn | Quy tắc giả định | Số đến hạn mỗi kỳ | Tổng lịch trong năm |
|---|---|---:|---:|
| Đóng năm | Một kỳ bằng 100% tổng quy năm | 21,4 | 21,4 |
| Đóng quý | Mỗi kỳ bằng 0,265 tổng quy năm, bốn kỳ | 5,671 | 22,684 |

```text
Mỗi kỳ quý = 21,4 x 0,265 = 5,671
Bốn kỳ    = 5,671 x 4 = 22,684
Chênh với đóng năm = 22,684 - 21,4 = 1,284
```

Hệ số 0,265 chỉ là dữ kiện giả định của bài, không phải khuyến nghị hoặc quy định thị trường. Bảng không ngầm cho phép mua đồng thời hai lịch. Trong các phần tiếp theo, Minh chọn **đóng năm** và đã thanh toán 21,4; nhánh đóng quý dừng ở đây.

### 5.4. Nâng MED giữa kỳ không làm mới toàn bộ báo giá

Ngày 20/06/2027, Minh yêu cầu nâng MED từ M1 lên M2. Yêu cầu được chấp thuận ngày 25/06, hiệu lực từ **01/07/2027**, không hồi tố cho sự kiện trước mốc này.

Quy tắc điều chỉnh được đề bài cung cấp:

- Phí tiêu chuẩn MED M2 quy năm là **6**.
- Quyết định mới giữ phụ phí MED bằng **25% của phí tiêu chuẩn MED M2**.
- Sản phẩm chính, ACC và HOSP không đổi.
- Phần phí tăng của năm hiện hành dùng hệ số thời gian **0,5**, không có mức tối thiểu hay quy tắc làm tròn khác.
- Khoản tăng đã được lập phải thu và Minh thanh toán đúng 1,25 theo thông báo.

```text
MED M2 quy năm = 6 + 6 x 25% = 7,5
MED M1 quy năm = 4 + 4 x 25% = 5
Chênh MED quy năm = 7,5 - 5 = 2,5
Phí tăng năm hiện hành = 2,5 x 0,5 = 1,25

Tổng quy năm của cấu hình mới = 21,4 - 5 + 7,5 = 23,9
Tiền phải thu năm 2027 theo nhánh đã chọn = 21,4 + 1,25 = 22,65
```

**23,9** là giá quy năm của cấu hình mới; **22,65** là tổng phải thu của năm 2027 có thay đổi giữa kỳ theo quy tắc giả định. Không tạo thêm một nghĩa vụ thu đủ 23,9 sau khi đã thu 21,4. Cũng không ghi đè `Q-02` thành 23,9: cần giữ báo giá và quyết định sửa đổi để giải thích 1,25 từ đâu ra.

### 5.5. Sự kiện trước ngày nâng hạng vẫn dùng quyền lợi cũ

Đề bài bổ sung quy tắc MED để kiểm tra ranh giới giữa phí và quyền lợi:

- MED hoàn trả chi phí điều trị thuộc phạm vi đã xác minh.
- Các phần điều trị và phẫu thuật thuộc MED cùng dùng **một hạn mức theo Lan trong năm bảo hiểm**, không có quỹ riêng cho mỗi mã hồ sơ.
- Với sự kiện trước 01/07, hạn mức áp dụng là **40**; phần tăng lên **60** chỉ áp cho sự kiện từ 01/07 theo sửa đổi, không hồi tố.
- Khấu trừ là **1 triệu cho cùng một sự kiện**, trước khi áp hạn mức năm còn dành được cho sự kiện đó.
- Hồ sơ A có sự kiện ngày **20/06**, tiếp nhận ngày **10/07**; chi phí hợp lệ ban đầu **19**.
- Các hồ sơ khác trong cùng sổ đã chi **20**; lúc duyệt A lần đầu không có giữ chỗ khác.
- Phạm vi, chứng từ và người nhận Lan đã được xác minh; không còn điều kiện hoặc loại trừ khác cần xét trong bài.

Phí tăng đã được thu sau sửa đổi không làm sự kiện 20/06 dùng mức 60:

```text
Quyền lợi A lần đầu = min(max(19 - 1, 0), 40 - 20)
                    = min(18, 20)
                    = 18
Sau khi chi A: tổng dùng = 20 + 18 = 38; còn 2 theo trần 40 áp cho A.
```

Không lấy phụ phí 25% để tăng khoản chi 18 hoặc hạn mức 40. Phụ phí thuộc bảng giá; căn cứ quyền lợi thuộc bộ điều khoản và lịch sử có hiệu lực.

### 5.6. Hồ sơ bổ sung và nhánh cạnh tranh hạn mức

**Nhánh chính, không có hồ sơ khác giữ phần còn lại:** ngày 05/08, chứng từ hợp lệ mới cho cùng sự kiện A làm tổng chi phí tăng thêm **10**. Tổng chi phí hợp lệ của A thành **29**, không phải một sự kiện mới.

```text
Quyền lợi A lũy kế sau bổ sung
  = min(max(29 - 1, 0), 40 - 20)
  = min(28, 20)
  = 20

Đã chi cho chính A = 18
Khoản chi thêm    = 20 - 18 = 2
Tổng dùng năm theo các khoản trong nhánh = 20 + 18 + 2 = 40
```

Không tính `10 - 1` như một yêu cầu mới, vì giả định khấu trừ theo cùng sự kiện. Không dùng số dư 2 làm trần **tổng** của A rồi trừ 18, vì như vậy khoản đã chi cho A bị tính hai lần.

**Chứng từ trùng:** nếu lần gửi sau chỉ là bản sao hóa đơn đã tính, không tăng 19 lên 29, không thu thêm phí và không chi thêm. Kiểm tra mã chứng từ, người, sự kiện, dữ liệu chi phí và lịch sử sử dụng; không chỉ dựa vào tên tập tin.

**Nhánh cạnh tranh độc lập:** sau khi A đã nhận 18 nhưng trước khi xét bổ sung, hồ sơ B cho một sự kiện khác trước 01/07, cùng Lan và cùng quỹ, có mức đủ điều kiện trước hạn mức là 6. Theo thứ tự phân bổ đã được giả định là hợp lệ, B được giữ **2** còn lại.

| Thời điểm của nhánh B-giữ-trước | Đã chi hồ sơ khác | Đã chi A | B đang giữ | Khả dụng theo trần 40 | A được tăng thêm |
|---|---:|---:|---:|---:|---:|
| Sau A lần đầu | 20 | 18 | 0 | 2 | Chưa xét |
| Sau B giữ 2 | 20 | 18 | 2 | 0 | 0 khi xét bổ sung lúc này |
| B bị hủy giữ theo quyết định đã xác minh | 20 | 18 | 0 | 2 | Có thể xét thêm 2 cho A |

Đề bài không đặt thứ tự ưu tiên phổ quát. Hệ thống thật cần căn cứ cho thứ tự, thời điểm và quyền giữ hoặc giải phóng phần hạn mức. Không gộp khoản bổ sung 2 của nhánh chính với khoản B đang giữ 2 để tuyên bố cả hai cùng dùng được.

Các nghiệp vụ khác cũng phải độc lập:

- Gửi lại quyết định thu phí tăng 1,25 không tạo nghĩa vụ thứ hai.
- Gửi lại lệnh thu không được ghi nhận một khoản nhận tiền hai lần; nếu thực tế có hai giao dịch, phải đối soát và xử lý tiền thừa theo quy tắc.
- Chuyển giữ chỗ sang đã chi không được vừa giữ 2 vừa cộng thêm 2 sử dụng.
- Từ chối B hoặc nhận thêm phí không tự sửa điều khoản của sự kiện A.

### 5.7. Sản phẩm bàn giao và các điểm phân tích

Bộ bàn giao của ca `H-27` cần có tối thiểu:

| Đầu ra | Nội dung kiểm chứng được |
|---|---|
| Phân rã Q-01/Q-02 | 18 tiêu chuẩn, 3,4 phụ phí đúng phạm vi, tổng 21,4 |
| Lịch được chọn | Đóng năm; nhánh quý chỉ để so sánh và không được thu thêm |
| Sửa đổi MED | M1/M2, quyết định, hiệu lực 01/07, phần tăng 1,25 và tổng quy năm mới 23,9 |
| Đối soát phí | Đã thu 21,4 và 1,25, không nhân đôi khi nhận lại thông báo |
| Bộ căn cứ A | Sự kiện 20/06, quyền lợi cũ, hạn mức 40, khấu trừ 1 theo sự kiện |
| Bảng chi trả | A 18 rồi tăng 2 trong nhánh chính; nhánh B-giữ-trước có kết quả khác được tách riêng |
| Vai trò | Minh chịu nghĩa vụ phí; Lan được bảo hiểm và nhận MED; Thu chỉ ở quyền lợi tử vong |

Những điểm quan trọng rút ra:

1. **Phí là tập dòng có quan hệ bao gồm.** Tính đúng từng dòng nhưng cộng một dòng đã gộp với các con của nó vẫn sai.
2. **Phụ phí có phạm vi.** Một quyết định cho sản phẩm chính không tự áp lên mọi bổ trợ hoặc mọi người.
3. **Quy năm không phải lịch thu.** Thay đổi giữa kỳ và định kỳ khác nhau tạo các tổng có mục đích khác nhau.
4. **Phí và quyền lợi có lịch sử riêng.** Thu đủ phí tăng không tự đổi quyền lợi của sự kiện cũ.
5. **Số tiền còn được chi trả cần sổ chung.** Đúng phiên bản mà bỏ khoản giữ của B vẫn có thể chi vượt quỹ.
6. **Giải thích được cả người và tiền.** Người nộp phí không tự là người nhận quyền lợi; phụ phí không tự là đồng chi trả hay loại trừ.

### 5.8. Bộ tiêu chí nghiệm thu cho ca H-27

Bảng dưới đây chuyển bộ bàn giao thành điều kiện kiểm chứng được. Mỗi dòng dùng đúng nhánh đã nêu; các trạng thái giữ chỗ của B không được áp vào nhánh chính hoặc nhánh so sánh định kỳ. Mọi số tiền vẫn tính bằng triệu đồng.

| Mã | Given — trạng thái và dữ kiện | When — thao tác kiểm thử | Then — kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | Q-01 ngày 10/12 có bốn dòng tiêu chuẩn 12; 1,2; 4; 0,8, chưa có UW-01 | Xem hoặc xuất báo giá tiêu chuẩn | Tổng là 18, ghi rõ giả định tiêu chuẩn và phần chờ thẩm định; không hiển thị 18 như phí đã chấp thuận hoặc bằng chứng quyền lợi có hiệu lực |
| AC-02 | UW-01 đã chấp thuận phụ phí chính 20% của 12 và MED 25% của 4 | Lập Q-02 và chuyển cách hiển thị từ tách sang gộp | Phụ phí lần lượt 2,4 và 1; tổng vẫn 21,4 ở cả hai cách; ACC/HOSP không bị tăng phí và cột giải thích 3,4 không đóng góp lần hai |
| AC-03 | Q-02 là 21,4 quy năm; hệ số quý là 0,265; Minh chọn đóng năm | Xác nhận lịch phải thu | Lịch được chọn có một khoản 21,4; phương án quý chỉ hiển thị so sánh 5,671 mỗi kỳ và 22,684 cả năm, không sinh thêm nghĩa vụ quý |
| AC-04 | MED M1 là 5 quy năm; M2 được chấp thuận là 7,5, hiệu lực 01/07 với hệ số thời gian 0,5; phí cũ đã thu đủ | Ghi nhận sửa đổi và lập khoản tăng | Phải thu thêm đúng 1,25; tổng quy năm mới 23,9 tách khỏi tổng phải thu năm hiện hành 22,65; giữ được Q-02 và quyết định sửa đổi, không thu thêm toàn bộ 23,9 |
| AC-05 | Khoản tăng 1,25 đã có nghĩa vụ và một giao dịch nhận tiền được phân bổ | Nhận lại cùng quyết định và cùng thông báo giao dịch | Không tạo nghĩa vụ hoặc khoản nhận thứ hai; nếu xuất hiện giao dịch ngân hàng khác thật sự thì tách ra đối soát, không coi đó là quyền thu thêm |
| AC-06 | A có sự kiện 20/06, tiếp nhận 10/07; chi phí 19; hồ sơ khác đã chi 20, không giữ chỗ; người nhận MED đã xác minh là Lan | Xét A sau ngày nâng hạng | Dùng phiên bản trước 01/07, trần 40 và khấu trừ 1; duyệt 18 cho Lan, không dùng trần 60, không chuyển cho Minh hoặc Thu và không nhân thêm phụ phí |
| AC-07 | Nhánh chính: A đã nhận 18; chứng từ mới hợp lệ nâng tổng chi phí cùng sự kiện từ 19 lên 29; không hồ sơ cạnh tranh | Xét bổ sung A | Khấu trừ một lần trên tổng cùng sự kiện; quyền lợi A lũy kế 20, chỉ chi thêm 2; tổng sử dụng chung là 40, không tính lại khoản đã chi cho A như khoản ngoài A |
| AC-08 | Chứng từ gửi lại đã nằm trong tập chi phí được chấp nhận của A | Tiếp nhận bản sao hoặc yêu cầu lặp | Liên kết với lần đã xử lý; không cộng chi phí, không chi thêm và không phát sinh phí chỉ vì tiếp nhận lại; vẫn giữ được dấu vết đối chiếu |
| AC-09 | Nhánh B-giữ-trước: hồ sơ khác đã chi 20, A đã chi 18, B giữ 2; phần điều trị/phẫu thuật dùng cùng quỹ MED của Lan trong năm | Xét bổ sung A, sau đó xét lại khi B đã được hủy giữ hợp lệ | Khi B còn giữ, khoản tăng A bằng 0; sau khi xác minh giải phóng 2 thì có thể xét thêm 2 cho A; chỉ một nhánh sử dụng phần 2 này tại mỗi trạng thái |

Để AC-09 không chỉ đúng khi kiểm thử tuần tự, bước xác nhận giữ/chi phải kiểm tra và cập nhật trên cùng sổ hạn mức dùng chung, không dựa vào số dư cũ ở từng màn hình hồ sơ. Trong nhánh có trần 40, điều kiện kiểm chứng là **khoản đã chi cộng khoản đang giữ không vượt 40**; khi chuyển một khoản từ giữ sang chi, tổng sử dụng không tăng thêm lần nữa. Nếu hai hồ sơ cùng đọc thấy còn 2, hệ thống phải phát hiện trạng thái đã đổi và tính lại hồ sơ xác nhận sau, thay vì cấp 2 cho cả hai. Đây là lựa chọn thiết kế để thực thi quy tắc giả định của ca, không phải quy tắc ưu tiên hồ sơ áp chung cho mọi sản phẩm.

## 6. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Gọi phí sản phẩm chính là tổng hợp đồng | Bỏ sót bổ trợ và phụ phí trong số khách hàng dự kiến phải đóng | Hiển thị phân rã, nhãn tổng và phạm vi cấu hình |
| Cộng phụ phí lần nữa vào dòng đã bao gồm | Thu hoặc báo giá cao hơn nghĩa vụ thực tế | Mô hình hóa quan hệ bao gồm; mỗi khoản đóng góp một lần |
| Áp phụ phí lên toàn bộ hợp đồng | Tăng sai các bổ trợ không thuộc quyết định | Khóa dòng cơ sở và phạm vi của quyết định thẩm định |
| Dùng một nhóm rủi ro chung cho mọi người | Báo sai phí khi hợp đồng có nhiều người tham gia | Gắn người, quyền lợi, lớp bảo vệ và quyết định theo từng phạm vi |
| Mặc định mọi quyền lợi có phí riêng | Thu thêm cho quyền lợi đã tích hợp | Đối chiếu cấu trúc gói và cách tính thực tế |
| Chia phí năm cho số kỳ | Sai số tiền đến hạn và tổng lịch năm | Lấy bảng hoặc hệ số định kỳ, làm tròn ở đúng cấp |
| Coi phụ phí rủi ro là phí rủi ro khấu trừ từ tài khoản | Cộng trùng hoặc làm sai giá trị tài khoản | Đọc định nghĩa, phân biệt khoản thu với khoản khấu trừ |
| Ghi đè báo giá tiêu chuẩn bằng kết quả thẩm định | Không giải thích được chênh lệch và giả định lúc tư vấn | Lưu phiên bản và liên kết quyết định mới, giữ bản trước |
| Thu phần tăng phí rồi sửa cả sự kiện cũ sang quyền lợi mới | Chi trả sai phạm vi hoặc hạn mức | Gắn hiệu lực sửa đổi với sự kiện, giữ phiên bản lịch sử |
| Tạo nghĩa vụ thu mới khi thông báo được gửi lại | Nhân đôi khoản phải thu hoặc hạch toán tiền | Nhận diện thông báo, quyết định và giao dịch; đối soát lặp |
| Dùng từng mã hồ sơ như một quỹ quyền lợi riêng | Nhiều hồ sơ cùng vượt hạn mức theo người | Xác định khóa sổ chung, khoản đã chi và giữ chỗ nhất quán |
| Mặc định người đóng phí nhận mọi khoản tiền | Thanh toán sai người hoặc thiếu hồ sơ đại diện | Xác minh người nhận của quyền lợi đang xét, tách khỏi nguồn tiền phí |

## 7. Bài thực hành

Mỗi bài dưới đây là một ca độc lập. Đơn vị tiền là **triệu đồng**. Không cộng nghĩa vụ phí, hồ sơ hoặc hạn mức của bài này vào bài khác.

### Bài 1: Phân rã và phát hiện cộng trùng

Một cấu hình cho một người có các dữ kiện đã chấp thuận:

- Sản phẩm chính: phí tiêu chuẩn 10; phụ phí 15% của **chính dòng 10**.
- Bổ trợ MED: phí tiêu chuẩn 3; phụ phí 20% của **chính dòng 3**.
- Bổ trợ ACC: phí tiêu chuẩn 0,6; không phụ phí.
- Không có thuế, giảm phí hoặc khoản cộng khác; mọi số là quy năm và được thu tách đúng phạm vi.

Màn hình đang hiển thị các dòng đóng góp vào tổng: `Sản phẩm chính 11,5`, `MED 3,6`, `ACC 0,6`, `Phụ phí tổng 2,1`.

1. Lập bảng tiêu chuẩn/phụ phí/tổng đúng cho ba thành phần.
2. Tính tổng tiêu chuẩn, tổng phụ phí và tổng đã chấp thuận.
3. Chỉ ra dòng phải đổi thành thông tin giải thích, không cộng tiếp.
4. Không có dữ liệu sức khỏe chi tiết trong màn hình phí. Điều đó có buộc người dùng màn hình không thể giải thích chênh lệch hay không? Nêu dữ kiện tối thiểu cần được cung cấp theo phân quyền.

### Bài 2: So sánh quy năm và định kỳ

Ca độc lập có tổng đã chấp thuận quy năm **20**, đã bao gồm mọi thành phần. Quy tắc giả định là:

- Đóng năm: một kỳ bằng 20.
- Đóng nửa năm: mỗi kỳ bằng **0,52 x 20**, hai kỳ trong năm.
- Cùng thời hạn, cấu hình và người; không sửa đổi giữa kỳ, không thuế hoặc giảm phí.
- Đề bài không có làm tròn vì các kết quả đều tính chính xác đến 0,01.

Tính số đến hạn mỗi kỳ, tổng lịch năm của hai lựa chọn và chênh lệch. Viết hai nhãn cần hiển thị để không làm khách hàng hiểu 20 là tổng dòng tiền năm của lựa chọn nửa năm. Không chọn phương án thay cho khách hàng.

### Bài 3: Phần phí tăng giữa kỳ

Ca độc lập có một quyền lợi R:

- Phí tiêu chuẩn R cũ quy năm: **4**; phụ phí cũ bằng 25% của 4.
- Phí tiêu chuẩn R mới quy năm: **7**; quyết định mới quy định phụ phí bằng 20% của 7.
- Những thành phần khác của hợp đồng có tổng phí đã chấp thuận quy năm **11**, không đổi.
- Quyền lợi mới được chấp thuận và có hiệu lực vào mốc đã xác định; quy tắc giả định tính phần tăng năm hiện hành bằng chênh phí R quy năm nhân **0,4**.
- Phí cũ của cả năm đã được đóng đủ; không khoản thu, hoàn hoặc giảm khác.

Tính phí R cũ, R mới, tổng quy năm cũ, tổng quy năm mới và khoản phải thu thêm của năm hiện hành. Giải thích tại sao không thu toàn bộ tổng quy năm mới thêm một lần. Nếu thông báo khoản tăng được gửi lại hai lần, nghĩa vụ có tăng gấp đôi không?

### Bài 4: Đã đóng thêm phí nhưng hồ sơ vẫn dùng bản cũ

Một ca độc lập có quy tắc giả định:

- MED V1 áp cho sự kiện trước 01/07/2027: hạn mức theo người trong năm **30**, khấu trừ **1 theo cùng sự kiện**.
- V2 tăng hạn mức lên 50 cho sự kiện từ 01/07, không hồi tố. Phần phí tăng đã được thu đúng.
- Người được bảo hiểm và người nhận MED là Lan; Minh là bên mua/người đóng phí; Thu chỉ được chỉ định cho quyền lợi tử vong khác.
- Sự kiện A ngày 20/06, tiếp nhận 10/07. Phạm vi, điều kiện và chứng từ đã được xác minh. Chi phí ban đầu hợp lệ **13**.
- Hồ sơ khác đã chi **15**; không giữ chỗ khác lúc xét đầu.
- Sau khi A đã nhận tiền lần đầu, chứng từ mới hợp lệ cùng sự kiện tăng chi phí thêm **8**.

Yêu cầu:

1. Tính khoản A lần đầu, tổng quyền lợi A sau bổ sung và khoản tăng trong nhánh không có hồ sơ cạnh tranh.
2. Trong nhánh độc lập, B giữ **2** sau lần chi đầu A nhưng trước lúc xét bổ sung: khoản tăng cho A là bao nhiêu?
3. Nếu lần gửi sau chỉ là chứng từ đã được tính, có tăng quyền lợi hay thu thêm phí không?
4. Chỉ ra người nhận và vì sao không dùng hạn mức 50 hoặc phụ phí để tăng số chi.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1**

| Thành phần | Tiêu chuẩn | Phụ phí | Tổng |
|---|---:|---:|---:|
| Chính | 10 | 10 x 15% = 1,5 | 11,5 |
| MED | 3 | 3 x 20% = 0,6 | 3,6 |
| ACC | 0,6 | 0 | 0,6 |
| Tổng | 13,6 | 2,1 | 15,7 |

Cộng ba dòng đã gồm phụ phí cho kết quả `11,5 + 3,6 + 0,6 = 15,7`. Dòng 2,1 phải được đánh dấu là phân rã giải thích, không đóng góp lần nữa. Nếu cộng cả bốn dòng sẽ thành 17,8, cao hơn đúng 2,1.

Có thể giải thích chênh lệch bằng mã quyết định đã chấp thuận, phạm vi người/quyền lợi, cơ sở, tỷ lệ và số tiền phụ phí theo quyền được cấp. Không mặc định phải mở toàn bộ dữ liệu sức khỏe cho người chỉ cần giải thích tổng phí. Nếu có tranh chấp cần lý do chuyên môn, chuyển đúng người có thẩm quyền và quyền truy cập.

**Bài 2**

```text
Đóng năm: mỗi kỳ 20; tổng năm = 20.
Đóng nửa năm: mỗi kỳ = 20 x 0,52 = 10,4.
Tổng lịch năm = 10,4 x 2 = 20,8.
Chênh = 20,8 - 20 = 0,8.
```

Hai nhãn có thể là “Phí đã chấp thuận quy năm: 20 triệu” và “Lịch đóng nửa năm: 10,4 triệu/kỳ; tổng hai kỳ 20,8 triệu”. Cần giữ cùng cấu hình, giả định và phạm vi khi so sánh; không gọi phép chia 20/2 là số phải thu.

**Bài 3**

```text
R cũ = 4 + 4 x 25% = 5.
R mới = 7 + 7 x 20% = 8,4.
Tổng quy năm cũ = 11 + 5 = 16.
Tổng quy năm mới = 11 + 8,4 = 19,4.
Chênh R quy năm = 8,4 - 5 = 3,4.
Phần phải thu thêm năm hiện hành = 3,4 x 0,4 = 1,36.
Tổng phải thu năm hiện hành theo giả định = 16 + 1,36 = 17,36.
```

19,4 mô tả cấu hình mới trên nền quy năm, không phải khoản mới phải thu ngoài 16 đã đóng. Thông báo gửi lại không tạo thêm nghĩa vụ; cần nhận diện cùng quyết định điều chỉnh và kỳ. Nếu ngân hàng thực tế chuyển hai lần thì đó là hai dòng tiền cần đối soát, không phải hai quyền thu hợp lệ tự phát sinh.

**Bài 4**

Sự kiện trước 01/07 và V2 không hồi tố nên áp V1:

```text
A lần đầu = min(13 - 1, 30 - 15) = min(12, 15) = 12.
Chi phí A sau bổ sung = 13 + 8 = 21.
Tổng A trong nhánh chính = min(21 - 1, 30 - 15) = min(20, 15) = 15.
Khoản tăng A = 15 - 12 = 3.
Tổng dùng = 15 + 12 + 3 = 30.
```

Nhánh B giữ trước, độc lập với nhánh chính:

```text
Phần quỹ dành được cho toàn bộ A = 30 - 15 - 2 = 13.
Tổng A = min(21 - 1, 13) = 13.
A đã nhận 12, do đó tăng thêm 1.
Tổng đã chi và giữ = 15 + 12 + 1 + 2 = 30.
```

Nếu chỉ nộp lại chứng từ đã dùng thì không cộng thêm 8, không tự phát sinh phí hoặc tiền chi. Lan là người nhận MED theo dữ kiện đã xác minh. Minh đóng phí và Thu có chỉ định ở quyền lợi khác không thay điều khoản người nhận này. Phí tăng không hồi tố, và phụ phí không phải hệ số nâng khoản chi; hạn mức 50 không áp cho A.

</details>

## 8. Câu hỏi tự kiểm tra

1. Vì sao hai cột “phí cơ bản” của hai sản phẩm không nên được hợp nhất chỉ theo tên?
2. Khi nào được cộng phí bổ trợ vào tổng, và khi nào một quyền lợi có tên nhưng không có dòng thu riêng?
3. Một quyết định tăng phí 20% của sản phẩm chính có đủ căn cứ để tăng 20% tổng hợp đồng không?
4. Vì sao phí bảo hiểm rủi ro khấu trừ từ tài khoản cần tách khỏi phụ phí do thẩm định trên báo giá?
5. Có thể dùng tổng quy năm để khẳng định số tiền khách hàng sẽ thực đóng trong năm thay đổi giữa kỳ không?
6. Những dữ kiện nào ngăn hệ thống nhận thêm phí rồi dùng quyền lợi mới cho một hồ sơ bổ sung của sự kiện cũ?
7. Người chuyển tiền phí có tự trở thành người nhận khoản điều trị hoặc người thụ hưởng không?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Vì định nghĩa có thể khác: phạm vi sản phẩm chính, quan hệ với phần thẩm định, quy năm/theo kỳ hoặc cơ chế tài khoản. Cần khóa nội hàm từ tài liệu của từng sản phẩm trước khi ánh xạ.
2. Chỉ cộng khi quyền lợi thực sự được chọn/chấp thuận theo trạng thái đang tính, thuộc đúng người và có phần phí thu riêng chưa nằm trong khoản khác. Quyền lợi tích hợp hoặc một dòng chỉ để minh họa phân rã không được tự cộng lần nữa.
3. Không. Cơ sở chỉ là dòng sản phẩm chính được quyết định chỉ rõ. Phải xác minh các bổ trợ có quyết định riêng, đã gồm phụ phí hay không và thời gian áp dụng.
4. Một khoản có thể là chi phí được khấu trừ từ giá trị tài khoản theo định nghĩa sản phẩm; khoản kia là phần tăng giá thu theo quyết định thẩm định trong mô hình bài. Gộp chúng theo chữ “rủi ro” có thể vừa cộng sai tiền khách hàng phải đóng vừa làm sai tài khoản.
5. Không đủ. Phải có lịch định kỳ, ngày hiệu lực, quy tắc tính phần tăng/giảm, khoản đã đến hạn và khoản đã phân bổ. Cấu hình mới quy năm có thể khác tổng lịch phải thu của năm đang diễn ra.
6. Ngày và định nghĩa sự kiện, phạm vi người/quyền lợi, bộ phiên bản hợp đồng, mốc chấp thuận/hiệu lực sửa đổi và điều kiện hồi tố. Đồng thời cần liên kết chứng từ với hồ sơ gốc, tổng đã chi và các khoản sử dụng/giữ chung để không cấp lại quỹ.
7. Không tự động. Tư cách bên mua, người được bảo hiểm, người thụ hưởng, người nộp và người nhận quyền lợi phải được xác định theo căn cứ thích hợp. Một người có thể kiêm vai trò, nhưng giao dịch chuyển tiền không tự tạo chỉ định nhận quyền lợi.

</details>

## 9. Checklist rà soát đặc tả thành phần phí

- [ ] Định nghĩa phí cơ bản đã được xác nhận cho đúng sản phẩm.
- [ ] Phí tiêu chuẩn và phí sau thẩm định có nhãn, trạng thái riêng.
- [ ] Mỗi bổ trợ gắn với đúng người, cấu hình, thời hạn và quyết định.
- [ ] Quyền lợi tích hợp không bị tự tạo thêm dòng thu.
- [ ] Phụ phí có cơ sở, phạm vi, đơn vị, thời gian và mã quyết định rõ ràng.
- [ ] Đã xác định các dòng đã bao gồm phụ phí để tránh cộng hai lần.
- [ ] Phí rủi ro khấu trừ từ tài khoản không bị gộp nhầm vào phụ phí thu riêng.
- [ ] Tổng quy năm, số đến hạn và tổng lịch năm được phân biệt.
- [ ] Định kỳ và làm tròn lấy từ quy tắc được cung cấp, không chia tùy ý.
- [ ] Thay đổi giữa kỳ giữ bản gốc, phần chênh và mốc hiệu lực truy nguyên được.
- [ ] Nghĩa vụ thu, tiền nhận và phân bổ không bị nhân đôi khi thông báo lặp.
- [ ] Tiền phí không tự làm thay đổi quyền lợi của sự kiện cũ.
- [ ] Hồ sơ bổ sung, yêu cầu trùng và nhiều hồ sơ dùng chung quỹ được xét đúng quan hệ.
- [ ] Người nhận quyền lợi được xác minh độc lập với người từng đóng phí.
- [ ] Ca kiểm thử có ít nhất một phụ phí đã gộp và một phụ phí chỉ áp một thành phần.
- [ ] Có thể dựng lại kết quả từ cấu hình, phiên bản biểu phí, quyết định và lịch đóng.

## 10. Ghi nhớ

Tách thành phần phí không chỉ để làm báo giá đẹp hơn. Việc tách đúng giúp giải thích chênh lệch sau thẩm định, thu đúng kỳ, phục vụ sửa đổi giữa kỳ và giữ được lịch sử đã cam kết.

Trước mỗi phép cộng, hãy hỏi: **dòng này thuộc ai, thuộc phần bảo vệ nào, tính cho thời gian nào, đã bao gồm gì và đang ở trạng thái nào?** Trước mỗi phép chi, hãy chuyển sang căn cứ quyền lợi và sổ hạn mức thích hợp; một phần phí tăng không thay thế được các kiểm tra đó.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở đối chiếu ngày 17/12/2026. Chúng hỗ trợ các điểm định nghĩa, giả định minh họa và quan hệ thẩm định–phí. Mọi con số trong ca H-27 và bốn bài thực hành là tự đặt, không trích biểu phí của các doanh nghiệp này.

1. [AIA Việt Nam — Quy tắc và Điều khoản Bình An Thịnh Vượng, V102026](https://www.aia.com.vn/content/dam/vn-wise/san-pham/san-pham-phan-phoi-qua-doi-tac-ngan-hang/vpbank/bhlkc-binh-an-thinh-vuong/3010-27-quy-tac-dieu-khoan-bhlkc-binh-an-thinh-vuong.pdf.coredownload.inline.pdf): xem Điều 15, 25, phần định nghĩa và Phụ lục 2 để phân biệt phí cơ bản, bán kèm, phí rủi ro và cơ chế khấu trừ. Chỉ minh họa sản phẩm và phiên bản nêu rõ, không đại diện mọi hợp đồng.
2. [Prudential Việt Nam — Bảng minh họa Phú – Trường An](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/tai-lieu-bieu-mau/phu-truong-an-bang-minh-hoa-sp.pdf): ví dụ tài liệu có giả định phí theo sức khỏe tiêu chuẩn và các định kỳ, với ngày lập minh họa năm 2023. Không dùng làm báo giá hiện tại.
3. [NAIC — Accelerated Underwriting](https://content.naic.org/insurance-topics/accelerated-underwriting): quan hệ giữa đánh giá/phân nhóm rủi ro và mức phí. Bối cảnh giám sát Hoa Kỳ; không dùng để tự xác định phụ phí hay nghĩa vụ pháp lý tại Việt Nam.

