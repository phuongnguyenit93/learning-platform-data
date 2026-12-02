# Xác định nguồn, đích và đường đi dữ liệu

> **Chương:** Khám phá và lập bản đồ dữ liệu  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Tìm đúng nơi dữ liệu cá nhân được tạo hoặc tiếp nhận, xác định mọi điểm đến và mô tả được từng chặng truyền, xử lý, sao chép, biến đổi, chia sẻ, lưu giữ và xóa.

Một nhóm sản phẩm biết dữ liệu khách hàng nằm trong cơ sở dữ liệu tài khoản. Khi nhận yêu cầu xóa, họ xóa bản ghi ở đó và tin rằng đã hoàn thành. Tuy nhiên, cùng dữ liệu có thể còn trong CRM, công cụ phân tích, tệp xuất cho đối tác, nhật ký truy cập, chỉ mục tìm kiếm và bản sao lưu. Nếu chỉ biết **nơi lưu trữ chính**, tổ chức không thể giải thích dữ liệu đã đi đâu, ai đang sử dụng và cách thực hiện yêu cầu của cá nhân trên toàn hệ thống.

Đó là lý do **khám phá và lập bản đồ dữ liệu (data discovery and mapping)** là nền tảng của quản trị quyền riêng tư. Bản đồ đáng tin cậy phải trả lời ba câu hỏi: **dữ liệu đến từ đâu (nguồn), đến những đâu (đích), đi qua những đường nào (luồng dữ liệu)**. Nó còn cần ghi nhận **vì sao dữ liệu được xử lý, ai chịu trách nhiệm, dữ liệu đã thay đổi như thế nào và khi nào phải được xóa**.

Trong mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, kỹ năng này giúp hiện thực hóa mục đích xử lý rõ ràng, tối thiểu hóa dữ liệu, thông báo minh bạch, Privacy by Design, quản lý chia sẻ, lưu giữ và xóa, hỗ trợ quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **nguồn dữ liệu, điểm thu thập, hệ thống tiếp nhận, nơi lưu, bên nhận, đích cuối, đường truyền và phép biến đổi**.
2. Đọc và tự lập được sơ đồ luồng dữ liệu (Data Flow Diagram – DFD) cho một quy trình có dữ liệu cá nhân.
3. Phân biệt **data inventory**, **data flow mapping** và **data lineage**; biết khi nào dùng từng góc nhìn.
4. Phát hiện các đường đi dễ bỏ sót như SDK, API gateway, log, hàng đợi, cache, tệp xuất, dịch vụ SaaS và bản sao lưu.
5. Thu thập bằng chứng từ tài liệu thiết kế, hệ thống đang chạy và các đầu mối nghiệp vụ để xác minh bản đồ.
6. Gắn mỗi luồng với mục đích, loại dữ liệu, vai trò của các bên, kiểm soát truy cập, thời hạn lưu và cơ chế xử lý quyền của chủ thể dữ liệu.
7. Sử dụng bản đồ để đánh giá một tính năng mới, truy vết sự cố và hạn chế dữ liệu cá nhân lan rộng không cần thiết.

## 2. Nguồn, đích và đường đi: hiểu chính xác đối tượng cần tìm

### 2.1. Nguồn dữ liệu (source)

**Nguồn** là nơi dữ liệu phát sinh hoặc nơi hệ thống đang xét nhận dữ liệu từ đó. Cần phân biệt:

- **Nguồn gốc nghiệp vụ (origin):** Người dùng nhập thông tin trên biểu mẫu; thiết bị đo tạo dữ liệu; nhân viên lập hồ sơ; đối tác cung cấp một danh sách theo thỏa thuận.
- **Nguồn kỹ thuật trực tiếp (immediate upstream source):** Dịch vụ hoặc kho gửi dữ liệu vào bước hiện tại, ví dụ API gateway, CRM, event bus hoặc tệp CSV trên vùng lưu trữ tạm.
- **Nguồn dữ liệu dẫn xuất (derived source):** Hệ thống tính điểm, phân nhóm, liên kết hoặc suy luận từ dữ liệu đã có. Kết quả suy luận cũng có thể là dữ liệu cá nhân.

Trong một luồng, hệ thống A có thể là **đích của dữ liệu từ trình duyệt**, đồng thời là **nguồn của dữ liệu truyền đến hệ thống B**. Vì vậy “nguồn” và “đích” phải được ghi **theo từng chặng hoặc từng hoạt động xử lý**, thay vì gán một nhãn cố định cho cả hệ thống.

Ví dụ: Địa chỉ giao hàng do khách nhập là nguồn gốc nghiệp vụ; API đơn hàng là nguồn trực tiếp của thông điệp gửi đến dịch vụ vận chuyển. Nếu chỉ ghi “nguồn: API đơn hàng”, bản đồ sẽ bỏ mất **cách dữ liệu được thu thập ban đầu**.

### 2.2. Đích dữ liệu (destination)

**Đích** là hệ thống, kho, dịch vụ hoặc bên nhận mà dữ liệu được chuyển đến, được truy cập hoặc được lưu trữ tại đó. Đích có thể là:

| Loại đích | Ví dụ | Vấn đề cần làm rõ |
| --- | --- | --- |
| **Hệ thống nghiệp vụ** | Cơ sở dữ liệu đơn hàng, hồ sơ khách hàng, hệ thống nhân sự | Ai dùng dữ liệu, cho mục đích nào và trong bao lâu? |
| **Kho phân tích** | Data warehouse, data lake, bảng báo cáo | Có giữ định danh trực tiếp hoặc khả năng nối về cá nhân không? |
| **Bộ nhớ tạm** | Cache, hàng đợi, tệp upload tạm | Dữ liệu tồn tại bao lâu và có được xóa đúng cách không? |
| **Công cụ vận hành** | Access log, trace, hệ thống báo lỗi, hệ thống hỗ trợ | Có ghi payload, email, token, vị trí hoặc URL chứa dữ liệu cá nhân không? |
| **Dịch vụ bên ngoài** | Vận chuyển, thanh toán, email, SDK phân tích, SaaS | Vai trò bên nhận, trường được gửi, việc xử lý tiếp và nhà thầu phụ là gì? |
| **Bản sao dự phòng** | Backup, bản sao nhiều vùng, snapshot | Chu kỳ lưu, kiểm soát truy cập và xử lý sau khôi phục ra sao? |
| **Người nhận thủ công** | Nhân viên được cấp tệp, đối tác nhận báo cáo | Có kiểm soát đúng người nhận và việc sao chép/chuyển tiếp không? |

Đích **không nhất thiết là nơi dữ liệu được lưu lâu dài**. Ví dụ, công cụ kiểm tra gian lận có thể nhận dữ liệu trong thời gian ngắn và tạo ra kết luận trả về; luồng gửi dữ liệu tới công cụ đó vẫn cần được lập bản đồ.

### 2.3. Đường đi dữ liệu (path/flow)

**Đường đi** là chuỗi chặng mà dữ liệu đi qua từ nguồn đến một hoặc nhiều đích. Trên từng chặng, có thể xảy ra hoạt động:

1. **Truyền:** API call, webhook, message queue, đồng bộ cơ sở dữ liệu, tệp xuất hoặc email.
2. **Nhận và kiểm tra:** Xác thực nguồn, kiểm tra schema, lọc trường, phân quyền và xử lý lỗi.
3. **Biến đổi:** Chuẩn hóa, gộp, tách, băm, giả danh, tổng hợp, phân loại hoặc suy luận.
4. **Lưu hoặc sao chép:** Ghi vào bảng, tạo chỉ mục, backup, cache, log, bản sao phân tích.
5. **Chia sẻ hoặc truy cập:** Hệ thống khác subscribe sự kiện, nhân viên xuất báo cáo, đối tác tiếp nhận.
6. **Kết thúc:** Xóa, ẩn danh khi thực sự đáp ứng điều kiện, hoặc tiếp tục giữ theo nghĩa vụ hợp lệ.

Một đường đi có thể **phân nhánh**. Bản đồ tuyến tính dạng “trình duyệt → API → database” thường chưa đầy đủ khi cùng request còn tạo log, trace, telemetry hoặc hàng đợi.

### 2.4. Một số thuật ngữ thực hành

| Thuật ngữ | Ý nghĩa trong bản đồ |
| --- | --- |
| **Upstream / downstream** | Hệ thống ở chặng trước / sau xét từ một hệ thống hoặc phép xử lý cụ thể |
| **Ingress / egress** | Điểm dữ liệu đi vào / đi ra khỏi một hệ thống, vùng mạng hoặc phạm vi quản trị |
| **System of record** | Nguồn quản lý bản ghi nghiệp vụ được xem là chính thức; không có nghĩa là bản sao duy nhất |
| **Source of truth** | Nguồn tham chiếu được ưu tiên khi nhiều hệ thống có dữ liệu khác nhau; cần xác định theo từng loại dữ liệu |
| **Sink** | Điểm nhận hoặc nơi dữ liệu kết thúc trong một luồng đang xét |
| **Transformation** | Phép biến đổi tạo ra trường, định dạng, cấu trúc hoặc dữ liệu dẫn xuất mới |
| **Trust boundary** | Ranh giới giữa các miền có quyền, chủ thể chịu trách nhiệm hoặc mức tin cậy khác nhau |
| **Lineage** | Dấu vết quan hệ nguồn gốc, biến đổi và phụ thuộc của dữ liệu qua các hệ thống |

## 3. Phân biệt inventory, flow map và lineage

Ba công cụ này bổ sung cho nhau nhưng trả lời các câu hỏi khác nhau.

| Công cụ | Câu hỏi chính | Đơn vị ghi nhận | Ví dụ kết quả |
| --- | --- | --- | --- |
| **Data inventory – kiểm kê dữ liệu** | Tổ chức đang xử lý những nhóm dữ liệu nào, ở hệ thống nào? | Tập dữ liệu, bảng, ứng dụng, chủ sở hữu, loại dữ liệu | “CRM lưu email và lịch sử tương tác khách hàng” |
| **Data flow map – bản đồ luồng** | Dữ liệu được chuyển từ nguồn nào tới đích nào, qua đường gì, vì sao? | Một chặng truyền, hoạt động và quan hệ giữa các bên | “Checkout API gửi tên và địa chỉ tới dịch vụ giao hàng” |
| **Data lineage – dòng dõi dữ liệu** | Một trường hay báo cáo được tạo từ nguồn nào, đã biến đổi ra sao và phụ thuộc vào đâu? | Phụ thuộc theo bảng, cột, trường, phép biến đổi, phiên bản | “Bảng phân nhóm khách hàng lấy từ order_items + customer_accounts” |

**Inventory** cho biết nơi cần tìm. **Flow mapping** cho biết dữ liệu đã hoặc có thể di chuyển tới đâu. **Lineage** giúp truy ngược trường hoặc hồ sơ đến nguồn và truy xuôi xem thay đổi ở nguồn ảnh hưởng tới những nơi nào.

Trong công việc bảo vệ quyền riêng tư, cần nối ba góc nhìn để trả lời: “Dữ liệu vị trí chính xác xuất hiện ở những hệ thống nào, được suy ra từ đâu, có đi tới nhà cung cấp nào và khi có yêu cầu xóa cần xử lý những bản sao nào?”

### 3.1. Độ chi tiết của bản đồ

Có thể xây bản đồ theo nhiều lớp:

- **Lớp nghiệp vụ:** Chương trình đăng ký, giao đơn, hỗ trợ khách hàng, nghiên cứu người dùng.
- **Lớp hệ thống:** Ứng dụng, dịch vụ API, cơ sở dữ liệu, SaaS, đối tác.
- **Lớp luồng:** Kết nối API, sự kiện, bảng đồng bộ, tệp xuất, quyền xem dashboard.
- **Lớp dữ liệu:** Nhóm dữ liệu hoặc trường cụ thể, ví dụ email, mã người dùng, địa chỉ, token, vị trí.
- **Lớp biến đổi:** Quy tắc nối, làm sạch, băm, tổng hợp, tạo phân loại.

Không nhất thiết mô tả mọi byte gói tin. Chọn mức chi tiết **đủ để nhận diện mục đích, phạm vi dữ liệu, bên nhận, rủi ro và biện pháp kiểm soát**. Với trường có độ nhạy cảm cao hoặc luồng rủi ro lớn, có thể cần lineage ở mức cột hoặc thuộc tính.

## 4. Đặt ranh giới và xác định phạm vi trước khi khám phá

Một tổ chức có thể có hàng trăm ứng dụng và hàng nghìn luồng dữ liệu. Nên bắt đầu từ **mục đích nghiệp vụ hoặc một hành trình dữ liệu có thể xác minh**, rồi mở rộng có kiểm soát.

### 4.1. Chọn đơn vị khám phá

Ví dụ, chọn phạm vi “xử lý đơn hàng và giao hàng”:

- **Đầu vào:** Khách tạo đơn, nhân viên hỗ trợ chỉnh địa chỉ, đối tác cập nhật trạng thái.
- **Đầu ra:** Yêu cầu giao hàng, thông báo cho khách, báo cáo doanh thu, log vận hành.
- **Hệ thống thuộc phạm vi:** Web/mobile, gateway, order service, database, queue, dịch vụ thông báo và nhà vận chuyển.
- **Bên liên quan:** Chủ sản phẩm, kỹ thuật, an ninh, quản trị dữ liệu, đối tác, bộ phận pháp chế/quyền riêng tư.
- **Ngoại lệ cần ghi lại:** Chẳng hạn báo cáo kế toán được xem như một luồng nối tiếp, sẽ phân tích ở vòng kế tiếp; không được mặc định luồng đó không tồn tại.

Nên ghi **ngày và môi trường kiểm tra** (production, staging hoặc development), vì luồng thực tế có thể khác nhau. Tài liệu kiến trúc của môi trường thử nghiệm chưa đủ đại diện cho dữ liệu thực của môi trường production.

### 4.2. Bắt đầu từ dữ liệu cá nhân

Một số loại dữ liệu nên ưu tiên tìm kiếm:

- Thông tin nhận diện trực tiếp: họ tên, điện thoại, email, số giấy tờ.
- Định danh có thể liên kết: user ID, cookie ID, mã thiết bị, mã khách hàng.
- Dữ liệu tài chính, sức khỏe, vị trí, sinh trắc hoặc thông tin nhạy cảm tùy bối cảnh pháp lý.
- Lịch sử giao dịch, hành vi, sự kiện ứng dụng và suy luận về cá nhân.
- Thông tin xác thực: mật khẩu, token, khóa bí mật hoặc mã phiên; cần kiểm soát nghiêm ngặt và không sao chép vào hồ sơ bản đồ.

Mức độ liên quan đến cá nhân phải được đánh giá trong **bối cảnh khả năng liên kết**. Dữ liệu đã được giả danh vẫn có thể là dữ liệu cá nhân nếu tổ chức hoặc bên khác có thể nhận diện lại bằng thông tin bổ sung. Không khẳng định “ẩn danh” chỉ vì đã xóa cột tên.

## 5. Quy trình khám phá nguồn, đích và từng chặng

### Bước 1 — Xác định mục đích và chủ sở hữu hoạt động

Ghi rõ lý do dữ liệu được xử lý và nhóm chịu trách nhiệm nghiệp vụ. Ví dụ “xác nhận và giao đơn hàng” cụ thể hơn “cải thiện hoạt động”. Xác định ai có quyền thay đổi mục đích, loại dữ liệu hoặc bên nhận. Không suy vai trò controller hay processor chỉ theo tên nhà cung cấp.

### Bước 2 — Liệt kê các điểm tạo và điểm nhận dữ liệu

Đi từ hành trình thực tế: màn hình nhập, biểu mẫu, API, sự kiện, batch import, đối tác, hỗ trợ khách hàng, tích hợp tự động. Phỏng vấn người vận hành để phát hiện các luồng thủ công thường không có trong sơ đồ kỹ thuật.

Với từng điểm thu thập, xác định:

- Dữ liệu được người dùng trực tiếp cung cấp, quan sát tự động hay suy luận từ dữ liệu có sẵn?
- Nguồn kỹ thuật và nguồn gốc ban đầu có giống nhau không?
- Dữ liệu được thu vì mục đích nào; người liên quan được thông tin ra sao?
- Có cơ sở xử lý và điều kiện chia sẻ phù hợp theo quy định áp dụng không?

### Bước 3 — Tìm mọi chặng chuyển tiếp và bản sao

Đối chiếu nhiều góc nhìn: endpoint, sự kiện phát trên bus, consumer, cấu hình webhook, tác vụ ETL/ELT, lịch đồng bộ, cấu hình backup, job export, tài khoản nhà cung cấp và đường chuyển dữ liệu thủ công.

Tại mỗi kết nối, đặt câu hỏi: **đâu là bên gửi, đâu là bên nhận, những trường nào đi qua, bên nhận có ghi lại hay chuyển tiếp nữa không?**

### Bước 4 — Đánh dấu phép biến đổi và đường nối dữ liệu

Xác định các phép:

- Chuẩn hóa: tách họ tên, đổi định dạng số điện thoại, chuẩn hóa thời gian.
- Liên kết: nối user ID với đơn hàng, cookie với tài khoản, email với CRM.
- Giả danh: thay định danh trực tiếp bằng mã có bảng ánh xạ.
- Tổng hợp: từ sự kiện cá nhân sang số đếm theo ngày hoặc nhóm.
- Suy luận: dự đoán sở thích, nhóm rủi ro, địa điểm thường lui tới.

Một bảng kết quả suy luận có thể cần được xử lý như dữ liệu cá nhân dù không chứa các trường đầu vào ban đầu. Bản đồ nên chỉ ra **quan hệ nguồn gốc và nơi dữ liệu dẫn xuất được lưu hoặc chia sẻ**.

### Bước 5 — Ghi mục đích, vai trò và ranh giới tin cậy

Mỗi luồng cần có một người chủ trì xem xét. Đặc biệt đánh dấu nơi dữ liệu vượt từ hệ thống nội bộ sang SaaS, đối tác độc lập hoặc nhà thầu phụ; nơi chuyển môi trường hoặc khu vực lưu trữ; nơi quyền truy cập thay đổi đáng kể.

**Ranh giới kỹ thuật** và **ranh giới pháp lý** không phải lúc nào cũng trùng nhau. Một hệ thống nội bộ có thể xử lý dữ liệu cho mục đích khác; một nhà cung cấp có thể vận hành nhiều dịch vụ với vai trò khác nhau theo từng hoạt động.

### Bước 6 — Kiểm tra trạng thái thực tế và lưu bằng chứng

Không chỉ dựa vào tài liệu thiết kế. So sánh sơ đồ với API contract, cấu hình hệ thống, thông điệp mẫu **đã được che dữ liệu**, danh mục event, sơ đồ cơ sở dữ liệu, quyền truy cập và kết quả kiểm tra lưu lượng trong môi trường được phép.

Đánh dấu luồng nào **đã xác minh**, **mới do chủ hệ thống khai báo** hoặc **còn nghi ngờ**. Khi không được phép truy cập hoặc không có đủ log, ghi hạn chế và giao nhiệm vụ xác minh, tránh coi “không quan sát thấy” là “không tồn tại”.

### Bước 7 — Bổ sung vòng đời, quyền của cá nhân và xóa dữ liệu

Mỗi đích cần có chính sách lưu giữ; xác định cơ chế cập nhật, xóa, trả dữ liệu và xử lý khi kết thúc hợp đồng. Cần truy vết yêu cầu của chủ thể dữ liệu qua dữ liệu chính, bản sao, dữ liệu dẫn xuất, nhà cung cấp, log và backup trong phạm vi nghĩa vụ áp dụng.

### Bước 8 — Duyệt và duy trì bản đồ

Chủ nghiệp vụ, chủ hệ thống và đầu mối quyền riêng tư/an ninh cùng xác nhận phần liên quan. Thiết lập điều kiện buộc rà soát khi thêm trường, thêm SDK, thay nhà cung cấp, đưa dữ liệu sang vùng mới, thay mục đích, thay retention hoặc phát hiện luồng chưa khai báo.

Không coi sơ đồ đã vẽ một lần là bằng chứng luôn đúng. **Bản đồ là tài liệu sống**, cần có chủ sở hữu, phiên bản, ngày xác minh và danh sách chênh lệch phải xử lý.

## 6. Sơ đồ minh họa từ nguồn gốc đến các đích

Ví dụ một hệ thống thương mại điện tử xử lý địa chỉ giao hàng và dữ liệu đơn:

~~~mermaid
flowchart TD
    A[Khách hàng nhập thông tin giao hàng] --> B[Ứng dụng web hoặc mobile]
    B --> C[API gateway]
    C --> D[Dịch vụ đơn hàng]
    D --> E[(Kho đơn hàng)]
    D --> F[Thông điệp giao đơn đã giảm trường]
    F --> G[Đơn vị vận chuyển]
    G --> H[Webhook trạng thái]
    H --> D
    D --> I[Event bus]
    I --> J[Hệ thống thông báo]
    I --> K[Kho phân tích]
    C -. Metadata vận hành .-> L[Access log và monitoring]
    D -. Trace và thông tin lỗi .-> L
    E -. Sao lưu có kiểm soát .-> M[(Backup)]
    K --> N[Báo cáo tổng hợp]
~~~

**Đọc sơ đồ theo ba tầng:**

1. **Nguồn gốc:** Khách tạo thông tin tại màn hình giao hàng.
2. **Đường đi:** Ứng dụng → gateway → dịch vụ đơn hàng → kho; sau đó phân nhánh sang đối tác giao hàng, event bus, hệ thống thông báo và phân tích.
3. **Đích bổ sung:** Log, trace, backup và báo cáo. Những đích này có thể lưu dữ liệu ở thời gian và độ chi tiết khác nhau.

Sơ đồ minh họa **những khả năng cần khảo sát**, không khẳng định mọi hệ thống đều gửi dữ liệu tới tất cả nhánh. Ví dụ, nhánh “metadata vận hành” cần kiểm chứng có thực sự chứa dữ liệu cá nhân hay không và được giữ bao lâu.

### 6.1. Đọc một đường đi ở cấp trường dữ liệu

Giả sử \`deliveryAddress\` xuất hiện ở biểu mẫu:

| Chặng | Dữ liệu được dùng ra sao? | Kiểm soát và câu hỏi cần xác minh |
| --- | --- | --- |
| Form → API | Người dùng gửi địa chỉ để tạo đơn | Xác định mục đích, thông báo, HTTPS, không để địa chỉ trong URL |
| API → Order DB | Dịch vụ lưu địa chỉ cho đơn hiện hành | Phân quyền theo đơn, thời hạn lưu phù hợp |
| Order DB → Đối tác vận chuyển | Gửi các phần địa chỉ cần cho giao hàng | Đúng bên nhận, giới hạn trường, điều kiện chia sẻ và sử dụng tiếp |
| API/Order service → Log | Có thể ghi đường dẫn, trạng thái lỗi, đôi khi cả payload | Kiểm tra log thực tế, che hoặc không ghi dữ liệu chi tiết |
| Order DB → Backup | Sao lưu để phục hồi | Quản lý khóa, quyền, chu kỳ giữ và cơ chế xử lý sau khôi phục |
| Order DB → Kho phân tích | Có thể có ETL tạo báo cáo theo vùng | Kiểm tra xem có cần địa chỉ đầy đủ hay chỉ mã vùng/tổng hợp |

Nếu địa chỉ được biến đổi thành **khu vực giao hàng** cho báo cáo, cần ghi phép biến đổi và xác định kho báo cáo có còn khả năng truy ngược về từng người hay không. Tránh tự kết luận rằng dữ liệu dẫn xuất là ẩn danh.

### 6.2. Phân nhánh dễ bị bỏ sót

Khi điều tra một luồng, cần hỏi thêm:

- Gateway hoặc WAF có giữ bản sao request trong nhật ký không?
- Công cụ theo dõi lỗi có thu thập payload, header hoặc ảnh chụp phiên không?
- SDK có tự thêm IP, device ID hoặc URL?
- Event bus có consumer ít được biết đến hoặc dead-letter queue không?
- Có bản sao từ production sang môi trường thử nghiệm không?
- Có báo cáo CSV định kỳ gửi qua email hoặc thư mục chia sẻ không?
- Có tác vụ nhập lại, khôi phục dữ liệu hoặc đồng bộ chậm tạo bản sao sau yêu cầu xóa không?

Đối với mỗi câu trả lời “có thể”, hãy tìm bằng chứng. Không tự vẽ một đích thành “đã xác nhận” chỉ vì nó phổ biến trong những kiến trúc tương tự.

## 7. Cách thu thập bằng chứng mà vẫn bảo vệ dữ liệu

**Khám phá dữ liệu không nên trở thành lý do sao chép hàng loạt dữ liệu cá nhân sang nơi mới.** Ưu tiên khám phá **metadata và cấu hình** trước, chỉ xem mẫu dữ liệu thật khi có mục đích, quyền và biện pháp bảo vệ phù hợp.

### 7.1. Các nguồn bằng chứng thường dùng

| Nguồn bằng chứng | Có thể xác minh | Giới hạn cần lưu ý |
| --- | --- | --- |
| Tài liệu nghiệp vụ, sơ đồ kiến trúc | Mục đích dự kiến, chủ hệ thống, tích hợp được phê duyệt | Có thể cũ hoặc bỏ qua các luồng thủ công |
| API schema, OpenAPI, event schema | Trường dữ liệu có thể đi qua một interface | Không chứng minh được mọi trường thực sự được gửi trong production |
| Cấu hình ETL/ELT, job đồng bộ | Bảng nguồn, bảng đích, lịch chạy, phép biến đổi | Có thể còn công việc thủ công hoặc script ngoài hệ thống |
| Catalog DB, metadata warehouse | Bảng, cột, nhãn dữ liệu, chủ sở hữu | Tên cột có thể mơ hồ, phân loại tự động có sai số |
| Cấu hình SDK, web/mobile và mạng | Các endpoint và loại sự kiện được gửi | Hành vi phụ thuộc môi trường, phiên bản, lựa chọn của người dùng |
| Log kết nối đã giảm nhạy cảm | Endpoint, lượng truyền, lỗi và thời điểm | Không mặc định cho biết payload; thiếu log không chứng minh thiếu luồng |
| IAM, ACL và hợp đồng | Quyền truy cập, người nhận, trách nhiệm xử lý dự kiến | Quyền được cấp khác với quyền đã dùng; hợp đồng có thể không phản ánh hành vi |
| Phỏng vấn chủ hệ thống và vận hành | Tệp xuất, quy trình thủ công, luồng ngoài giờ, shadow IT | Cần kiểm chứng bằng cấu hình, mẫu quy trình hoặc bằng chứng khác |
| Quy trình khôi phục và backup | Nơi bản sao tồn tại, thời gian giữ, đường phục hồi | Cần kiểm tra chu kỳ và khả năng dữ liệu được tạo lại |

### 7.2. Thu thập bằng chứng có kiểm soát

Nên:

1. Sử dụng metadata: tên tập dữ liệu, loại trường, hệ thống, owner, nhãn phân loại và kết nối.
2. Dùng dữ liệu tổng hợp hoặc giả lập để thử luồng khi có thể.
3. Che định danh, token và nội dung cá nhân trong minh họa hoặc bằng chứng.
4. Giới hạn quyền tiếp cận tài liệu khám phá vì bản đồ có thể làm lộ nơi chứa dữ liệu nhạy cảm.
5. Ghi nguồn bằng chứng, thời điểm, môi trường và người xác nhận mà không đính kèm raw dump không cần thiết.

Tránh:

- Chạy truy vấn \`SELECT *\` và xuất toàn bộ dữ liệu cá nhân chỉ để kiểm tra có cột gì.
- Sao chép bí mật xác thực hoặc URL nội bộ có token vào tài liệu.
- Tạo tập dữ liệu thử từ production mà không có cơ sở và biện pháp bảo vệ thích hợp.
- Mặc định kết quả công cụ quét tự động chính xác hoàn toàn; cần xác minh những phát hiện có tác động.

### 7.3. Độ tin cậy của phát hiện

Có thể ghi ba mức đơn giản:

- **Đã xác minh:** Được đối chiếu với cấu hình đang hoạt động hoặc bằng chứng tương đương trong môi trường liên quan.
- **Được khai báo:** Có tài liệu/chủ hệ thống xác nhận nhưng chưa kiểm chứng kỹ thuật tại thời điểm khảo sát.
- **Chưa xác định:** Có tín hiệu tồn tại hoặc còn thiếu thông tin quan trọng về trường, bên nhận hay thời hạn lưu.

Gắn **ngày xác minh** và **phiên bản hệ thống** giúp đội ngũ biết bản đồ có còn phản ánh trạng thái hiện hành. Những khoảng trống phải được giao đầu mối xử lý, không để biến mất khi xuất báo cáo.

## 8. Chuẩn hóa kết quả thành bản ghi luồng dữ liệu

Một bản đồ chỉ đẹp về hình ảnh nhưng không có thông tin về dữ liệu và mục đích thì khó dùng để quản trị. Nên lưu được bản ghi có cấu trúc cho từng luồng quan trọng.

### 8.1. Những trường cần có

| Trường | Mục đích |
| --- | --- |
| \`flow_id\`, \`flow_name\` | Định danh và giải thích một luồng |
| \`business_purpose\` | Liên hệ luồng với mục đích nghiệp vụ được phê duyệt |
| \`data_origin\` | Nguồn gốc ban đầu của thông tin |
| \`source_system\`, \`destination_system\` | Hai đầu của một chặng |
| \`transfer_method\` | API, webhook, queue, batch, truy cập trực tiếp, export |
| \`data_categories\` hoặc \`fields\` | Loại dữ liệu, mức chi tiết, độ nhạy cảm |
| \`transformation\` | Phép lọc, chuẩn hóa, nối, băm, tổng hợp, suy luận |
| \`controller\`, \`processor\`, \`recipient\` | Vai trò các bên trong hoạt động cụ thể |
| \`processing_location\` | Nơi xử lý/lưu trữ, nếu cần để đánh giá nghĩa vụ |
| \`security_controls\` | Xác thực, phân quyền, mã hóa, audit và giới hạn truy cập |
| \`retention\`, \`deletion_procedure\` | Vòng đời dữ liệu tại đích và bản sao |
| \`data_subject_rights_path\` | Cách xử lý yêu cầu của cá nhân đến đích |
| \`owner\`, \`verification_status\`, \`last_verified\` | Trách nhiệm duy trì và độ tin cậy |
| \`evidence_reference\` | Tham chiếu đến tài liệu, cấu hình hoặc biên bản được kiểm soát |

Trường \`processing_location\` không nên bị đơn giản hóa thành một quốc gia nếu dữ liệu có thể được sao chép sang vùng khác hoặc được truy cập quản trị từ địa điểm khác. Cần xác minh vị trí thực tế và các yêu cầu pháp lý áp dụng.

### 8.2. Ví dụ bản ghi YAML minh họa

~~~yaml
flow_id: "shipping-001"
flow_name: "Gửi thông tin nhận hàng cho đơn vị vận chuyển"
business_purpose: "Thực hiện giao đơn đã đặt"
data_origin: "Người mua nhập ở bước thanh toán"
source_system: "order-service"
destination_system: "approved-shipping-provider"
transfer_method: "HTTPS API"
data_categories:
  - "Mã tham chiếu đơn"
  - "Tên người nhận"
  - "Số điện thoại liên hệ"
  - "Địa chỉ giao hàng"
transformation:
  - "Ánh xạ theo danh sách trường được phép"
  - "Không gửi lịch sử mua hàng hoặc điểm thưởng"
controller: "Đơn vị vận hành cửa hàng, cần xác minh theo hoạt động"
recipient_role: "Đánh giá theo hoạt động và điều kiện xử lý thực tế"
security_controls:
  - "Xác thực dịch vụ và phân quyền theo đối tác"
  - "TLS và bảo vệ khóa truy cập"
  - "Không ghi toàn bộ payload vào log thường"
retention: "Theo lịch lưu giữ đã phê duyệt tại từng bên"
deletion_procedure: "Theo quy trình và nghĩa vụ đã xác định"
data_subject_rights_path: "Bộ phận hỗ trợ phối hợp nhà cung cấp"
owner: "Nhóm quản lý đơn hàng"
verification_status: "declared"
last_verified: "Chưa xác minh kỹ thuật"
evidence_reference: "Tài liệu hợp đồng và API được quản lý nội bộ"
~~~

Đây là **mẫu học tập**, không phải dữ liệu hệ thống thật hay tuyên bố rằng vai trò của đối tác vận chuyển luôn là processor. Các giá trị cần thay bằng bằng chứng, phân tích vai trò và quyết định phê duyệt cụ thể. Không ghi bí mật, thông tin tài khoản thật hoặc dữ liệu khách hàng vào catalog.

### 8.3. Một luồng có thể tạo nhiều bản ghi phụ thuộc

Ví dụ \`shipping-001\` có thể kéo theo:

- Dịch vụ đơn hàng gửi sự kiện thành công lên event bus.
- Gateway tạo access log với một số metadata.
- Đối tác vận chuyển phản hồi trạng thái qua webhook.
- Kho backup sao chép dữ liệu đơn hàng.

Nếu các nhánh có **đích, mục đích hoặc retention khác nhau**, cần biểu diễn thành những luồng riêng có liên kết nguồn gốc thay vì gộp tất cả vào một dòng “chia sẻ thông tin giao hàng”.

## 9. Truy vết xuôi và truy vết ngược bằng lineage

Một bản đồ đầy đủ cần hỗ trợ cả hai chiều:

**Truy vết xuôi (forward tracing):** Biết trường nguồn hoặc sự kiện đầu vào, tìm các hệ thống/báo cáo/bên nhận phụ thuộc. Hữu ích khi thay schema, thêm dữ liệu nhạy cảm hoặc xử lý sự cố rò rỉ.

**Truy vết ngược (backward tracing):** Biết một bảng, báo cáo hoặc hồ sơ suy luận, tìm nguồn gốc và phép biến đổi đã tạo ra nó. Hữu ích khi giải thích nguồn dữ liệu, phát hiện sai mục đích hoặc xác minh tính chính xác.

### 9.1. Ví dụ bảng phụ thuộc

| Nguồn | Phép biến đổi | Đích | Có cần khả năng liên kết cá nhân? |
| --- | --- | --- | --- |
| \`orders.delivery_address\` | Chuẩn hóa địa chỉ | \`shipping_requests.address\` | Có, phục vụ giao đúng đơn |
| \`orders.delivery_address\` | Trích mã vùng | \`analytics.region_count\` | Có thể không cần, nếu tổng hợp đúng mức |
| \`orders.customer_id\` + \`orders.items\` | Nối và tính tổng | \`customer_spend_summary\` | Có, nếu tổng theo từng khách hàng |
| \`checkout_events\` | Đếm theo ngày | \`checkout_daily_totals\` | Có thể loại định danh nếu chỉ cần tổng số |

Một bảng được gọi là “báo cáo” có thể vẫn chứa dữ liệu cá nhân nếu từng dòng gắn với User ID hoặc nhóm rất nhỏ. Cần đánh giá khả năng liên kết và suy luận thực tế.

### 9.2. Tư duy duyệt đồ thị

Về mặt mô hình, có thể coi **hệ thống và tập dữ liệu là nút (node)**, **luồng hoặc phép biến đổi là cạnh (edge)**. Khi cần tìm nơi dữ liệu có thể đã đến, bắt đầu từ nút nguồn và duyệt theo các cạnh đầu ra. Khi cần truy nguồn một báo cáo, duyệt theo các cạnh đầu vào.

~~~text
Ví dụ đồ thị đã lập bản đồ:

checkout_form -> order_api -> orders_db
                         \-> operational_logs
orders_db -> shipping_export -> shipping_provider
orders_db -> analytics_job -> daily_region_report
orders_db -> backup_archive

Truy vết xuôi từ orders_db:
shipping_export, shipping_provider, analytics_job,
daily_region_report, backup_archive

Truy vết ngược từ daily_region_report:
analytics_job, orders_db, order_api, checkout_form
~~~

Đây là **quan hệ phụ thuộc**, không tự xác nhận rằng mọi dữ liệu ở \`orders_db\` đều có mặt trong từng đích. Để truy vết chính xác một trường, cần thêm ánh xạ ở mức cột/trường và quy tắc biến đổi. Để truy vết một người, còn cần cơ chế liên hệ bản ghi và đánh giá quyền được truy cập, tránh làm lộ dữ liệu khi tra cứu.

### 9.3. Khi nào dùng truy vết?

- **Thay đổi schema:** Nếu thêm ngày sinh vào event chung, ai sẽ nhận trường mới?
- **Ứng phó sự cố:** Một kho export bị mở công khai; dữ liệu xuất phát từ nguồn nào và có bản sao tại những nơi nào?
- **Yêu cầu xóa:** Sau khi xóa ở nguồn chính, cần gửi yêu cầu đến hệ thống nào và ngăn việc dữ liệu cũ được đồng bộ trở lại ra sao?
- **Đánh giá tác động:** Một tính năng mới muốn nối vị trí với hành vi mua hàng; những hệ thống và bên nhận nào sẽ nhận thêm khả năng suy luận?
- **Kiểm soát chất lượng:** Một báo cáo sai số liệu; lỗi phát sinh từ nguồn, phép biến đổi hay lịch đồng bộ?

## 10. Gắn bản đồ với nghĩa vụ quyền riêng tư

Lập bản đồ dữ liệu chỉ có ý nghĩa quản trị khi kết quả giúp trả lời về **mục đích, sự cần thiết, minh bạch, quyền và rủi ro đối với người liên quan**.

### 10.1. Xác định mục đích cho từng nhánh

Giả sử \`customer_email\` đi đến ba đích:

| Đích | Mục đích được đề xuất | Kiểm tra quyền riêng tư |
| --- | --- | --- |
| Hệ thống tài khoản | Đăng nhập và thông báo cần thiết | Có phù hợp với hoạt động tài khoản và cơ sở xử lý không? |
| Công cụ gửi hóa đơn | Chuyển chứng từ giao dịch | Có đúng bên nhận, phạm vi dữ liệu và thời hạn lưu không? |
| Nền tảng quảng cáo | Phân nhóm và quảng cáo | Có mục đích/cơ sở xử lý, minh bạch và lựa chọn phù hợp riêng cho hoạt động này không? |

**Cùng một trường dữ liệu** nhưng điều kiện xử lý có thể khác nhau ở từng nhánh. Không dùng câu “người dùng đã cung cấp email” làm cơ sở chung cho mọi đường đi.

### 10.2. Tối thiểu hóa thu thập và chia sẻ

Đối với mỗi cạnh, hỏi: Đích cần **nguyên trường**, **một phần trường**, **mã tham chiếu**, **dữ liệu đã giảm độ chính xác** hay chỉ **số liệu tổng hợp**?

Ví dụ, báo cáo số đơn theo tỉnh không nhất thiết cần chuyển địa chỉ đường phố và số điện thoại. Đối tác vận chuyển có thể cần địa chỉ đầy đủ để giao hàng nhưng không cần điểm thưởng hay toàn bộ lịch sử giao dịch.

**Privacy by Design** có thể được thể hiện bằng yêu cầu kỹ thuật cụ thể: data contract với allowlist trường, kiểm tra quyền theo bên nhận, định danh giới hạn phạm vi, luồng tách biệt theo mục đích và kiểm thử payload gửi đi.

### 10.3. Minh bạch về bên nhận và việc xử lý

Bản đồ giúp kiểm tra chính sách quyền riêng tư có phản ánh đúng **những bên hoặc nhóm bên nhận thực tế**, mục đích tương ứng và các thông tin phải cung cấp theo quy định áp dụng hay không.

Không cần công bố cấu trúc hạ tầng nội bộ đến mức gây rủi ro an ninh, nhưng không nên mô tả chung chung khi dữ liệu thực tế được dùng cho mục đích hoặc được chia sẻ ngoài phạm vi người liên quan có thể hiểu từ thông báo.

### 10.4. Vai trò controller, processor và bên nhận

Đối với mỗi luồng, cần xác định bên nào quyết định **mục đích và phương tiện thiết yếu**, bên nào xử lý **thay mặt và theo chỉ dẫn**, bên nào có mục đích độc lập và liệu có tình huống **cùng kiểm soát** hay không. Vai trò được phân tích **theo hoạt động cụ thể**, không suy từ tên nhà cung cấp hoặc việc có hợp đồng.

Thông tin này giúp xác định ai chịu trách nhiệm thông báo, phối hợp quyền của chủ thể dữ liệu, bảo vệ dữ liệu, giám sát nhà cung cấp và xử lý sự cố theo pháp luật/hợp đồng có liên quan.

### 10.5. Lưu giữ, xóa và chống tái tạo dữ liệu

Mỗi nút và cạnh lưu giữ dữ liệu có thể có thời hạn khác nhau:

- Cơ sở dữ liệu nghiệp vụ có lịch lưu giữ theo loại hồ sơ.
- Queue, dead-letter queue và cache có thời gian tồn tại kỹ thuật riêng.
- Log, trace và bản ghi lỗi có thời gian lưu phục vụ vận hành/an ninh.
- Kho phân tích, tệp export, backup, nhà cung cấp có chính sách riêng.

Bản đồ cần ghi được **nơi phải xóa**, **nơi có nghĩa vụ giữ lại**, **cách hạn chế sử dụng khi giữ lại** và **nơi có nguy cơ tái tạo dữ liệu sau xóa** từ replay, đồng bộ chậm hoặc khôi phục backup.

Không khẳng định rằng một yêu cầu xóa đã hoàn thành ở mọi nơi nếu bằng chứng mới xác nhận xóa ở cơ sở dữ liệu chính. Cần diễn đạt phạm vi và trạng thái xử lý chính xác.

## 11. Dùng bản đồ để đánh giá rủi ro và PIA/DPIA

**Privacy Impact Assessment (PIA)** hoặc, trong một số khung pháp luật, **Data Protection Impact Assessment (DPIA)** giúp đánh giá tính cần thiết, tương xứng và rủi ro đối với cá nhân khi xử lý dữ liệu. Bản đồ nguồn–đích–luồng là đầu vào quan trọng vì cho thấy dữ liệu đi đâu, được biến đổi như thế nào và ai có thể tiếp cận.

### 11.1. Những dấu hiệu nên ưu tiên xem xét sâu

| Dấu hiệu trên bản đồ | Câu hỏi đánh giá |
| --- | --- |
| Dữ liệu nhạy cảm qua nhiều hệ thống | Có thể giảm số bản sao, số người nhận hoặc độ chi tiết không? |
| Dữ liệu vị trí hay hành vi được nối dài hạn | Có phát sinh theo dõi, suy luận nhạy cảm hoặc xâm phạm kỳ vọng không? |
| Một nguồn gửi tới nhiều SDK/đối tác | Mục đích của từng bên nhận là gì? Hạn lưu và chuyển tiếp được kiểm soát không? |
| Một bảng dữ liệu phục vụ nhiều mục đích | Các nhóm có thể truy cập và tái sử dụng ngoài phạm vi cần thiết không? |
| Phân loại khách hàng bằng dữ liệu dẫn xuất | Có nguy cơ suy luận sai, phân biệt đối xử hoặc quyết định gây tác động đáng kể không? |
| Dữ liệu đi qua nhiều khu vực tài phán | Có nghĩa vụ bổ sung về chuyển và xử lý dữ liệu không? |
| Không xác định được owner hoặc thời hạn lưu | Ai chịu trách nhiệm khắc phục và chứng minh việc xử lý phù hợp? |
| Dữ liệu cá nhân xuất hiện trong log và công cụ hỗ trợ | Có thể giảm dữ liệu ghi nhận và hạn chế truy cập không? |

Điều kiện pháp lý phải lập PIA/DPIA và nội dung bắt buộc **khác nhau tùy hệ thống pháp luật áp dụng**. Bản đồ giúp xác định tình huống cần đánh giá, nhưng không tự thay thế việc phân tích pháp lý hoặc hồ sơ tác động.

### 11.2. Rủi ro từ sự thay đổi đường đi

Một quyết định kiến trúc tưởng như nhỏ có thể làm thay đổi quyền riêng tư:

- Thêm một trường vào event có nhiều subscriber.
- Đổi SDK sang nhà cung cấp khác có mặc định thu thập thêm metadata.
- Cho phép nhà phân tích truy vấn trực tiếp kho dữ liệu từng khách hàng.
- Tạo bản sao production phục vụ kiểm thử.
- Dùng dữ liệu vốn thu cho giao hàng để huấn luyện mô hình đề xuất.
- Đưa luồng xử lý sang khu vực lưu trữ hoặc bên nhận mới.

Khi đó, cần cập nhật bản đồ và kiểm tra lại **mục đích, cơ sở xử lý, thông báo, quyền, hợp đồng, kiểm soát và retention** trước khi chấp thuận thay đổi.

## 12. Kiểm chứng bản đồ và duy trì chất lượng

### 12.1. So sánh “dự kiến” với “thực tế”

Bản đồ nên phân biệt rõ:

- **Luồng được thiết kế:** Có trong tài liệu hoặc cấu hình dự kiến.
- **Luồng đang hoạt động:** Có bằng chứng triển khai hoặc dữ liệu truyền thực tế trong phạm vi khảo sát.
- **Luồng lịch sử:** Đã dừng nhưng còn dữ liệu ở đích, bản sao hoặc hợp đồng.
- **Luồng chưa xác minh:** Có tín hiệu hoặc lời khai nhưng chưa đủ bằng chứng.

Một tích hợp đã ngừng gửi API request **không có nghĩa toàn bộ dữ liệu trước đó đã được xóa**. Ngược lại, một endpoint có trong tài liệu không chứng minh người dùng thật sự đã gửi dữ liệu qua endpoint đó.

### 12.2. Quy tắc kiểm tra chất lượng

| Câu hỏi kiểm tra | Dấu hiệu cần sửa |
| --- | --- |
| Mỗi nút có tên, chủ hệ thống và loại dữ liệu không? | “Database chung” không rõ ai quản lý |
| Mỗi cạnh có nguồn, đích và mục đích không? | Mũi tên “sync” không rõ loại dữ liệu |
| Có nhánh ẩn và phép biến đổi không? | Không có log/queue/backup dù hệ thống được biết có dùng |
| Có mô tả nguồn gốc ban đầu không? | Chỉ thấy “nhận từ CRM”, không biết CRM lấy dữ liệu từ đâu |
| Có phân biệt dữ liệu dẫn xuất và dữ liệu gốc không? | Bảng điểm rủi ro không có lineage |
| Có xác định vai trò các bên và ranh giới chia sẻ không? | Một đích SaaS không có mục đích hoặc bên chịu trách nhiệm |
| Có retention và cơ chế xử lý quyền không? | Bản sao không có lịch xóa và owner |
| Có bằng chứng và ngày xác minh không? | Chỉ có sơ đồ cũ không biết còn hiệu lực hay không |

### 12.3. Chỉ số theo dõi có ích

Một số chỉ số vận hành có thể giúp chọn nơi kiểm tra:

- Tỷ lệ hệ thống xử lý dữ liệu cá nhân có **owner** và phân loại dữ liệu.
- Tỷ lệ luồng quan trọng có **nguồn, đích, mục đích, bên nhận và bằng chứng xác minh**.
- Số luồng chưa rõ mục đích, chưa rõ nguồn gốc hoặc chưa có thời hạn lưu.
- Số luồng ngoài danh mục được phát hiện qua rà soát.
- Số thay đổi tích hợp/schema đã được cập nhật vào bản đồ trước khi phát hành.
- Tỷ lệ đích liên quan có thể được tìm thấy khi xử lý một yêu cầu dữ liệu hoặc sự cố mô phỏng.

Không nên dùng “số lượng mũi tên trong sơ đồ” làm thước đo thành công. Chất lượng đến từ **mức độ đúng, khả năng truy vết, tính cập nhật và khả năng hành động**.

### 12.4. Cơ chế thay đổi và cập nhật

~~~mermaid
flowchart TD
    A[Đề xuất thay đổi tính năng hoặc tích hợp] --> B[Kiểm tra tác động đến nguồn, trường và đích]
    B --> C{Có luồng hoặc mục đích mới?}
    C -- Có --> D[Cập nhật bản đồ và đánh giá rủi ro]
    C -- Không --> E[Xác nhận không thay đổi dữ liệu liên quan]
    D --> F[Rà soát mục đích, thông báo, chia sẻ, retention và quyền]
    F --> G[Phê duyệt theo quy trình áp dụng]
    E --> G
    G --> H[Triển khai và xác minh luồng thực tế]
    H --> I[Ghi ngày xác minh và người chịu trách nhiệm]
~~~

Với thay đổi có rủi ro lớn, cần tiến hành PIA/DPIA hoặc rà soát chuyên môn theo quy định áp dụng trước khi triển khai. Không sử dụng sơ đồ như một thủ tục hình thức sau khi tính năng đã tự động bắt đầu chia sẻ dữ liệu.

## 13. Các tình huống thực hành

### Tình huống A — Phát hiện SDK phân tích nhận thêm dữ liệu

Một ứng dụng thương mại điện tử có sơ đồ chỉ ghi “app → backend → database”. Khi kiểm tra thực tế, nhóm phát hiện SDK phân tích còn nhận sự kiện mở màn hình, URL, mã thiết bị và đôi khi email sau đăng nhập.

**Phân tích nguồn–đích–luồng:**

1. **Nguồn gốc:** Hoạt động người dùng trong ứng dụng; thông tin tài khoản được liên kết sau đăng nhập.
2. **Nguồn kỹ thuật:** SDK tích hợp trong ứng dụng; có thể có các trường được thư viện tự thêm.
3. **Đích:** Endpoint của nhà cung cấp phân tích và những kho xử lý tiếp theo cần được xác minh.
4. **Đường đi và rủi ro:** Luồng trực tiếp từ ứng dụng tới bên thứ ba không xuất hiện trong sơ đồ backend, đồng thời có nguy cơ ghi nhận thông tin nhận diện không cần thiết.

**Hành động:** Cập nhật inventory và bản đồ, kiểm tra payload theo các trạng thái sử dụng, xác định bên nhận và vai trò, đối chiếu mục đích/thông báo, giảm trường và kiểm soát retention. Đánh dấu những nhánh chưa xác minh thay vì tự suy đoán nơi nhà cung cấp lưu dữ liệu.

**Bài học:** Quan sát đường đi thực tế ở **phía ứng dụng và các SDK**, không chỉ ở máy chủ do nhóm trực tiếp quản lý.

### Tình huống B — Yêu cầu xóa không tới hệ thống phụ

Một khách hàng yêu cầu xóa thông tin không còn cần thiết. Nhóm kỹ thuật xóa trong hệ thống tài khoản, nhưng địa chỉ email vẫn xuất hiện ở CRM và công cụ gửi bản tin vì hai hệ thống nhận bản sao qua job đồng bộ.

**Cách dùng bản đồ:**

1. Từ trường \`account.email\`, truy vết xuôi các luồng đồng bộ và bảng đích.
2. Đối chiếu từng đích với mục đích, cơ sở giữ lại và quyền/ngoại lệ có thể áp dụng.
3. Xác định luồng cập nhật/xóa đến CRM, nền tảng gửi email và các bản sao phát sinh.
4. Kiểm tra job đồng bộ có thể **tạo lại email sau khi xóa** hay không; thiết kế tín hiệu xóa hoặc xử lý phiên bản phù hợp.
5. Ghi kết quả thực hiện và những giới hạn thực tế của bản sao lưu/nhà cung cấp.

**Bài học:** Yêu cầu của chủ thể dữ liệu cần được truy vết qua **tất cả đường đi liên quan**, không chỉ đến nơi lưu dữ liệu gốc.

### Tình huống C — Báo cáo nội bộ tạo suy luận nhạy cảm

Nhóm nhân sự xuất bảng tổng hợp làm việc từ nhiều ứng dụng. Báo cáo chỉ có mã nhân viên và điểm đánh giá, nhưng nhóm quản trị có bảng ánh xạ mã với danh tính. Một dịch vụ phân tích mới muốn nhận toàn bộ bảng để dự đoán khả năng nghỉ việc.

**Phân tích:**

- Mã nhân viên là định danh có thể liên kết; không đủ cơ sở gọi dữ liệu đã ẩn danh.
- Báo cáo có **nguồn và phép biến đổi** từ nhiều hệ thống, cần truy vết từng trường.
- Dự đoán khả năng nghỉ việc là dữ liệu suy luận mới, có thể tác động đến người lao động.
- Đích phân tích mới và mục đích mới cần được đánh giá riêng, gồm rủi ro, vai trò bên nhận, minh bạch và yêu cầu pháp lý áp dụng.

**Hướng xử lý:** Lập lineage của các trường đầu vào và điểm số đầu ra, giảm dữ liệu khi có thể, giới hạn quyền truy cập, xem xét PIA/DPIA khi phù hợp và kiểm soát cách sử dụng kết quả.

**Bài học:** Bản đồ không chỉ theo dõi **dữ liệu được sao chép** mà còn theo dõi **thông tin mới được suy luận** từ nguồn cũ.

### Tình huống D — Tệp xuất thủ công nằm ngoài bản đồ

Một đội chăm sóc khách hàng tải CSV từ CRM để xử lý các yêu cầu khẩn cấp, lưu tạm vào thư mục chia sẻ, rồi gửi qua email cho nhà cung cấp hỗ trợ. Tích hợp này không có API nên không xuất hiện trong sơ đồ.

**Phân tích:**

- Nguồn kỹ thuật: CRM và tệp export.
- Đường đi: CRM → máy trạm hoặc vùng tạm → thư mục chia sẻ → email/tệp đính kèm → nhà cung cấp.
- Đích có thể gồm máy trạm, hộp thư, thư mục chia sẻ, bản sao tải về và hệ thống của đối tác.
- Rủi ro: sai người nhận, quyền tệp quá rộng, dữ liệu dư thừa, tồn đọng bản sao và thiếu chứng cứ xóa.

**Hướng xử lý:** Phỏng vấn người vận hành, ghi đầy đủ luồng thủ công, xác định dữ liệu thật sự cần chuyển và quyền nhận, chọn kênh được quản lý, đặt thời hạn và trách nhiệm xóa tệp, bổ sung quy trình phê duyệt/kiểm tra.

**Bài học:** Khám phá bằng kiến trúc tự động sẽ bỏ sót **luồng do con người thực hiện** nếu không kết hợp khảo sát nghiệp vụ.

## 14. Bảng kiểm sử dụng ngay

| Câu hỏi | Bằng chứng hoặc kết quả mong đợi |
| --- | --- |
| Đã nêu mục đích và phạm vi của hoạt động cần lập bản đồ chưa? | Tên hoạt động, chủ nghiệp vụ, hệ thống liên quan |
| Nguồn gốc dữ liệu ban đầu là gì? | Người cung cấp, hệ thống tạo, đối tác hoặc phép suy luận |
| Đã ghi các nguồn trực tiếp và đích của từng chặng chưa? | Danh sách luồng với ID, bên gửi, bên nhận |
| Loại dữ liệu và độ chi tiết trên mỗi chặng là gì? | Danh sách trường hoặc nhóm dữ liệu, nhãn phân loại |
| Có ghi phép biến đổi và khả năng liên kết về cá nhân không? | Quy tắc nối, giả danh, tổng hợp hoặc suy luận |
| Có xem xét các đường đi ngoài hệ thống chính không? | SDK, log, cache, queue, backup, export, SaaS, email |
| Ai chịu trách nhiệm và vai trò các bên là gì? | Owner, controller/processor/bên nhận theo hoạt động |
| Mục đích và điều kiện chia sẻ của mỗi nhánh đã được xác minh chưa? | Bản đồ mục đích, hợp đồng và xem xét phù hợp |
| Có thể giảm trường, số bản sao hoặc số bên nhận không? | Biện pháp tối thiểu hóa và thay đổi contract |
| Có hạn lưu và quy trình xóa tại các đích không? | Lịch lưu, trách nhiệm xử lý và kiểm chứng |
| Có hỗ trợ truy vết khi có yêu cầu của cá nhân không? | Forward/backward tracing và luồng phối hợp |
| Đã so sánh sơ đồ với thực tế đang chạy chưa? | Bằng chứng, trạng thái xác minh, thời điểm/phiên bản |
| Bản đồ có được bảo vệ và cập nhật theo thay đổi không? | Phân quyền tài liệu, owner, quy trình rà soát |
| Có rủi ro cần đánh giá tác động chuyên sâu không? | Quyết định PIA/DPIA hoặc rà soát theo quy định |

## 15. Những nhầm lẫn thường gặp

**“Biết dữ liệu nằm ở bảng nào là đủ.”** Bảng chính không cho biết dữ liệu đã được gửi cho bên nhận nào, biến đổi ra sao hoặc có bản sao ở đâu.

**“Nguồn dữ liệu luôn là máy chủ gửi request.”** Máy chủ gửi thường chỉ là nguồn của chặng hiện tại; nguồn gốc ban đầu có thể là người dùng, đối tác hoặc một phép suy luận.

**“Một sơ đồ mạng thay thế được bản đồ quyền riêng tư.”** Sơ đồ mạng có thể chỉ ra kết nối, nhưng bản đồ quyền riêng tư còn phải ghi mục đích, loại dữ liệu, người nhận, thời hạn lưu và quyền của cá nhân.

**“Đã mã hóa nên không cần biết dữ liệu đi đâu.”** Mã hóa hỗ trợ bảo mật nhưng không xác định sự phù hợp của mục đích, việc chia sẻ hay cách đáp ứng yêu cầu xóa.

**“Dữ liệu ở log hoặc cache không cần lập bản đồ.”** Những bản sao đó có thể chứa dữ liệu cá nhân hoặc bí mật; cần xác định nội dung thực tế và vòng đời.

**“Bên thứ ba chỉ là nơi chuyển tiếp, không cần đánh giá.”** Việc tiếp nhận, lưu, sử dụng và chuyển tiếp của bên nhận cần được xem xét theo hoạt động thực tế và quy định áp dụng.

**“Dữ liệu đã băm hoặc được dùng trong báo cáo thì không thể nhận diện.”** Khả năng liên kết và nhận diện lại phụ thuộc dữ liệu bổ sung, khóa ánh xạ, độ chi tiết và ngữ cảnh.

**“Sơ đồ được phê duyệt năm ngoái luôn đúng.”** Thêm SDK, consumer, trường dữ liệu hoặc nhà cung cấp có thể làm bản đồ lỗi thời; cần xác minh định kỳ và khi có thay đổi.

**“Không thấy lưu lượng trong một lần kiểm tra nghĩa là không có luồng.”** Một luồng có thể chạy theo lịch, chỉ kích hoạt khi lỗi hoặc chỉ phát sinh ở những tài khoản nhất định; phải ghi rõ giới hạn khảo sát.

## Kết luận

**Xác định nguồn, đích và đường đi dữ liệu** là công việc biến những hoạt động xử lý rải rác thành một **bản đồ có thể kiểm chứng**. Nguồn cho biết thông tin phát sinh từ đâu, đích cho biết ai hoặc hệ thống nào có thể tiếp cận, còn đường đi và lineage giải thích việc truyền, sao chép, biến đổi và suy luận giữa các điểm đó.

Một bản đồ hữu ích phải kết hợp **bằng chứng kỹ thuật, hiểu biết nghiệp vụ và trách nhiệm quản trị**. Khi gắn từng luồng với mục đích, dữ liệu tối thiểu, vai trò các bên, quyền truy cập, thông báo, thời hạn lưu và cơ chế hỗ trợ quyền của chủ thể dữ liệu, tổ chức có cơ sở thực hiện **Privacy by Design**, quản lý chia sẻ và xóa dữ liệu, đánh giá tác động quyền riêng tư và ứng phó sự cố trên toàn bộ vòng đời dữ liệu cá nhân.
