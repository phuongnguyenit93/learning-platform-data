# Contract context

Trong chương **Cơ sở và trách nhiệm** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **contract context** là bối cảnh hợp đồng giúp xác định vì sao một hoạt động xử lý dữ liệu diễn ra, những bên nào tham gia, mỗi bên được phép làm gì và phải bảo vệ dữ liệu như thế nào. Một hợp đồng bán hàng có thể giải thích tại sao cần địa chỉ giao hàng; hợp đồng thuê nhà cung cấp dịch vụ có thể phân định trách nhiệm với dữ liệu được giao xử lý; thỏa thuận dịch vụ nội bộ có thể quy định đầu mối triển khai và thời gian phản hồi yêu cầu xóa.

**Có hợp đồng không đồng nghĩa với có quyền thu thập, sử dụng hoặc chia sẻ mọi dữ liệu.** Phải xác định hoạt động xử lý cụ thể, mục đích, tính cần thiết, quy định pháp luật áp dụng, giới hạn sử dụng, các bên nhận và những biện pháp được thực thi trong thực tế. Hợp đồng là một thành phần của hồ sơ trách nhiệm; nó không thay thế phân loại dữ liệu, kiểm kê, tối thiểu hóa, masking, retention và kiểm soát log, bản sao, backup, dữ liệu kiểm thử.

Bài học trình bày cả bối cảnh hợp đồng với người có dữ liệu và hợp đồng giữa tổ chức với đơn vị xử lý dữ liệu. Các minh họa pháp lý được phân biệt theo khu vực áp dụng: một cơ chế trong GDPR không đương nhiên là cơ chế tương ứng trong pháp luật Việt Nam.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích contract context liên quan thế nào tới mục đích, cơ sở xử lý hợp lệ và nguyên tắc trách nhiệm giải trình.
2. Phân biệt **xử lý cần thiết để thực hiện hợp đồng với cá nhân** và **hợp đồng quy định trách nhiệm giữa bên giao và bên nhận xử lý dữ liệu**.
3. Đặt câu hỏi về tính cần thiết của từng trường dữ liệu, luồng chia sẻ và thời hạn lưu.
4. Xác định vai trò Data owner, Data custodian, nhóm pháp lý/riêng tư và nhà cung cấp theo hoạt động thực tế.
5. Ánh xạ điều khoản hợp đồng sang data inventory, data map, classification, quyền truy cập, masking, retention, xóa và kiểm toán.
6. Thiết kế quy trình kiểm tra việc chuyển dữ liệu cho nhà cung cấp, sử dụng nhà thầu phụ và kết thúc quan hệ hợp đồng.
7. Ghi nhận bằng chứng để giải thích **quyết định nào đã được phê duyệt, ai triển khai và hệ thống đã thực hiện đúng hay chưa**.

## 2. Contract context gồm những lớp thông tin nào?

Một bản ghi contract context hữu ích cần mô tả tối thiểu bốn lớp:

| Lớp | Câu hỏi | Ví dụ hệ thống bán hàng |
|---|---|---|
| **Quan hệ và cam kết** | Hợp đồng giữa những bên nào? Phần dịch vụ nào được cung cấp? | Nền tảng nhận đơn và giao hàng cho khách |
| **Hoạt động xử lý** | Dữ liệu nào được dùng để thực hiện nhiệm vụ cụ thể? | Tên người nhận, địa chỉ giao, thông tin liên hệ cần thiết |
| **Điều kiện pháp lý và trách nhiệm** | Quy định nào áp dụng? Ai quyết định mục đích, ai xử lý theo chỉ dẫn? | Chủ thể quyết định mục đích, nhà cung cấp giao vận xử lý phần dữ liệu được giao |
| **Kiểm soát và vòng đời** | Ai được truy cập, chia sẻ, giữ, xóa và xác minh? | API giao vận giới hạn trường; bản sao tại đối tác có lịch xử lý |

Trong data inventory, contract context có thể là **thuộc tính liên kết** tới một hợp đồng hoặc một hoạt động xử lý. Không nên dán toàn văn hợp đồng, dữ liệu khách hàng hoặc bí mật thương mại vào catalog nếu không cần thiết. Dùng ID tham chiếu tới kho tài liệu có phân quyền và ghi lại những điều kiện cần để hệ thống thực thi.

**Điểm mấu chốt:** không đánh đồng một đối tượng như “đơn hàng” với một mục đích duy nhất. Một giao dịch có thể phát sinh nhiều hoạt động: xác nhận đơn, giao hàng, thanh toán, hỗ trợ, lưu chứng từ và tiếp thị. Mỗi hoạt động có thể có nhu cầu dữ liệu, bên nhận, điều kiện pháp lý và retention khác nhau.

## 3. Ba cách hiểu về “contract” cần phân biệt

### 3.1. Hợp đồng với người có dữ liệu

Đây là bối cảnh trong đó một cá nhân yêu cầu hoặc ký kết dịch vụ và một số thao tác xử lý có thể thực sự cần để thực hiện dịch vụ đó. Ví dụ, cần một địa điểm giao hàng để giao sản phẩm đến địa chỉ người mua đã chọn.

Câu hỏi không dừng ở việc **“trong hợp đồng có đề cập dữ liệu hay không?”**. Phải hỏi: hoạt động xử lý này có cần thiết khách quan để thực hiện đúng phần dịch vụ đã thỏa thuận không? Có lựa chọn ít dữ liệu hơn vẫn đáp ứng dịch vụ không?

Trong **GDPR của Liên minh châu Âu**, Điều 6(1)(b) quy định một cơ sở xử lý liên quan đến tính cần thiết cho việc thực hiện hợp đồng với chính chủ thể dữ liệu hoặc các bước tiền hợp đồng theo yêu cầu của người đó. Hướng dẫn 2/2019 của EDPB nhấn mạnh tính cần thiết phải được xem xét khách quan; chỉ viết hoạt động xử lý vào điều khoản hợp đồng không đủ để tự tạo cơ sở này.

Điều 6(1)(b) là **ví dụ theo GDPR**, không phải một quy tắc có thể áp nguyên xi vào mọi quốc gia. Khi xử lý dữ liệu tại Việt Nam, phải xem đúng quy định Việt Nam áp dụng cho hoạt động cụ thể, bao gồm quy định về sự đồng ý và những trường hợp xử lý theo cơ chế khác mà pháp luật cho phép.

### 3.2. Hợp đồng dịch vụ giữa tổ chức với nhà cung cấp

Một tổ chức có thể thuê đơn vị giao vận, cloud, CRM, hỗ trợ khách hàng hoặc công cụ phân tích. Hợp đồng dịch vụ và phụ lục xử lý dữ liệu (thường được gọi là **Data Processing Agreement, DPA**, trong các bối cảnh sử dụng thuật ngữ này) giúp xác định:

- Mục đích và phạm vi xử lý được giao.
- Loại dữ liệu, nhóm chủ thể, thời hạn và hệ thống nhận.
- Trách nhiệm bảo mật, phân quyền, nhân sự, nhà thầu phụ và thông báo sự cố.
- Hỗ trợ yêu cầu của người có dữ liệu.
- Xử lý, trả lại hoặc xóa dữ liệu khi hết mục đích/hết hợp đồng.
- Cơ chế cung cấp bằng chứng và kiểm tra tuân thủ.

**Hợp đồng với nhà cung cấp không tự tạo ra cơ sở hợp lệ để tổ chức nguồn thu thập mọi dữ liệu từ cá nhân.** Đó là hai quyết định khác nhau: lý do tổ chức được phép xử lý dữ liệu và cách tổ chức giao một phần công việc xử lý cho bên khác.

### 3.3. Thỏa thuận vận hành và dịch vụ nội bộ

Một thỏa thuận giữa đội ứng dụng, Data Platform và Security có thể ghi **SLA/SLO, đầu mối, quy trình sự cố, lịch backup, thời gian xử lý yêu cầu xóa**. Loại thỏa thuận này hữu ích cho accountability nhưng không thay thế điều kiện pháp lý cho việc xử lý dữ liệu cá nhân.

Ví dụ, SLA “đội kho dữ liệu xử lý lệnh xóa trong thời hạn vận hành được duyệt” giúp phân công trách nhiệm kỹ thuật, còn Data owner và nhóm chức năng có thẩm quyền phải xác định **dữ liệu nào có căn cứ để xóa hoặc giữ lại**.

### 3.4. Bảng so sánh

| Loại bối cảnh | Câu hỏi trọng tâm | Sai lầm dễ gặp |
|---|---|---|
| Hợp đồng với chủ thể dữ liệu | Hoạt động xử lý cụ thể có thực sự cần để thực hiện phần dịch vụ này không? | Coi mọi dữ liệu ghi trong điều khoản là “cần thiết” |
| Hợp đồng/DPA với bên xử lý | Bên nhận được xử lý gì, theo chỉ dẫn nào và chịu trách nhiệm ra sao? | Coi DPA như giấy phép thu thập hay chia sẻ không giới hạn |
| Hợp đồng với đối tác độc lập | Mỗi bên tự quyết định mục đích nào, nghĩa vụ được phân chia ra sao? | Mặc định mọi bên nhận đều là processor |
| SLA/OLA nội bộ | Ai thực thi kiểm soát, trong thời hạn nào và cung cấp bằng chứng gì? | Nhầm phân công kỹ thuật với quyền quyết định mục đích |

## 4. Context pháp lý: xác định chế độ áp dụng trước khi kết luận

Một hệ thống có thể phục vụ khách hàng ở nhiều thị trường. Việc chọn cơ sở xử lý, thông tin cần cung cấp cho cá nhân, điều khoản với nhà cung cấp và yêu cầu đối với chuyển dữ liệu cần được xác định theo **quy định thực sự áp dụng**, không chỉ theo vị trí đặt máy chủ.

Tại Việt Nam, **Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** có hiệu lực từ **01/01/2026**; **Nghị định 356/2025/NĐ-CP** quy định chi tiết một số điều và biện pháp thi hành cũng có hiệu lực từ **01/01/2026**. Khi lập hồ sơ, cần kiểm tra nội dung và phạm vi áp dụng hiện hành của các văn bản này cùng quy định chuyên ngành, thay vì suy diễn từ tiêu đề “contract” hoặc sử dụng máy móc danh sách cơ sở xử lý của GDPR.

Tại các hoạt động thuộc phạm vi GDPR, cần phân biệt những nội dung chẳng hạn:

- **Điều 5:** nguyên tắc về mục đích, tối thiểu hóa, lưu trữ và trách nhiệm giải trình.
- **Điều 6:** cơ sở xử lý; không phải hoạt động nào phát sinh trong quan hệ hợp đồng cũng đáp ứng Điều 6(1)(b).
- **Điều 28:** yêu cầu đối với quan hệ giữa controller và processor, hợp đồng/chỉ dẫn xử lý và các nghĩa vụ liên quan.
- **Điều 30:** hồ sơ hoạt động xử lý, bao gồm mục đích, loại dữ liệu, bên nhận và các nội dung khác trong phạm vi quy định.

**Không dùng “contract” như một cơ sở mặc định liên quốc gia.** Hãy ghi rõ khu vực pháp lý, hoạt động, quy tắc cụ thể đã được đánh giá và người phê duyệt. Nếu căn cứ chưa được xác nhận, trạng thái hồ sơ phải là **chờ đánh giá**, không tự gán “được phép vì có hợp đồng”.

Các nguồn đối chiếu chính thức và hướng dẫn được liệt kê ở cuối bài. Chúng hỗ trợ nghiên cứu, nhưng việc kết luận áp dụng cho trường hợp cụ thể thuộc quy trình xem xét pháp lý và quản trị của tổ chức.

## 5. Tách hoạt động xử lý khỏi nhãn “phục vụ hợp đồng”

Trong một hệ thống thương mại, cần lập danh sách từng hoạt động xử lý theo mục đích. Ví dụ:

| Hoạt động | Mục đích | Nhóm dữ liệu có thể cần | Đánh giá sơ bộ |
|---|---|---|---|
| Xác nhận đơn hàng | Ghi nhận giao dịch người mua yêu cầu | Mã đơn, sản phẩm, thông tin liên hệ liên quan | Cần xác minh phạm vi tối thiểu theo dịch vụ |
| Giao hàng vật lý | Chuyển sản phẩm đến địa điểm được chọn | Tên người nhận, địa chỉ, kênh liên hệ cần thiết | Có mối liên hệ trực tiếp với nhiệm vụ giao hàng |
| Thanh toán | Xử lý giao dịch và đối soát | Mã giao dịch, số tiền, token thanh toán nếu dùng | Nên tránh lưu dữ liệu thẻ không cần thiết |
| Chăm sóc sau bán | Giải quyết yêu cầu, bảo hành hoặc tranh chấp phù hợp | Đơn liên quan, lịch sử yêu cầu, chứng từ cần thiết | Cần xác định trigger và phạm vi thời gian |
| Quảng cáo cá nhân hóa | Tăng tương tác hoặc doanh thu | Hành vi mua sắm, hồ sơ sở thích | Không tự coi là cần thiết cho giao một đơn |
| Huấn luyện mô hình phân tích | Tối ưu hệ thống hoặc phát triển sản phẩm | Có thể dùng số liệu tổng hợp hoặc giả lập | Mục đích mới; cần đánh giá độc lập |
| Giám sát lỗi và bảo mật | Phát hiện bất thường, xử lý sự cố | Event ID, error code, mã tham chiếu tối thiểu | Không cần mặc định ghi mọi request body |

Ví dụ, hoàn tất giao hàng không đòi hỏi phải đưa toàn bộ lịch sử mua sắm và sở thích tiếp thị cho đơn vị giao vận. Một điều khoản chung “để cải thiện dịch vụ” chưa giải thích vì sao trường đó phải được truyền đến một bên nhận cụ thể.

### 5.1. Phép thử về tính cần thiết

Với từng thao tác thu thập, đọc, truyền, lưu hoặc chia sẻ, trả lời theo trình tự:

1. **Dịch vụ và nghĩa vụ cụ thể:** khách hàng yêu cầu kết quả nào?
2. **Mục đích xử lý:** thao tác nào phải xảy ra để đạt kết quả đó?
3. **Trường cần thiết:** bỏ trường này thì hoạt động có còn thực hiện được không?
4. **Phương án ít dữ liệu hơn:** có thể dùng mã tham chiếu, dữ liệu tổng hợp, cơ chế liên lạc trung gian, xác thực theo thời điểm hoặc không lưu lâu không?
5. **Người nhận và phạm vi:** bên nào thật sự cần nhận, và có cần mọi bản ghi không?
6. **Thời gian và vòng đời:** cần dữ liệu tới mốc nào, có nghĩa vụ giữ lại gì không?
7. **Kết luận có căn cứ:** điều kiện pháp lý nào áp dụng, ai đã phê duyệt và bằng chứng ở đâu?

Đây là phép thử thiết kế nghiệp vụ và kỹ thuật; **không tự tạo kết luận pháp lý**. Khi dùng khái niệm “cần thiết cho hợp đồng” theo GDPR, phải áp thêm tiêu chuẩn pháp lý của quy định đó.

### 5.2. Tình huống phản chứng

Đội sản phẩm muốn yêu cầu người mua khai ngày sinh để được giao một món hàng thông thường. Họ đề nghị thêm vào điều khoản: “Khách hàng đồng ý cung cấp ngày sinh để thực hiện hợp đồng”.

Việc chèn câu trên **không chứng minh ngày sinh cần thiết cho giao hàng**. Cần hỏi liệu dịch vụ hoặc quy định cụ thể thực sự đòi hỏi thông tin độ tuổi, có phương pháp xác minh ít dữ liệu hơn không và điều kiện xử lý nào phù hợp. Nếu không có nhu cầu hợp lệ, nên bỏ trường đó khỏi form, API, database, log và bản chia sẻ.

## 6. Contract context và classification

Hợp đồng thường chỉ rõ loại dịch vụ và các bên nhận, từ đó hỗ trợ đánh giá **hậu quả nếu dữ liệu bị lộ, sửa sai hoặc mất**. Tuy nhiên, **classification** vẫn cần đánh giá theo nội dung và bối cảnh thực tế, không gán nhãn chỉ dựa trên tên hợp đồng.

Ba chiều cần xem xét:

- **C — Confidentiality:** lộ tên, địa chỉ, số điện thoại hoặc hồ sơ giao dịch có thể ảnh hưởng đến quyền riêng tư và bí mật kinh doanh.
- **I — Integrity:** sửa số tiền, địa chỉ giao hoặc trạng thái giao dịch có thể gây sai lệch quyết định và nghĩa vụ thực hiện.
- **A — Availability:** mất khả năng truy cập dữ liệu cần thiết có thể làm gián đoạn thanh toán, giao nhận hoặc hỗ trợ.

| Tài sản trong context hợp đồng | C | I | A | Gợi ý kiểm soát |
|---|---|---|---|---|
| Điều khoản dịch vụ đã công bố | Có thể thấp | Có thể cao nếu bị sửa | Tùy nhu cầu vận hành | Quyền đọc công khai, quyền sửa rất hạn chế |
| Địa chỉ giao hàng của một đơn | Có thể đáng kể | Có thể đáng kể | Phụ thuộc thời điểm giao | Giới hạn xem/ghi và thời hạn dùng |
| Hàng trăm nghìn hồ sơ đơn hàng | Có thể nghiêm trọng do quy mô | Có thể nghiêm trọng | Tùy yêu cầu dịch vụ | Giảm quyền xuất hàng loạt, phân vùng, giám sát |
| Chứng từ đối soát | Tùy nội dung | Có thể cao | Tùy nghĩa vụ lưu/tra cứu | Bảo vệ toàn vẹn, phiên bản và lưu giữ có căn cứ |
| Khóa tích hợp đối tác | Có thể rất cao | Có thể rất cao | Tùy thiết kế | Kho bí mật, luân chuyển/thu hồi, không ghi log |

Các mức này là **minh họa**, cần đánh giá cụ thể. Kể cả dữ liệu được phép công bố, quyền sửa và retention vẫn cần kiểm soát. Ngược lại, một tập dữ liệu đã mã hóa vẫn có thể cần nhãn cao vì hậu quả khi bị giải mã trái phép không thay đổi.

**Không ghi toàn bộ hợp đồng vào hệ thống log để làm bằng chứng phân loại.** Có thể liên kết đến hồ sơ hợp đồng, loại dịch vụ, ID chính sách, owner và các trường thuộc phạm vi xử lý.

## 7. Phân biệt trách nhiệm pháp lý với vai trò vận hành

Các tên vai trò thường được dùng trong quản trị dữ liệu:

- **Data owner:** chịu trách nhiệm nghiệp vụ về mục đích, chất lượng quyết định sử dụng, phạm vi và nhu cầu retention.
- **Data steward:** duy trì định nghĩa, metadata, data inventory và lineage.
- **Data custodian:** triển khai và vận hành kiểm soát trên hạ tầng, database, API, log, backup và job xóa.
- **Security/Privacy/Legal:** xác minh nghĩa vụ, tiêu chuẩn bảo vệ, đánh giá tác động và điều kiện hợp đồng trong phạm vi được giao.
- **Bên nhận/nhà cung cấp:** thực hiện phần hoạt động theo vai trò và nghĩa vụ được xác lập trong thực tế và thỏa thuận.

Những vai trò nội bộ này **không tự động đồng nhất** với tư cách pháp lý như controller, processor, bên kiểm soát dữ liệu, bên xử lý dữ liệu hoặc bên kiểm soát và xử lý dữ liệu theo hệ thống luật áp dụng. Vai trò pháp lý phải được xác định từ việc **ai quyết định mục đích/phương tiện và ai xử lý theo chỉ dẫn**, cùng các định nghĩa pháp luật liên quan. Không thể chỉ đổi tên trong hợp đồng để thay đổi bản chất hoạt động.

Ví dụ, một nhà cung cấp phân tích nhận dữ liệu để chạy báo cáo theo yêu cầu có thể xử lý theo chỉ dẫn; nhưng nếu nhà cung cấp tự sử dụng dữ liệu để quảng cáo cho khách hàng khác hoặc huấn luyện sản phẩm riêng, cần đánh giá lại bản chất vai trò và tính hợp lệ của mục đích mới. Một điều khoản “nhà cung cấp chỉ là bên xử lý” không tự hóa giải hoạt động thực tế đó.

### 7.1. Phân công theo RACI minh họa

| Quyết định/hoạt động | Data owner | Legal/Privacy | Security | Data custodian | Nhà cung cấp |
|---|---|---|---|---|---|
| Xác định mục đích nghiệp vụ | A/R | C | C | C | C |
| Xác minh căn cứ và điều kiện pháp lý | C | A/R | C | I | C |
| Định nghĩa loại trường cần chia sẻ | A/R | C | C | R thiết kế kỹ thuật | C |
| Đánh giá nhãn và bảo vệ | A | C | R | R cấu hình | C |
| Đàm phán điều khoản xử lý dữ liệu | C | A/R | C | C | R phần cam kết |
| Triển khai quyền, masking, log | I | C | C | A/R trong phần hệ thống | R phần hạ tầng đích |
| Đặt retention theo mục đích/nghĩa vụ | A/R | C/đồng phê duyệt theo quy trình | C | C | C |
| Xóa, trả lại hoặc hạn chế dữ liệu | A về yêu cầu | C | C | R nguồn | R đích theo nghĩa vụ |
| Kiểm tra bằng chứng và ngoại lệ | A theo phạm vi | C | R kiểm soát | R bằng chứng | R cung cấp bằng chứng |

A là người chịu trách nhiệm cuối cùng trong **hoạt động cụ thể** theo quy trình tổ chức, R là bên thực hiện, C là tham vấn, I là được thông báo. Bảng này là ví dụ học tập; cần tránh nhiều A mơ hồ cho một quyết định và tách nhiệm vụ nếu cần.

## 8. Điều khoản xử lý dữ liệu cần biến thành kiểm soát nào?

Khi tổ chức giao dữ liệu cho một nhà cung cấp, bản đánh giá contract context cần kết nối từng nội dung cam kết với bằng chứng kỹ thuật và trách nhiệm.

| Nội dung thỏa thuận | Câu hỏi kiểm tra | Hành động kỹ thuật/vận hành |
|---|---|---|
| **Phạm vi dịch vụ** | Mục đích, nhóm khách hàng và dữ liệu cụ thể là gì? | Chỉ cho phép API/job phục vụ mục đích đã duyệt |
| **Chỉ dẫn xử lý** | Ai được ra chỉ dẫn, xử lý ngoài chỉ dẫn có được phép không? | Chính sách quyền và thay đổi chỉ sau phê duyệt |
| **Tối thiểu hóa** | Bên nhận có cần toàn bộ trường/bản ghi không? | Allowlist trường, lọc bản ghi, giới hạn export |
| **Confidentiality & security** | Nhân sự, quyền truy cập, mã hóa, log được quản lý thế nào? | RBAC, MFA khi phù hợp, bảo vệ khóa, giám sát |
| **Địa điểm/chuyển dữ liệu** | Dữ liệu nằm ở đâu và có luồng chuyển tiếp nào? | Kiểm kê vùng lưu, subprocessors, transfer controls |
| **Nhà thầu phụ** | Ai được thêm bên xử lý tiếp và theo quy trình nào? | Danh mục bên nhận, trigger rà soát và kiểm soát lineage |
| **Thông báo sự cố** | Ai thông báo, kênh và thời hạn theo nghĩa vụ áp dụng? | Runbook, đầu mối, audit và quy trình xử lý |
| **Hỗ trợ quyền của cá nhân** | Ai giúp tra cứu, sửa, hạn chế hoặc xóa? | API/job xử lý yêu cầu, tracking và xác nhận |
| **Retention** | Mốc giữ và căn cứ áp dụng cho từng nhóm dữ liệu? | TTL, archive, chính sách backup/log, hold |
| **Kết thúc hợp đồng** | Dữ liệu được trả lại/xóa ra sao, ngoại lệ giữ lại nào? | Offboarding, revoke, export an toàn, xóa và chứng nhận |
| **Kiểm toán** | Cần cung cấp thông tin gì để chứng minh? | Evidence, kết quả kiểm thử, audit quyền và job |
| **Thay đổi dịch vụ** | Thêm trường, region, bên nhận hoặc mục đích thì sao? | Review và cập nhật data map, DPA, classification |

Ví dụ, hợp đồng nêu “dữ liệu chỉ được dùng để giao vận” cần được thực thi bằng allowlist payload và quyền theo vận đơn; nếu API vẫn cho đối tác tải toàn bộ lịch sử khách hàng, điều khoản chưa được chuyển thành kiểm soát thực sự.

Trong phạm vi GDPR, Điều 28 đưa ra các nội dung liên quan đến hợp đồng xử lý dữ liệu, chỉ dẫn, bảo mật, nhà xử lý phụ, hỗ trợ quyền, xóa/trả lại và thông tin phục vụ kiểm toán. Không mặc định mọi điều khoản trên là yêu cầu với cùng câu chữ ở mọi quốc gia; hãy đối chiếu luật và loại quan hệ thực tế.

## 9. Data inventory và data map phải liên kết với hợp đồng ra sao?

Một hợp đồng có thể bao phủ **nhiều data asset**, và một asset có thể phục vụ **nhiều hợp đồng/mục đích**. Không nên lưu duy nhất một giá trị contract_id trên cả database nếu các bảng/trường chịu những điều kiện khác nhau.

Một mô hình quan hệ minh họa:

~~~mermaid
flowchart LR
    C["Hợp đồng / phụ lục xử lý\nID, phiên bản, ngày hiệu lực"] --> P["Hoạt động xử lý\nmục đích + điều kiện"]
    P --> A["Data asset\ntrường, loại chủ thể, nhãn"]
    A --> S["Sharing point\nnguồn → bên nhận"]
    S --> D["Bản sao ở đích\nAPI, DB, log, backup"]
    P --> R["Retention policy\ntrigger + căn cứ"]
    R --> D
    P --> O["Owner và bên có thẩm quyền"]
    S --> T["Controls & evidence\nIAM, masking, audit, deletion"]
    O --> T
~~~

Các trường nên liên kết:

| Đối tượng | Thuộc tính liên quan contract context |
|---|---|
| Contract record | ID, loại quan hệ, bên ký, phiên bản, ngày hiệu lực/kết thúc, kho tài liệu có quyền |
| Processing activity | Mục đích, hoạt động, điều kiện pháp lý đã xác minh, dữ liệu và người có dữ liệu |
| Data asset | Chủ sở hữu, custodian, classification C/I/A, nguồn, nơi lưu |
| Sharing point | Bên nhận, endpoint, trường, tần suất, khu vực và phạm vi quyền |
| Retention rule | Trigger, thời hạn có căn cứ, action, ngoại lệ và bên thực thi |
| Evidence | Quyết định phê duyệt, bản cấu hình, kiểm thử, audit, xác nhận xóa |
| Review | Người duyệt, ngày, trigger thay đổi, trạng thái |

Có thể dùng mã tham chiếu tới hợp đồng, nhưng **không đưa thông tin bí mật hợp đồng hoặc dữ liệu khách hàng trực tiếp vào YAML catalog**. Quyền truy cập hồ sơ pháp lý và metadata kỹ thuật có thể khác nhau; cần tách tài liệu theo nguyên tắc ít quyền nhất.

## 10. Quy trình xét một hoạt động xử lý gắn hợp đồng

Một quy trình thực hành:

~~~mermaid
flowchart TD
    A["Đề xuất hoạt động xử lý hoặc chia sẻ dữ liệu"] --> B["Xác định quan hệ hợp đồng và mục đích cụ thể"]
    B --> C["Xác minh quy định áp dụng và điều kiện xử lý"]
    C --> D{"Đủ căn cứ, thẩm quyền và bằng chứng?"}
    D -->|Chưa| E["Bổ sung đánh giá hoặc điều chỉnh phạm vi"]
    E --> B
    D -->|Có| F["Kiểm kê trường, bên nhận, bản sao và nhãn C/I/A"]
    F --> G["Tối thiểu hóa, thiết kế quyền và kênh chia sẻ"]
    G --> H["Xác định retention, xóa, hold, backup, test"]
    H --> I["Phê duyệt hợp đồng / chính sách / triển khai"]
    I --> J["Kiểm thử kỹ thuật, ghi evidence"]
    J --> K["Theo dõi hiệu lực và rà soát thay đổi"]
~~~

**Bước 1 — Mô tả dịch vụ.** Ghi chính xác người yêu cầu, kết quả dịch vụ và hoạt động dữ liệu cần thiết. Tránh dùng mô tả quá rộng “nâng cao trải nghiệm”.

**Bước 2 — Đánh giá căn cứ.** Xác định nơi áp dụng, loại dữ liệu, nhóm người liên quan, vai trò thực tế và điều kiện xử lý. Nếu có nhiều mục đích, ghi riêng từng mục đích và cơ chế phù hợp.

**Bước 3 — Xác minh tính cần thiết.** So sánh phương án xử lý tối thiểu với phương án muốn thu thập/chuyển rộng. Ghi lý do giữ từng trường, từng bên nhận.

**Bước 4 — Phân loại và thiết kế.** Xem tác động C/I/A, số lượng, khả năng liên kết, nơi lưu, cơ chế mã hóa, quyền đọc/sửa/xuất, masking và audit.

**Bước 5 — Xác định vòng đời.** Nêu mục đích kết thúc khi nào, phần nào cần giữ vì nghĩa vụ khác, xử lý backup/đích nhận, ngoại lệ hold và kiểm thử restore.

**Bước 6 — Phê duyệt và thực thi.** Cập nhật inventory, data map, record hợp đồng, policy và runbook; áp cấu hình, chạy kiểm tra; ghi phiên bản bằng chứng.

**Bước 7 — Rà soát.** Khi hợp đồng đổi, thêm nhà cung cấp, thay schema hoặc mở kênh chia sẻ mới, đánh giá lại hoạt động và cập nhật chính sách.

## 11. Ví dụ xuyên suốt: hợp đồng đặt hàng và đối tác giao vận

Một người mua đặt hàng trên nền tảng trực tuyến. Nền tảng sử dụng đối tác giao hàng để thực hiện việc chuyển hàng. Ngoài ra, nhóm sản phẩm muốn gửi dữ liệu cho hệ thống quảng cáo.

### 11.1. Luồng A — Giao đúng sản phẩm

Thông tin có thể cần:

- Mã đơn và trạng thái hợp lệ.
- Tên hoặc mã người nhận phù hợp với quy trình giao nhận.
- Địa chỉ đích, hướng dẫn giao hàng cần thiết.
- Cách liên lạc trong giai đoạn giao hàng, nếu không có phương án ít dữ liệu hơn.

Data owner xác nhận mục đích, còn custodian thiết kế API và giới hạn số đơn/đối tác. Không cần gửi lịch sử mua hàng nhiều năm hay token đăng nhập.

### 11.2. Luồng B — Giao dữ liệu cho đơn vị vận chuyển

Đây là quyết định **chia sẻ và phân công xử lý với một bên nhận**. Cần làm rõ vai trò pháp lý thực tế của đơn vị giao vận, thỏa thuận và căn cứ chia sẻ phù hợp; không mặc định mọi đối tác giao hàng đều có cùng tư cách pháp lý trong mọi tình huống.

Data map ghi:

- Sharing point và endpoint API.
- Danh tính dịch vụ đích và phạm vi vận đơn được giao.
- Trường được phép truyền, kênh truyền, audit.
- Subprocessors/bên nhận tiếp theo (nếu có).
- Thời hạn và trách nhiệm xử lý bản chính, log, backup và yêu cầu xóa tại đích.
- Đầu mối sự cố và quy trình ngừng tích hợp.

### 11.3. Luồng C — Quảng cáo theo lịch sử mua

Đội marketing muốn gửi toàn bộ lịch sử mua cho một đối tác để cá nhân hóa quảng cáo. Dù người mua có giao dịch hợp đồng với nền tảng, **mục đích quảng cáo cần được đánh giá độc lập**. Không thể suy ra nó là hoạt động cần thiết để giao một đơn.

Cần xem cơ chế pháp lý phù hợp, thông tin cho cá nhân, quyền/giới hạn áp dụng, trường tối thiểu và có thể thay thế bằng dữ liệu tổng hợp không. Chỉ triển khai khi đã đủ điều kiện và phê duyệt. Việc ký DPA với nhà cung cấp quảng cáo không tự giải quyết câu hỏi này.

### 11.4. So sánh ba luồng

| Quyết định | Giao hàng | Đối tác giao vận | Quảng cáo |
|---|---|---|---|
| Mục đích | Hoàn thành đơn | Thực hiện phần dịch vụ được giao | Tiếp thị hoặc phân tích riêng |
| Bên có dữ liệu | Người mua/người nhận | Dữ liệu từ hệ thống nguồn | Có thể cùng người mua |
| Trường cần | Địa chỉ, liên hệ cần thiết | Tối thiểu theo vận đơn được phân công | Cần đánh giá độc lập |
| Quan hệ hợp đồng | Với khách hàng | Với đơn vị cung cấp dịch vụ | Với nhà cung cấp quảng cáo |
| Câu hỏi pháp lý | Điều kiện nào cho thao tác xử lý này? | Có được chuyển cho bên nhận và theo vai trò nào? | Cơ chế xử lý nào cho mục đích mới? |
| Retention | Theo xử lý đơn và nghĩa vụ còn lại | Theo điều kiện được duyệt ở đích | Không kế thừa mặc định hạn giữ đơn hàng |
| Điểm kiểm soát | Form, API, database | Outbound API, log, đích nhận | SDK, batch, audience upload, báo cáo |

## 12. Contract context và retention

Hợp đồng thường có **ngày hiệu lực, ngày chấm dứt và nghĩa vụ tiếp tục sau chấm dứt**. Tuy nhiên, những mốc này không nhất thiết trùng với thời điểm phải xóa mọi dữ liệu.

Retention cần gắn với:

1. **Mục đích nghiệp vụ:** cần giữ dữ liệu cho hoạt động nào?
2. **Trigger:** tính từ khi tạo bản ghi, hoàn tất đơn, đóng ticket, chấm dứt dịch vụ hay một mốc khác?
3. **Nghĩa vụ giữ lại:** loại hồ sơ và căn cứ nào đòi hỏi tiếp tục lưu?
4. **Phạm vi trường:** còn cần toàn bộ payload hay chỉ chứng từ tối thiểu?
5. **Trạng thái xử lý:** active, archive hạn chế, hold, xóa/ẩn danh có kiểm chứng.
6. **Bản sao và nơi nhận:** primary store, cache, search, report, log, export, backup và bên thứ ba.

Ví dụ hợp đồng với khách hết hiệu lực ngày 30/11 không tự suy ra **mọi dữ liệu phải xóa ngay 30/11**; có thể còn nghĩa vụ lưu chứng từ được xác minh. Nhưng việc giữ chứng từ cũng không cho phép sử dụng địa chỉ và lịch sử mua hàng để quảng cáo vô thời hạn.

**Không lấy nhãn “Mật” làm công thức thời hạn.** Classification quyết định cách bảo vệ, còn retention quyết định giữ vì sao, bao lâu và kết thúc thế nào.

### 12.1. Những bản sao dễ bị quên

- **Log và traces:** middleware hoặc SaaS có thể ghi request body; cần giảm dữ liệu tại nguồn và lịch giữ riêng.
- **Cache và search index:** quyền truy cập và chính sách xóa của hệ thống chính không tự xóa bản phụ.
- **File export:** tệp CSV/PDF có thể tồn tại trong thư mục dùng chung sau khi API ngừng hoạt động.
- **Backup/snapshot:** một bản backup cũ có thể làm sống lại dữ liệu đã xóa sau restore.
- **Dev/test:** dữ liệu sao từ production có thể có nhãn nhạy cảm như nguồn và cần hạn xóa.
- **Subprocessor:** nhà cung cấp có thể chuyển dữ liệu cho bên thực hiện một phần dịch vụ; cần ghi đúng điều kiện và nghĩa vụ áp dụng.

Backup bất biến có thể cần quy trình riêng cho lịch hết hạn và tái áp lệnh xóa sau phục hồi; không tự coi backup được miễn mọi yêu cầu xóa. Quyết định xử lý ngoại lệ phải được rà soát theo pháp luật và hợp đồng.

## 13. Khi hợp đồng kết thúc: quy trình offboarding dữ liệu

Chấm dứt quan hệ hợp đồng thường tạo **nhiều thay đổi kỹ thuật**, không chỉ tắt API.

~~~mermaid
sequenceDiagram
    participant O as Data owner / Legal
    participant C as Custodian nguồn
    participant V as Nhà cung cấp / custodian đích
    participant G as Data catalog / evidence
    O->>C: Thông báo chấm dứt và phạm vi xử lý
    C->>G: Tra hợp đồng, điểm chia sẻ, bản sao
    C->>C: Dừng cấp dữ liệu mới, thu hồi quyền phù hợp
    O->>V: Chỉ dẫn xử lý/hoàn trả/xóa theo căn cứ
    V->>V: Xử lý bản chính, log, bản sao theo chính sách
    V-->>O: Kết quả và ngoại lệ có căn cứ
    C->>G: Ghi xác nhận, việc còn mở, hạn backup
    O->>G: Phê duyệt đóng quan hệ hoặc xử lý ngoại lệ
~~~

Quy trình chi tiết:

**1. Xác định phạm vi.** Xem phiên bản hợp đồng, mục đích, tài sản, nơi nhận, bản sao và bên nhận tiếp theo. Không chỉ xét hệ thống chính.

**2. Dừng chia sẻ mới.** Thu hồi token, quyền API, tài khoản dịch vụ, job đồng bộ hoặc tệp trao đổi; vẫn duy trì kênh quản trị cần thiết để giải quyết dữ liệu đã chuyển.

**3. Quyết định trả lại, xóa hoặc giữ hạn chế.** Phân biệt yêu cầu hợp đồng với nghĩa vụ pháp lý áp dụng. Nếu còn căn cứ giữ lại, ghi phạm vi, thời hạn và quyền truy cập hạn chế.

**4. Xử lý các bản sao.** Bao gồm log, cache, export, backup, test và hệ thống downstream trong phạm vi có thể và cần thực hiện theo nghĩa vụ áp dụng. Xác định lịch hết hạn backup và trách nhiệm sau restore.

**5. Thu thập bằng chứng.** Ghi ID yêu cầu, loại dữ liệu, thời điểm, hệ thống, kết quả, ngoại lệ và người xác nhận mà không sao chép lại nội dung cá nhân đã xóa.

**6. Kiểm chứng đóng.** Đối chiếu với data map; nếu còn hệ thống chưa xác nhận, giữ trạng thái “đang xử lý/ngoại lệ”, không đánh dấu hoàn tất sai.

**7. Rà soát trách nhiệm.** Ai tiếp nhận yêu cầu của cá nhân hoặc thông báo sự cố phát hiện sau khi hợp đồng kết thúc? Cần quy định được đầu mối và thời hạn hỗ trợ nếu còn nghĩa vụ.

### 13.1. Ngoại lệ bảo tồn (hold)

Một yêu cầu bảo tồn có căn cứ có thể làm tạm hoãn xóa **đúng phạm vi liên quan**. Hold phải có người duyệt, căn cứ, tài sản/nhóm trường, ngày rà soát, điều kiện giải tỏa và biện pháp hạn chế quyền. Không giữ toàn bộ dữ liệu của tất cả khách hàng chỉ vì có tranh chấp liên quan một giao dịch.

Khi hold kết thúc, đối chiếu các căn cứ còn hiệu lực; nếu đã quá hạn và không còn mục đích hợp lệ thì tiếp tục xử lý xóa, không tự tạo hạn giữ mới.

## 14. Ghi nhận contract context trong hệ thống

Mẫu YAML sau là **metadata minh họa cho data catalog/policy registry**, không phải cấu trúc YAML của bài học hay mẫu thỏa thuận pháp lý dùng để ký.

~~~yaml
contract_context_id: CC-DELIVERY-2026-01
contract_reference: controlled_contract_record
relationship_type: customer_order_and_vendor_delivery
jurisdictions_to_assess:
  - country_or_region_relevant_to_data_subject
  - country_or_region_relevant_to_processing
legal_review:
  status: approved_for_documented_scope
  decision_reference: legal_review_record
  reviewed_at: "2026-11-30"
activities:
  - activity_id: fulfill_shipment
    purpose: complete_customer_delivery
    data_owner: order_business
    source_asset: orders.delivery_contact
    fields:
      - shipment_ref
      - recipient_name
      - recipient_phone
      - shipping_address
    data_subject_categories:
      - customer_or_recipient
    classification:
      confidentiality: T2
      integrity: T2
      availability: T1
      scheme: internal_illustration
    sharing_points:
      - SP-DELIVERY-02
    permitted_recipients:
      - approved_delivery_service
    permitted_use: delivery_only
    minimization:
      rows: assigned_shipments_only
      fields: allowlist
      logs: no_contact_payload
      test_data: synthetic_preferred
    retention:
      policy_id: approved_delivery_retention
      trigger: approved_delivery_support_window_end
      expiration_action: delete_or_minimize
      exceptions: approved_hold_only
    downstream_handling:
      delete_request_tracking: required
      backup_rotation_review: required
      restore_revalidation: required
governance:
  approval_owner: order_data_owner
  custodian: order_platform
  privacy_contact_role: legal_privacy
  review_on:
    - purpose_change
    - new_data_field
    - new_recipient
    - new_subprocessor
    - retention_change
    - contract_termination
  evidence_reference: protected_evidence_index
~~~

Trong ví dụ, nhãn T2 và tên trường là giả định. Trạng thái **approved_for_documented_scope** chỉ nên được dùng nếu tổ chức thực sự có quyết định phê duyệt; một file khai báo như vậy không làm phát sinh phê duyệt pháp lý.

Trường **jurisdictions_to_assess** là danh sách khu vực cần kiểm tra, không có nghĩa chỉ cần hai vùng đó hoặc cứ đặt máy chủ ở đâu thì chỉ áp dụng luật ở đó. Việc xác định phạm vi của từng luật cần đánh giá thực tế.

### 14.1. Chính sách chia sẻ ở tầng kỹ thuật

Một đoạn pseudocode diễn đạt kết nối giữa contract context và data map:

~~~text
function shareDeliveryData(client, shipmentRef):
    context = loadContractContextFor("fulfill_shipment")
    policy = loadApprovedSharingPolicy("SP-DELIVERY-02")

    assert context.legalReviewIsValidForCurrentScope()
    assert context.purpose == policy.purpose
    assert policy.isActive()
    assert authorized(client, shipmentRef, policy)

    fields = intersect(context.allowedFields, policy.fieldAllowlist)
    payload = loadOnlyApprovedFields(shipmentRef, client.scope, fields)
    assert payload.hasNoUnexpectedFields()

    result = sendViaApprovedChannel(client, payload)
    recordMinimalAudit(
        contextId = context.id,
        sharingPointId = policy.id,
        clientRef = client.reference,
        shipmentRef = shipmentRef,
        policyVersion = policy.version,
        resultCode = result.code
    )
    return result
~~~

Đây là pseudocode học thuật. Trong ứng dụng thực tế còn phải xử lý lỗi, race condition, retry, idempotency, xác thực danh tính, quyền theo tenant, đối chiếu policy version, dừng khẩn cấp và hành vi bất thường. Một hàm có tên **legalReviewIsValidForCurrentScope** chỉ hữu ích nếu bên quản trị đã định nghĩa cách xác minh trạng thái và phê duyệt thực sự.

## 15. Tình huống thay đổi hợp đồng và tác động tới chính sách

Contract context không phải thông tin “ghi một lần rồi để đó”. Những thay đổi sau phải được chuyển đến người chịu trách nhiệm dữ liệu và hệ thống:

| Thay đổi | Cần xem xét |
|---|---|
| Bổ sung dịch vụ mới trong hợp đồng | Có mục đích mới và trường dữ liệu mới không? |
| Đối tác yêu cầu thêm quyền xuất | Có vượt phạm vi tối thiểu và quyền hiện tại không? |
| Thêm nhà thầu phụ | Điều kiện cho phép, vai trò, dữ liệu, khu vực, trách nhiệm xóa |
| Đổi nơi lưu hoặc hạ tầng | Data map, mã hóa, quyền, quy tắc chuyển dữ liệu |
| Thay thời hạn giữ | Căn cứ giữ lại, ảnh hưởng bản sao/backup và job xóa |
| Thay đổi tính chất dữ liệu | Classification, khả năng liên kết, thông báo liên quan |
| Mở mục đích quảng cáo/AI | Đánh giá điều kiện xử lý độc lập, sự cần thiết và phương án ít dữ liệu |
| Chấm dứt hợp đồng | Dừng chia sẻ mới, xử lý dữ liệu đã chuyển, xác minh kết quả |
| Sự cố hoặc thiếu kiểm soát | Nghĩa vụ thông báo, điều tra, khắc phục và bằng chứng |
| Thay đổi luật/quy định | Xem lại chính sách, hợp đồng, điều kiện và thời hạn áp dụng |

### 15.1. Xử lý xung đột giữa hợp đồng và chính sách

Giả sử hợp đồng ghi dữ liệu “được giữ không giới hạn để tối ưu dịch vụ”, trong khi mục đích xử lý thực tế chỉ cần dữ liệu giao vận tạm thời và yêu cầu pháp lý áp dụng đặt ra giới hạn.

Không triển khai retention vô hạn chỉ vì có câu đó. Data owner cùng Legal/Privacy cần đánh giá và sửa điều kiện trước khi custodian cập nhật hệ thống. Chỗ nào chưa có căn cứ rõ phải ghi khoảng trống và kiểm soát tạm theo quy trình phê duyệt.

Ngược lại, nếu có nghĩa vụ hợp lệ phải giữ một phần hồ sơ, không được xóa toàn bộ ngay khi hết hợp đồng chỉ để đạt KPI xóa. Cần giữ đúng trường và mục đích còn hiệu lực, hạn chế quyền và xóa khi căn cứ kết thúc.

## 16. Bằng chứng trách nhiệm giải trình

Có hợp đồng đã ký là **bằng chứng về thỏa thuận**, chưa đủ chứng minh hệ thống thực thi đúng.

Một bộ bằng chứng nên liên kết được:

1. **Mục đích:** service/processing activity và kết quả được yêu cầu.
2. **Điều kiện xử lý:** căn cứ đã được đánh giá, phạm vi pháp luật và quyết định phê duyệt.
3. **Dữ liệu:** trường, nhóm chủ thể, nhãn, data asset và data map.
4. **Người nhận:** danh tính đối tác, subprocessors nếu có, sharing point và vùng xử lý.
5. **Kiểm soát:** quyền thực tế, masking/redaction, mã hóa, log, giám sát và giới hạn export.
6. **Retention:** trigger, lịch, hold, bản sao, xử lý xóa và xác nhận từ bên nhận.
7. **Thay đổi:** lịch sử review khi schema, hợp đồng, mục đích hoặc luật thay đổi.
8. **Kiểm tra:** kết quả truy cập trái quyền, kiểm thử payload dư, kiểm thử restore và hoàn tất offboarding.

| Mục kiểm tra | Bằng chứng phù hợp | Điều chưa được chứng minh nếu chỉ có tài liệu |
|---|---|---|
| Chỉ chia sẻ trường tối thiểu | API schema đầu ra, test response, cấu hình allowlist | Điều khoản hợp đồng không chứng minh payload thực tế |
| Chỉ đối tác được phép truy cập | Danh sách credential, scope, test 403/deny, audit | Danh sách bên được duyệt không chứng minh đã chặn bên khác |
| Có retention ở đích | Policy có phiên bản, job kết quả, xác nhận bên nhận | Ghi “xóa sau hết hợp đồng” không chứng minh đã xóa |
| Có xử lý backup | Rotation, quyền restore, thử khôi phục và tái áp xóa | Có mã hóa không chứng minh dữ liệu hết hạn không sống lại |
| Có xử lý sự cố | Runbook, liên hệ, diễn tập và ticket minh họa | Có email đầu mối không bảo đảm quy trình hoạt động |
| Đã chấm dứt chia sẻ | Token bị thu hồi, job tắt, status data map, xác nhận xóa | Tắt webhook không giải quyết dữ liệu cũ |

Không ghi dữ liệu khách hàng thật vào bằng chứng xóa. Có thể ghi ID yêu cầu, policy version, mốc thời gian, hệ thống, số lượng và kết quả ở mức tối thiểu có kiểm soát.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Hướng xử lý |
|---|---|---|
| “Đã có hợp đồng nên được thu mọi thông tin” | Thu thập và chia sẻ vượt mục đích | Xác định từng hoạt động và đánh giá tính cần thiết |
| Dùng quy tắc hợp đồng của GDPR cho mọi thị trường | Kết luận không đúng pháp luật áp dụng | Ghi khu vực, quy định, người đánh giá và quyết định |
| Coi DPA là cơ sở cho dữ liệu nguồn | Bỏ qua điều kiện xử lý với người có dữ liệu | Tách legal basis khỏi điều khoản phân công trách nhiệm |
| Gọi đối tác nào cũng là processor | Che khuất quyền tự quyết mục đích thực tế | Đánh giá vai trò theo hoạt động và luật áp dụng |
| Dùng chung payload cho giao hàng, BI và quảng cáo | Trường dư lan rộng qua nhiều hệ thống | Schema và allowlist riêng theo mục đích |
| Ghi “Mật” nhưng API cho export toàn bảng | Nhãn không biến thành kiểm soát | Áp quyền theo bản ghi, giới hạn export, test |
| Hết hợp đồng là xóa mọi thứ lập tức | Có thể mất hồ sơ còn nghĩa vụ giữ hợp lệ | Tách trường, mục đích và retention |
| Hết hợp đồng chỉ tắt API | Bản cũ vẫn ở SaaS, log, backup | Offboarding bao gồm dữ liệu đã chuyển |
| Phụ lục không đề cập subprocessors | Không thấy nơi dữ liệu đi tiếp | Kiểm kê bên nhận và điều kiện thay đổi |
| Dữ liệu test coi là không nhạy cảm | Bản production bị lộ ở môi trường yếu | Ưu tiên dữ liệu giả lập, áp chính sách cho ngoại lệ |
| Không kiểm tra sau restore | Dữ liệu đã xóa quay lại | Thử phục hồi và tái áp trạng thái xóa |
| Không cập nhật khi đổi hợp đồng | Catalog và policy chạy theo điều kiện cũ | Trigger review theo phiên bản và hiệu lực |

## 18. Bài tập tình huống

### Tình huống A — Hợp đồng có điều khoản thu thập mọi dữ liệu

Ứng dụng giao hàng yêu cầu ảnh khuôn mặt, ngày sinh và lịch sử mua hàng trước khi cho đặt một món hàng thông thường. Điều khoản dịch vụ viết rằng tất cả thông tin này “cần cho việc thực hiện hợp đồng”.

**Câu hỏi:** Có đủ căn cứ để mặc định thu thập không?

**Gợi ý:** Không. Phải xác định nhu cầu và điều kiện pháp lý thực sự cho từng loại dữ liệu. Xem có cơ chế xác minh ít dữ liệu hơn không; nếu không có lý do hợp lệ, loại trường khỏi quy trình, API, log và bản sao. Câu chữ trong hợp đồng không tự chứng minh sự cần thiết khách quan.

### Tình huống B — DPA đã ký nhưng payload vượt phạm vi

Nền tảng đã ký phụ lục với đối tác giao vận. API lại gửi thêm lịch sử mua hàng và ghi chú nội bộ vì backend dùng trực tiếp entity khách hàng.

**Câu hỏi:** Hệ thống thiếu kiểm soát gì?

**Gợi ý:** Thiếu allowlist trường, kiểm thử payload, đánh giá lại mục đích và phạm vi chia sẻ. Cần xác định dữ liệu đã gửi, xử lý tại bên nhận theo quy trình, sửa API, cập nhật data map và bằng chứng. DPA không làm payload dư trở thành cần thiết.

### Tình huống C — Nhà cung cấp muốn dùng dữ liệu cho sản phẩm riêng

Một SaaS hỗ trợ khách hàng tự đề nghị dùng nội dung ticket để huấn luyện mô hình chung cho nhiều khách hàng của họ.

**Câu hỏi:** Có thể xem đó chỉ là tiếp tục xử lý theo hợp đồng hiện có không?

**Gợi ý:** Cần đánh giá mục đích mới, tư cách các bên theo hoạt động thực tế, cơ chế pháp lý, dữ liệu cần dùng, phương án giả lập/ẩn danh được kiểm chứng, retention và điều khoản cần cập nhật. Không tự mở rộng chỉ dẫn xử lý ban đầu.

### Tình huống D — Chấm dứt hợp đồng nhưng backup còn nguyên

Đối tác đã xóa dữ liệu khỏi database sau offboarding nhưng có backup cũ, không hỗ trợ xóa từng bản ghi.

**Câu hỏi:** Có thể xác nhận đã xử lý xong mọi dữ liệu không?

**Gợi ý:** Chưa đủ nếu không có thông tin về backup. Cần xem nghĩa vụ áp dụng, lịch hết hạn, giới hạn quyền, điều kiện restore và cơ chế tái áp xóa. Báo cáo nêu rõ phần hoàn tất, ngoại lệ và bằng chứng theo hệ thống.

### Tình huống E — Một hồ sơ, nhiều hạn giữ

Hệ thống giữ đơn hàng để giao hàng và giữ một phần chứng từ để đối soát theo nghĩa vụ đã xác minh. Nhóm kỹ thuật muốn dùng cùng một TTL cho cả bảng.

**Câu hỏi:** Điều gì cần thay đổi?

**Gợi ý:** Tách trường và mục đích, xác định trigger từng nhóm, có thể dùng archive hạn chế. Hết mục đích giao hàng thì giảm/xóa dữ liệu không còn cần, nhưng bảo tồn đúng phần thuộc nghĩa vụ khác. Custodian triển khai theo chính sách được phê duyệt.

### Tình huống F — Hợp đồng SaaS đổi nhà thầu phụ

Nhà cung cấp CRM chuyển một phần lưu trữ log sang đối tác mới tại vùng khác. Người quản lý sản phẩm cho rằng không cần làm gì vì hợp đồng chính không đổi.

**Câu hỏi:** Data map và hồ sơ trách nhiệm cần kiểm tra gì?

**Gợi ý:** Quyền sử dụng subprocessors, thông báo/phê duyệt theo điều kiện áp dụng, khu vực xử lý, loại dữ liệu trong log, classification, retention, quyền truy cập, phạm vi chuyển tiếp và đường xóa. Nếu cần, cập nhật thỏa thuận và kiểm soát kỹ thuật.

## 19. Checklist đánh giá contract context

- [ ] Xác định hợp đồng/quan hệ liên quan, các bên, phiên bản và ngày hiệu lực.
- [ ] Ghi rõ từng hoạt động xử lý và mục đích thay vì dùng mô tả chung.
- [ ] Xác minh phạm vi pháp luật áp dụng và điều kiện xử lý theo hoạt động.
- [ ] Phân biệt quan hệ với cá nhân, quan hệ nhà cung cấp và SLA nội bộ.
- [ ] Xác định vai trò thực tế của các bên, tránh chỉ dựa vào tên gọi trong hợp đồng.
- [ ] Đánh giá tính cần thiết của từng trường, bản ghi, kênh chia sẻ và thời gian lưu.
- [ ] Có Data owner, custodian, Legal/Privacy và đầu mối nhà cung cấp.
- [ ] Liên kết contract context tới data inventory, C/I/A, data map và sharing points.
- [ ] Xác định trường allowlist, quyền theo bản ghi/client, masking và kênh bảo vệ.
- [ ] Ghi điều kiện về nhà thầu phụ, sự cố, quyền của người có dữ liệu và hỗ trợ kiểm tra.
- [ ] Có trigger retention, thời hạn có căn cứ, xóa, ngoại lệ hold và phạm vi bản sao.
- [ ] Log, export, backup, restore, test và dữ liệu tại bên nhận được bao phủ.
- [ ] Có quy trình khi sửa đổi mục đích, nhà cung cấp, schema, region hoặc điều kiện giữ.
- [ ] Có offboarding bao gồm dữ liệu đã chia sẻ và kết quả xử lý từ bên nhận.
- [ ] Có bằng chứng cấu hình, kiểm thử, phê duyệt và lịch rà soát.

## 20. Tài liệu tham khảo để đối chiếu

Tài liệu dưới đây cung cấp khung pháp lý và hướng dẫn cụ thể. Khi sử dụng trong dự án, cần kiểm tra phạm vi áp dụng, nội dung đang có hiệu lực, quy định bổ sung và quyết định của người có thẩm quyền:

1. **Cổng văn bản Chính phủ Việt Nam:** [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160), ban hành 26/06/2025, hiệu lực 01/01/2026.
2. **Cổng văn bản Chính phủ Việt Nam:** [Nghị định số 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160), ban hành 31/12/2025, hiệu lực 01/01/2026, quy định chi tiết một số điều và biện pháp thi hành Luật Bảo vệ dữ liệu cá nhân.
3. **Liên minh châu Âu:** [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/ojv), đặc biệt các Điều 5, 6, 28 và 30 cho những trường hợp nằm trong phạm vi GDPR.
4. **European Data Protection Board:** [Guidelines 2/2019 về xử lý dữ liệu theo Điều 6(1)(b) GDPR khi cung cấp dịch vụ trực tuyến](https://www.edpb.europa.eu/documents/guideline/guidelines-22019-on-the-processing-of-personal-data-under-article-61b-gdpr-in_en), hướng dẫn về tính cần thiết khi thực hiện hợp đồng.

Không dùng tài liệu hướng dẫn hoặc mẫu điều khoản làm thay cho việc xem xét pháp lý của hoạt động cụ thể. Các thời hạn, nhãn T0–T3, danh tính hệ thống và chính sách minh họa trong bài chỉ có mục đích đào tạo.

---

**Điểm cần ghi nhớ:** **Contract context** giúp xác định mục đích, điều kiện pháp lý, các bên chịu trách nhiệm và những giới hạn cần thực thi trong hệ thống. Hợp đồng với cá nhân, hợp đồng với đơn vị xử lý và thỏa thuận vận hành giải quyết các câu hỏi khác nhau. Kết quả đánh giá phải đi vào **data inventory, classification, data map, minimization, masking, quyền truy cập, retention, xóa, log, backup và test**, kèm bằng chứng có thể kiểm tra. Một điều khoản được ký chỉ là điểm khởi đầu của trách nhiệm giải trình; kiểm soát trên dữ liệu thực tế mới chứng minh hoạt động đã được quản trị.
