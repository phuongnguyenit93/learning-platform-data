# Bên kiểm soát dữ liệu (controller)

> **Chương:** Chủ thể và phạm vi dữ liệu  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Nhận diện đúng bên kiểm soát dữ liệu cá nhân trong từng hoạt động xử lý; hiểu trách nhiệm của vai trò này đối với mục đích, phạm vi thu thập, minh bạch, quyền của chủ thể dữ liệu, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

Một ứng dụng đặt lịch khám có thể tự quyết định cần thu thập những thông tin nào, dùng chúng để làm gì và giữ bao lâu. Ứng dụng có thể thuê một nhà cung cấp lưu trữ để vận hành cơ sở dữ liệu. Khi người dùng hỏi ai chịu trách nhiệm giải thích việc thu thập, sửa thông tin hoặc xử lý yêu cầu xóa, câu trả lời không thể chỉ dựa vào việc dữ liệu đang nằm trên máy chủ của ai. Phải xác định **ai quyết định mục đích và những phương tiện thiết yếu của việc xử lý**.

Trong nhiều khung bảo vệ dữ liệu, chủ thể giữ vai trò ra quyết định đó được gọi là **bên kiểm soát dữ liệu (data controller)**. Đây là vai trò trung tâm của quản trị quyền riêng tư vì họ định hình toàn bộ vòng đời dữ liệu cá nhân: từ quyết định có thu thập hay không, yêu cầu thu thập tối thiểu, thông báo cho cá nhân, lựa chọn người được chia sẻ, đến bảo đảm thời hạn lưu giữ và việc thực hiện các quyền phù hợp.

> **Lưu ý phạm vi:** “Controller”, “bên kiểm soát dữ liệu cá nhân”, “bên kiểm soát và xử lý” và các thuật ngữ gần nhau không phải lúc nào cũng có phạm vi pháp lý trùng khớp giữa các quốc gia. Bài học sử dụng **controller** theo nghĩa chức năng phổ biến: chủ thể quyết định mục đích và phương tiện thiết yếu của hoạt động xử lý. Khi triển khai thực tế, phải đối chiếu khái niệm, nghĩa vụ và thời hạn theo pháp luật áp dụng, hợp đồng và quy định nội bộ có hiệu lực.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích được vai trò **controller** và phân biệt với **data subject**, **processor**, **joint controller** và bên nhận dữ liệu khác.
2. Xác định controller dựa trên quyết định thực tế về **mục đích** và **phương tiện thiết yếu**, thay vì dựa vào tên chức danh, quyền sở hữu máy chủ hoặc nhãn trong hợp đồng.
3. Nhận diện được khi cùng một tổ chức mang vai trò khác nhau trong những hoạt động xử lý khác nhau.
4. Phân tích trách nhiệm của controller theo vòng đời dữ liệu: thu thập, sử dụng, chia sẻ, bảo vệ, lưu giữ, xóa và hỗ trợ quyền của chủ thể dữ liệu.
5. Đề xuất cơ chế phối hợp với processor, nhà cung cấp và những controller khác; nhận diện tình huống cần đánh giá tác động quyền riêng tư.
6. Lập bảng phân vai và kiểm tra được bằng chứng thực hiện trách nhiệm giải trình cho một tính năng sản phẩm.

## 2. Controller là ai?

### 2.1. Khái niệm cốt lõi

**Controller** là cá nhân, tổ chức hoặc chủ thể được pháp luật có liên quan xác định là bên **tự mình hoặc cùng bên khác quyết định vì sao dữ liệu cá nhân được xử lý và cách thức thiết yếu để xử lý dữ liệu đó**.

Hai câu hỏi giúp hiểu vai trò:

- **Mục đích (purposes):** Dữ liệu được xử lý để đạt kết quả gì? Ví dụ: giao đơn hàng, quản lý nhân sự, đánh giá gian lận, gửi bản tin, nghiên cứu hành vi.
- **Phương tiện thiết yếu (essential means):** Những quyết định cốt lõi nào xác định phạm vi xử lý? Ví dụ: nhóm người được thu thập, loại dữ liệu, người nhận, thời gian lưu, điều kiện truy cập, mức độ liên kết và các thông số ảnh hưởng đáng kể đến quyền của cá nhân.

Chẳng hạn, một cửa hàng quyết định thu địa chỉ để giao hàng và chọn nhà cung cấp vận chuyển. Cửa hàng thường có vai trò controller với quá trình thu thập thông tin giao hàng phục vụ đơn hàng. Nhà cung cấp vận chuyển cần được đánh giá riêng đối với từng cách sử dụng: có thể xử lý theo chỉ dẫn hoặc tự quyết định một mục đích độc lập theo pháp luật và hoạt động cụ thể.

**Điểm mấu chốt:** Một tổ chức có thể là controller dù không tự xây dựng ứng dụng, không vận hành cơ sở dữ liệu và thuê đối tác thực hiện hầu hết công việc kỹ thuật.

### 2.2. “Quyết định mục đích và phương tiện” không có nghĩa tự làm mọi thao tác

Controller có thể giao cho nhân viên hoặc nhà cung cấp:

- Chọn loại máy chủ, thiết lập backup, giám sát hiệu năng.
- Thực hiện nhập liệu, chuyển đổi định dạng hoặc hỗ trợ khách hàng.
- Chạy tác vụ xóa, xuất bản sao dữ liệu hoặc xử lý yêu cầu truy cập theo quy trình.
- Triển khai kiểm soát truy cập, mã hóa, kiểm thử bảo mật theo yêu cầu.

Việc ủy quyền hoặc thuê ngoài các thao tác này **không tự động chuyển vai trò quyết định mục đích** sang người vận hành kỹ thuật. Tuy nhiên, nhà cung cấp có thể trở thành controller đối với một hoạt động cụ thể nếu họ tự quyết định dùng dữ liệu cho mục đích riêng; khi đó cần xem lại sự phù hợp của vai trò và luồng chia sẻ.

### 2.3. Dữ liệu cá nhân thuộc phạm vi nào?

Vai trò controller gắn với **hoạt động xử lý dữ liệu cá nhân cụ thể**, không chỉ gắn với một cơ sở dữ liệu hay một hợp đồng. Dữ liệu cá nhân có thể bao gồm thông tin nhận diện trực tiếp và thông tin có thể giúp xác định một người khi liên kết với nguồn khác, tùy định nghĩa áp dụng.

Các thao tác cần xem xét bao gồm thu thập, ghi nhận, lưu, phân tích, đối chiếu, truy vấn, truyền, cung cấp cho bên nhận, cập nhật, hạn chế, lưu giữ và xóa. Dữ liệu trong log, thiết bị, công cụ phân tích, tập dữ liệu thử nghiệm và các bản sao cũng có thể nằm trong phạm vi nếu liên quan đến cá nhân.

Do đó, cần mô tả **mục đích + thao tác + dữ liệu + bên tham gia** trước khi kết luận bên nào là controller.

## 3. Phân biệt các vai trò trong hệ sinh thái dữ liệu

### 3.1. Bảng so sánh

| Vai trò | Câu hỏi xác định | Hành vi điển hình | Lưu ý |
| --- | --- | --- | --- |
| **Chủ thể dữ liệu (data subject)** | Thông tin đang liên quan đến người nào? | Khách hàng, nhân viên, bệnh nhân, người dùng ứng dụng | Là người có các quyền và lợi ích được bảo vệ theo luật áp dụng; không phải một bên xử lý chỉ vì họ tự nhập dữ liệu |
| **Bên kiểm soát (controller)** | Ai quyết định mục đích và phương tiện thiết yếu của hoạt động xử lý? | Doanh nghiệp xác định trường dữ liệu, cách sử dụng và thời hạn lưu của tính năng | Chịu trách nhiệm trong phạm vi vai trò và nghĩa vụ áp dụng; không nhất thiết trực tiếp cất giữ dữ liệu |
| **Bên xử lý (processor)** | Ai xử lý dữ liệu thay mặt controller và theo chỉ dẫn phù hợp? | Đơn vị hạ tầng xử lý dữ liệu khách hàng theo dịch vụ đã thỏa thuận | Có trách nhiệm riêng theo luật/hợp đồng; không được tự do chuyển dữ liệu sang mục đích độc lập |
| **Các bên đồng kiểm soát (joint controllers)** | Hai hay nhiều bên có cùng quyết định về mục đích và phương tiện thiết yếu của cùng hoạt động xử lý không? | Hai tổ chức cùng thiết kế một chương trình thu thập thông tin và quyết định cách sử dụng | Cần phân định trách nhiệm, cơ chế hỗ trợ cá nhân và thông tin minh bạch theo luật áp dụng |
| **Bên thứ ba hoặc bên nhận dữ liệu** | Ai được dữ liệu chuyển tới hoặc có quyền tiếp nhận? | Đối tác vận chuyển, phân tích, thanh toán hoặc quảng cáo | “Bên nhận” không tự cho biết họ là controller hay processor; xác định vai trò cho từng mục đích |
| **Nhà thầu phụ xử lý (subprocessor)** | Processor có sử dụng bên khác để xử lý theo chuỗi dịch vụ không? | Nhà cung cấp hạ tầng do đơn vị SaaS thuê | Cần xem xét cho phép sử dụng, nghĩa vụ chuyển tiếp và cơ chế kiểm soát theo luật/hợp đồng |

**Nhận diện vai trò là việc đánh giá chức năng thực tế.** Một hợp đồng tự gọi tất cả các bên là processor cũng không đủ nếu một bên thực sự tự quyết định mục đích mới. Ngược lại, việc một nhà cung cấp lựa chọn hệ điều hành hay công nghệ sao lưu không tự biến họ thành controller của toàn bộ dữ liệu khách hàng.

### 3.2. Một tổ chức có thể mang nhiều vai trò

Ví dụ một công ty cung cấp nền tảng bán hàng:

| Hoạt động xử lý | Mục đích và quyết định chủ yếu | Vai trò có thể có |
| --- | --- | --- |
| Lưu danh sách khách hàng mà một cửa hàng nhập vào phần mềm | Cửa hàng quyết định bán hàng và quản lý khách hàng; nền tảng xử lý theo chỉ dẫn | Cửa hàng: controller; nền tảng: processor đối với hoạt động này |
| Quản lý tài khoản nhân sự của chính công ty nền tảng | Công ty nền tảng quyết định quản lý người lao động của mình | Công ty nền tảng: controller |
| Phân tích dữ liệu khách hàng của cửa hàng để tạo hồ sơ quảng cáo riêng của nền tảng | Nền tảng tự xác định mục đích và phương tiện mới | Có thể phát sinh vai trò controller riêng và vấn đề về cơ sở xử lý, minh bạch, chia sẻ; cần đánh giá cụ thể |
| Hai công ty cùng thiết kế chương trình khách hàng chung và cùng quyết định mục đích, loại thông tin, cách tiếp cận | Quyết định chung đối với một hoạt động xử lý | Có thể là joint controllers đối với hoạt động chung |

Không nên gán **một vai trò cố định cho mọi loại dữ liệu của cả doanh nghiệp**. Nên phân tích theo tập hoạt động hoặc mục đích cụ thể, bởi hợp đồng, dòng dữ liệu và trách nhiệm có thể thay đổi giữa các chức năng.

### 3.3. Có chia sẻ dữ liệu thì có phải đồng kiểm soát không?

**Không nhất thiết.** Hai controller độc lập có thể chia sẻ dữ liệu trong một giao dịch mà không cùng quyết định mục đích và phương tiện của cùng hoạt động xử lý. Ví dụ, hai tổ chức có thể nhận dữ liệu phục vụ hai nghĩa vụ nghiệp vụ độc lập.

Tương tự, dùng chung một nền tảng kỹ thuật, cùng truy cập một dashboard hoặc cùng hưởng lợi từ một hoạt động không đủ để mặc định tồn tại joint controllership. Cần xem liệu các bên có **cùng tham gia quyết định những yếu tố cốt lõi** của hoạt động xử lý hay không.

Khi thực sự có joint controllers, cần làm rõ phân chia trách nhiệm thực hiện thông báo, hỗ trợ quyền, quản lý sự cố, bảo vệ dữ liệu và cách cá nhân tìm được đầu mối liên hệ theo yêu cầu áp dụng. Phân chia công việc nội bộ không đương nhiên làm mất các quyền mà cá nhân có theo luật.

## 4. Cách xác định controller trong một hoạt động xử lý

Không bắt đầu từ câu hỏi “dữ liệu do ai sở hữu?”. Hãy bắt đầu từ **hành động và quyết định**.

### 4.1. Sáu bước phân tích

1. **Khoanh vùng hoạt động:** Ví dụ “thu địa chỉ để giao hàng”, “phân tích sự kiện để cải thiện sản phẩm” hoặc “gửi bản tin quảng cáo”; tránh mô tả quá rộng là “xử lý dữ liệu khách hàng”.
2. **Liệt kê các bên:** Bộ phận kinh doanh, đơn vị vận hành sản phẩm, nhà cung cấp SaaS, đơn vị thanh toán, nhà cung cấp SDK, đối tác nhận dữ liệu.
3. **Tìm người quyết định mục đích:** Ai đề xuất và có quyền thay đổi lý do xử lý? Ai quyết định ngừng việc sử dụng dữ liệu cho mục đích đó?
4. **Tìm người quyết định phương tiện thiết yếu:** Ai quyết định nhóm chủ thể, loại dữ liệu, đối tượng nhận, thời gian lưu, liên kết dữ liệu và những yếu tố ảnh hưởng đáng kể đến cá nhân?
5. **Xem các chỉ dẫn, hợp đồng và hành vi thực tế:** Nhà cung cấp chỉ chạy tác vụ theo hướng dẫn hay có sử dụng thông tin cho mục đích riêng? Có bên nào cùng đưa ra quyết định cốt lõi?
6. **Ghi nhận vai trò theo từng hoạt động:** Kết luận tạm thời, bằng chứng, đầu mối chịu trách nhiệm và các vấn đề pháp lý cần xác minh; rà soát khi tính năng hoặc đối tác thay đổi.

### 4.2. Sơ đồ câu hỏi ra quyết định

~~~mermaid
flowchart TD
    A[Chọn một hoạt động xử lý dữ liệu cá nhân] --> B[Ai quyết định mục đích xử lý?]
    B --> C{Một bên hay nhiều bên cùng quyết định?}
    C -- Một bên --> D[Xem bên đó quyết định phương tiện thiết yếu]
    C -- Nhiều bên --> E[Đánh giá có cùng quyết định về một hoạt động hay không]
    E --> F{Có cùng quyết định cốt lõi?}
    F -- Có --> G[Có thể là joint controllers]
    F -- Không --> H[Phân tích các controller độc lập và luồng chia sẻ]
    D --> I[Controller đối với hoạt động được xét]
    I --> J[Ai xử lý thay mặt theo chỉ dẫn?]
    G --> J
    H --> J
    J --> K[Xác định processor hoặc vai trò độc lập của mỗi bên]
    K --> L[Ghi vào bản đồ xử lý và kiểm tra nghĩa vụ áp dụng]
~~~

Đây là sơ đồ **phân tích vai trò**, không phải công cụ kết luận pháp lý tự động. Một trường hợp có thể chứa nhiều hoạt động xử lý khác nhau; mỗi hoạt động có thể dẫn đến vai trò khác.

### 4.3. Những yếu tố dễ gây nhầm lẫn

- **“Ai mua phần mềm?”** Là dấu hiệu về quan hệ dịch vụ, nhưng chưa đủ xác định controller.
- **“Ai giữ mật khẩu quản trị cơ sở dữ liệu?”** Thể hiện quyền thao tác kỹ thuật, không tự quyết định mục đích xử lý.
- **“Ai thu phí từ khách hàng?”** Có thể liên quan đến hoạt động kinh doanh nhưng không đủ để xác định vai trò trong từng luồng dữ liệu.
- **“Ai viết chính sách quyền riêng tư?”** Có thể là bên chịu trách nhiệm truyền đạt thông tin, nhưng cần đối chiếu với quyết định thực tế.
- **“Ai nhận dữ liệu?”** Người nhận có thể là processor, controller độc lập hoặc một bên cùng kiểm soát; không thể kết luận chỉ từ việc nhận dữ liệu.
- **“Ai chịu trách nhiệm nếu đối tác xảy ra sự cố?”** Phải xem các vai trò, nghĩa vụ theo luật, hợp đồng và nguyên nhân thực tế; không có một câu trả lời chung chỉ dựa trên nơi đặt máy chủ.

## 5. Trách nhiệm của controller xuyên suốt vòng đời dữ liệu

Vai trò controller thể hiện ở những quyết định **trước khi thu thập** và các biện pháp **trong suốt quá trình xử lý**, không chỉ khi xảy ra sự cố.

| Giai đoạn | Quyết định controller cần làm rõ | Bằng chứng nên lưu giữ |
| --- | --- | --- |
| **Xác định mục đích** | Dữ liệu được dùng để làm gì, cho ai, trên cơ sở xử lý phù hợp nào? | Mục đích nghiệp vụ, căn cứ áp dụng, chủ sở hữu hoạt động |
| **Thiết kế và thu thập** | Cần thu những trường nào? Có phương án ít xâm lấn hơn không? | Bảng ánh xạ mục đích – trường dữ liệu, quyết định giảm thu thập |
| **Thông báo và lựa chọn** | Người liên quan cần được biết gì, khi nào, bằng hình thức nào? Có lựa chọn/quyền kiểm soát gì? | Nội dung thông báo, luồng sản phẩm, kết quả kiểm thử |
| **Lưu trữ và truy cập** | Ai được xem, sửa, xuất, kết nối hoặc xóa dữ liệu? | Ma trận phân quyền, chính sách bảo mật, nhật ký kiểm tra |
| **Sử dụng và suy luận** | Việc phân tích có phù hợp mục đích đã xác định? Có tạo hồ sơ hoặc suy luận nhạy cảm không? | Mô tả mô hình phân tích, kiểm soát quyền truy vấn, đánh giá tác động khi cần |
| **Chia sẻ** | Bên nhận nào, mục đích nào, trường nào, có quyền xử lý tiếp ra sao? | Bản đồ luồng dữ liệu, danh sách bên nhận, hợp đồng và rà soát |
| **Lưu giữ** | Thời hạn cần thiết và những nghĩa vụ lưu trữ nào áp dụng? | Lịch lưu giữ theo loại dữ liệu, cơ chế hết hạn |
| **Xóa hoặc kết thúc xử lý** | Khi hết mục đích hoặc có yêu cầu hợp lệ, dữ liệu và bản sao được xử lý thế nào? | Bằng chứng xóa, quy trình xử lý backup/nhà cung cấp |
| **Thay đổi và sự cố** | Ai đánh giá rủi ro khi có mục đích mới, đối tác mới hoặc nghi ngờ dữ liệu bị lộ? | Hồ sơ thay đổi, đánh giá tác động, nhật ký sự cố và quyết định thông báo |

### 5.1. Xác định mục đích và cơ sở xử lý

Mỗi hoạt động cần có **mục đích cụ thể, rõ ràng và phù hợp**, gắn với cơ sở xử lý theo pháp luật liên quan. Không có một cơ sở áp dụng giống nhau cho mọi quốc gia hoặc loại xử lý.

**Sự đồng ý** có thể là một cơ sở trong những trường hợp áp dụng, nhưng không được mặc định mọi hoạt động đều có thể dựa vào một ô chọn duy nhất. Cần xem khi nào pháp luật đòi hỏi sự đồng ý, điều kiện để sự đồng ý có giá trị, việc rút lại, các trường hợp được xử lý theo căn cứ khác và nghĩa vụ chứng minh tương ứng. Không dùng thông báo chung chung để che giấu mục đích mới.

Ví dụ: địa chỉ giao hàng được thu để giao đơn. Nếu muốn dùng địa chỉ chính xác để quảng cáo theo vị trí, controller phải đánh giá lại mục đích, mức cần thiết, cơ sở xử lý, tính minh bạch và khả năng lựa chọn theo quy định áp dụng. Việc **đã có dữ liệu** không đồng nghĩa được quyền **dùng cho mọi mục đích**.

### 5.2. Giảm thu thập và Privacy by Design

Controller cần biến mục đích thành yêu cầu dữ liệu tối thiểu. Với tính năng thống kê số lượt đặt lịch mỗi ngày, một bảng đếm tổng có thể đáp ứng mục đích mà không cần giữ danh sách người dùng và thời gian hành động cấp cá nhân trong hệ thống phân tích.

Một số quyết định thiết kế hiệu quả:

1. Thu thập đúng dữ liệu phục vụ chức năng đã xác định, tránh trường “để dành sau này”.
2. Dùng mức chi tiết thấp hơn khi đủ mục đích, như khu vực thay cho tọa độ chính xác.
3. Hạn chế định danh bền vững và hoạt động liên kết nhiều nguồn.
4. Đặt cấu hình mặc định theo hướng giảm xử lý không cần thiết.
5. Tách dữ liệu xác thực, vận hành, phân tích và quảng cáo khi mục đích và quyền truy cập khác nhau.
6. Đưa giới hạn trường, bên nhận, thời hạn lưu, thực hiện quyền và kiểm thử dữ liệu vào tiêu chí nghiệm thu.

**Privacy by Design** có nghĩa đưa trách nhiệm quyền riêng tư vào quyết định sản phẩm, kiến trúc, mua dịch vụ và vận hành ngay từ đầu. Không đợi đến khi viết xong hệ thống mới tìm cách bổ sung thông báo hoặc xóa dữ liệu.

### 5.3. Minh bạch với chủ thể dữ liệu

Controller phải xác định nội dung và cách cung cấp thông tin theo yêu cầu áp dụng; thông tin nên giúp cá nhân hiểu:

- Bên nào chịu trách nhiệm cho hoạt động xử lý và cách liên hệ.
- Những nhóm dữ liệu nào được xử lý và nguồn thu thập, khi cần công bố.
- Mục đích và cơ sở xử lý tương ứng theo luật áp dụng.
- Nhóm bên nhận, việc chia sẻ hoặc chuyển dữ liệu có liên quan.
- Thời gian lưu hoặc tiêu chí xác định thời gian lưu.
- Những quyền, lựa chọn và kênh gửi yêu cầu mà cá nhân có thể sử dụng.
- Những thông tin bổ sung cần thiết trong bối cảnh xử lý, ví dụ xử lý tự động hoặc rủi ro đáng kể nếu luật yêu cầu.

Minh bạch cần được kiểm chứng trên hành trình thực tế. Nếu ứng dụng truyền dữ liệu cho SDK ngay khi vừa mở nhưng thông báo chỉ xuất hiện sau khi người dùng hoàn tất đăng ký, cần xem lại thời điểm thông báo và cách xử lý.

### 5.4. Bảo mật và quản lý quyền truy cập

Controller xác định mức bảo vệ phù hợp với rủi ro, yêu cầu kỹ thuật và nghĩa vụ liên quan. Biện pháp có thể gồm mã hóa phù hợp, quản lý khóa, xác thực nhiều yếu tố, phân quyền tối thiểu, kiểm soát truy cập theo đối tượng, ghi nhật ký, sao lưu, kiểm thử và kế hoạch ứng phó.

Việc thuê processor triển khai các kiểm soát kỹ thuật không loại bỏ trách nhiệm của controller trong việc đánh giá, chọn lựa, giám sát và phản ứng phù hợp. Đồng thời, processor cũng có các nghĩa vụ trực tiếp theo luật/hợp đồng của mình; không nên diễn đạt rằng tất cả nghĩa vụ kỹ thuật chỉ thuộc controller.

### 5.5. Lưu giữ và xóa dữ liệu

Controller cần quyết định **giữ loại dữ liệu nào trong bao lâu và vì sao**. Thời hạn có thể khác nhau giữa hồ sơ giao dịch, dữ liệu kế toán, log an ninh, bản ghi phân tích và yêu cầu hỗ trợ.

Khi thời hạn kết thúc hoặc có yêu cầu hợp lệ, quy trình cần tính đến:

- Cơ sở dữ liệu chính và các phiên bản sao.
- Dữ liệu cache, hàng đợi, kho phân tích, log, tệp xuất và bản sao làm việc.
- Nhà cung cấp và các bên nhận dữ liệu cần phối hợp thực hiện.
- Bản sao lưu, thời hạn vòng đời backup, cơ chế phục hồi và hạn chế truy cập.
- Những dữ liệu phải tiếp tục lưu vì nghĩa vụ áp dụng và cách giới hạn mục đích sử dụng trong thời gian giữ lại.

Không nên hứa “xóa khỏi mọi hệ thống ngay lập tức” nếu kiến trúc hoặc nghĩa vụ lưu giữ chưa cho phép; thay vào đó phải xác định phạm vi, ngoại lệ, thời hạn và cơ chế xác minh đúng thực tế.

## 6. Controller và việc thực hiện quyền của chủ thể dữ liệu

Các quyền cụ thể, điều kiện, ngoại lệ và thời hạn xử lý phụ thuộc vào pháp luật áp dụng. Thường gặp các nhóm quyền như được thông tin, truy cập, đính chính, xóa, phản đối hoặc hạn chế xử lý, rút lại sự đồng ý trong trường hợp phù hợp, và những quyền khác theo hệ thống pháp luật tương ứng.

Một controller cần chuẩn bị **quy trình xử lý yêu cầu có thể vận hành**, chứ không chỉ đặt một địa chỉ email ở cuối chính sách.

### 6.1. Quy trình xử lý yêu cầu

~~~mermaid
flowchart TD
    A[Nhận yêu cầu của chủ thể dữ liệu] --> B[Ghi nhận loại yêu cầu và mốc tiếp nhận]
    B --> C[Xác minh danh tính với mức phù hợp]
    C --> D[Xác định hoạt động xử lý và hệ thống liên quan]
    D --> E[Đánh giá quyền, điều kiện và ngoại lệ áp dụng]
    E --> F[Phân công hệ thống nội bộ và processor thực hiện]
    F --> G[Kiểm tra kết quả, bản sao và bên nhận liên quan]
    G --> H[Phản hồi và lưu bằng chứng trong thời hạn áp dụng]
~~~

**Lưu ý:** Xác minh quá mức có thể tạo thêm rủi ro quyền riêng tư. Ví dụ, không nên mặc định yêu cầu mọi người gửi ảnh giấy tờ tùy thân nếu có thể xác minh an toàn bằng phương thức ít dữ liệu hơn. Ngược lại, phản hồi yêu cầu truy cập khi chưa xác minh đúng có thể tiết lộ dữ liệu cho người mạo danh.

### 6.2. Vai trò của processor trong luồng yêu cầu

Nếu dữ liệu nằm trên nền tảng thuê ngoài, controller thường là bên xác định cách phản hồi quyền của cá nhân trong phạm vi vai trò của mình, còn processor hỗ trợ tìm, xuất, cập nhật hoặc xóa theo cơ chế đã thỏa thuận và nghĩa vụ áp dụng. Hợp đồng và thiết kế API cần cho phép phối hợp kịp thời.

Ví dụ: khách hàng yêu cầu xóa hồ sơ tại cửa hàng. Cửa hàng phải xác định yêu cầu hợp lệ, những giao dịch cần giữ vì nghĩa vụ pháp lý và tập dữ liệu có thể xóa; nền tảng SaaS cần có công cụ hoặc quy trình thực thi đúng phạm vi được hướng dẫn. Nếu nền tảng có mục đích xử lý độc lập đối với một số dữ liệu, phần đó phải được phân tích và xử lý theo vai trò tương ứng.

### 6.3. Đo lường chất lượng thực hiện

Có thể theo dõi tỷ lệ yêu cầu được ghi nhận đầy đủ, tỷ lệ xử lý đúng thời hạn áp dụng, số lần cần chuyển cho đối tác, các loại lỗi xác minh, số bản sao bị bỏ sót và mức độ hoàn tất xóa. Khi đo lường, chỉ giữ dữ liệu chứng minh cần thiết; không tạo một kho dữ liệu yêu cầu quyền vô thời hạn.

## 7. Làm việc với processor và nhà cung cấp

### 7.1. Phải xác định quan hệ theo từng luồng

Khi mua phần mềm gửi email, dịch vụ lưu trữ hoặc nền tảng phân tích, controller cần hiểu chính xác **bên nhận xử lý dữ liệu nào, cho mục đích nào, theo hướng dẫn nào, trong thời gian bao lâu và có chuyển tiếp cho ai**.

Một nhà cung cấp có thể vừa xử lý thay mặt khách hàng, vừa có hoạt động riêng như quản lý tài khoản khách hàng của họ, thanh toán hoặc bảo đảm an ninh dịch vụ. Điều này không có nghĩa mọi mục đích riêng đều mặc nhiên phù hợp; mỗi hoạt động cần vai trò, căn cứ và thông tin minh bạch thích hợp.

### 7.2. Những điều khoản và kiểm soát thường cần cân nhắc

| Chủ đề | Câu hỏi khi làm việc với processor |
| --- | --- |
| Chỉ dẫn và phạm vi | Dữ liệu được xử lý theo chỉ dẫn nào, phục vụ mục đích gì và có ngoại lệ nào theo luật không? |
| Loại dữ liệu và nhóm chủ thể | Những nhóm thông tin và cá nhân nào đi vào dịch vụ? Có dữ liệu nhạy cảm không? |
| Bảo mật | Có biện pháp bảo vệ, kiểm soát truy cập, nhật ký, khôi phục và kiểm thử phù hợp không? |
| Nhân sự được tiếp cận | Có quy định hạn chế quyền, bảo mật thông tin và truy cập theo nhiệm vụ không? |
| Nhà thầu phụ | Có điều kiện cho phép sử dụng subprocessor, thông báo thay đổi và chuyển tiếp nghĩa vụ không? |
| Hỗ trợ quyền | Có công cụ, thời hạn phối hợp và đầu mối để thực hiện yêu cầu của cá nhân không? |
| Sự cố | Phát hiện, chuyển thông tin, hợp tác điều tra và bảo toàn chứng cứ theo cơ chế nào? |
| Kết thúc dịch vụ | Dữ liệu được xuất trả, xóa, giữ lại theo nghĩa vụ nào và xác minh kết quả ra sao? |
| Kiểm tra tuân thủ | Cung cấp thông tin, chứng nhận, kết quả đánh giá hoặc hình thức kiểm tra nào phù hợp? |
| Chuyển dữ liệu và địa điểm xử lý | Dữ liệu được xử lý ở đâu, bởi ai và có nghĩa vụ pháp lý bổ sung không? |

Hợp đồng là một biện pháp kiểm soát quan trọng nhưng **không thay thế kiểm chứng kỹ thuật**. Cần kiểm tra payload thực tế, quyền truy cập, cấu hình retention, báo cáo sự cố và tính khả dụng của chức năng xuất/xóa dữ liệu.

### 7.3. Khi nhà cung cấp muốn sử dụng dữ liệu cho mục đích riêng

Giả sử một processor đề nghị dùng nội dung giao dịch của khách hàng để đào tạo mô hình dùng chung cho nhiều khách hàng. Controller cần đánh giá liệu đây có còn là hoạt động theo chỉ dẫn và mục đích ban đầu hay không. Nếu xuất hiện mục đích độc lập, phải xác định vai trò tương ứng, cơ sở xử lý, thông báo, phạm vi dữ liệu, quyền và các điều kiện hợp đồng/pháp lý trước khi cho phép.

Từ “cải thiện dịch vụ” trong một điều khoản chung không đủ để giải thích mọi loại phân tích hoặc tái sử dụng. Cần mô tả thực tế dữ liệu nào được dùng, cách bảo vệ, sự cần thiết và hệ quả đối với người liên quan.

## 8. Trách nhiệm giải trình: chứng minh quyết định bằng hồ sơ

Controller cần tổ chức quản trị sao cho có thể giải thích và kiểm chứng được **ai quyết định gì, dựa trên thông tin nào, kiểm soát được triển khai ra sao**.

### 8.1. Bản ghi hoạt động xử lý

Một mẫu thông tin thực hành, chỉ mang tính minh họa:

~~~yaml
activity: "Giao đơn hàng"
controller: "Đơn vị kinh doanh vận hành cửa hàng"
owner: "Bộ phận vận hành đơn hàng"
purpose: "Xác nhận và giao hàng cho khách"
data_subjects:
  - "Người đặt hàng"
  - "Người nhận hàng"
data_categories:
  - "Tên người nhận"
  - "Số điện thoại liên lạc"
  - "Địa chỉ giao"
systems:
  - "Hệ thống quản lý đơn"
recipients:
  - "Nhà cung cấp giao hàng theo quan hệ đã xác định"
lawful_basis: "Xác định theo quy định áp dụng"
retention: "Theo lịch lưu giữ được phê duyệt"
data_subject_requests: "Quy trình hỗ trợ khách hàng"
security_controls:
  - "Phân quyền theo đơn hàng"
  - "Giới hạn trường khi gửi cho bên nhận"
  - "Nhật ký truy cập được bảo vệ"
review_trigger:
  - "Thêm mục đích dùng dữ liệu"
  - "Đổi nhà cung cấp"
  - "Thay đổi thời hạn lưu"
~~~

Mẫu trên không phải là cấu trúc dữ liệu bắt buộc theo luật. Giá trị thực tế nằm ở việc thông tin **đúng với luồng xử lý**, được phê duyệt bởi chủ thể có trách nhiệm và cập nhật khi thay đổi.

### 8.2. Phân công trách nhiệm vận hành

| Công việc | Đầu mối thực hiện thường gặp | Vai trò controller trong quyết định |
| --- | --- | --- |
| Đề xuất mục đích và dữ liệu | Chủ sản phẩm hoặc nghiệp vụ | Phê duyệt phạm vi, mục đích và căn cứ phù hợp |
| Thiết kế luồng thu thập | UX và kỹ thuật | Bảo đảm tối thiểu hóa, thông báo và kiểm soát lựa chọn |
| Đánh giá nhà cung cấp | Mua sắm, bảo mật, pháp chế, kỹ thuật | Quyết định phạm vi chia sẻ, điều kiện và giám sát |
| Quản lý truy cập | Chủ hệ thống, an ninh thông tin | Xác định và kiểm soát quyền phù hợp với mục đích |
| Xử lý yêu cầu cá nhân | Bộ phận hỗ trợ, quyền riêng tư, vận hành | Bảo đảm có đầu mối, quyết định điều kiện và kiểm chứng kết quả |
| Xóa và lưu giữ | Quản trị dữ liệu và kỹ thuật | Phê duyệt thời hạn, ngoại lệ và cơ chế xử lý bản sao |
| Ứng phó sự cố | An ninh, pháp chế, bộ phận quyền riêng tư | Đánh giá tác động, nghĩa vụ thông báo và hành động khắc phục |

Phân công các công việc này không thay thế việc xác định **chủ thể pháp lý** thực sự mang vai trò controller. Bảng có thể được dùng như khởi điểm để xây dựng ma trận trách nhiệm nội bộ phù hợp cấu trúc tổ chức.

### 8.3. Đánh giá tác động quyền riêng tư

**Privacy Impact Assessment (PIA)** và, trong những bối cảnh pháp luật tương ứng, **Data Protection Impact Assessment (DPIA)** giúp controller đánh giá mức cần thiết, tính tương xứng và rủi ro đối với người liên quan. Điều kiện phải lập đánh giá, nội dung và thủ tục có thể khác nhau giữa các hệ thống pháp luật.

Những hoạt động đáng cân nhắc đánh giá sâu:

- Theo dõi hành vi hoặc vị trí trên quy mô lớn.
- Xử lý dữ liệu nhạy cảm hoặc dữ liệu liên quan người dễ bị tổn thương.
- Dùng nhận dạng sinh trắc học hoặc tạo hồ sơ dự đoán có ảnh hưởng đáng kể.
- Liên kết nguồn dữ liệu trước đây được sử dụng cho mục đích riêng biệt.
- Chia sẻ hoặc chuyển dữ liệu phức tạp qua nhiều nhà cung cấp/khu vực.
- Triển khai quyết định tự động có khả năng ảnh hưởng lớn đến cá nhân.

Một bản đánh giá có thể bao gồm mô tả hoạt động, mục đích, nhóm dữ liệu, vai trò từng bên, luồng dữ liệu, phương án ít xâm lấn hơn, kịch bản gây hại, biện pháp giảm thiểu, rủi ro còn lại, người chấp thuận và điều kiện rà soát. **Controller cần chịu trách nhiệm đưa kết quả đánh giá vào thiết kế và vận hành**, không chỉ lưu tài liệu.

## 9. Ứng phó khi có sự cố dữ liệu cá nhân

Khi nghi ngờ rò rỉ, truy cập trái phép hoặc sử dụng dữ liệu sai mục đích, việc có một processor vận hành hệ thống không có nghĩa controller có thể đứng ngoài quy trình.

Controller cần phối hợp theo vai trò và nghĩa vụ áp dụng để:

1. **Tiếp nhận và xác minh tín hiệu:** Dữ liệu gì, hệ thống nào, hành động nào và thông tin nào đã được xác nhận?
2. **Khoanh vùng và giảm thiểu:** Thu hồi liên kết, hạn chế quyền, dừng luồng chia sẻ sai, vô hiệu hóa bí mật nếu cần; cân nhắc tác động vận hành.
3. **Bảo toàn bằng chứng:** Nhật ký, cấu hình, thời điểm thay đổi, bản ghi trao đổi và những hạn chế về độ đầy đủ của dữ liệu điều tra.
4. **Đánh giá ảnh hưởng:** Số người bị tác động, loại thông tin, khả năng nhận diện, phạm vi phơi lộ, nguy cơ tổn hại và biện pháp giảm thiểu.
5. **Xác định nghĩa vụ thông báo:** Phối hợp pháp chế hoặc bộ phận quyền riêng tư để đánh giá nghĩa vụ với cơ quan có thẩm quyền, cá nhân, đối tác và thời hạn theo pháp luật/hợp đồng áp dụng.
6. **Khắc phục và phòng ngừa lặp lại:** Sửa nguyên nhân, rà soát các luồng tương tự, kiểm tra bản sao và quyền, đánh giá hiệu quả rồi lưu bài học.

Không được suy luận từ “không tìm thấy bản ghi tải dữ liệu” thành “chắc chắn không có truy cập”. Tính sẵn có và độ bao phủ của log phải được đưa vào đánh giá.

**Lưu ý:** Thời hạn báo cáo, các ngưỡng xác định sự cố và trách nhiệm từng bên không có một quy tắc chung cho mọi quốc gia; người thực hiện cần kiểm tra yêu cầu có hiệu lực trong bối cảnh cụ thể.

## 10. Các tình huống thực hành

### Tình huống A — Website bán hàng thuê SaaS quản lý đơn

Một cửa hàng trực tuyến quyết định cần tên người nhận, điện thoại và địa chỉ để giao đơn. Cửa hàng thuê hệ thống SaaS để lưu đơn và tạo phiếu giao; nhà cung cấp SaaS chọn cơ sở dữ liệu, phương thức sao lưu và lịch cập nhật phần mềm. Sau đó nhà cung cấp đề xuất tự dùng toàn bộ lịch sử mua hàng để phân tích hành vi của người mua trên nhiều cửa hàng.

**Phân tích vai trò:**

1. Với hoạt động xử lý đơn hàng do cửa hàng quyết định, cửa hàng thường là **controller**; nhà cung cấp SaaS thường là **processor** nếu xử lý theo chỉ dẫn của cửa hàng.
2. Việc SaaS quyết định một số thông số kỹ thuật không tự khiến họ trở thành controller cho mục đích giao đơn.
3. Nếu SaaS tự quyết định dùng lịch sử mua hàng cho một mục đích độc lập, cần đánh giá liệu họ mang vai trò controller đối với hoạt động mới và có được phép thực hiện không.

**Việc controller cần làm:** Kiểm kê trường dữ liệu gửi vào SaaS, kiểm tra hợp đồng và bên nhận tiếp theo, giới hạn trường, thiết lập hạn lưu và hỗ trợ yêu cầu của cá nhân, kiểm tra thực tế quyền truy cập và chức năng xóa.

**Bài học:** Không gộp mọi hoạt động xử lý của cùng một nhà cung cấp vào một nhãn duy nhất.

### Tình huống B — Doanh nghiệp thuê dịch vụ xử lý bảng lương

Một doanh nghiệp quyết định trả lương và quản lý thông tin người lao động. Doanh nghiệp gửi dữ liệu cần thiết cho đơn vị chuyên tính lương. Đơn vị này xử lý theo hướng dẫn, đồng thời có thể phải thực hiện một số nghĩa vụ pháp lý trực tiếp trong bối cảnh hoạt động của họ.

**Phân tích vai trò:** Doanh nghiệp thường là controller đối với hoạt động quản lý nhân sự và tính lương mà mình xác định. Đơn vị thuê ngoài có thể là processor đối với tác vụ thực hiện theo chỉ dẫn; vai trò đối với các hoạt động độc lập, nếu có, phải đánh giá riêng.

**Việc controller cần làm:** Giảm số trường được chia sẻ, giới hạn nhân sự có quyền truy cập, thỏa thuận bảo mật và hỗ trợ quyền, xác định thời hạn lưu cùng cơ chế trả/xóa dữ liệu khi hết hợp đồng.

**Bài học:** Hoạt động thuê ngoài không xóa trách nhiệm quản trị dữ liệu nhân viên.

### Tình huống C — Hai tổ chức cùng tổ chức sự kiện

Hai đơn vị cùng thiết kế một biểu mẫu đăng ký sự kiện, cùng quyết định hỏi tên, email, chức danh, chia sẻ dữ liệu đăng ký giữa hai bên và sử dụng cho một chương trình chăm sóc sau sự kiện. Họ cùng lựa chọn thời hạn lưu và cách phản hồi người đăng ký.

**Phân tích vai trò:** Có dấu hiệu **joint controllers** đối với hoạt động thu thập và sử dụng chung vì hai bên cùng quyết định mục đích và phương tiện thiết yếu. Tuy nhiên, nếu sau đó mỗi bên tự sử dụng dữ liệu cho hoạt động riêng, cần phân tích riêng các hoạt động tiếp theo và điều kiện sử dụng thích hợp.

**Việc cần làm:** Ghi nhận quyết định chung, phân chia nhiệm vụ thông báo và phản hồi quyền, xác định đầu mối xử lý yêu cầu, trách nhiệm bảo vệ và xóa, kiểm tra cơ sở xử lý và nghĩa vụ áp dụng. Không giả định rằng một checkbox chung cho phép mọi bên thực hiện mọi mục đích.

**Bài học:** Joint controllership được xác định theo **quyết định chung thực tế**; một quan hệ hợp tác thương mại đơn thuần chưa đủ.

### Tình huống D — Dữ liệu phân tích ứng dụng và SDK bên ngoài

Đội sản phẩm quyết định ghi nhận sự kiện mở màn hình, đăng nhập và vị trí để cải thiện trải nghiệm. Một SDK phân tích nhận sự kiện từ ứng dụng, tự động bổ sung định danh thiết bị và địa chỉ IP, lưu một phần dữ liệu ở hệ thống khác.

**Câu hỏi để xác định vai trò và trách nhiệm:**

- Công ty vận hành ứng dụng quyết định mục đích và trường nào?
- SDK thu thập thêm những trường nào mặc định, có thật sự cần không?
- Nhà cung cấp SDK có dùng dữ liệu cho mục đích riêng hay chỉ theo chỉ dẫn?
- Ai xác định thời hạn lưu và phạm vi chia sẻ?
- Thông báo cho người dùng có mô tả đúng luồng dữ liệu không?

**Hướng xử lý:** Kiểm tra payload và chính sách SDK, giảm trường thu thập, giới hạn dữ liệu tự bổ sung, xác định lại vai trò theo từng mục đích, cập nhật kiểm soát chia sẻ và đánh giá tác động nếu có rủi ro đáng kể.

**Bài học:** Nhãn “SDK phân tích” không cho biết dữ liệu thực tế được xử lý ra sao; controller cần biết và kiểm soát kiến trúc đã triển khai.

## 11. Bảng kiểm dành cho người triển khai

| Câu hỏi cần xác minh | Bằng chứng mong đợi |
| --- | --- |
| Đã tách hoạt động xử lý theo mục đích cụ thể chưa? | Danh mục hoạt động, dữ liệu và mục đích |
| Có xác định controller, processor và các bên nhận cho từng hoạt động không? | Bản đồ vai trò và luồng dữ liệu, đầu mối phụ trách |
| Đã giải thích ai quyết định phương tiện thiết yếu chưa? | Biên bản quyết định về dữ liệu, người nhận, hạn lưu và truy cập |
| Có cơ sở xử lý và thông báo phù hợp theo quy định liên quan không? | Hồ sơ đánh giá, thông báo, kiểm thử trải nghiệm |
| Có thể giảm dữ liệu hoặc hạn chế khả năng liên kết không? | Quyết định thiết kế và yêu cầu kỹ thuật |
| Có kiểm tra processor và nhà thầu phụ không? | Điều khoản, danh sách bên nhận, kiểm thử cấu hình |
| Có luồng thực hiện quyền của chủ thể dữ liệu không? | Quy trình xác minh, xử lý và bằng chứng kết quả |
| Có hạn lưu và xử lý bản sao dữ liệu không? | Lịch retention, quy trình xóa, chính sách backup |
| Có đánh giá khi thêm mục đích, mô hình phân tích hoặc nhà cung cấp không? | Hồ sơ thay đổi, PIA/DPIA khi thích hợp |
| Có quy trình phối hợp sự cố và xác định nghĩa vụ thông báo không? | Runbook, đầu mối, diễn tập và hồ sơ xử lý |
| Có người chịu trách nhiệm duy trì thông tin vai trò không? | Chủ sở hữu bản ghi hoạt động và lịch rà soát |

## 12. Những nhầm lẫn thường gặp

**“Dữ liệu nằm trên máy chủ của nhà cung cấp nên nhà cung cấp là controller.”** Không nhất thiết. Vị trí và quyền quản trị kỹ thuật không tự trả lời ai quyết định mục đích xử lý.

**“Controller bắt buộc phải tự thu thập dữ liệu trực tiếp từ cá nhân.”** Không nhất thiết. Dữ liệu có thể đi qua nhiều hệ thống; điều quan trọng là quyết định đối với hoạt động xử lý.

**“Chỉ cần gọi một bên là processor trong hợp đồng thì vai trò đã chắc chắn.”** Không đủ. Vai trò phải phù hợp với hành vi và quan hệ xử lý thực tế.

**“Nhà cung cấp có thể dùng dữ liệu cho mọi việc vì đã ký hợp đồng.”** Không đúng. Phải xem mục đích, chỉ dẫn, cơ sở xử lý, giới hạn chia sẻ và nghĩa vụ áp dụng.

**“Hai bên có cùng truy cập dữ liệu nghĩa là joint controllers.”** Chưa chắc. Cần đánh giá quyết định chung về mục đích và phương tiện thiết yếu đối với cùng hoạt động.

**“Controller có thể chuyển hết trách nhiệm quyền riêng tư cho processor.”** Không thể giả định như vậy. Nhiệm vụ có thể được giao, nhưng vai trò và nghĩa vụ pháp lý cần xác định theo quy định áp dụng.

**“Có mã hóa là hoàn thành trách nhiệm.”** Mã hóa chỉ giải quyết một phần an ninh. Controller còn phải kiểm soát tính cần thiết, mục đích, minh bạch, quyền của cá nhân, chia sẻ và hạn lưu.

**“Khách hàng đồng ý một lần là mọi hoạt động sau này đều được phép.”** Không đúng như một nguyên tắc chung. Mục đích mới và cách xử lý mới cần được đánh giá lại theo quy định có hiệu lực.

## Kết luận

**Bên kiểm soát dữ liệu (controller)** được nhận diện thông qua **quyết định thực tế về mục đích và phương tiện thiết yếu của một hoạt động xử lý dữ liệu cá nhân**. Vai trò này có thể tồn tại ngay cả khi dữ liệu nằm ở nhà cung cấp thuê ngoài, và một tổ chức có thể là controller cho hoạt động này nhưng là processor cho hoạt động khác.

Để thực hiện tốt trách nhiệm, controller phải đưa bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu: xác định mục đích và cơ sở xử lý, thu thập tối thiểu, thông báo minh bạch, thiết kế theo Privacy by Design, kiểm soát truy cập và bên nhận, đặt hạn lưu, xóa dữ liệu theo nghĩa vụ và hỗ trợ quyền của chủ thể dữ liệu. Việc ghi nhận rõ vai trò, giám sát processor, đánh giá tác động và kiểm chứng kỹ thuật giúp biến trách nhiệm giải trình thành hoạt động có thể thực hiện và kiểm tra được.
