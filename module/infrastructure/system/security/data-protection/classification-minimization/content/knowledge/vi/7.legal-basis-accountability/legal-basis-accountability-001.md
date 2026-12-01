# Lawful basis: xác định cơ sở xử lý dữ liệu hợp pháp và chứng minh trách nhiệm

**Lawful basis** là **cơ sở pháp lý cho phép một hoạt động xử lý dữ liệu cá nhân được thực hiện** trong phạm vi pháp luật áp dụng. Cơ sở đó phải gắn với **mục đích xử lý cụ thể**, loại dữ liệu cần thiết, chủ thể có trách nhiệm và điều kiện thực tế của hoạt động xử lý. Chọn một nhãn như “consent” hoặc “contract” trong biểu mẫu nội bộ không tự làm hoạt động trở nên hợp pháp.

Bài nằm trong chương **Cơ sở và trách nhiệm** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Khi thiết kế chính sách phân loại và tối thiểu hóa dữ liệu, lawful basis cần được đánh giá cùng **data inventory, data map, nhãn nhạy cảm, purpose limitation, masking, giới hạn chia sẻ, retention, xóa dữ liệu và kiểm soát bản sao tại log, backup, môi trường kiểm thử**.

Mục tiêu của bài là giúp người học trả lời được:

1. Vì sao một mục đích xử lý cần được xem xét cơ sở pháp lý trước khi thu thập hoặc tái sử dụng dữ liệu?
2. Những cơ sở xử lý phổ biến được quy định thế nào trong GDPR, và vì sao không được áp dụng nguyên danh sách đó cho mọi quốc gia?
3. Làm sao chứng minh cơ sở đã chọn là phù hợp, thay vì chỉ ghi một nhãn trên tài liệu?
4. Khi thay đổi mục đích, nhà cung cấp, loại dữ liệu hoặc vòng đời, cần xem xét lại quyết định ở đâu?

> **Phạm vi:** Các khái niệm và ví dụ GDPR dưới đây dùng để học phương pháp thiết kế. Phần Việt Nam nêu khung pháp luật có hiệu lực tại thời điểm biên soạn. Khi áp dụng thực tế, phải xác định đúng lãnh thổ, đối tượng, ngành nghề và phiên bản pháp luật liên quan; tài liệu học tập không thay thế việc thẩm định pháp lý cho một sản phẩm cụ thể.

## 1. Phân biệt lawful basis, mục đích và trách nhiệm giải trình

Ba câu hỏi cốt lõi khác nhau:

| Khái niệm | Câu hỏi | Ví dụ với đơn hàng |
| --- | --- | --- |
| **Purpose (mục đích)** | Dữ liệu được xử lý để đạt kết quả nào? | Dùng địa chỉ để giao hàng đã đặt. |
| **Lawful basis (cơ sở xử lý)** | Vì sao pháp luật cho phép xử lý dữ liệu cho mục đích đó? | Trong một trường hợp chịu GDPR, xử lý cần thiết để thực hiện hợp đồng có thể phù hợp với giao hàng. |
| **Accountability (trách nhiệm giải trình)** | Ai quyết định, có bằng chứng gì và chứng minh tuân thủ bằng cách nào? | Ma trận mục đích–trường–cơ sở, luồng gửi hãng giao, retention và hồ sơ review. |

Một mục đích có ích cho doanh nghiệp chưa chắc đã có cơ sở xử lý hợp lệ. Ngược lại, có một cơ sở xử lý không có nghĩa được thu **mọi trường** hoặc dùng lại dữ liệu cho **mọi mục đích**.

**Ví dụ:** thu địa chỉ để giao hàng không tự động cho phép gửi địa chỉ cho đơn vị quảng cáo. Luồng quảng cáo là mục đích mới, có bên nhận mới và có thể cần cơ sở/điều kiện khác. Kể cả khi hoạt động được phép, vẫn phải đánh giá dữ liệu có thật sự cần thiết và được giữ bao lâu.

### Cơ sở xử lý không thay thế các nguyên tắc còn lại

Một hoạt động xử lý còn phải đáp ứng các yêu cầu áp dụng khác về minh bạch, công bằng, mục đích, tối thiểu hóa, tính chính xác, thời hạn lưu giữ, bảo mật và trách nhiệm giải trình. Trong GDPR, những nguyên tắc này được nêu tại Điều 5; Điều 6 quy định tính hợp pháp của hoạt động xử lý.

Ví dụ, người dùng đồng ý nhận bản tin bằng email không làm cho việc đòi ngày sinh đầy đủ trở nên cần thiết nếu hệ thống không hề sử dụng ngày sinh cho bản tin.

## 2. Trước tiên phải xác định hệ quy định nào áp dụng

Các khuôn khổ pháp luật có thể khác nhau về cách xác định cơ sở xử lý, yêu cầu về đồng ý, ngoại lệ, quyền của cá nhân và nghĩa vụ của tổ chức. Doanh nghiệp có thể chịu **nhiều khuôn khổ cùng lúc**, tùy người được xử lý dữ liệu, nơi hoạt động, đối tượng hướng đến và hành vi xử lý.

| Bước đánh giá phạm vi | Câu hỏi cần làm rõ |
| --- | --- |
| Đối tượng dữ liệu | Dữ liệu của ai, thuộc nhóm nào, có trẻ em hoặc dữ liệu nhạy cảm không? |
| Nơi và bên tham gia | Controller/processor, đơn vị xử lý, nhà cung cấp và bên nhận ở đâu? |
| Phạm vi luật | GDPR, pháp luật Việt Nam, luật ngành và quy định về thông tin liên lạc/marketing nào liên quan? |
| Mục đích cụ thể | Mỗi thao tác dùng dữ liệu để làm gì, dữ liệu nào là cần thiết? |
| Thời điểm | Luật và văn bản hướng dẫn nào đang có hiệu lực khi hoạt động bắt đầu và diễn ra? |

**Không nên đồng nhất** thuật ngữ “sáu lawful bases của GDPR” với một danh sách chung cho Việt Nam. Phần tiếp theo trình bày hai khung để minh họa phương pháp tư duy và điểm cần phân biệt.

## 3. Sáu cơ sở xử lý theo GDPR — Điều 6(1)

GDPR liệt kê sáu cơ sở tại Điều 6(1). Phải chọn cơ sở **thật sự áp dụng** cho **mục đích và hoạt động xử lý đang xem xét**. Một hệ thống có thể dùng các cơ sở khác nhau cho các mục đích khác nhau.

| Cơ sở GDPR | Khi nào có thể phù hợp | Ví dụ minh họa | Điều cần kiểm chứng |
| --- | --- | --- | --- |
| **(a) Consent — Đồng ý** | Cá nhân tự nguyện đồng ý cho một hoặc nhiều mục đích xác định, đáp ứng điều kiện hiệu lực. | Tự chọn đăng ký email quảng bá. | Đồng ý cụ thể, có thông tin, có thể chứng minh và rút lại; không dùng im lặng làm đồng ý. |
| **(b) Contract — Hợp đồng** | Xử lý **cần thiết khách quan** để thực hiện hợp đồng với cá nhân hoặc bước trước hợp đồng theo yêu cầu của họ. | Địa chỉ đủ chi tiết để giao đơn đã đặt. | Hoạt động thật sự cần cho dịch vụ cốt lõi, không chỉ được đưa vào điều khoản sử dụng cho tiện. |
| **(c) Legal obligation — Nghĩa vụ pháp lý** | Cần xử lý để tuân thủ nghĩa vụ pháp luật áp dụng với controller. | Giữ một số thông tin giao dịch theo nghĩa vụ lưu trữ thực tế. | Xác định văn bản, nghĩa vụ, tập trường và thời hạn liên quan. |
| **(d) Vital interests — Lợi ích sống còn** | Cần bảo vệ tính mạng hoặc lợi ích sống còn của một người trong hoàn cảnh phù hợp. | Cung cấp dữ liệu cần thiết để xử lý tình huống nguy cấp đe dọa tính mạng. | Không dùng cho tình huống vận hành thông thường chỉ vì muốn xử lý nhanh. |
| **(e) Public task / official authority — Nhiệm vụ công / thẩm quyền công** | Cần để thực hiện nhiệm vụ vì lợi ích công hoặc quyền lực công có căn cứ luật định. | Cơ quan có thẩm quyền xử lý dữ liệu để thực hiện nhiệm vụ theo luật. | Nhiệm vụ và thẩm quyền phải có cơ sở trong luật thích hợp. |
| **(f) Legitimate interests — Lợi ích hợp pháp** | Cần cho lợi ích chính đáng của controller/bên thứ ba và không bị quyền, lợi ích, tự do cơ bản của cá nhân lấn át. | Một số biện pháp phát hiện gian lận, tùy đánh giá cân bằng cụ thể. | Xác định lợi ích, chứng minh tính cần thiết, đánh giá tác động và quyền của cá nhân. |

**Các giới hạn quan trọng:**

- Theo Điều 6(1), cơ sở (f) **không áp dụng cho hoạt động của cơ quan công quyền trong khi thực hiện nhiệm vụ của họ**.
- Các cơ sở (c) và (e) gắn với yêu cầu về căn cứ trong luật EU hoặc luật quốc gia thành viên theo Điều 6(3).
- **Lợi ích hợp pháp** không đồng nghĩa “doanh nghiệp thấy có lợi”; cần đánh giá mục đích, tính cần thiết, cân bằng tác động và kỳ vọng hợp lý của cá nhân.
- **Hợp đồng** không tự hợp pháp hóa quảng cáo cá nhân hóa, thu thập vị trí chính xác hoặc bất kỳ điều khoản nào được thêm vào hợp đồng.
- Nếu một xử lý dựa trên **đồng ý**, cần thiết kế việc chứng minh đồng ý và xử lý khi rút lại; không dùng “cơ sở dự phòng” tùy tiện để tiếp tục đúng hoạt động sau khi cá nhân rút đồng ý.

### Dữ liệu thuộc nhóm đặc biệt cần thêm điều kiện

Với **nhóm dữ liệu cá nhân đặc biệt (special categories)** thuộc Điều 9 GDPR, một cơ sở Điều 6 **chưa đủ**: còn phải xác định **điều kiện ngoại lệ thích hợp theo Điều 9(2)** cho hoạt động đó. Trong một số trường hợp liên quan dữ liệu về bản án và tội phạm, Điều 10 đặt ra điều kiện riêng. Không giả định “đã có consent thông thường” hoặc “đã mã hóa” là đủ cho mọi loại dữ liệu nhạy cảm.

Ví dụ, ứng dụng chỉ cần chứng minh người dùng **đủ điều kiện** thì nên xem xét cách xác minh và lưu **kết quả tối thiểu** thay vì mặc nhiên thu và lưu mọi dữ liệu gốc; điều kiện luật chuyên ngành và khả năng chứng minh vẫn phải được đánh giá.

Nguồn chính thức: [GDPR (EU) 2016/679 — EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), đặc biệt Điều 5, 6, 7, 9, 10, 13–14, 25 và 30.

## 4. Khung pháp luật về sự đồng ý và trường hợp không cần đồng ý tại Việt Nam

Tại Việt Nam, **Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15**, ban hành ngày **26/06/2025**, có hiệu lực từ **01/01/2026**. Văn bản hướng dẫn quan trọng gồm **Nghị định 356/2025/NĐ-CP**, có hiệu lực từ **01/01/2026**. Khi xác định căn cứ xử lý, phải đọc các quy định này cùng luật chuyên ngành và các văn bản áp dụng với hoạt động cụ thể.

### 4.1. Sự đồng ý theo Điều 9

Điều 9 Luật Bảo vệ dữ liệu cá nhân quy định về **sự đồng ý của chủ thể dữ liệu cá nhân**. Những điểm quan trọng cho thiết kế hệ thống gồm:

- Đồng ý phải dựa trên **sự tự nguyện** và cá nhân **biết rõ** loại dữ liệu, mục đích, bên kiểm soát hoặc bên kiểm soát và xử lý cùng quyền, nghĩa vụ liên quan.
- Hình thức thể hiện phải **rõ ràng, cụ thể**, có khả năng thể hiện hoặc kiểm chứng theo quy định.
- **Từng mục đích** phải được xử lý rõ; không buộc cá nhân đồng ý với mục đích khác ngoài nội dung thỏa thuận như một điều kiện kèm theo.
- **Im lặng hoặc không phản hồi không được coi là đồng ý**.
- Khi có thay đổi lựa chọn hoặc yêu cầu của cá nhân, cần xử lý theo quyền, nghĩa vụ và ngoại lệ được luật quy định, không coi một nút checkbox cũ là quyền sử dụng vô thời hạn cho mọi mục đích.

### 4.2. Các trường hợp xử lý không cần sự đồng ý theo Điều 19

Điều 19 quy định các **trường hợp không cần sự đồng ý**, trong đó có các tình huống bảo vệ tính mạng, sức khỏe hoặc quyền, lợi ích hợp pháp trong hoàn cảnh theo luật; xử lý liên quan tình huống khẩn cấp/an ninh, phòng chống vi phạm; hoạt động cơ quan nhà nước theo pháp luật; **thực hiện thỏa thuận** giữa chủ thể dữ liệu và chủ thể liên quan theo luật; cùng các trường hợp khác được pháp luật quy định.

**Không thể suy ra** rằng bất kỳ hợp đồng, lợi ích thương mại hoặc mục đích an ninh nào đều tự động được miễn đồng ý. Mỗi trường hợp cần xác định **đúng điều kiện điều luật**, chứng minh tính cần thiết, nghĩa vụ giám sát/bảo vệ và yêu cầu khác tương ứng.

### 4.3. Không sao chép máy móc quy tắc giữa các khuôn khổ

| Tình huống | Cách tư duy phù hợp |
| --- | --- |
| Hệ thống chịu GDPR | Đối chiếu một trong các cơ sở Điều 6 và điều kiện bổ sung nếu cần; bảo đảm các nguyên tắc GDPR. |
| Hệ thống chịu pháp luật Việt Nam | Đối chiếu quy định về đồng ý, các trường hợp không cần đồng ý và nghĩa vụ liên quan theo luật Việt Nam, không chỉ gắn nhãn “legitimate interest”. |
| Hoạt động có yếu tố quốc tế | Xác định đồng thời các yêu cầu thực sự áp dụng; luồng xuyên biên giới có thể có nghĩa vụ độc lập khác với cơ sở xử lý. |
| Hoạt động thuộc lĩnh vực đặc thù | Kiểm tra quy định chuyên ngành, yêu cầu thông báo, bảo mật, lưu trữ và quyền của cá nhân liên quan. |

Nguồn tra cứu chính thức: [Luật số 91/2025/QH15 — Cổng thông tin văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) và [Nghị định 356/2025/NĐ-CP — Công báo Chính phủ](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-356-2025-nd-cp-468371.htm). Với một bài toán thực tế, nên đối chiếu điều khoản tiếng Việt và tình trạng hiệu lực tại thời điểm triển khai.

## 5. Chọn cơ sở theo **mục đích**, không theo tên bảng hoặc ứng dụng

Một bảng `customers` có thể phục vụ giao hàng, phát hành chứng từ, chăm sóc khách hàng, chống gian lận và quảng cáo. Những mục đích này có thể có **cơ sở/điều kiện pháp lý khác nhau**, tập trường và thời hạn lưu khác nhau.

| Mục đích xử lý | Dữ liệu ứng viên | Ví dụ tư duy theo GDPR | Cần làm rõ thêm |
| --- | --- | --- | --- |
| Giao đơn hàng đã đặt | Mã đơn, người nhận, địa chỉ cần thiết | Hợp đồng, nếu thật sự cần để thực hiện giao hàng. | Có cần số điện thoại? Đối tác nhận những trường nào? |
| Gửi bản tin tiếp thị tự chọn | Email, trạng thái và bằng chứng đăng ký | Đồng ý có thể là cơ sở phù hợp; còn phải kiểm tra quy tắc marketing điện tử áp dụng. | Cách đăng ký, rút đồng ý và thời hạn lưu bằng chứng tối thiểu. |
| Tuân thủ nghĩa vụ chứng từ | Trường dữ liệu mà quy định đòi hỏi | Nghĩa vụ pháp lý khi có căn cứ luật cụ thể. | Văn bản, loại chứng từ, thời hạn và quyền truy cập. |
| Phát hiện hành vi sử dụng API bất thường | Tín hiệu kỹ thuật được lựa chọn | Có thể xem xét legitimate interests nếu đủ điều kiện và qua đánh giá cân bằng. | Dữ liệu nào thực sự cần, cửa sổ theo dõi, rủi ro đối với cá nhân. |
| Phân tích số giao dịch theo ngày | Ngày, số lượng tổng hợp | Trước hết xem có thể xử lý dưới dạng thống kê không nhận diện không; nếu vẫn là dữ liệu cá nhân phải chọn cơ sở tương ứng. | Nhóm nhỏ có thể tái nhận diện; ai được xem báo cáo? |
| Hỗ trợ khách về đơn đang thực hiện | Mã đơn và thông tin cần xác minh | Phụ thuộc yêu cầu thực tế và quan hệ với cá nhân; không mặc nhiên cho phép xem toàn bộ hồ sơ. | Quy trình xác thực người hỏi, quyền nhân viên, retention log hỗ trợ. |

Đây là **ví dụ đánh giá**, không phải kết luận pháp lý áp dụng giống nhau cho mọi ứng dụng. Một cơ sở được viện dẫn phải gắn với **sự kiện thực tế**, phạm vi luật, bên chịu trách nhiệm và bằng chứng tương ứng.

## 6. Quy trình xác định và lưu bằng chứng lawful basis

### Bước 1 — Liệt kê các hoạt động xử lý

Đừng bắt đầu từ cột `legal_basis: consent` trong một file chung. Lập danh sách các **hoạt động có mục đích riêng**: đăng ký tài khoản, hoàn tất đơn hàng, gửi marketing, bảo vệ tài khoản, báo cáo, hỗ trợ khách, kiểm thử, chia sẻ đối tác.

Mỗi hoạt động cần mô tả: **ai**, **dữ liệu nào**, **làm gì**, **vì sao**, **ở đâu**, **đến khi nào**.

### Bước 2 — Xác định luật áp dụng cho hoạt động

Xem xét đối tượng, tổ chức chịu trách nhiệm, nước/vùng hoạt động, bên nhận, dữ liệu đặc biệt và quy định chuyên ngành. Nếu không rõ, phải ghi thành vấn đề cần thẩm định, **không tự chọn cơ sở thuận tiện nhất**.

### Bước 3 — Kiểm tra tính cần thiết và phương án ít dữ liệu hơn

Với từng trường, trả lời “Nếu bỏ trường này, mục đích cụ thể nào không đạt được?”. Có thể chuyển từ ngày sinh sang cờ đủ tuổi, từ địa chỉ chính xác sang khu vực, từ định danh khách sang thống kê tổng hợp hoặc không tạo bản sao ở warehouse hay không?

**Lawful basis và data minimization phải cùng được đánh giá**: có một căn cứ xử lý không cho phép thu thập dư thừa.

### Bước 4 — Chọn cơ sở/điều kiện đúng với sự thật

- Nếu dựa trên **đồng ý**, thiết kế luồng lựa chọn, thông tin cung cấp, bằng chứng và xử lý việc rút lại.
- Nếu dựa trên **hợp đồng/thỏa thuận**, chứng minh dữ liệu là cần thiết cho nghĩa vụ hoặc yêu cầu cụ thể, không chỉ được liệt kê trong điều khoản dịch vụ.
- Nếu dựa trên **nghĩa vụ luật định**, chỉ ra văn bản và nội dung nghĩa vụ áp dụng.
- Nếu viện dẫn **lợi ích hợp pháp theo GDPR**, ghi rõ đánh giá lợi ích, tính cần thiết, cân bằng quyền và biện pháp giảm tác động.
- Nếu viện dẫn **khẩn cấp, lợi ích sống còn hoặc thẩm quyền công**, ghi tình huống, thẩm quyền, điều kiện, thời điểm và giới hạn sử dụng.

### Bước 5 — Ghi quyết định và sự không chắc chắn

Hồ sơ phải thể hiện **người quyết định, ngày quyết định, căn cứ và bằng chứng**. Khi chưa xác minh được điều kiện hoặc có ý kiến khác nhau, ghi trạng thái **cần review**, tránh đánh dấu “approved” chỉ vì đã có dữ liệu trong hệ thống.

### Bước 6 — Biến quyết định thành hành vi kỹ thuật

Các điều kiện pháp lý cần có cơ chế thực thi: mục đích và lựa chọn của cá nhân được tách riêng, API giới hạn trường, người nhận có quyền phù hợp, log được lọc, retention được định nghĩa, yêu cầu xóa được chuyển tới các bản sao liên quan.

### Bước 7 — Kiểm tra trước phát hành và sau khi đổi hệ thống

Đối chiếu form/consent, API, queue, DB, BI, nhà cung cấp và log thực tế với hồ sơ quyết định. Khi có mục đích mới, dữ liệu mới, thay đổi bên nhận hoặc sửa retention, mở lại đánh giá.

```mermaid
flowchart TD
    A["Hoạt động xử lý và mục đích cụ thể"] --> B["Xác định hệ pháp luật và đối tượng áp dụng"]
    B --> C["Tập trường, dữ liệu nhạy cảm, người nhận, thời hạn"]
    C --> D{"Có thể không xử lý hoặc dùng ít dữ liệu hơn?"}
    D -- "Có" --> E["Loại bỏ, rút gọn hoặc tổng hợp"]
    D -- "Không" --> F["Giữ dữ liệu cần thiết"]
    E --> G["Đối chiếu cơ sở/điều kiện pháp lý áp dụng"]
    F --> G
    G --> H{"Có đủ căn cứ và bằng chứng?"}
    H -- "Chưa" --> I["Bổ sung đánh giá hoặc thay đổi thiết kế"]
    I --> C
    H -- "Có" --> J["Ghi quyết định, owner, kiểm soát và retention"]
    J --> K["Kiểm thử, triển khai và theo dõi thay đổi"]
```

## 7. Thiết kế consent đúng mục đích và có thể kiểm chứng

Khi một hoạt động thực sự dựa trên đồng ý, giao diện và backend phải giúp tổ chức **chứng minh người dùng đã đồng ý cho nội dung gì và ở thời điểm nào**.

**Ví dụ:** màn hình thanh toán có tùy chọn đăng ký bản tin tiếp thị. Không nên coi việc mua hàng là đồng ý với email marketing. Nên cho người dùng lựa chọn riêng, diễn đạt rõ nội dung nhận và có cách thay đổi lựa chọn theo yêu cầu áp dụng.

Một bản ghi minh họa:

```json
{
  "subject_ref": "sub_8f20",
  "purpose_id": "marketing_newsletter",
  "consent_notice_version": "newsletter-2026-01",
  "choice": "granted",
  "recorded_at": "2026-11-30T06:00:00Z",
  "capture_channel": "web_checkout"
}
```

Mô hình này chỉ là **một cách lưu bằng chứng**, không có nghĩa mọi tổ chức phải lưu chính xác các trường đó hoặc dùng định danh cá nhân trực tiếp. Tập bằng chứng, quyền truy cập và thời gian giữ phải được xác định theo nghĩa vụ thực tế. Không ghi toàn bộ session, IP, fingerprint hay nội dung biểu mẫu ngoài nhu cầu chỉ để “bảo đảm có bằng chứng”.

### Khi người dùng thay đổi hoặc rút lại đồng ý

Một luồng kỹ thuật cần xử lý đồng nhất:

1. Xác minh đúng người thực hiện hành động theo mức độ phù hợp.
2. Cập nhật lựa chọn **theo mục đích** với dấu thời gian và trạng thái.
3. Ngăn các job/event gửi mới cho mục đích đã rút, xử lý hàng đợi còn chờ.
4. Thông báo hoặc đồng bộ trạng thái cho bên xử lý liên quan nếu cần.
5. Đánh giá việc xóa, rút gọn hoặc giữ bằng chứng tối thiểu có căn cứ; không mặc nhiên xóa mọi dữ liệu cần cho nghĩa vụ khác.
6. Kiểm tra hoạt động thực tế và khả năng job cũ, cache hay backup làm trạng thái lỗi thời xuất hiện lại.

Với GDPR, Điều 7(3) quy định việc rút lại đồng ý không ảnh hưởng tính hợp pháp của xử lý dựa trên đồng ý **trước thời điểm rút**; việc rút phải có thể thực hiện dễ dàng như việc đưa ra đồng ý. Quy tắc chi tiết của những hệ pháp luật khác cần đối chiếu riêng.

## 8. Khi cơ sở không phải consent: chứng minh “cần thiết”

Một lỗi phổ biến là sử dụng từ “necessary” như lời giải thích duy nhất. Cần có **lập luận và bằng chứng cụ thể**.

### Contract / agreement

Nếu chức năng giao hàng cần địa chỉ để chuyển hàng đến khách, hãy ghi:

- Giao dịch hoặc dịch vụ cụ thể mà cá nhân yêu cầu.
- Vì sao thiếu địa chỉ thì không thực hiện được giao tận nơi.
- Độ chi tiết tối thiểu: địa chỉ chỉ thu ở bước giao hàng; chọn nhận tại điểm tập kết có thể cần tập trường khác.
- Những bên nhận thật sự cần trường này; ví dụ bộ phận thống kê không cần toàn bộ địa chỉ.
- Thời điểm hết nhu cầu và căn cứ giữ lại một phần dữ liệu nếu có.

Nếu một sản phẩm muốn thu `birth_date` chỉ để giao đơn đồ gia dụng không có yêu cầu độ tuổi, việc ghi “để thực hiện hợp đồng” không chứng minh được tính cần thiết.

### Legal obligation

Để viện dẫn nghĩa vụ pháp lý, hồ sơ cần liên kết đến **nghĩa vụ thực sự áp dụng**, chỉ rõ tài liệu/trường phải giữ, thời hạn và phạm vi được sử dụng. Một chính sách nội bộ của công ty **không tự biến thành nghĩa vụ pháp lý**.

### Legitimate interests theo GDPR

Một **Legitimate Interests Assessment (LIA)** thường xem xét ba nhóm vấn đề:

| Nhóm | Câu hỏi |
| --- | --- |
| **Purpose test** | Lợi ích theo đuổi có cụ thể và hợp pháp không? Ai được hưởng lợi? |
| **Necessity test** | Hoạt động có thật sự cần cho lợi ích đó; có phương án ít xâm phạm hơn không? |
| **Balancing test** | Quyền, tự do và lợi ích của cá nhân có lấn át lợi ích được viện dẫn không? Xét kỳ vọng hợp lý, mức nhạy cảm, nguy cơ, đối tượng dễ bị tổn thương và biện pháp bảo vệ. |

Kết quả không nên chỉ ghi “đã cân bằng, đạt”. Cần nêu các lựa chọn bị loại, dữ liệu còn giữ, quyền phản đối của cá nhân trong trường hợp áp dụng, cách minh bạch thông tin và các điều kiện rà soát lại. LIA theo GDPR **không được dùng như tên thay thế** cho các trường hợp không cần đồng ý của luật Việt Nam.

## 9. Lawful basis và dữ liệu nhạy cảm, trẻ em, dữ liệu suy luận

Tính hợp lệ thường đòi hỏi đánh giá **sâu hơn** khi dữ liệu hay đối tượng có đặc điểm đặc biệt. Đây là nơi classification hỗ trợ xác định độ ưu tiên review.

| Tình huống | Vì sao cần chú ý | Thiết kế dữ liệu đề xuất |
| --- | --- | --- |
| Dữ liệu sức khỏe, sinh trắc hoặc đặc biệt nhạy cảm | Có thể chịu điều kiện pháp lý bổ sung, kiểm soát cao hơn. | Chỉ nhận trường/cờ kết quả thật sự cần, giới hạn nơi lưu và bên nhận. |
| Dữ liệu trẻ em | Quy định về quyền, sự đồng ý/đại diện và biện pháp bảo vệ có thể khác. | Tránh định danh và theo dõi không cần thiết, rà soát độ tuổi và quy trình phù hợp. |
| Dữ liệu suy luận hoặc điểm rủi ro | Có thể tiết lộ hoặc tác động mạnh đến cá nhân dù không chứa tên. | Xác định mục đích, nguồn tạo, độ chính xác, thời hạn và cách giải thích. |
| Dữ liệu có định danh gián tiếp | ID thiết bị, cookie, mã đơn hoặc tổ hợp thuộc tính có thể liên kết với người. | Không tự coi dữ liệu là phi cá nhân khi chưa đánh giá khả năng nhận diện. |
| Chia sẻ xuyên biên giới | Có thể có nghĩa vụ riêng về chuyển dữ liệu và bên nhận. | Lập data map, xác định vai trò, phạm vi, nơi lưu và yêu cầu chuyển dữ liệu. |

**Masking, pseudonymization và encryption** làm giảm một số rủi ro nhưng không tự tạo ra lawful basis. Một định danh được băm vẫn có thể là dữ liệu cá nhân khi có khả năng liên kết ngược. Ngược lại, khi đã tạo dữ liệu tổng hợp thực sự không thể nhận diện trong bối cảnh áp dụng, cách đánh giá có thể thay đổi; không nên tuyên bố ẩn danh chỉ vì đã bỏ tên.

## 10. Gắn lawful basis với data inventory và data map

Hồ sơ pháp lý phải gắn với **luồng và các bản sao thực tế**; nếu chỉ nằm trong một bản memo, người phát triển khó biến nó thành giới hạn kỹ thuật.

Xem luồng dữ liệu minh họa cho cửa hàng trực tuyến:

```mermaid
flowchart LR
    U["Khách hàng"] --> O["Checkout API"]
    O --> DB[("Orders DB")]
    DB --> SH["Shipping Adapter"]
    SH --> P["Đơn vị vận chuyển"]
    O --> EV["Event Broker: mã đơn + trạng thái"]
    EV --> BI["Thống kê tổng hợp"]
    O --> LG[("Log metadata tối thiểu")]
    DB --> BK[("Backup theo chính sách")]
    U --> MC["Lựa chọn nhận bản tin"]
    MC --> ML["Mailing List"]
```

Lập ma trận theo **mục đích**, thay vì gán một cơ sở chung cho node `Orders DB`:

| Flow/hoạt động | Mục đích | Trường cần thiết | Điều kiện pháp lý cần đánh giá | Vòng đời/bản sao |
| --- | --- | --- | --- | --- |
| `checkout_to_orders` | Lập và xử lý đơn | Mã đơn, thông tin đơn/giao phù hợp | Quan hệ hợp đồng/thỏa thuận và luật áp dụng. | DB, backup, log; có mốc retention. |
| `orders_to_shipping` | Giao hàng | Tên/địa chỉ/điện thoại **nếu cần** cho cách giao | Phạm vi xử lý phù hợp mục đích giao và nghĩa vụ chia sẻ. | Dữ liệu ở đối tác theo thỏa thuận và pháp luật. |
| `orders_to_metrics` | Đếm đơn theo ngày | Ngày và chỉ số tổng hợp | Đánh giá liệu còn là dữ liệu cá nhân; nếu có, xác định cơ sở. | Dataset tổng hợp; hạn giữ riêng. |
| `checkout_to_newsletter` | Gửi thông tin tiếp thị | Email và trạng thái lựa chọn | Khi dựa trên đồng ý, phải chứng minh đồng ý theo từng mục đích. | Ngừng gửi khi thay đổi lựa chọn; quản lý bằng chứng. |
| `orders_to_logs` | Chẩn đoán lỗi | Mã tương quan, lỗi, độ trễ | Đánh giá cơ sở/điều kiện cho mục đích vận hành. | TTL và lọc PII/token trước ghi. |
| `orders_to_backup` | Phục hồi hệ thống | Dữ liệu đủ cho yêu cầu phục hồi hợp lệ | Xác định mục đích và nghĩa vụ bảo vệ/lưu trữ có liên quan. | Hạn giữ, quyền restore, xử lý dữ liệu đã xóa. |

**Lưu ý:** cùng một `email` có thể phục vụ liên hệ đơn hàng và marketing; hai mục đích cần được quản lý tách biệt, kể cả khi dữ liệu về mặt vật lý nằm chung một bảng. Việc ngừng marketing không mặc nhiên yêu cầu xóa email còn cần cho đơn hàng; ngược lại, còn lưu email để xử lý đơn không cho phép tiếp tục gửi quảng cáo.

## 11. Hồ sơ giải trình: nên lưu những bằng chứng gì?

**Accountability** trong GDPR bao gồm trách nhiệm tuân thủ và **khả năng chứng minh tuân thủ** theo Điều 5(2). Trong thực hành, hồ sơ phải cho phép reviewer trả lời: *Ai cho phép hoạt động này, theo cơ sở nào, với dữ liệu gì, cho ai và trong bao lâu?*

Một hồ sơ ngắn theo từng hoạt động có thể chứa:

| Trường hồ sơ | Ý nghĩa |
| --- | --- |
| `processing_activity_id` | ID duy nhất cho hoạt động và các phiên bản. |
| `purpose` | Mục đích cụ thể có thể kiểm chứng. |
| `applicable_regimes` | Những hệ quy định đã được đánh giá. |
| `legal_basis_assessment` | Điều khoản/cơ sở và lý do phù hợp cho từng hệ pháp luật. |
| `data_categories` | Trường/nhóm dữ liệu và phân loại nhạy cảm. |
| `necessity_rationale` | Vì sao cần từng nhóm dữ liệu; phương án ít dữ liệu hơn. |
| `controller_processor_roles` | Chủ thể quyết định và bên xử lý thực hiện. |
| `recipients_and_locations` | Hệ thống, đối tác, vùng xử lý và luồng chuyển. |
| `transparency_and_rights` | Thông tin cung cấp cho cá nhân và cách xử lý quyền áp dụng. |
| `retention_and_deletion` | Mốc hết nhu cầu, nghĩa vụ giữ, cơ chế xóa, bản sao liên quan. |
| `evidence_refs` | Tham chiếu tới notice, hợp đồng, LIA, consent record, test, phiên bản sơ đồ. |
| `owner_review_status` | Người chịu trách nhiệm, trạng thái, ngày duyệt và lần xem xét tiếp. |

Ví dụ metadata phục vụ **mục đích gửi bản tin**:

```yaml
processing_activity_id: newsletter_signup
purpose: "Gửi email bản tin do người nhận lựa chọn"
data_categories:
  - email_address
  - consent_status
applicable_regimes:
  - "Xác định theo phạm vi người dùng và hoạt động thực tế"
legal_basis_assessment:
  status: "pending_legal_review"
  candidate: "consent"
  explanation: "Bản tin tự chọn; cần kiểm tra quy định áp dụng"
minimization:
  collect: [email_address]
  avoid: [date_of_birth, home_address, full_profile]
recipients:
  - "Dịch vụ gửi email được phê duyệt"
retention:
  active_subscription: "Theo nhu cầu gửi bản tin và chính sách được duyệt"
  evidence_after_opt_out: "Xác định theo nghĩa vụ/chính sách áp dụng"
controls:
  opt_out_by_purpose: true
  log_full_email_by_default: false
  review_vendor_retention: true
owner: "product_newsletter"
evidence_refs:
  - "notice-version-id"
  - "consent-flow-review"
  - "provider-contract-id"
```

Giá trị `pending_legal_review` là **trạng thái chưa phê duyệt**, không phải bằng chứng có quyền triển khai. Mẫu này không đòi lưu trữ văn bản luật hoặc thông tin cá nhân nhạy cảm trong chính YAML. Chỉ nên giữ **tham chiếu và metadata cần thiết** ở tài liệu kiểm kê.

### Lưu hồ sơ một cách tối thiểu

“Có trách nhiệm giải trình” không đồng nghĩa giữ toàn bộ IP, nội dung trình duyệt, request body và lịch sử hoạt động vô thời hạn. Bằng chứng nên được thiết kế **đúng mục đích, đủ kiểm chứng, có hạn lưu và bảo vệ quyền truy cập**. Những tài liệu chứa dữ liệu cá nhân cũng là tài sản cần được phân loại và quản lý vòng đời.

## 12. Khi mục đích hoặc điều kiện thay đổi

Một cơ sở xử lý được đánh giá ở thời điểm thiết kế không bảo đảm mọi phiên bản tương lai đều phù hợp. Một số thay đổi phải mở lại review:

- **Thêm mục đích mới:** dùng dữ liệu giao dịch để quảng cáo, huấn luyện mô hình hoặc phân tích hành vi cá nhân.
- **Thêm trường/dữ liệu nhạy cảm:** thu vị trí chính xác, sinh trắc, giấy tờ, sức khỏe hoặc kết hợp nguồn có khả năng nhận diện mới.
- **Thay đổi người nhận:** tích hợp bên thứ ba, SDK analytics, webhook hoặc chuyển dữ liệu sang vùng mới.
- **Đổi phương thức xử lý:** profiling, quyết định tự động, gắn định danh xuyên dịch vụ.
- **Kéo dài retention:** giữ log/backup/warehouse vượt mục đích ban đầu.
- **Người dùng đổi lựa chọn:** rút đồng ý, phản đối hoặc yêu cầu xóa/chỉnh sửa theo quyền áp dụng.
- **Luật hoặc quy định thay đổi:** cần xác nhận điều kiện mới và cập nhật cơ chế kỹ thuật.

Một mô hình review thay đổi:

```text
Change request
  -> xác định mục đích cũ và mục đích mới
  -> kiểm tra luật và các bên chịu trách nhiệm
  -> đánh giá lại tính cần thiết, phân loại, nơi nhận
  -> xác định căn cứ và biện pháp bảo vệ cho mục đích mới
  -> cập nhật notice, quyền lựa chọn, hợp đồng khi cần
  -> cập nhật data inventory, data map, retention, test
  -> phê duyệt theo mức tác động
  -> triển khai và xác minh thực tế
```

Nếu xử lý tiếp cho một mục đích khác, phải đánh giá các điều kiện về **mục đích và khả năng sử dụng tiếp** theo đúng hệ pháp luật; không suy rằng cơ sở xử lý ban đầu tự động theo dữ liệu đến mọi nơi.

## 13. Trách nhiệm cụ thể của từng vai trò

| Vai trò | Trách nhiệm thường gặp trong quy trình |
| --- | --- |
| **Business/product owner** | Nêu mục đích, chứng minh nhu cầu nghiệp vụ, quyết định phạm vi chức năng và xử lý thay đổi mục đích. |
| **Data owner** | Kiểm kê loại dữ liệu, phân loại, mục đích, người nhận, retention và nghĩa vụ xử lý bản sao. |
| **Legal/privacy/compliance** | Đánh giá hệ luật áp dụng, căn cứ, điều kiện đặc biệt, thông báo, quyền cá nhân và yêu cầu cần thiết khác. |
| **Architect/backend/data engineer** | Thiết kế API/event schema, giới hạn trường, quyền truy cập, luồng chia sẻ và xóa dữ liệu. |
| **Security/SRE/operations** | Bảo vệ log, backup, key/secret, giám sát, phục hồi và thực thi retention. |
| **QA/test** | Kiểm tra luồng đồng ý, quyền, điều kiện tắt xử lý, giới hạn payload và dữ liệu trong test. |
| **Processor/nhà cung cấp** | Thực hiện trong phạm vi được giao và các nghĩa vụ pháp luật/hợp đồng áp dụng; cung cấp thông tin vận hành cần cho kiểm kê, giám sát và xử lý yêu cầu. |

Vai trò và trách nhiệm pháp lý cụ thể cần xác định theo **định nghĩa của từng hệ quy định**, không chỉ theo tên chức danh nội bộ. Có thể một tổ chức vừa quyết định mục đích ở một luồng, vừa làm bên xử lý theo chỉ dẫn ở luồng khác.

## 14. Các sai lầm thường gặp

**“Muốn xử lý gì cũng được miễn có checkbox.”** Đồng ý phải hợp lệ, cụ thể và phù hợp với mục đích. Một lựa chọn nhận bản tin không biện minh cho việc thu địa chỉ nhà, vị trí hay lịch sử mua hàng không cần cho bản tin.

**“Đã ký điều khoản sử dụng nên mọi dữ liệu đều cần cho hợp đồng.”** Một điều khoản được viết vào hợp đồng không tự chứng minh từng trường dữ liệu cần thiết để thực hiện dịch vụ theo pháp luật áp dụng.

**“Legitimate interests là cơ sở chung trên toàn cầu.”** Đây là cơ sở cụ thể của GDPR và một số khuôn khổ có quy định tương tự; không được áp dụng nguyên nhãn đó cho Việt Nam mà bỏ qua luật đang có hiệu lực.

**“Bảo mật tốt thì không phải xác định lawful basis.”** Mã hóa, masking, IAM và audit là biện pháp kiểm soát; chúng không thay thế căn cứ xử lý hoặc giới hạn mục đích.

**“Một bảng chỉ được có một lawful basis.”** Cùng trường có thể phục vụ nhiều mục đích, mỗi mục đích đòi hỏi phân tích riêng. Cần tránh sử dụng lẫn dữ liệu giữa các mục đích.

**“Rút đồng ý nghĩa là phải xóa tất cả dữ liệu của người đó ngay lập tức.”** Việc xử lý yêu cầu và xóa phải xét **các mục đích, nghĩa vụ giữ và ngoại lệ hợp lệ**. Cũng không thể tiếp tục mục đích dựa trên đồng ý đã bị rút mà không xem xét lại tính hợp pháp.

**“Đã xóa trong bảng chính thì kết thúc nghĩa vụ.”** Bản sao ở cache, search index, queue/DLQ, export, vendor, log và backup có vòng đời khác nhau; cần cơ chế phù hợp và bằng chứng xử lý.

**“Không thu tên thì không có dữ liệu cá nhân.”** ID phiên, IP, mã thiết bị và sự kiện kết hợp có thể nhận diện hoặc liên kết với một cá nhân, tùy bối cảnh và luật áp dụng.

## 15. Bài tập thực hành: phân tách mục đích của một ứng dụng đặt hàng

**Bối cảnh:** Một cửa hàng trực tuyến xử lý:

- `email`, `recipient_name`, `delivery_address`, `order_id` để giao hàng.
- `invoice_info` để phát hành, lưu chứng từ theo yêu cầu áp dụng.
- `email` và `purchase_history` để gợi ý quảng cáo cá nhân hóa.
- `ip_address`, `request_id`, `error_code` để phát hiện lỗi và hoạt động bất thường.
- Bản sao dữ liệu đơn hàng vào warehouse và staging.

Nhóm sản phẩm đề xuất gắn **một nhãn “consent” cho toàn bộ bảng `customers`** và giữ tất cả trường trong năm năm.

**Yêu cầu:**

1. Chia thành các hoạt động xử lý có mục đích riêng và nêu cơ sở/điều kiện cần kiểm tra **nếu áp dụng GDPR**. Nếu triển khai tại Việt Nam, nêu cách xác định điều kiện tương ứng theo luật Việt Nam.
2. Chỉ ra trường nào nên giới hạn hoặc bỏ ở mỗi hoạt động và vì sao.
3. Thiết kế ma trận bằng chứng cần lưu cho ít nhất hai mục đích.
4. Nêu cách xử lý nếu khách hủy nhận quảng cáo nhưng đơn hàng còn phải giao.
5. Xác định những bản sao cần review trước khi kết luận xóa dữ liệu hoàn tất.

### Gợi ý lời giải

| Hoạt động | Hướng đánh giá | Tối thiểu hóa đề xuất |
| --- | --- | --- |
| Hoàn thành giao hàng | Với GDPR, xem tính cần thiết cho hợp đồng; với Việt Nam, xem xử lý theo thỏa thuận và các điều kiện luật áp dụng. | Chỉ lấy thông tin liên hệ/giao nhận cần cho phương thức giao; không chuyển lịch sử mua cho hãng vận chuyển. |
| Lưu chứng từ bắt buộc | Với GDPR, xem nghĩa vụ pháp lý; tại Việt Nam tra cứu nghĩa vụ lưu theo pháp luật chuyên ngành. | Chỉ lưu trường/chứng từ mà nghĩa vụ thực tế yêu cầu và trong thời hạn phù hợp. |
| Tiếp thị cá nhân hóa | Đánh giá riêng cơ sở hợp lệ, thông báo, lựa chọn và quy tắc marketing áp dụng. | Không mặc nhiên sử dụng lịch sử mua hoặc gửi cho đối tác khi không có căn cứ; thu theo đúng mục đích. |
| An toàn và vận hành | Đánh giá cơ sở theo hệ luật, mức cần thiết và tác động; xem xét biện pháp giám sát ít xâm phạm. | Dùng mã lỗi, thời gian, tín hiệu kỹ thuật vừa đủ; không lưu mọi request body. |
| Analytics/staging | Đánh giá mục đích và nơi nhận, đặc biệt khả năng dùng dữ liệu tổng hợp/sinh giả. | Warehouse chỉ lưu tập trường cần phân tích; staging ưu tiên dữ liệu giả. |

Nếu khách hủy quảng cáo, cần ngừng các job quảng cáo và xử lý dữ liệu/bản sao **dành cho mục đích quảng cáo**, đồng thời xác định các mục đích khác còn căn cứ hợp lệ để tiếp tục phục vụ đơn hàng hoặc nghĩa vụ giữ chứng từ. Ma trận phải thể hiện rõ **điều khoản tham chiếu, người phê duyệt, điều kiện rút/đổi lựa chọn, retention và các nơi nhận**.

Các bản sao cần rà soát có thể gồm primary DB, read replica, cache, queue, log, warehouse, export, nhà cung cấp tiếp thị/vận chuyển, snapshot backup và staging. Không nên khẳng định tất cả bản sao được xóa tức thì nếu kiến trúc backup hoặc bên thứ ba chưa hỗ trợ; phải ghi chính sách và giới hạn thực tế.

## 16. Checklist review lawful basis và accountability

- [ ] Đã liệt kê **mục đích xử lý cụ thể** thay vì chọn một cơ sở cho toàn bộ database.
- [ ] Đã xác định **hệ pháp luật và thời điểm hiệu lực** áp dụng.
- [ ] Đã đối chiếu cơ sở/điều kiện xử lý với **sự kiện và bằng chứng thực tế**.
- [ ] Đã kiểm tra điều kiện bổ sung cho dữ liệu nhạy cảm, trẻ em hoặc hoạt động đặc biệt khi áp dụng.
- [ ] Mỗi trường dữ liệu có lý do cần thiết; đã cân nhắc bỏ, rút gọn, dùng cờ kết quả hoặc tổng hợp.
- [ ] Đã đánh giá tính minh bạch, quyền cá nhân, điều kiện đồng ý/rút lại hoặc phản đối khi tương ứng.
- [ ] Đã ghi người chịu trách nhiệm, người review, điều khoản liên quan và trạng thái phê duyệt.
- [ ] Đã ghi người nhận, bên thứ ba, vùng xử lý, các bản sao và data lineage cần thiết.
- [ ] Retention, xóa hoặc hạn chế sử dụng được xác định **theo mục đích và nghĩa vụ**, kể cả log, backup, test.
- [ ] Có kiểm thử đảm bảo API/event chỉ chứa tập trường cần; log không ghi PII/token ngoài nhu cầu.
- [ ] Thay đổi mục đích, schema, bên nhận hoặc luật sẽ kích hoạt đánh giá lại.
- [ ] Có bằng chứng để kiểm tra sau triển khai và cơ chế xử lý khi thực tế khác với thiết kế.

## 17. Tài liệu pháp luật và hướng dẫn để tra cứu

Các nguồn dưới đây là **điểm xuất phát để đối chiếu điều khoản**, không thay thế xác định phạm vi pháp luật cho từng hoạt động:

1. **Liên minh châu Âu:** [GDPR — Quy định (EU) 2016/679, văn bản trên EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/). Xem Điều 5 (nguyên tắc và accountability), Điều 6 (cơ sở xử lý), Điều 7 (điều kiện đồng ý), Điều 9–10 (một số dữ liệu đặc biệt), Điều 13–14 (cung cấp thông tin), Điều 25 (bảo vệ dữ liệu từ thiết kế) và Điều 30 (hồ sơ hoạt động xử lý).
2. **Ủy ban châu Âu:** [Legal grounds for processing data](https://commission.europa.eu/law/law-topic/data-protection/information-business-and-organisations/legal-grounds-processing-data_en) — giải thích các trường hợp xử lý theo GDPR.
3. **Việt Nam:** [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 — Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=214590&pageid=27160), ban hành 26/06/2025, hiệu lực 01/01/2026; đặc biệt Điều 9 và Điều 19.
4. **Việt Nam:** [Nghị định 356/2025/NĐ-CP — Công báo Chính phủ](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-356-2025-nd-cp-468371.htm), hiệu lực 01/01/2026, quy định chi tiết một số điều và biện pháp thi hành Luật Bảo vệ dữ liệu cá nhân.

Lawful basis chỉ được áp dụng có trách nhiệm khi **mỗi mục đích có căn cứ rõ, dữ liệu được giới hạn đủ dùng, các nơi nhận và bản sao được kiểm soát, thời hạn lưu có lý do và mọi quyết định đều có thể chứng minh**. Khả năng giải trình nằm ở sự nhất quán giữa hồ sơ, thiết kế và hệ thống đang vận hành.

