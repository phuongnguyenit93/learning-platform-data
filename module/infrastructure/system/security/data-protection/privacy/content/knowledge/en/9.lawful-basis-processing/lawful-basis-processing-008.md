# Khi nào cần đánh giá cơ sở xử lý

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **cơ sở xử lý dữ liệu cá nhân** là gì, vì sao phải đánh giá cho từng hoạt động xử lý và tại sao việc có dữ liệu trong hệ thống chưa đồng nghĩa với được phép sử dụng dữ liệu đó.
2. Xác định **thời điểm cần đánh giá lần đầu**: trước khi thu thập, sử dụng, chia sẻ, lưu giữ hoặc tạo dữ liệu suy luận vì một mục đích xác định.
3. Nhận diện các **tình huống buộc phải rà soát lại**, như thay đổi mục đích, thêm dữ liệu nhạy cảm, triển khai mô hình AI, đổi đối tác, kéo dài thời hạn lưu hoặc xuất hiện quyền/yêu cầu mới của chủ thể dữ liệu.
4. Phân biệt cơ sở xử lý với **mục đích xử lý, sự đồng ý, tính cần thiết, tính tương thích, minh bạch, nghĩa vụ bảo mật và đánh giá tác động quyền riêng tư**.
5. Sử dụng một quy trình ra quyết định và bộ hồ sơ tối thiểu để giải trình **ai xử lý dữ liệu nào, để làm gì, theo điều kiện nào, trong bao lâu và khi nào cần đánh giá lại**.
6. Biết khi nào phải chuyển vấn đề sang bộ phận phụ trách privacy, pháp chế hoặc tuân thủ thay vì tự phỏng đoán quy định.

> **Thông điệp chính:** Hãy xác định và kiểm tra cơ sở xử lý **trước khi bắt đầu hoạt động xử lý**, sau đó **đánh giá lại khi điều kiện hoặc mục đích thay đổi**. Không nên chỉ hỏi người dùng đồng ý một lần rồi coi mọi việc sử dụng dữ liệu trong tương lai đều đã được cho phép.

**Phạm vi bài học:** Các thuật ngữ về cơ sở xử lý được dùng để giải thích phương pháp quản trị quyền riêng tư. Từng hệ thống pháp luật có **các căn cứ, điều kiện, ngoại lệ, yêu cầu chứng minh và quy định riêng**. Ví dụ về các cơ sở quen thuộc trong một số khung pháp luật, đặc biệt là GDPR, **không phải danh sách áp dụng mặc định cho mọi tổ chức tại Việt Nam hay mọi quốc gia**. Trước khi triển khai, phải đối chiếu quy định hiện hành áp dụng cho tổ chức, hoạt động và người có dữ liệu.

## 2. Cơ sở xử lý là gì?

### 2.1. Câu hỏi pháp lý đứng sau một thao tác kỹ thuật

**Cơ sở xử lý (lawful basis / legal ground for processing)** là điều kiện hoặc căn cứ pháp lý phù hợp cho phép một chủ thể tiến hành hoạt động xử lý dữ liệu cá nhân trong một hoàn cảnh xác định, theo hệ thống quy định áp dụng.

Ví dụ, các câu lệnh kỹ thuật sau đều có thể xử lý dữ liệu cá nhân:

- Lưu email người dùng khi đăng ký.
- Truy vấn hồ sơ để giao một đơn hàng.
- Gửi số điện thoại cho đơn vị vận chuyển.
- Phân tích lịch sử tương tác để tạo điểm dự đoán.
- Gửi thông tin sức khỏe cho một đơn vị khác.
- Giữ lại hồ sơ sau khi tài khoản đã đóng.
- Xóa hoặc hạn chế sử dụng dữ liệu theo yêu cầu hợp lệ.

Câu lệnh SQL hay API không tự cho biết hoạt động có được phép hay không. Muốn trả lời phải biết **mục đích, loại dữ liệu, vai trò các bên, nguồn dữ liệu, người bị ảnh hưởng, thời điểm, điều kiện pháp lý và cách thức thực hiện**.

### 2.2. Cơ sở xử lý khác mục đích xử lý

- **Mục đích** trả lời: “Chúng ta xử lý dữ liệu để đạt kết quả gì?”
- **Cơ sở xử lý** trả lời: “Theo điều kiện pháp lý nào, hoạt động xử lý phục vụ mục đích đó được phép diễn ra?”
- **Tính cần thiết/tối thiểu hóa** trả lời: “Cần bao nhiêu dữ liệu và phải thực hiện thao tác nào để đạt mục đích?”
- **Minh bạch** trả lời: “Cá nhân có được thông tin thích hợp về việc xử lý không?”
- **Bảo mật** trả lời: “Dữ liệu được bảo vệ trước các rủi ro truy cập hoặc sử dụng không được phép như thế nào?”
- **Quyền của chủ thể dữ liệu** trả lời: “Cá nhân có các quyền gì đối với hoạt động và dữ liệu này, và tổ chức hỗ trợ họ ra sao?”

Những câu hỏi trên **bổ sung cho nhau**. Chứng minh được một căn cứ xử lý không tự xóa bỏ nghĩa vụ giới hạn mục đích, tối thiểu hóa, minh bạch, bảo mật, lưu giữ có thời hạn và hỗ trợ quyền của cá nhân.

### 2.3. Ví dụ đơn hàng

Một khách đặt đơn giao hàng tại nhà. Để hoàn thành đơn, hệ thống cần thông tin người nhận và địa chỉ. Đội sản phẩm cần xác định căn cứ xử lý phù hợp với giao dịch và quy định áp dụng. Tuy nhiên, ngay cả khi việc xử lý phục vụ đơn hàng được phép, điều đó **không tự cho phép**:

- Thu thêm bản chụp giấy tờ nếu không cần cho chức năng hoặc nghĩa vụ xác định.
- Gửi lịch sử mua sắm nhiều năm cho nhà vận chuyển.
- Dùng địa chỉ giao hàng để lập hồ sơ sở thích cho quảng cáo mà chưa đánh giá mục đích và điều kiện riêng.
- Giữ toàn bộ thông tin không thời hạn “để tiện về sau”.

Vì vậy, **đánh giá cơ sở xử lý không phải thao tác đánh dấu một ô “hợp pháp” cho toàn bộ cơ sở dữ liệu**. Nó phải gắn với hoạt động thực tế và giới hạn phù hợp.

## 3. Khi nào phải đánh giá cơ sở xử lý lần đầu?

### 3.1. Trước khi triển khai xử lý dữ liệu cá nhân

Nguyên tắc vận hành là **đánh giá trước khi thu thập hoặc bắt đầu hoạt động xử lý**. Với một chức năng mới, việc đánh giá phải diễn ra trong khâu xác định yêu cầu hoặc thiết kế, không chờ đến lúc phát hành rồi mới bổ sung văn bản.

Nên xác định sớm:

1. **Ai** là cá nhân có dữ liệu và tổ chức/bên nào quyết định mục đích.
2. **Mục đích cụ thể** của việc xử lý.
3. **Loại dữ liệu và nguồn**: dữ liệu người dùng nhập, dữ liệu hệ thống tạo, dữ liệu nhận từ bên thứ ba hoặc dữ liệu suy luận.
4. **Thao tác**: thu, ghi, lưu, phân tích, kết hợp, chia sẻ, xóa hoặc quyết định dựa trên dữ liệu.
5. **Điều kiện pháp lý** áp dụng đối với hoạt động đó, bao gồm những điều kiện bổ sung nếu có.
6. **Giới hạn và kiểm soát**: mức cần thiết, thông báo, lựa chọn/quyền, người nhận, thời hạn, bảo mật và khả năng chứng minh.

### 3.2. Không chỉ lúc người dùng nhập biểu mẫu

Một tổ chức có thể xử lý dữ liệu cá nhân **mà không mở biểu mẫu mới**:

- SDK tự nhận IP, mã thiết bị hoặc sự kiện sử dụng.
- Hệ thống tạo nhãn sở thích, điểm dự đoán hoặc vector embedding.
- Một bảng được nối với dữ liệu từ đối tác.
- Dữ liệu vận hành được chuyển sang kho phân tích.
- Nhân viên tải danh sách khách hàng ra file.
- Dữ liệu được giữ lại sau khi mục đích ban đầu đã kết thúc.

Các hoạt động này cũng cần được xem xét về mục đích và căn cứ xử lý, không thể mặc định rằng “dữ liệu đã có nên không cần đánh giá”.

### 3.3. Điểm kiểm tra trước khi mở rộng tính năng

| Giai đoạn | Thời điểm thích hợp | Đầu ra cần có |
| --- | --- | --- |
| Hình thành yêu cầu | Khi ý tưởng có hoạt động xử lý dữ liệu cá nhân | Mô tả mục đích, người bị ảnh hưởng, dữ liệu cần |
| Thiết kế | Trước khi chốt biểu mẫu, schema, SDK, mô hình hoặc tích hợp | Đánh giá căn cứ/điều kiện xử lý, biện pháp giảm dữ liệu |
| Trước phát hành | Trước khi dữ liệu thật được xử lý hoặc gửi bên nhận mới | Xác nhận luồng thực tế đúng hồ sơ đã duyệt |
| Vận hành | Khi mục đích, dữ liệu, người nhận hoặc rủi ro thay đổi | Đánh giá lại và cập nhật chính sách/kiểm soát |
| Ngừng chức năng | Khi không còn mục đích hoặc điều kiện xử lý | Dừng thu/sử dụng, quản lý lưu giữ, xóa hoặc hạn chế |

**Cơ sở xử lý phải được xác định trên cơ sở hoạt động thực tế**. Không nên chọn một căn cứ pháp lý trước rồi cố viết lại mô tả tính năng để khớp với căn cứ đó.

## 4. Những tình huống cần đánh giá lại

Một căn cứ đã được xem xét tại thời điểm ban đầu không phải giấy phép không giới hạn thời gian và phạm vi. Cần **kích hoạt rà soát** khi điều kiện xử lý thay đổi đủ để có thể ảnh hưởng tới kết luận trước đó.

| Sự kiện thay đổi | Vì sao cần đánh giá lại? | Ví dụ |
| --- | --- | --- |
| **Mục đích mới** | Căn cứ phù hợp với mục đích cũ chưa chắc phù hợp mục đích mới | Từ hỗ trợ đơn hàng sang quảng cáo nhắm mục tiêu |
| **Dùng tiếp dữ liệu cho phân tích hoặc nghiên cứu** | Mục đích, kỳ vọng và điều kiện sử dụng tiếp có thể khác | Dùng tin nhắn hỗ trợ để huấn luyện bộ phân loại |
| **Thu thêm loại dữ liệu** | Loại thông tin mới có thể làm tăng yêu cầu hoặc tác động | Thêm ảnh giấy tờ, vị trí chính xác, dữ liệu sức khỏe |
| **Xử lý dữ liệu đặc biệt nhạy cảm** | Có thể có điều kiện pháp lý bổ sung ngoài căn cứ chung | Dùng sinh trắc để nhận diện |
| **Nhóm người dùng mới** | Trẻ em, người lao động hoặc người ở quan hệ phụ thuộc có yêu cầu khác | Mở ứng dụng cho học sinh nhỏ tuổi |
| **Dự đoán, lập hồ sơ, quyết định tự động** | Đầu ra và tác động không còn giống xử lý dữ liệu nguồn | Điểm “nguy cơ bỏ học” từ hành vi sử dụng |
| **Đối tác/nhà cung cấp mới** | Xuất hiện bên nhận và khả năng dùng lại dữ liệu | Chuyển sự kiện sang SDK quảng cáo |
| **Chuyển dữ liệu hoặc thay đổi nơi xử lý** | Quy định về bên nhận, địa điểm, chuyển dữ liệu có thể phát sinh | Đổi khu vực lưu/nhà thầu xử lý |
| **Thêm nguồn dữ liệu/kết hợp hồ sơ** | Khả năng nhận diện và mục đích suy luận thay đổi | Ghép dữ liệu đơn hàng với dữ liệu vị trí |
| **Kéo dài thời hạn lưu** | Căn cứ giữ một phần dữ liệu có thể đã kết thúc | Giữ log khách hàng từ vài tuần thành nhiều năm |
| **Đổi cách xác minh hoặc quản lý đồng ý** | Điều kiện cho phép xử lý có thể không còn được đáp ứng | Bỏ bước xác minh tư cách đại diện của trẻ |
| **Cá nhân thay đổi lựa chọn hoặc thực hiện quyền** | Phải xem hoạt động nào được tiếp tục, ngừng hoặc hạn chế | Người dùng rút lại đồng ý cho một mục đích |
| **Thay đổi quy định hoặc nghĩa vụ liên quan** | Các điều kiện áp dụng có thể đổi theo thời gian | Quy định mới đối với loại dữ liệu/sản phẩm |
| **Đóng dịch vụ, hết hợp đồng hoặc chuyển giao nghiệp vụ** | Cơ sở cho một số hoạt động ban đầu có thể không còn | Đóng tài khoản nhưng giữ hồ sơ cho mục đích khác |
| **Phát hiện hoạt động thu ngoài dự kiến** | Luồng thực tế khác mô tả đã được duyệt | Gateway log nguyên payload chứa dữ liệu nhạy cảm |

Một thay đổi nhỏ về giao diện không nhất thiết đòi một cuộc đánh giá pháp lý đầy đủ nếu dữ liệu, mục đích, điều kiện và rủi ro không thay đổi. Nhưng phải có **cơ chế sàng lọc thay đổi** để xác định khi nào cần rà soát sâu, thay vì để nhóm kỹ thuật tự bỏ qua.

## 5. Ví dụ về các loại cơ sở xử lý trong một số khung pháp luật

Không tồn tại một **danh sách căn cứ duy nhất áp dụng cho mọi quốc gia**. Để hiểu cách phân biệt, có thể tham khảo những cơ sở thường được nhắc tới trong khuôn khổ **GDPR của Liên minh châu Âu**. Đây chỉ là ví dụ học thuật về cách tư duy; cần kiểm tra văn bản hiện hành và phạm vi áp dụng trong tình huống cụ thể.

| Ví dụ cơ sở theo cấu trúc GDPR | Ý nghĩa khái quát | Câu hỏi đánh giá |
| --- | --- | --- |
| **Sự đồng ý (consent)** | Xử lý theo sự đồng ý đáp ứng điều kiện của cá nhân có quyền quyết định | Sự đồng ý có tự nguyện, cụ thể, được thông tin và có thể rút lại theo yêu cầu không? |
| **Cần thiết để thực hiện hợp đồng** | Xử lý thực sự cần cho hợp đồng với cá nhân hoặc bước trước hợp đồng theo yêu cầu của họ | Nếu không xử lý dữ liệu này, có thể thực hiện nghĩa vụ hợp đồng cụ thể không? |
| **Tuân thủ nghĩa vụ pháp lý** | Xử lý cần để thực hiện nghĩa vụ pháp lý áp dụng cho tổ chức | Nghĩa vụ đến từ quy định nào, yêu cầu trường nào và giữ trong bao lâu? |
| **Bảo vệ lợi ích sống còn** | Xử lý cần để bảo vệ tính mạng/lợi ích sống còn của cá nhân trong hoàn cảnh thích hợp | Có tình huống nghiêm trọng và thực sự cần xử lý như vậy không? |
| **Nhiệm vụ vì lợi ích công/quyền hạn công** | Xử lý cần cho nhiệm vụ công hoặc thực thi thẩm quyền được giao | Có nhiệm vụ/thẩm quyền hợp lệ và giới hạn pháp luật rõ ràng không? |
| **Lợi ích chính đáng (legitimate interests)** | Cân nhắc lợi ích hợp lệ, mức cần thiết và quyền/lợi ích của cá nhân theo điều kiện áp dụng | Có thể chứng minh nhu cầu, tính cần thiết và cân bằng quyền hay không? Có giới hạn chủ thể được viện dẫn không? |

**Điểm cần nhớ:** Cấu trúc trên thuộc một khuôn khổ pháp lý cụ thể. Ở nơi khác, cơ chế xử lý hợp pháp, trường hợp không cần đồng ý hoặc nghĩa vụ chứng minh có thể được xây dựng khác. Không tự gắn nhãn `legitimate_interests`, `contract` hay `consent` rồi coi hệ thống đã đáp ứng luật tại nơi xử lý.

### 5.1. Sự đồng ý là một cơ sở, không phải câu trả lời mặc định cho tất cả

Trong tình huống mà pháp luật yêu cầu sự đồng ý, phải xem xét phạm vi, thông tin, cách thu thập, tính tự nguyện, tư cách của người đồng ý và cơ chế rút lại. Ngược lại, có những hoạt động thuộc điều kiện/căn cứ xử lý khác theo quy định áp dụng; không nên ép mọi xử lý phải dùng một ô checkbox nếu điều này gây sai lệch cách giải thích cho người dùng.

### 5.2. Không suy luận căn cứ từ nhãn nội bộ

Các mục như “đồng ý mặc định”, “cần cho vận hành”, “lợi ích kinh doanh”, “tuân thủ quy trình công ty” hoặc “phục vụ khách hàng” **không tự là cơ sở pháp lý hợp lệ**. Phải có sự đối chiếu giữa hoạt động thực tế và điều kiện mà luật áp dụng quy định.

## 6. Quy trình ra quyết định: Đánh giá trước, rà soát khi thay đổi

### 6.1. Luồng đánh giá tổng quát

```mermaid
flowchart TD
    A["Có hoạt động xử lý dữ liệu cá nhân dự kiến hoặc thay đổi?"] --> B["Mô tả mục đích, dữ liệu, nguồn, thao tác và người bị ảnh hưởng"]
    B --> C["Xác định pháp luật, vai trò các bên và điều kiện áp dụng"]
    C --> D["Đánh giá cơ sở xử lý phù hợp cho hoạt động"]
    D --> E{"Có điều kiện bổ sung hoặc rủi ro đáng kể?"}
    E -- "Có" --> F["Rà soát dữ liệu đặc thù, trẻ em, chia sẻ, PIA/DPIA, quyền và bảo vệ"]
    E -- "Không" --> G["Rà soát tính cần thiết, minh bạch, lưu giữ và quyền"]
    F --> H{"Đã đáp ứng đầy đủ điều kiện?"}
    G --> H
    H -- "Không / chưa rõ" --> I["Điều chỉnh hoặc tạm dừng, chuyển người có trách nhiệm rà soát"]
    H -- "Có" --> J["Ghi nhận, phê duyệt và triển khai có kiểm soát"]
    J --> K["Giám sát thay đổi, yêu cầu quyền và thời hạn"]
    K --> L{"Có thay đổi ảnh hưởng kết luận?"}
    L -- "Có" --> B
    L -- "Không" --> K
```

Sơ đồ là **khung quản trị**; không thay thế việc xác định căn cứ hợp lệ theo một văn bản pháp luật cụ thể.

### 6.2. Bảy bước thực hành

1. **Nhận diện hoạt động:** Không chỉ ghi tên tính năng; ghi dữ liệu nào được lấy, biến đổi, sử dụng và chuyển đi.
2. **Xác định mục đích:** Mục đích phải đủ cụ thể để kiểm tra tính cần thiết và sự tương thích.
3. **Xác định luật và vai trò:** Tổ chức hoạt động ở đâu, dữ liệu của ai, bên nào quyết định mục đích, bên nào xử lý theo hướng dẫn?
4. **Xem xét căn cứ và điều kiện:** Đánh giá vì sao căn cứ được viện dẫn phù hợp với hoạt động; nếu dữ liệu/đối tượng có yêu cầu bổ sung thì đánh giá riêng.
5. **Giảm phạm vi:** Chỉ xử lý những trường, nguồn, đối tượng, thời hạn và bên nhận thật sự cần.
6. **Thiết kế quyền, minh bạch và bảo vệ:** Cung cấp thông tin, quản lý lựa chọn, phân quyền, bảo mật và quy trình lưu/xóa phù hợp.
7. **Ghi nhận và theo dõi:** Lưu kết luận, người phê duyệt, bằng chứng, điều kiện và các sự kiện kích hoạt rà soát lại.

Không nên chọn một căn cứ chỉ vì nó **thuận tiện nhất cho sản phẩm**. Nếu chưa chắc chắn, chuyển vấn đề sang bộ phận có trách nhiệm thay vì tự suy đoán hoặc triển khai “tạm” với dữ liệu thật.

## 7. Khi mục đích mới xuất hiện

### 7.1. Một tập dữ liệu có thể phục vụ nhiều mục đích khác nhau

Giả sử dịch vụ học tập thu email để tạo tài khoản và gửi thông báo khóa đã đăng ký. Sau đó nhóm tăng trưởng muốn dùng email để quảng cáo sản phẩm của đối tác.

Đây không chỉ là thay đổi code gửi email; **mục đích sử dụng dữ liệu đã thay đổi**. Cần đánh giá:

- Mục đích mới có liên hệ thế nào với mục đích ban đầu?
- Người dùng có được thông tin và có thể dự đoán hợp lý việc sử dụng tiếp không?
- Cơ sở xử lý/điều kiện nào áp dụng cho mục đích mới?
- Nếu cần đồng ý hoặc lựa chọn riêng, hệ thống có quản lý được không?
- Ai sẽ nhận dữ liệu, có dùng cho mục đích riêng hoặc chia sẻ tiếp không?
- Có cách đạt mục đích mà không xuất danh sách mức cá nhân không?

**Không tự động dùng lại kết luận cũ.** Việc xử lý tài khoản có thể được đánh giá phù hợp nhưng không chứng minh quyền sử dụng email cho quảng cáo của đối tác.

### 7.2. Đánh giá tính tương thích của xử lý tiếp

Một số khung pháp luật yêu cầu xem **tính tương thích giữa mục đích ban đầu và mục đích tiếp theo**, hoặc quy định các điều kiện riêng cho xử lý tiếp.

Những yếu tố quan trọng thường gồm mối liên hệ hai mục đích, bối cảnh thu thập, kỳ vọng của cá nhân, bản chất dữ liệu, hậu quả và biện pháp bảo vệ. **Đánh giá tương thích không tự thay thế việc xác định các điều kiện pháp lý khác**. Không thể kết luận “mới nhưng có lợi cho người dùng” là đủ.

### 7.3. Khi chỉ thay phương tiện kỹ thuật

Chuyển database sang dịch vụ mới để tiếp tục cùng mục đích chưa chắc là một mục đích mới. Tuy nhiên, cần kiểm tra các yếu tố có thể thay đổi điều kiện xử lý: nhà cung cấp, khu vực lưu, quyền truy cập, dữ liệu log mới, thời hạn và việc nhà cung cấp có sử dụng cho mục đích riêng hay không.

**Không đánh giá lại tên mục đích một cách hình thức; đánh giá sự thay đổi thực tế của dữ liệu và rủi ro.**

## 8. Khi thêm dữ liệu mới hoặc tăng mức độ nhạy cảm

### 8.1. Dữ liệu cần thiết cho chức năng không phải luôn là mọi dữ liệu có thể thu

Ứng dụng chỉ cần số liệu tổng hợp để đo lượng học viên hoàn tất bài nhưng lại đề xuất thu ngày sinh, vị trí GPS và nội dung tin nhắn để “phân tích sâu hơn”. Khi thêm các trường đó, phải đánh giá mục đích và điều kiện riêng **trước khi bật thu**, không chờ dữ liệu đã nằm trong kho.

Một cơ sở xử lý phù hợp với địa chỉ giao hàng **không mặc nhiên** phù hợp với thông tin sức khỏe hay sinh trắc được thêm sau.

### 8.2. Dữ liệu nhạy cảm hoặc được bảo vệ đặc biệt

Một số loại dữ liệu có thể chịu điều kiện nghiêm ngặt hơn tùy pháp luật, ví dụ thông tin sức khỏe, sinh trắc dùng để nhận dạng, dữ liệu di truyền, tín ngưỡng, đời sống riêng tư, dữ liệu trẻ em hoặc hồ sơ có thể gây ảnh hưởng lớn.

**Trong khuôn khổ GDPR**, một số “loại dữ liệu cá nhân đặc biệt” có cơ chế điều kiện riêng ngoài việc xác định căn cứ xử lý thông thường; dữ liệu về án tích cũng chịu quy tắc riêng. Các phân loại cụ thể **không nên sao chép nguyên sang hệ thống pháp luật khác**.

Khi xuất hiện dữ liệu có mức tác động cao, nhóm cần:

1. Phân loại dữ liệu theo quy định và chính sách áp dụng.
2. Xác định căn cứ chung và điều kiện bổ sung nếu pháp luật yêu cầu.
3. Chứng minh tính cần thiết; xem có thể dùng kết quả xác minh hoặc dữ liệu ít chi tiết hơn không.
4. Rà soát ai được xem, dùng để làm gì, thời hạn, nhà cung cấp và khả năng suy luận.
5. Xem có cần đánh giá tác động quyền riêng tư, biện pháp bảo vệ nâng cao hoặc tham vấn bộ phận chuyên trách không.

### 8.3. Dữ liệu “không nhạy cảm” vẫn có thể gây hại khi kết hợp

Một mốc thời gian truy cập, vị trí thường lui tới hoặc lịch sử xem nội dung có thể giúp suy luận thông tin rất riêng tư. Khi **kết hợp nguồn** hoặc tạo **dữ liệu dẫn xuất**, tổ chức cần xem liệu bản chất và tác động của hoạt động đã thay đổi đủ để rà soát lại căn cứ/điều kiện xử lý hay chưa.

## 9. Khi xử lý dữ liệu của trẻ em hoặc người dễ bị tổn thương

### 9.1. Độ tuổi và quyền đại diện

Dịch vụ ban đầu thiết kế cho người trưởng thành nhưng sau đó mở cho học sinh nhỏ tuổi cần rà soát lại cả **đối tượng dữ liệu, thông báo, căn cứ xử lý, sự đồng ý khi áp dụng, quyền đại diện và biện pháp bảo vệ**.

Không tồn tại một mốc tuổi duy nhất áp dụng cho mọi dịch vụ và quốc gia. Quyền tự quyết của trẻ, vai trò cha mẹ/người giám hộ và yêu cầu xác minh có thể thay đổi theo tuổi, loại xử lý và chế độ pháp lý.

Một checkbox “phụ huynh đồng ý” không mặc nhiên đủ cho mọi hoạt động, đặc biệt khi dữ liệu được dùng để theo dõi liên tục, tạo hồ sơ nhạy cảm hoặc chia sẻ cho bên ngoài.

### 9.2. Chênh lệch quyền lực và tính tự nguyện

Trong quan hệ lao động, giáo dục, y tế hoặc dịch vụ thiết yếu, một người có thể khó từ chối yêu cầu cung cấp dữ liệu. Điều này cần được xem xét nghiêm túc **nếu tổ chức dự định dựa vào sự đồng ý** hoặc bất kỳ cơ chế nào cần lựa chọn thực chất.

Ví dụ nhân viên buộc phải chấp thuận sử dụng hình ảnh khuôn mặt cho một tính năng phụ trợ để được tiếp tục làm việc có thể đặt ra vấn đề về tính tự nguyện và phương án thay thế. Cần xem xét điều kiện pháp lý áp dụng, mục đích, tính cần thiết và giải pháp ít xâm lấn hơn.

### 9.3. Không biến bảo vệ thành giám sát không giới hạn

Một tính năng an toàn cho trẻ có thể cần xử lý vị trí trong tình huống phù hợp, nhưng không vì mục đích “bảo vệ” mà tự động được thu lịch sử GPS chi tiết mọi lúc. **Căn cứ, mục đích, tính tương xứng và tác động thực tế** vẫn phải được xem xét.

## 10. Khi bổ sung đối tác, công cụ phân tích hoặc chuyển nơi xử lý

### 10.1. Chia sẻ không phải bước kỹ thuật trung lập

Nhà vận chuyển, dịch vụ gửi email, công cụ đo lỗi, nhà cung cấp phân tích hoặc nền tảng AI có thể nhận các trường dữ liệu khác nhau. Khi có bên nhận mới, cần rà soát:

| Câu hỏi | Vì sao liên quan cơ sở xử lý? |
| --- | --- |
| Bên nhận xử lý cho mục đích nào? | Có thể là mục đích đã duyệt hoặc mục đích riêng của bên nhận |
| Vai trò các bên là gì? | Trách nhiệm xác định mục đích, hướng dẫn xử lý và nghĩa vụ pháp lý có thể khác |
| Trường nào thật sự cần được chuyển? | Chia sẻ quá mức không được biện minh chỉ vì đối tác có thể nhận |
| Bên nhận có dùng lại, kết hợp hoặc chia sẻ tiếp không? | Có thể xuất hiện hoạt động xử lý và điều kiện mới |
| Dữ liệu ở đâu, ai truy cập từ xa? | Có thể phát sinh quy định riêng về chuyển hoặc truy cập dữ liệu |
| Có cách đáp ứng quyền và xóa khi hết mục đích không? | Điều kiện xử lý và vòng đời phải được thực hiện trên thực tế |

**Hợp đồng bảo mật hoặc mã hóa kết nối không phải căn cứ pháp lý tự động cho mọi việc chuyển dữ liệu.** Chúng là biện pháp quản trị/bảo vệ cần phối hợp với đánh giá mục đích và căn cứ.

### 10.2. Dữ liệu đi qua SDK ngay cả khi người dùng chưa gửi biểu mẫu

Một SDK có thể xử lý IP, mã phiên, sự kiện hành vi hoặc dữ liệu kỹ thuật từ khi ứng dụng mở. Khi bật SDK hoặc thay cấu hình, phải kiểm kê **luồng dữ liệu thật**, mục đích, bên nhận và điều kiện xử lý phù hợp.

Không mặc định SDK nào cũng thu mọi loại dữ liệu. Cần kiểm tra phiên bản, cấu hình, quyền thiết bị, log, metadata và dữ liệu gửi đi thực tế.

### 10.3. Chuyển dữ liệu xuyên biên giới có thể tạo nghĩa vụ riêng

Ngay cả khi cơ sở cho mục đích xử lý vẫn còn phù hợp, **chuyển dữ liệu sang khu vực hoặc bên nhận mới** có thể cần đánh giá các điều kiện chuyển dữ liệu, hợp đồng và biện pháp bảo vệ độc lập theo pháp luật áp dụng. Không nên gộp “đã có cơ sở xử lý” với “mọi việc chuyển dữ liệu đều được phép”.

## 11. Khi tạo điểm số, hồ sơ suy luận hoặc ra quyết định từ dữ liệu

### 11.1. Dữ liệu phát sinh cũng là một phần hoạt động xử lý

Một hệ thống có thể có dữ liệu gốc như lịch sử học, giờ đăng nhập và kết quả bài làm. Sau đó hệ thống tạo:

- Điểm “nguy cơ bỏ học”.
- Nhãn “ít tập trung”.
- Dự đoán nhu cầu hỗ trợ.
- Danh sách ưu tiên tiếp cận dịch vụ.
- Vector embedding từ nội dung hội thoại.

Những đầu ra này có thể vẫn là **dữ liệu cá nhân** nếu gắn hoặc có thể liên hệ với một cá nhân. Việc tạo và sử dụng chúng cần mục đích và điều kiện xử lý phù hợp, không thể suy rằng “hệ thống tự tính nên không thu thập thêm”.

### 11.2. Khi nào phải nâng mức đánh giá?

Đặc biệt nên rà soát trước khi:

1. Kết hợp nhiều nguồn làm tăng khả năng nhận diện hoặc tiết lộ đặc điểm riêng tư.
2. Tạo nhãn nhạy cảm hoặc điểm dự đoán có thể bị hiểu thành kết luận chắc chắn.
3. Dùng điểm để phân bổ quyền lợi, hạn chế cơ hội hoặc đưa ra quyết định có ảnh hưởng đáng kể.
4. Huấn luyện hoặc triển khai mô hình với dữ liệu cá nhân ngoài mục đích ban đầu.
5. Chuyển dữ liệu cho nhà cung cấp mô hình có thể giữ log, huấn luyện lại hoặc sử dụng cho mục đích riêng.
6. Mở rộng xử lý cho trẻ em hoặc nhóm người có nguy cơ bị tác động không cân xứng.

### 11.3. Không áp dụng cơ sở cho dữ liệu gốc một cách máy móc

Ví dụ các sự kiện học tập được lưu để hiển thị tiến độ. Việc tạo hồ sơ dự đoán năng lực để phân loại học sinh là hoạt động **có mục đích và hậu quả khác**; cần xem xét các điều kiện xử lý riêng, tính cần thiết, độ tin cậy và quyền của người học.

Đối với mô hình, còn cần xem xét khả năng lưu dấu, tái tạo thông tin đầu vào, tác động khi dữ liệu nguồn được sửa/xóa và cách giới hạn sử dụng kết quả.

## 12. Khi thời hạn lưu giữ, bản sao hoặc nghĩa vụ thay đổi

### 12.1. Hết mục đích không đồng nghĩa còn được giữ vô hạn

Một mục đích đã hoàn tất có thể làm thay đổi điều kiện tiếp tục sử dụng dữ liệu. Ví dụ:

- Đơn hàng đã giao xong.
- Khóa học đã kết thúc.
- Tài khoản đã đóng.
- Vụ việc hỗ trợ đã giải quyết.
- Quy trình tuyển dụng hoặc thử nghiệm đã kết thúc.

Tổ chức cần xác định **mục đích nào còn hiệu lực, có nghĩa vụ lưu giữ nào áp dụng và những trường nào thực sự cần giữ**. Không vì một nghĩa vụ giữ một loại hồ sơ mà suy rằng mọi dữ liệu liên quan được dùng lại cho mọi mục đích.

### 12.2. Bản sao và lưu trữ phục hồi

Dữ liệu có thể tồn tại trong database chính, read replica, backup, log, cache, chỉ mục tìm kiếm, kho phân tích và bên nhận. Việc thay đổi chính sách lưu giữ phải xem tác động tới **những nơi phụ thuộc**.

Backup có thể phục vụ mục đích phục hồi riêng, với thời hạn và kiểm soát phù hợp. Tuy nhiên, một bản backup không nên trở thành nguồn khai thác dữ liệu cá nhân cho mục đích mới chỉ vì dữ liệu vẫn còn ở đó.

### 12.3. Đánh giá lại khi cần kéo dài thời hạn

Nếu nhóm muốn giữ lịch sử tương tác thêm nhiều năm để “đào tạo AI sau này”, phải xác định rõ mục đích mới, điều kiện xử lý, dữ liệu cần, tác động và phương án ít xâm lấn hơn. **Dữ liệu còn lưu không phải lý do đủ để tiếp tục giữ.**

## 13. Khi sự đồng ý thay đổi hoặc không còn đáp ứng điều kiện

### 13.1. Phân biệt sự đồng ý với thao tác tick checkbox

Nếu pháp luật yêu cầu đồng ý cho hoạt động cụ thể, một cơ chế quản trị cần xem xét:

- Người đồng ý có thẩm quyền/đủ điều kiện theo quy định áp dụng không?
- Thông tin đã cung cấp có rõ mục đích, loại dữ liệu và phạm vi xử lý không?
- Sự lựa chọn có thực chất và tự nguyện trong hoàn cảnh quan hệ giữa các bên không?
- Hoạt động xử lý có nằm trong phạm vi đã được đồng ý không?
- Có thể ghi nhận, xác minh và quản lý tình trạng đồng ý theo từng mục đích khi cần không?
- Có cơ chế rút lại hoặc thay đổi lựa chọn theo điều kiện áp dụng không?

Không nên coi một cờ `consent = true` cho toàn bộ tài khoản là đủ để chứng minh nhiều mục đích khác nhau.

### 13.2. Khi cá nhân rút lại đồng ý

Nếu một hoạt động **dựa trên sự đồng ý** và người dùng rút lại hợp lệ, tổ chức phải đánh giá việc tiếp tục thu, sử dụng, chia sẻ hoặc giữ dữ liệu cho **mục đích đó** theo quy định áp dụng. Việc rút lại không nhất thiết khiến mọi hoạt động xử lý trước đó trở thành bất hợp pháp, cũng không tự động xóa mọi dữ liệu mà tổ chức còn nghĩa vụ giữ hợp lệ.

Cần nhận diện các hệ thống và bên nhận liên quan, cập nhật trạng thái, ngừng luồng cần ngừng và xử lý bản sao trong phạm vi phải thực hiện.

### 13.3. Không đổi căn cứ một cách cơ hội để né lựa chọn của người dùng

Một phản mẫu là công bố xử lý dựa trên sự đồng ý, sau khi người dùng từ chối hoặc rút lại thì **lập tức đổi nhãn sang một căn cứ khác** chỉ để tiếp tục cùng hành vi mà không có đánh giá độc lập. Cơ sở xử lý phải được xác định và giải thích phù hợp từ đầu theo điều kiện pháp lý thực tế; không được giả định có thể thay đổi tùy ý để tránh nghĩa vụ.

Khi có lý do pháp lý thực sự dẫn đến thay đổi hoạt động/căn cứ, cần chuyển cho người phụ trách đánh giá, ghi nhận kết luận và cập nhật minh bạch, kỹ thuật và quyền cá nhân theo quy định áp dụng.

## 14. Đánh giá một số cơ sở thường dễ bị hiểu nhầm

### 14.1. “Cần cho hợp đồng” không đồng nghĩa với “có ghi trong điều khoản”

Trong một số chế độ pháp lý, cơ sở liên quan hợp đồng đòi hỏi hoạt động xử lý **thực sự cần thiết** để thực hiện hợp đồng hoặc bước liên quan được luật quy định. Việc tổ chức thêm một điều khoản “có thể thu mọi dữ liệu để cải thiện dịch vụ” không tự biến mọi phép phân tích hoặc quảng cáo thành cần thiết cho hợp đồng.

**Câu hỏi:** Nếu bỏ phép xử lý đề xuất, nghĩa vụ hợp đồng cụ thể có thực sự không thể thực hiện không? Có giải pháp ít dữ liệu hơn không?

### 14.2. “Nghĩa vụ pháp lý” cần chỉ ra nghĩa vụ cụ thể

Một phòng ban nói “chúng tôi lưu vì luật yêu cầu” phải có khả năng xác định **quy định hoặc nghĩa vụ thực tế, loại dữ liệu cần, phạm vi người chịu nghĩa vụ và thời hạn/điều kiện liên quan**.

Chính sách nội bộ hoặc sở thích vận hành không tự trở thành nghĩa vụ pháp lý. Và nếu nghĩa vụ chỉ cần giữ một tập trường, không nên dùng nó để biện minh giữ mọi hành vi người dùng không liên quan.

### 14.3. “Lợi ích chính đáng” không phải “mọi lợi ích kinh doanh”

Trong hệ thống pháp lý có cơ sở **lợi ích chính đáng**, thường cần chứng minh lợi ích cụ thể, xem hoạt động có cần thiết và đánh giá cân bằng với quyền/lợi ích của cá nhân, theo điều kiện của chính chế độ đó.

Một phương pháp tham khảo là:

1. **Xác định lợi ích:** Ai có lợi ích và lợi ích cụ thể là gì?
2. **Kiểm tra cần thiết:** Có phương án ít xâm lấn hơn vẫn đạt được mục tiêu không?
3. **Cân bằng tác động:** Người dùng có dự đoán được xử lý không? Loại dữ liệu, nguy cơ và biện pháp giảm thiểu thế nào?
4. **Ghi nhận và theo dõi:** Có quyền liên quan, cách phản đối và điểm rà soát khi tình huống thay đổi không?

Đây là **mô hình tư duy**, không phải cách mặc định viện dẫn lợi ích chính đáng ở mọi quốc gia. Một số chủ thể và hoạt động có giới hạn riêng; không nên lạm dụng để thay thế căn cứ bắt buộc.

### 14.4. Lợi ích sống còn và tình huống khẩn cấp

Một tình huống thực sự nguy cấp có thể có cơ chế xử lý phù hợp theo quy định áp dụng. Tuy nhiên, không nên mở rộng lý do “bảo vệ an toàn” thành quyền theo dõi không giới hạn hoặc chia sẻ hồ sơ thường xuyên.

Cần đánh giá **tính khẩn cấp, sự cần thiết, dữ liệu tối thiểu, bên nhận, thời hạn và hậu quả cho cá nhân**. Khi tình huống kết thúc, mục đích và các điều kiện giữ dữ liệu có thể thay đổi.

## 15. Quyền của chủ thể dữ liệu có thể kích hoạt đánh giá lại

### 15.1. Quyền và cơ sở xử lý có liên hệ nhưng không giống nhau

Tùy hệ thống pháp luật, người có dữ liệu có thể có quyền được thông tin, truy cập, chỉnh sửa, xóa, hạn chế/phản đối xử lý, rút lại đồng ý hoặc các quyền liên quan khác.

**Quyền cụ thể có thể phụ thuộc hoạt động và căn cứ được viện dẫn.** Vì vậy, nếu tổ chức không biết dữ liệu nào đang được xử lý cho mục đích nào và theo điều kiện nào, rất khó trả lời yêu cầu đúng phạm vi.

### 15.2. Ví dụ yêu cầu xóa

Một người yêu cầu xóa tài khoản. Hệ thống đang có:

- Hồ sơ đăng nhập phục vụ sử dụng tài khoản.
- Lịch sử giao dịch cần đánh giá nghĩa vụ lưu giữ.
- Nhật ký bảo mật có lịch lưu riêng.
- Hồ sơ sở thích dùng cho một mục đích phụ trợ.
- Dữ liệu đã gửi cho một số đối tác.

Việc xử lý không nên là “xóa hoặc giữ tất cả”. Cần xác định **mục đích/cơ sở còn hiệu lực cho từng tập dữ liệu**, quyền và ngoại lệ áp dụng, bên nhận liên quan và cách thông báo kết quả.

### 15.3. Xác minh danh tính tương xứng

Khi cá nhân yêu cầu truy cập hoặc xóa, cần bảo vệ dữ liệu khỏi việc gửi cho người mạo danh. Nhưng buộc mọi người gửi thêm ảnh giấy tờ đầy đủ qua kênh không an toàn có thể tạo rủi ro thu thập mới. Hãy đánh giá cách xác minh tương xứng và các lựa chọn thay thế khi phù hợp.

## 16. Ví dụ thực hành: Ứng dụng đặt hàng

### 16.1. Bối cảnh

Một nền tảng đặt hàng xử lý tên người nhận, địa chỉ, số điện thoại, trạng thái thanh toán và lịch sử đơn. Đội phát triển đề xuất năm hoạt động:

1. Gửi thông tin người nhận cần thiết cho đơn vị giao hàng.
2. Lưu một phần thông tin giao dịch vì nghĩa vụ áp dụng.
3. Gửi quảng cáo qua SMS cho mọi số điện thoại đã dùng để nhận hàng.
4. Tạo điểm dự đoán về mức thu nhập từ lịch sử mua sắm.
5. Chuyển toàn bộ hồ sơ người mua cho một đối tác phân tích mới.

### 16.2. Ma trận sàng lọc

| Hoạt động | Mục đích | Tại sao cần đánh giá căn cứ? | Hướng xử lý minh họa |
| --- | --- | --- | --- |
| Gửi dữ liệu cho vận chuyển | Hoàn thành đơn đang xử lý | Có bên nhận nhưng trực tiếp liên quan giao hàng; cần đúng vai trò, trường và điều kiện | Xác định cơ sở phù hợp; chỉ gửi thông tin cần giao đơn, giới hạn thời hạn |
| Lưu hồ sơ giao dịch cần thiết | Đáp ứng nghĩa vụ lưu giữ cụ thể | Sau khi giao hàng, một số điều kiện giữ có thể khác mục đích vận hành ban đầu | Xác định nghĩa vụ thực tế, loại trường và hạn lưu; khóa dùng ngoài mục đích |
| SMS quảng cáo tới số nhận hàng | Tiếp thị | Mục đích khác với cung cấp dịch vụ giao hàng | Không bật dựa trên kết luận giao hàng; đánh giá điều kiện/đồng ý/lựa chọn phù hợp |
| Điểm “thu nhập dự đoán” | Lập hồ sơ/suy luận | Đầu ra mới có thể nhạy cảm, sai và gây tác động | Xác định mục đích/điều kiện và nhu cầu; xem PIA; cân nhắc bỏ xử lý |
| Xuất hồ sơ sang đối tác | Phân tích/chia sẻ | Bên nhận, nơi lưu, sử dụng lại và phạm vi xử lý thay đổi | Sàng lọc mục đích, vai trò, trường tối thiểu, điều kiện chia sẻ/chuyển dữ liệu |

### 16.3. Kết luận

Không thể gán cùng một cơ sở cho toàn bộ bảng `orders` rồi cho phép năm hoạt động như nhau. Từng mục đích/thao tác có điều kiện và giới hạn khác nhau. Một số có thể phục vụ trực tiếp giao dịch, một số có thể phát sinh nghĩa vụ giữ, số khác là xử lý tiếp cần đánh giá riêng và có thể không phù hợp.

## 17. Ví dụ thực hành: Nền tảng học trực tuyến cho trẻ em

### 17.1. Bối cảnh

Nền tảng hiện dùng email/ID để quản lý tài khoản, kết quả bài để hiển thị tiến độ và kênh liên hệ của phụ huynh để gửi thông báo hợp lệ. Đội sản phẩm muốn:

- Mở nền tảng cho trẻ nhỏ hơn nhóm tuổi hiện tại.
- Thu video camera để phân tích cảm xúc học sinh.
- Dùng kết quả học tập để dự đoán nguy cơ bỏ học.
- Gửi điểm dự đoán cho đối tác quảng cáo “để cá nhân hóa nội dung”.
- Giữ lịch sử hành vi suốt nhiều năm để huấn luyện AI trong tương lai.

### 17.2. Khi nào phải đánh giá?

| Thay đổi | Điểm kích hoạt | Điều phải xem xét |
| --- | --- | --- |
| Mở cho nhóm tuổi mới | **Đối tượng dữ liệu mới** | Quyền trẻ em, đại diện, minh bạch phù hợp tuổi và căn cứ/điều kiện áp dụng |
| Thu camera | **Loại dữ liệu/phạm vi thu mới** | Tính cần thiết, dữ liệu nhạy cảm/sinh trắc nếu liên quan, phương án không dùng camera |
| Điểm “nguy cơ bỏ học” | **Suy luận và tác động mới** | Độ tin cậy, mục đích, quyền, nguy cơ gắn nhãn và PIA |
| Chia sẻ điểm với quảng cáo | **Mục đích và bên nhận mới** | Điều kiện xử lý/chia sẻ, nhu cầu thực tế, rủi ro hồ sơ cá nhân |
| Giữ lâu để huấn luyện AI chưa xác định | **Mục đích tương lai mơ hồ và kéo dài lưu** | Không tự dự trữ; xác định bài toán cụ thể, nguồn tối thiểu và hạn lưu |

Đặc biệt, hoạt động phân tích cảm xúc hoặc dự đoán có thể thiếu tin cậy và gây tác động đáng kể đến người học. Một tuyên bố “nâng cao trải nghiệm giáo dục” không thay thế việc xác định **mô hình đang làm gì, dữ liệu gì cần, quyền của trẻ ra sao và kết luận được dùng thế nào**.

### 17.3. Thiết kế thay thế

Nền tảng có thể thử thống kê tổng số bài hoàn tất, phản hồi người học tự nguyện hoặc cơ chế hỗ trợ do giáo viên/người học chủ động yêu cầu thay vì mặc định thu video, theo dõi liên tục và lập điểm tâm lý.

Khi có mục đích rõ, cần thực hiện đánh giá căn cứ, thông báo, quyền đại diện (nếu áp dụng), giảm dữ liệu, chia sẻ, bảo mật, lưu/xóa và đánh giá tác động **trước khi phát hành tính năng**.

## 18. Ví dụ thực hành: Dịch vụ y tế và thông tin sức khỏe

Một dịch vụ đặt lịch khám chỉ cần thông tin liên hệ và thời gian khám. Đội kinh doanh muốn thu toàn bộ bệnh sử ở bước tạo tài khoản để dự phòng khi người dùng có thể sử dụng khám chuyên khoa sau này.

**Vấn đề cần xác định:**

- Mục đích đặt lịch có thật sự cần bệnh sử đầy đủ không?
- Có thể hỏi dữ liệu sức khỏe khi người dùng chọn dịch vụ khám tương ứng không?
- Quy định áp dụng có điều kiện riêng cho dữ liệu sức khỏe và vai trò cơ sở y tế hay không?
- Dữ liệu có được chuyển sang bên quảng cáo, SDK hoặc kho phân tích ngoài phạm vi chăm sóc không?
- Tính minh bạch, quyền, thời hạn và phương án xử lý khi lịch khám bị hủy đã được xác định chưa?

**Định hướng:** Không dùng sự cần thiết của thông tin liên hệ để suy ra quyền thu toàn bộ hồ sơ sức khỏe. Đánh giá từng mục đích theo chức năng thật, điều kiện áp dụng và cách ít dữ liệu hơn. Nếu hoạt động chăm sóc hợp pháp đòi thông tin đặc thù, cần xác định ai được quyền truy cập, căn cứ/điều kiện riêng, thời điểm thu và phạm vi lưu.

## 19. Cách lập hồ sơ đánh giá cơ sở xử lý

### 19.1. Sổ hoạt động xử lý (processing inventory)

Một hồ sơ phục vụ giải trình không nên chỉ có cột “đã đồng ý: Có/Không”. Cần cho phép truy ngược:

| Trường hồ sơ | Nội dung cần ghi | Ví dụ minh họa |
| --- | --- | --- |
| Mã hoạt động | ID để quản trị | `PROC-REMINDER-01` |
| Chủ sở hữu | Người quyết định nhu cầu nghiệp vụ | Nhóm tính năng thông báo |
| Mục đích | Kết quả cụ thể | Gửi nhắc lịch qua kênh được chọn |
| Dữ liệu và nguồn | Các trường và nơi nhận | Địa chỉ email do người dùng cung cấp |
| Chủ thể dữ liệu | Người bị ảnh hưởng | Người đăng ký nhận nhắc lịch |
| Thao tác | Thu, lưu, truy cập, gửi, xóa | Gửi thông báo theo sự kiện lịch |
| Cơ sở và điều kiện áp dụng | Kết quả đánh giá, nguồn quy định/ý kiến phê duyệt | Tham chiếu hồ sơ đánh giá pháp lý |
| Điều kiện bổ sung | Độ tuổi, loại dữ liệu, chia sẻ/chuyển dữ liệu | Chỉ ghi nếu thực sự áp dụng |
| Thông báo và lựa chọn | Đường dẫn/phiên bản thông báo, cơ chế quản lý | Thông tin tại bước bật tính năng |
| Người nhận | Đội nội bộ, nhà cung cấp | Dịch vụ gửi thông báo |
| Mức cần thiết | Trường tối thiểu và phương án thay thế | Không cần ngày sinh |
| Thời hạn lưu/xóa | Tiêu chí hết hạn và bản sao liên quan | Theo chính sách đã phê duyệt |
| Quyền cá nhân | Cơ chế truy cập, đổi, xóa hoặc lựa chọn | Cài đặt kênh thông báo |
| Tác động/kiểm soát | Rủi ro và biện pháp phù hợp | Phân quyền, log tối thiểu |
| Sự kiện rà soát lại | Trigger khi có thay đổi | Đổi mục đích hoặc nhà cung cấp |
| Người đánh giá/ngày | Trách nhiệm và lịch kiểm tra | Tham chiếu bản đánh giá |

Một danh mục như vậy có thể lưu **metadata mà không chứa giá trị dữ liệu cá nhân thật**. Bản thân hồ sơ còn cần quản lý quyền vì có thể ghi thông tin về hệ thống và hoạt động.

### 19.2. Ví dụ cấu trúc YAML để mô tả, không tự kết luận pháp lý

```yaml
processing_id: PROC-REMINDER-01
purpose: send_course_schedule_reminder
data_categories:
  - email_address
source: user_provided
processing_actions:
  - store_contact
  - send_reminder
recipients:
  - notification_provider
legal_assessment:
  status: review_completed
  reference: approved_processing_assessment
privacy_controls:
  - collect_at_feature_activation
  - no_unrelated_profile_fields
  - restricted_access
retention_rule: approved_reminder_contact_policy
review_triggers:
  - new_purpose
  - new_data_category
  - new_recipient
  - law_or_policy_change
owner: learning_product_team
```

Trường `legal_assessment.status` là **trạng thái quản trị**, không phải một căn cứ pháp lý. Tham chiếu `approved_processing_assessment` phải dẫn đến hồ sơ thật được người có trách nhiệm phê duyệt; không được đánh dấu “review_completed” khi chưa có đánh giá.

### 19.3. Khi một hoạt động có nhiều mục đích

Một địa chỉ email có thể tham gia ba hoạt động: đăng nhập, gửi thông báo học tập và tiếp thị. Tốt hơn nên mô tả **ba mục đích và điều kiện riêng** thay vì gắn một `basis` duy nhất cho cột `users.email`.

Các mục đích có thể có thời hạn lưu, người nhận và quyền/lựa chọn khác nhau. Một hành động rút lại lựa chọn cho tiếp thị không nhất thiết vô hiệu hóa kênh đăng nhập, nhưng phải ngừng xử lý theo phạm vi quyền và điều kiện áp dụng đối với mục đích bị ảnh hưởng.

## 20. Đưa đánh giá vào thiết kế kỹ thuật

### 20.1. Gắn mục đích vào luồng xử lý

Một cơ chế quản trị có thể định nghĩa:

- Danh mục các mục đích xử lý đã được xem xét.
- Tập trường được phép cho từng mục đích.
- Các vai trò và hệ thống được thực hiện thao tác.
- Bên nhận được chấp thuận và các điều kiện chia sẻ.
- Thời hạn lưu/tiêu chí hết hạn.
- Trạng thái lựa chọn của cá nhân khi được yêu cầu.
- Sự kiện thay đổi buộc phải rà soát hồ sơ.

Hệ thống không nên chỉ kiểm tra một cờ chung như `processing_allowed = true` cho toàn bộ hồ sơ.

### 20.2. Ví dụ kiểm soát phía máy chủ

Đoạn JavaScript sau minh họa **cổng kỹ thuật** ngăn gọi một mục đích chưa được phê duyệt. Nó **không tự quyết định cơ sở pháp lý** và không thay thế việc đánh giá của người phụ trách:

```javascript
// Minh họa kiểm soát policy; không phải bộ quy tắc pháp lý.
const processingPolicy = {
  "COURSE_REMINDER": {
    approved: true,
    allowedFields: ["email", "course_id"],
    allowedActions: ["send_course_reminder"],
  },
  "TARGETED_ADS": {
    approved: false,
    allowedFields: [],
    allowedActions: [],
  },
};

function mayProcess({ trustedPurposeId, action, fields }) {
  const policy = processingPolicy[trustedPurposeId];

  if (!policy || !policy.approved) return false;
  if (!policy.allowedActions.includes(action)) return false;

  return fields.every((field) => policy.allowedFields.includes(field));
}

mayProcess({
  trustedPurposeId: "TARGETED_ADS",
  action: "export_students",
  fields: ["email"],
}); // false
```

**Giới hạn ví dụ:** Trong triển khai thật phải kiểm tra thêm danh tính, quyền theo vai trò/bản ghi, điều kiện xử lý và lựa chọn cá nhân khi áp dụng, nguồn dữ liệu, bên nhận, quyền/quy định hiện hành và tình trạng phê duyệt. Client không được tự chọn `trustedPurposeId` tùy ý để vượt chính sách. Giá trị `approved: true` chỉ phản ánh một kết luận đã được đánh giá và ghi nhận, **không chứng minh tính hợp pháp bằng bản thân boolean**.

### 20.3. Sự kiện kích hoạt đánh giá lại

Một hệ thống phê duyệt thay đổi có thể tự gắn cờ khi:

- Thêm cột/nguồn dữ liệu cá nhân vào schema hoặc pipeline.
- Bật SDK, kết nối đối tác, tạo API export hoặc đồng bộ sang kho mới.
- Tạo điểm dự đoán, mô hình, bảng phân nhóm hoặc hình thức xử lý suy luận.
- Đổi thời hạn lưu hoặc bổ sung bản sao.
- Đổi mục đích, chức năng hoặc đối tượng người dùng.

Tự động phát hiện chỉ là **bước cảnh báo**, không thay cho việc con người xem xét tác động và pháp luật.

## 21. Kết hợp với Privacy by Design và tối thiểu hóa

**Privacy by Design** đòi hỏi câu hỏi “được phép xử lý theo điều kiện nào?” xuất hiện **ngay khi lựa chọn kiến trúc và luồng dữ liệu**, không phải sau khi hệ thống đã thu thập xong.

| Quyết định thiết kế | Câu hỏi liên quan cơ sở xử lý | Biện pháp thực hành |
| --- | --- | --- |
| Thêm trường vào form | Mục đích và điều kiện nào cần trường này? | Chỉ thu trường cần, hỏi đúng thời điểm |
| Thêm SDK hoặc log | Luồng thu mới có mục đích/điều kiện phù hợp không? | Kiểm tra cấu hình và payload, giảm dữ liệu |
| Chuyển dữ liệu sang kho phân tích | Mục đích thống kê có cần bản ghi cá nhân không? | Tổng hợp tại nguồn khi đủ, hạn chế ID |
| Thêm dự đoán AI | Mục đích và tác động của suy luận có khác ban đầu không? | Đánh giá mục đích, độ tin cậy, cần thiết và PIA khi phù hợp |
| Chia sẻ đối tác | Bên nhận có xử lý cho mục đích riêng không? | Giới hạn trường, điều kiện sử dụng lại và lưu/xóa |
| Giữ dữ liệu lâu hơn | Mục đích và nghĩa vụ giữ còn hiệu lực không? | Đánh giá thời hạn, xóa hoặc hạn chế xử lý |
| Thực hiện quyền cá nhân | Quyền nào áp dụng đối với từng mục đích/điều kiện? | Truy vết mục đích, xử lý đúng luồng và bản sao |

Nếu **không cần thu dữ liệu** để đạt mục đích, tốt hơn là không tạo hoạt động xử lý phải tìm cách biện minh, lưu giữ và bảo vệ về sau.

## 22. Đánh giá tác động quyền riêng tư (PIA/DPIA) có thay thế cơ sở xử lý không?

**Không.** Hai đánh giá có mục đích bổ sung:

- **Đánh giá cơ sở xử lý:** Có điều kiện pháp lý nào phù hợp cho hoạt động, và điều kiện đó đã được đáp ứng chưa?
- **Đánh giá tác động quyền riêng tư (PIA/DPIA):** Hoạt động có thể ảnh hưởng cá nhân như thế nào, mức rủi ro và biện pháp giảm thiểu ra sao?

Một hoạt động được dự kiến có cơ sở xử lý phù hợp vẫn có thể mang rủi ro lớn và đòi kiểm soát tăng cường. Ngược lại, một PIA đánh giá rủi ro thấp **không tạo ra căn cứ pháp lý** nếu hoạt động không đáp ứng điều kiện xử lý.

### 22.1. Tình huống nên sàng lọc để đánh giá sâu

- Theo dõi hành vi hoặc vị trí trên quy mô lớn.
- Kết hợp nguồn dữ liệu làm tăng khả năng nhận diện hoặc suy luận riêng tư.
- Xử lý dữ liệu sức khỏe, sinh trắc dùng để nhận dạng hoặc loại dữ liệu được bảo vệ đặc biệt.
- Lập hồ sơ cá nhân, dự đoán nhạy cảm hoặc đưa ra quyết định có ảnh hưởng đáng kể.
- Xử lý dữ liệu trẻ em, người bị ảnh hưởng bất cân xứng hoặc người khó từ chối.
- Chuyển dữ liệu cho đối tác/khu vực mới, tăng truy cập hoặc kéo dài thời hạn lưu.
- Thay đổi công nghệ làm phát sinh hoạt động dùng lại hoặc tiết lộ dữ liệu ngoài dự kiến.

Nghĩa vụ thực hiện **PIA, DPIA hoặc hồ sơ tương đương** là vấn đề của quy định và bối cảnh áp dụng. Không nên tự đưa ra một ngưỡng bắt buộc duy nhất cho mọi loại xử lý.

### 22.2. Đánh giá tác động nên đặt câu hỏi gì?

1. Cá nhân có biết và hiểu hoạt động không?
2. Loại dữ liệu, độ chính xác và tần suất có tương xứng mục đích không?
3. Có khả năng suy luận, phân biệt đối xử hoặc theo dõi ngoài dự kiến không?
4. Rủi ro lộ/sử dụng sai đối với từng nhóm người dùng là gì?
5. Có phương án ít dữ liệu hơn hoặc không thu không?
6. Ai được xem và ai chịu trách nhiệm nếu có sai sót?
7. Dữ liệu được giữ, chia sẻ và xóa thế nào, kể cả dữ liệu dẫn xuất/bản sao?
8. Người dùng có thể thực hiện quyền an toàn, dễ tiếp cận và có ý nghĩa không?

## 23. Vai trò và trách nhiệm khi đánh giá

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| **Chủ sản phẩm/nghiệp vụ** | Nêu mục đích, nhu cầu và các thay đổi dự kiến; giải trình giá trị xử lý |
| **Privacy / pháp chế / tuân thủ** | Đối chiếu điều kiện pháp lý, yêu cầu bổ sung, quyền, thông báo và quyết định phê duyệt thích hợp |
| **Kỹ sư/kiến trúc sư** | Mô tả luồng dữ liệu thật, API, SDK, bản sao, phân quyền, nơi nhận, cập nhật/xóa |
| **Security** | Đánh giá rủi ro truy cập không phép, lạm dụng quyền, mã hóa, giám sát và ứng phó sự cố |
| **Data/Analytics/ML** | Mô tả đầu vào, phép tính, nguồn, tính cần thiết, suy luận, rủi ro và thời hạn của dữ liệu dẫn xuất |
| **Vận hành/hỗ trợ** | Tiếp nhận yêu cầu của cá nhân, xác minh phù hợp và phối hợp xử lý từng mục đích |
| **Đối tác/nhà cung cấp** | Thực hiện giới hạn mục đích, bảo vệ dữ liệu và phối hợp yêu cầu/sự cố theo trách nhiệm áp dụng |

**Không nên yêu cầu kỹ sư tự chọn căn cứ pháp lý chỉ từ tên bảng**, cũng không nên yêu cầu bộ phận pháp chế đưa ra kết luận khi chưa có mô tả kỹ thuật về dữ liệu thực tế và các bên nhận.

## 24. Checklist: Khi nào cần đánh giá cơ sở xử lý?

- [ ] **Trước khi thu hoặc xử lý lần đầu**: đã xác định mục đích, nguồn, dữ liệu, người bị ảnh hưởng và điều kiện pháp lý áp dụng.
- [ ] **Trước khi sử dụng dữ liệu cho mục đích khác**: đã xem tính tương thích, căn cứ và quyền/lựa chọn liên quan.
- [ ] **Khi thêm trường, nguồn, độ chính xác hoặc tần suất**: đã chứng minh tính cần thiết và đánh giá điều kiện bổ sung.
- [ ] **Khi có dữ liệu đặc biệt nhạy cảm hoặc dữ liệu dẫn xuất nhạy cảm**: đã phân loại và rà soát yêu cầu pháp lý thích hợp.
- [ ] **Khi có trẻ em hoặc nhóm người dùng mới**: đã xem độ tuổi, quyền đại diện, khả năng hiểu và điều kiện riêng.
- [ ] **Khi thêm AI, phân loại, suy luận hoặc quyết định tự động**: đã đánh giá mục đích, rủi ro sai lệch và tác động.
- [ ] **Khi thêm SDK, đối tác, nhà thầu phụ hoặc luồng xuất dữ liệu**: đã kiểm tra mục đích từng bên và dữ liệu thật được chuyển.
- [ ] **Khi thay đổi nơi lưu/chuyển dữ liệu**: đã xem nghĩa vụ và điều kiện chuyển dữ liệu độc lập nếu áp dụng.
- [ ] **Khi kéo dài thời hạn hoặc thêm bản sao**: đã xác định căn cứ giữ, mục đích, bảo mật và quy trình xóa/restore.
- [ ] **Khi cá nhân rút lại đồng ý hoặc thực hiện quyền**: đã xác định luồng xử lý cần dừng, tiếp tục hoặc điều chỉnh theo điều kiện áp dụng.
- [ ] **Khi hợp đồng, quan hệ dịch vụ hoặc nghĩa vụ kết thúc**: đã rà soát mục đích và căn cứ còn hiệu lực.
- [ ] **Khi luật, sản phẩm hoặc đối tượng áp dụng thay đổi**: đã đặt lịch đánh giá lại và cập nhật chính sách.
- [ ] **Khi phát hiện dữ liệu bị thu ngoài dự kiến**: đã kiểm kê SDK/log và ngừng hoặc điều chỉnh hoạt động không phù hợp.
- [ ] Đã ghi nhận bằng chứng, người đánh giá/phê duyệt, phạm vi, thời điểm và sự kiện cần rà soát tiếp.
- [ ] Đã kiểm tra song song **tính cần thiết, minh bạch, bảo mật, chia sẻ, thời hạn và quyền chủ thể dữ liệu**.

## 25. Những hiểu lầm thường gặp

**“Đánh giá cơ sở xử lý chỉ cần làm khi xin đồng ý.”** Không đúng. Phải đánh giá hoạt động xử lý dự kiến theo điều kiện của chế độ pháp lý, dù căn cứ phù hợp là sự đồng ý hay cơ chế khác.

**“Chỉ cần xác định một căn cứ cho toàn bộ database.”** Không đúng. Cùng bảng dữ liệu có thể phục vụ nhiều mục đích và thao tác có điều kiện khác nhau.

**“Khi dữ liệu đã thu hợp lệ thì dùng cho bất cứ mục đích nào về sau.”** Không đúng. Xử lý tiếp và mục đích mới cần được đánh giá theo điều kiện áp dụng.

**“Đã ký hợp đồng với người dùng thì mọi phân tích dữ liệu đều cần thiết cho hợp đồng.”** Không đúng. Phải chứng minh nhu cầu thực tế của hoạt động đối với nghĩa vụ cụ thể.

**“Đã có chính sách bảo mật nghĩa là có căn cứ xử lý.”** Không đúng. Bảo mật là biện pháp bảo vệ, không tự tạo điều kiện pháp lý cho một mục đích.

**“Một checkbox chung là đủ cho mọi hoạt động.”** Không thể mặc định. Nếu dựa vào đồng ý, phạm vi, thông tin, tính tự nguyện và quản lý lựa chọn phải phù hợp.

**“Dữ liệu do máy suy luận không cần cơ sở xử lý.”** Không đúng. Tạo hoặc sử dụng điểm dự đoán gắn với cá nhân vẫn có thể là hoạt động xử lý dữ liệu cá nhân.

**“Đổi đối tác chỉ là thay API, không cần rà soát.”** Chưa chắc. Bên nhận, địa điểm, mục đích sử dụng lại và việc chuyển dữ liệu có thể phát sinh nghĩa vụ khác.

**“Hết mục đích nhưng còn backup thì cứ dùng lại dữ liệu trong backup.”** Không đúng. Việc lưu để phục hồi có mục đích và giới hạn riêng; không thể biến backup thành nguồn phân tích/tiếp thị tùy ý.

**“Nếu người dùng rút lại đồng ý, có thể đổi sang căn cứ khác chỉ bằng cách sửa cờ.”** Không thể mặc định. Cần xem điều kiện thực tế và pháp luật, tránh thay nhãn để né quyền/lựa chọn của cá nhân.

**“PIA rủi ro thấp nghĩa là không cần cơ sở xử lý.”** Không đúng. Đánh giá rủi ro và điều kiện hợp pháp là hai câu hỏi khác nhau.

**“GDPR có sáu căn cứ nên ở đâu cũng dùng đúng sáu căn cứ đó.”** Không đúng. Phải xác định hệ thống pháp luật, đối tượng và nghĩa vụ thực sự áp dụng.

## 26. Câu hỏi tự kiểm tra

1. Vì sao cơ sở xử lý không nên được lưu như một cờ duy nhất cho toàn bộ bảng `users`?
2. Một dịch vụ đăng ký qua email muốn bắt đầu gửi quảng cáo cho đối tác. Những thay đổi nào kích hoạt đánh giá lại?
3. Ứng dụng không thêm biểu mẫu nhưng bật SDK để ghi các sự kiện chi tiết. Vì sao vẫn cần rà soát?
4. Phân biệt “mục đích”, “cơ sở xử lý” và “tính cần thiết” trong tình huống giao hàng.
5. Nếu công ty ghi trong điều khoản rằng mọi dữ liệu đều “cần cho hợp đồng”, điều đó đã chứng minh điều kiện xử lý phù hợp chưa?
6. Vì sao dữ liệu sức khỏe hoặc sinh trắc được thêm vào một chức năng cũ có thể đòi đánh giá bổ sung?
7. Khi học viên rút lại đồng ý cho mục đích phụ trợ theo điều kiện áp dụng, hệ thống cần kiểm tra những nơi nào?
8. Tại sao chuyển dữ liệu cho nhà cung cấp ở khu vực mới có thể cần đánh giá riêng dù mục đích xử lý ban đầu không đổi?
9. Mô hình tạo nhãn “nguy cơ bỏ học” từ dữ liệu bài học. Ngoài cơ sở xử lý, cần xem xét vấn đề privacy nào?
10. Vì sao “đã hoàn thành PIA” không đồng nghĩa “có căn cứ pháp lý”?
11. Nêu năm sự kiện có thể kích hoạt rà soát cơ sở xử lý trong suốt vòng đời một tính năng.
12. Nếu tổ chức chưa xác định được cơ sở hoặc điều kiện phù hợp cho một pipeline mới, hướng xử lý kỹ thuật/điều phối nên là gì?

**Gợi ý trả lời:**

1. Một bảng có nhiều mục đích và bên nhận; điều kiện xử lý, quyền và thời hạn có thể khác.
2. Mục đích mới, bên nhận mới, dữ liệu được dùng tiếp, kỳ vọng người dùng và điều kiện chia sẻ/quản lý lựa chọn.
3. SDK có thể thu và gửi dữ liệu cá nhân ngoài luồng form, tạo hoạt động xử lý mới.
4. Mục đích là giao đơn; cơ sở là điều kiện pháp lý phù hợp; cần thiết là chỉ thu/gửi trường đúng nhu cầu giao.
5. Chưa; cần đánh giá sự cần thiết thực tế, loại dữ liệu, điều kiện pháp lý và các nghĩa vụ liên quan.
6. Loại dữ liệu và mức tác động thay đổi, có thể xuất hiện điều kiện xử lý bổ sung.
7. Luồng thu, cơ sở dữ liệu, analytics, nhà cung cấp, bản sao và dữ liệu dẫn xuất liên quan đến mục đích đó.
8. Điều kiện chuyển dữ liệu, vai trò bên nhận, nơi xử lý và các biện pháp bảo vệ có thể khác.
9. Độ chính xác, thiên lệch, tác động, minh bạch, quyền và phương án ít dữ liệu hơn.
10. PIA đánh giá tác động và giảm thiểu; không tự cung cấp điều kiện cho phép xử lý.
11. Mục đích mới, loại dữ liệu mới, đối tác mới, kéo dài lưu, người dùng mới, luật mới, suy luận AI, lựa chọn quyền.
12. Không xử lý dữ liệu thật cho luồng chưa được đánh giá; giảm hoặc dừng đề xuất và chuyển người có trách nhiệm thẩm định.

## 27. Ghi nhớ

- **Đánh giá cơ sở xử lý trước khi bắt đầu** thu, sử dụng, suy luận, chia sẻ hoặc giữ dữ liệu cá nhân vì một mục đích xác định.
- **Rà soát lại khi điều kiện thay đổi**, đặc biệt với mục đích mới, dữ liệu nhạy cảm, trẻ em, mô hình dự đoán, đối tác, chuyển dữ liệu, kéo dài lưu và thay đổi quyền/lựa chọn của cá nhân.
- **Căn cứ xử lý không đồng nghĩa với sự đồng ý**, và cũng không thay thế giới hạn mục đích, tối thiểu hóa, minh bạch, bảo mật, lưu giữ có thời hạn hoặc thực hiện quyền chủ thể dữ liệu.
- **Mỗi mục đích và thao tác cần hồ sơ đủ rõ**: dữ liệu, nguồn, người bị ảnh hưởng, điều kiện pháp lý, bên nhận, thời hạn, biện pháp bảo vệ, người phê duyệt và sự kiện rà soát.
- **Các căn cứ được nêu trong một khuôn khổ pháp luật không tự động áp dụng ở mọi nơi.** Luôn xác định luật và bối cảnh thực tế; khi chưa rõ, cần thẩm định trước thay vì suy đoán.
- Với mọi đề xuất xử lý mới, câu hỏi quyết định là: **“Vì sao chúng ta được phép xử lý dữ liệu này, để làm gì, trong giới hạn nào, và điều gì có thể khiến kết luận đó phải được xem xét lại?”**
