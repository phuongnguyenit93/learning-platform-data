# DPIA/PIA là gì? Đánh giá tác động bảo vệ dữ liệu và quyền riêng tư

## 1. Vì sao cần DPIA/PIA?

Một công ty triển khai ứng dụng di động để phục vụ khách hàng. Nhóm kỹ thuật dự kiến thu thập vị trí thiết bị, lịch sử giao dịch và các sự kiện thao tác để cải thiện sản phẩm. Nhóm phân tích đề xuất lưu dữ liệu chi tiết nhiều năm, còn đối tác quảng cáo muốn nhận mã định danh để đo lường chiến dịch.

Dù từng yêu cầu có lý do kinh doanh, khi ghép lại hệ thống có thể cho phép theo dõi hành vi, suy ra nơi ở, phân nhóm người dùng hoặc chia sẻ dữ liệu vượt kỳ vọng ban đầu. Một đợt kiểm thử bảo mật thông thường có thể cho biết máy chủ có mã hóa và quyền truy cập hay không, nhưng chưa trả lời đầy đủ: **việc xử lý có cần thiết, tương xứng, minh bạch và chấp nhận được đối với quyền riêng tư của con người hay không?**

**DPIA (Data Protection Impact Assessment)** và **PIA (Privacy Impact Assessment)** là các cách tiếp cận có cấu trúc để mô tả hoạt động xử lý, nhận diện tác động đến cá nhân, đánh giá tính cần thiết và các rủi ro, lựa chọn biện pháp giảm thiểu, đưa ra quyết định có trách nhiệm và theo dõi rủi ro còn lại.

Trong module `SECURITY_DATA_PROTECTION_PRIVACY`, DPIA/PIA kết nối toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, Privacy by Design, kiểm soát sử dụng và chia sẻ, lưu giữ, xóa dữ liệu cùng quyền của chủ thể dữ liệu.

**Ý chính:** DPIA/PIA không đơn thuần là bảng kiểm tra xem đã có mã hóa hay chưa. Đây là công cụ ra quyết định về **có nên thực hiện hoạt động xử lý này không, nếu có thì thực hiện với phạm vi và biện pháp nào**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích DPIA và PIA, điểm chung và khác biệt theo ngữ cảnh áp dụng.
2. Xác định khi nào cần sàng lọc hoặc thực hiện đánh giá đầy đủ, và vì sao nên làm trước khi triển khai.
3. Mô tả hoạt động xử lý dữ liệu, luồng chia sẻ, mục đích, cơ sở xử lý, các bên liên quan và vòng đời dữ liệu.
4. Phân tích tác động đối với quyền và lợi ích của chủ thể, đánh giá khả năng xảy ra và mức độ nghiêm trọng.
5. Đề xuất biện pháp giảm thiểu, đánh giá rủi ro còn lại và ghi nhận quyết định, trách nhiệm theo dõi.
6. Áp dụng tư duy DPIA/PIA cho một tình huống thực tế về analytics, định vị hoặc hệ thống nhiều microservices.

## 2. DPIA và PIA có nghĩa là gì?

### 2.1. DPIA: Data Protection Impact Assessment

**DPIA** thường được hiểu là **đánh giá tác động bảo vệ dữ liệu**, đặc biệt trong các khuôn khổ pháp lý sử dụng thuật ngữ này. Trọng tâm là mô tả và đánh giá hoạt động xử lý dữ liệu cá nhân, tính cần thiết và tương xứng, rủi ro đối với quyền và tự do của cá nhân, cùng các biện pháp được đưa ra để giảm rủi ro.

Một DPIA có chất lượng phải gắn với **hoạt động xử lý cụ thể**, không chỉ mô tả chung rằng tổ chức có hệ thống an ninh mạng. Ví dụ: “Đánh giá hoạt động sử dụng vị trí liên tục của nhân viên giao hàng để tối ưu tuyến đường” cụ thể và hữu ích hơn “Đánh giá ứng dụng di động”.

### 2.2. PIA: Privacy Impact Assessment

**PIA** thường được dịch là **đánh giá tác động quyền riêng tư**, được nhiều tổ chức và cơ quan sử dụng để đánh giá tác động của sản phẩm, hệ thống, quy trình hoặc chính sách đối với đời sống riêng tư và việc xử lý dữ liệu.

PIA có thể xem xét những câu hỏi rộng hơn nghĩa vụ bảo vệ dữ liệu ở một khuôn khổ cụ thể, như cảm giác bị giám sát, khả năng kiểm soát của người dùng, tác động của việc suy luận thông tin nhạy cảm hay nguy cơ phân biệt đối xử. Tuy nhiên, **tên gọi PIA không bảo đảm phạm vi luôn rộng hơn hoặc nhẹ hơn DPIA**; nội dung thực tế tùy luật, quy định ngành và phương pháp của từng tổ chức.

### 2.3. Điểm giống nhau và khác nhau

| Tiêu chí | DPIA | PIA |
| --- | --- | --- |
| Tên tiếng Anh | Data Protection Impact Assessment | Privacy Impact Assessment |
| Trọng tâm thường gặp | Xử lý dữ liệu cá nhân và rủi ro đối với quyền, tự do theo yêu cầu bảo vệ dữ liệu | Tác động quyền riêng tư của hoạt động, hệ thống hoặc chính sách |
| Bối cảnh | Có thể là nghĩa vụ pháp lý theo điều kiện cụ thể | Có thể là yêu cầu pháp lý, chính sách tổ chức hoặc phương pháp quản trị |
| Thời điểm | Nên thực hiện trước hoạt động xử lý có rủi ro thuộc phạm vi áp dụng | Nên thực hiện từ giai đoạn thiết kế để còn thay đổi phương án |
| Đầu ra | Mô tả xử lý, đánh giá tính cần thiết, rủi ro, biện pháp, quyết định | Những đầu ra tương tự, tùy khung phương pháp |
| Quan hệ | Có thể được tích hợp trong quy trình PIA chung | Một quy trình PIA đủ yêu cầu có thể bao gồm phần DPIA |

Không nên kết luận “đã làm PIA nên chắc chắn đáp ứng mọi nghĩa vụ DPIA” chỉ dựa trên tên biểu mẫu. Phải đối chiếu **nội dung, tiêu chí kích hoạt, trách nhiệm phê duyệt và yêu cầu của pháp luật đang áp dụng**.

### 2.4. Có phải mọi dự án đều cần một DPIA đầy đủ?

Không phải mọi hoạt động xử lý dữ liệu đều tự động thuộc diện bắt buộc thực hiện **DPIA theo một khuôn khổ pháp lý nhất định**. Nhưng tổ chức nên có bước **screening (sàng lọc)** nhất quán để quyết định cần đánh giá đầy đủ hay đánh giá nhẹ hơn, đồng thời lưu lý do.

Một hoạt động có thể không bắt buộc DPIA theo ngưỡng pháp lý này nhưng vẫn đáng thực hiện PIA theo rủi ro thực tế hoặc theo chính sách nội bộ. Ngược lại, không được dùng kết luận “rủi ro thấp” trong mẫu nội bộ để bỏ qua nghĩa vụ đánh giá chuyên biệt mà pháp luật đặt ra.

## 3. Phân biệt DPIA/PIA với các hoạt động gần nhau

| Hoạt động | Câu hỏi trọng tâm | Quan hệ với DPIA/PIA |
| --- | --- | --- |
| Security risk assessment | Hệ thống có thể bị tấn công, lạm dụng hay gián đoạn như thế nào? | Cung cấp bằng chứng và kiểm soát an ninh, nhưng không đủ để đánh giá toàn bộ quyền riêng tư |
| Threat modeling | Những tác nhân, đường tấn công và điểm yếu nào có thể xuất hiện? | Hữu ích để xác định rủi ro truy cập, tiết lộ, sửa đổi và mất dữ liệu |
| Privacy review | Thiết kế hoặc thay đổi cụ thể có đáp ứng nguyên tắc và chính sách quyền riêng tư không? | Có thể là bước sàng lọc hoặc đầu vào của PIA/DPIA |
| Data inventory/ROPA | Dữ liệu gì được xử lý, do ai, ở đâu, vì mục đích nào? | Là nguồn thông tin chính để mô tả hoạt động xử lý |
| Data flow mapping | Dữ liệu đi từ đâu, qua hệ thống nào và tới những ai? | Cho biết ranh giới chia sẻ, bản sao, lưu giữ và các điểm rủi ro |
| Vendor assessment | Bên thứ ba bảo vệ dữ liệu và thực hiện nghĩa vụ ra sao? | Cung cấp bằng chứng về bên nhận/xử lý dữ liệu |
| Transfer impact assessment | Việc chuyển dữ liệu giữa các quốc gia/địa điểm có tác động hoặc yêu cầu gì? | Có thể cần thực hiện riêng hoặc bổ sung vào DPIA tùy khuôn khổ |
| Incident response | Khi xảy ra sự cố thì phát hiện, khắc phục và thông báo như thế nào? | Bài học từ sự cố giúp cập nhật DPIA/PIA; không thay thế đánh giá trước xử lý |

**DPIA/PIA phải xem cả rủi ro do hệ thống hoạt động đúng thiết kế.** Ví dụ một công cụ theo dõi vị trí lưu và phân tích chính xác, không bị tấn công, vẫn có thể xâm nhập đời sống riêng tư nếu thu thập liên tục ngoài mục đích cần thiết.

## 4. DPIA/PIA phục vụ ai và quyết định nào?

Người đọc báo cáo có thể gồm chủ sản phẩm, nhóm kỹ thuật, người phụ trách quyền riêng tư, pháp chế, bảo mật, lãnh đạo phê duyệt và nhóm kiểm toán. Đầu ra phải đủ rõ để các bên ra quyết định:

- Có thể **loại bỏ** hoạt động xử lý không cần thiết không?
- Có thể giữ mục đích nhưng **giảm dữ liệu, thời gian lưu hoặc đối tượng theo dõi** không?
- Có phải thay đổi hợp đồng với nhà cung cấp, luồng chia sẻ hoặc cơ chế minh bạch và lựa chọn không?
- Những quyền nào của chủ thể có thể bị ảnh hưởng, và cách đáp ứng thực tế ra sao?
- Rủi ro còn lại sau kiểm soát là bao nhiêu, ai có thẩm quyền chấp nhận?
- Có cần trì hoãn triển khai, thử nghiệm giới hạn hoặc tham vấn cơ quan có thẩm quyền theo nghĩa vụ áp dụng không?
- Điều gì cần đo/kiểm tra định kỳ sau khi triển khai?

Kết quả không nhất thiết là “được” hay “không được” ngay lập tức. Một đánh giá tốt có thể dẫn tới **đổi kiến trúc, giảm phạm vi, thêm bước kiểm soát hoặc dừng phương án** khi rủi ro và nghĩa vụ chưa được xử lý đầy đủ.

## 5. Khi nào nên sàng lọc hoặc thực hiện đánh giá?

### 5.1. Các dấu hiệu cần xem xét DPIA/PIA

Tùy khuôn khổ pháp lý, những yếu tố sau thường gợi ý cần đánh giá kỹ:

1. Xử lý dữ liệu nhạy cảm, dữ liệu trẻ em hoặc của nhóm người dễ bị tổn thương.
2. Theo dõi hành vi, vị trí hoặc hoạt động một cách có hệ thống.
3. Thu thập hoặc liên kết dữ liệu ở quy mô lớn, trên nhiều nguồn, nhiều mục đích hoặc nhiều bên nhận.
4. Lập hồ sơ, chấm điểm hoặc dùng mô hình tự động để đưa ra quyết định ảnh hưởng đến cá nhân.
5. Dùng công nghệ hoặc mục đích mới mà tác động khó dự đoán.
6. Xử lý thông tin từ môi trường làm việc có bất cân xứng quyền lực, chẳng hạn theo dõi nhân viên.
7. Dùng dữ liệu sinh trắc học, giấy tờ định danh hoặc phương tiện nhận diện người dùng theo cách có rủi ro cao.
8. Chia sẻ dữ liệu rộng cho nhiều nhà cung cấp, đối tác hoặc qua các ranh giới pháp lý.
9. Kết hợp dữ liệu mà cá nhân khó dự đoán để suy ra trạng thái, hành vi hoặc đặc điểm nhạy cảm.
10. Dùng dữ liệu theo cách mà lỗi hoặc việc lạm dụng có thể gây thiệt hại lớn về tài chính, an toàn, danh dự hoặc quyền tiếp cận dịch vụ.

Đây là **tín hiệu sàng lọc**, không phải bảng liệt kê duy nhất hoặc tiêu chí pháp lý chính xác cho tất cả địa phương. Cần kiểm tra luật, danh mục hoạt động bắt buộc, hướng dẫn của cơ quan quản lý và chính sách ngành tại thời điểm triển khai.

### 5.2. Các câu hỏi screening

| Câu hỏi | Ví dụ câu trả lời làm tăng nhu cầu đánh giá |
| --- | --- |
| Có xử lý dữ liệu cá nhân không? | Có mã thiết bị ổn định liên kết được tới một người |
| Có thu thập dữ liệu mới không? | Bổ sung vị trí chính xác, liên tục |
| Có thay đổi mục đích không? | Dữ liệu chống gian lận sẽ dùng thêm cho quảng cáo |
| Có người nhận mới không? | Đối tác đo lường nhận sự kiện người dùng |
| Có thay đổi quy mô hoặc thời hạn? | Tăng lưu giữ từ vài ngày lên nhiều năm |
| Có hồ sơ/đánh giá cá nhân tự động không? | Chấm điểm ảnh hưởng quyền lợi khách hàng |
| Có dễ khiến chủ thể bất ngờ không? | Theo dõi ngoài thời gian dùng dịch vụ |
| Có đáp ứng được quyền của chủ thể không? | Không thể xác định/xóa dữ liệu đã chia sẻ |
| Có thay đổi công nghệ hoặc kiến trúc không? | Thay analytics nội bộ bằng fingerprinting |
| Có dữ liệu nhạy cảm hoặc đối tượng dễ tổn thương không? | Hồ sơ y tế, trẻ em, người phụ thuộc trong quan hệ lao động |

Nếu không phát hiện yếu tố rủi ro đáng kể, có thể ghi lại **kết luận screening**, người quyết định, bằng chứng và điều kiện phải sàng lọc lại. Nếu có yếu tố rủi ro cao, thay đổi quan trọng hoặc nghĩa vụ bắt buộc, thực hiện đánh giá chi tiết trước khi bắt đầu hoạt động xử lý thuộc phạm vi.

### 5.3. Đánh giá trước khi triển khai

Đánh giá sau khi tất cả kiến trúc đã cố định dễ trở thành thủ tục ký tên. Thời điểm hiệu quả là khi đội sản phẩm còn có thể chọn giữa “thu thập vị trí liên tục” và “chỉ lấy vị trí trong tác vụ đang diễn ra”, hoặc giữa “giữ dữ liệu chi tiết” và “chỉ giữ báo cáo tổng hợp”.

Có thể cần đánh giá bổ sung khi hệ thống đã hoạt động, nhất là khi phát hiện rủi ro hoặc mục đích mới. Việc đánh giá không hoàn thành bằng cách in báo cáo và cất vào một thư mục.

## 6. Quy trình DPIA/PIA từ đầu đến cuối

Một cách tổ chức thực hành là:

```mermaid
flowchart TD
    A[Ý tưởng / thay đổi xử lý dữ liệu] --> B[Screening: phạm vi và dấu hiệu rủi ro]
    B --> C{Cần đánh giá chi tiết?}
    C -->|Chưa cần| D[Ghi kết luận, căn cứ và điều kiện đánh giá lại]
    C -->|Có| E[Mô tả mục đích, dữ liệu, các bên, luồng và vòng đời]
    E --> F[Đánh giá tính cần thiết, tương xứng và căn cứ xử lý]
    F --> G[Nhận diện tác động đối với cá nhân]
    G --> H[Đánh giá khả năng, mức nghiêm trọng, rủi ro ban đầu]
    H --> I[Chọn biện pháp giảm thiểu và chủ sở hữu]
    I --> J[Đánh giá rủi ro còn lại]
    J --> K{Rủi ro và điều kiện triển khai đã xử lý phù hợp?}
    K -->|Chưa| L[Đổi thiết kế, giảm phạm vi, tạm dừng hoặc tham vấn theo nghĩa vụ]
    L --> F
    K -->|Đã đủ căn cứ| M[Phê duyệt có điều kiện và triển khai kiểm soát]
    M --> N[Kiểm tra thực tế, giám sát, đánh giá lại khi thay đổi]
    D --> N
```

**Quy trình có tính lặp:** một phương án giảm rủi ro có thể thay đổi luồng dữ liệu, kéo theo câu hỏi mới về bên nhận, thời hạn lưu hoặc quyền truy cập. Không nhất thiết mỗi vòng quay phải tạo lại toàn bộ tài liệu, nhưng quyết định phải có lịch sử và bằng chứng.

### Các giai đoạn và đầu ra

| Giai đoạn | Công việc | Đầu ra tối thiểu |
| --- | --- | --- |
| Screening | Kiểm tra dấu hiệu rủi ro và nghĩa vụ | Kết luận, căn cứ, người phụ trách |
| Scoping | Xác định dự án, hoạt động xử lý và giới hạn đánh giá | Mô tả phạm vi, các giả định |
| Data mapping | Liệt kê dữ liệu, hệ thống, bên nhận, lưu giữ/xóa | Sơ đồ luồng và data inventory |
| Necessity & proportionality | Kiểm tra mục đích, giảm thiểu, minh bạch, quyền | Đánh giá phương án và lý do chọn |
| Risk assessment | Xác định rủi ro đối với cá nhân | Risk register có khả năng/mức hậu quả |
| Mitigation | Thiết kế kiểm soát kỹ thuật và tổ chức | Kế hoạch hành động, chủ sở hữu |
| Residual risk | Đánh giá rủi ro sau kiểm soát | Mức còn lại, quyết định, điều kiện |
| Sign-off | Phê duyệt theo thẩm quyền và yêu cầu pháp lý | Quyết định có ngày, người duyệt |
| Monitoring | Kiểm chứng kiểm soát và thay đổi | Kết quả test, trigger đánh giá lại |

## 7. Xác định phạm vi đánh giá đúng cách

Một tổ chức có nhiều sản phẩm và luồng xử lý. Nếu phạm vi quá rộng (“đánh giá toàn bộ nền tảng”), rủi ro khó cụ thể. Nếu quá hẹp (“đánh giá một API”), báo cáo có thể bỏ qua dữ liệu đã đi tiếp tới đối tác.

**Đơn vị đánh giá nên là hoạt động xử lý có mục đích, cách vận hành và ranh giới dữ liệu có thể mô tả rõ.**

Ví dụ:

- **Quá rộng:** “Hệ thống thương mại điện tử”.
- **Quá hẹp:** “Endpoint `POST /events`”.
- **Phù hợp hơn:** “Thu thập và phân tích sự kiện sử dụng ứng dụng để tối ưu trải nghiệm mua hàng, gồm SDK di động, backend, kho analytics và bên xử lý đo lường”.

Phạm vi cần nêu **những gì được đưa vào** và **những gì tạm thời ngoài phạm vi**, kèm mối phụ thuộc. Không loại một nhà cung cấp ra ngoài chỉ vì “họ vận hành độc lập” nếu dữ liệu thực tế đang được gửi cho họ.

### Thông tin đầu vào quan trọng

- Mục tiêu nghiệp vụ và tính năng.
- Quy mô người dùng, nhóm chủ thể và khu vực cung cấp.
- Loại và nguồn dữ liệu.
- Các hành động xử lý: thu thập, tạo ra, phân loại, liên kết, chia sẻ, xuất, lưu, xóa.
- Danh sách hệ thống và luồng dữ liệu.
- Vai trò của các bên: người quyết định mục đích/phương tiện, bên xử lý, đối tác nhận dữ liệu.
- Thiết kế quyền truy cập, an ninh, retention, backup và xóa.
- Điều kiện pháp lý và thông báo cho cá nhân.
- Các giả định chưa xác minh, các quyết định chưa được đưa ra.

Một đánh giá không nên được phê duyệt dựa trên sơ đồ hệ thống lỗi thời. Nếu luồng dữ liệu chưa rõ, cần ghi mức độ bất định và yêu cầu xác minh trước khi thông qua những thay đổi quan trọng.

## 8. Lập bản đồ dữ liệu và các bên liên quan

Giả sử ứng dụng phân tích hành trình sử dụng của khách hàng:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Ứng dụng di động
    participant G as API / Event Gateway
    participant S as Analytics nội bộ
    participant V as Nhà cung cấp phân tích
    participant R as Dashboard vận hành

    U->>A: Sử dụng tính năng
    A->>A: Kiểm tra điều kiện thu thập cho từng mục đích
    A->>G: Sự kiện tối thiểu theo thiết kế
    G->>G: Kiểm tra mục đích, allowlist và quyền
    G->>S: Lưu sự kiện có TTL
    S->>R: Báo cáo tổng hợp
    opt Chỉ khi chia sẻ bên thứ ba đã được phép
        G->>V: Tập trường được phê duyệt
    end
    Note over G,V: Bản sao, log, backup và cơ chế xóa phải được đánh giá
```

Các dấu hỏi trong đánh giá không nằm chỉ ở chỗ có TLS:

- Ứng dụng có gửi IP hoặc mã tài khoản khi không cần không?
- SDK có tự thu thập thêm thuộc tính không nằm trong schema đã duyệt không?
- Nhà cung cấp có dùng dữ liệu cho mục đích riêng hay chia sẻ tiếp không?
- Nếu người dùng rút đồng ý khi áp dụng, cả luồng client lẫn server có ngừng gửi không?
- Dữ liệu đã đồng bộ sẽ được giữ trong analytics, log, backup và file xuất bao lâu?
- Có thể thực hiện yêu cầu truy cập/xóa dữ liệu liên quan đến chủ thể phù hợp với quyền và nghĩa vụ áp dụng không?

### Bảng kiểm kê luồng minh họa

| Điểm xử lý | Dữ liệu cần thiết | Bên có thể truy cập | Mục đích | Thời hạn dự kiến | Câu hỏi rủi ro |
| --- | --- | --- | --- | --- | --- |
| Thiết bị | Sự kiện và mã phiên ngắn hạn | Ứng dụng | Ghi nhận sử dụng tính năng | Chỉ trong hàng đợi gửi | Có bản sao trong SDK, cache hoặc log không? |
| API Gateway | Event schema đã lọc | Dịch vụ thu thập | Kiểm tra và chuyển tiếp | Theo nhu cầu xử lý | Có ghi nguyên request vào log không? |
| Kho phân tích | Sự kiện đã giảm chi tiết | Nhân sự analytics được phân quyền | Đo mức sử dụng | TTL theo mục đích | Có thể ghép hành trình riêng từng người không? |
| Dashboard | Số liệu tổng hợp | Nhóm sản phẩm | Ra quyết định cải tiến | Theo kỳ báo cáo | Nhóm quá nhỏ có làm lộ cá nhân không? |
| Nhà cung cấp | Trường đã ký duyệt | Bên nhận có hợp đồng | Báo cáo thuê ngoài | Theo hợp đồng và luật | Có bên xử lý phụ hoặc sử dụng thứ cấp không? |

Các thời hạn trong bảng là **tiêu chí phải xác định**, không phải khuyến nghị cố định. Một quy trình hoàn chỉnh cần ghi mốc/tiêu chí lưu giữ cụ thể cho từng loại dữ liệu và lý do lựa chọn.

## 9. Đánh giá tính cần thiết và tương xứng

**Necessity (tính cần thiết)** hỏi: với mục đích cụ thể này, dữ liệu hoặc thao tác có thực sự cần không? **Proportionality (tính tương xứng)** hỏi: mức xâm nhập vào quyền riêng tư có được giới hạn hợp lý so với mục tiêu và các phương án ít xâm nhập hơn không?

Các câu hỏi nên được đặt trước khi chọn thuật toán hay biện pháp bảo mật:

1. Mục đích có rõ ràng, cụ thể và được phép không?
2. Có cách khác đạt mục tiêu với ít dữ liệu hoặc độ chi tiết thấp hơn không?
3. Có cần định danh cá nhân, hay dữ liệu tổng hợp/ẩn danh phù hợp là đủ?
4. Có cần thu thập liên tục, hay chỉ ở lúc người dùng kích hoạt tác vụ?
5. Có cần giữ từng sự kiện lâu dài, hay chỉ giữ kết quả tổng hợp?
6. Có cần chia sẻ cho đối tác, hay có thể xử lý ở hệ thống nội bộ?
7. Các quyền và lựa chọn của chủ thể có được thiết kế thực thi được không?
8. Việc xử lý có thể gây bất lợi bất cân xứng cho một nhóm người không?

### Ví dụ: kiểm tra độ tuổi

Nếu mục tiêu chỉ là biết người dùng có đáp ứng một ngưỡng độ tuổi, cần cân nhắc giải pháp chỉ trả kết quả “đủ điều kiện/không đủ điều kiện” khi phù hợp thay vì chuyển toàn bộ ngày sinh cho mọi dịch vụ. Nhưng kết quả Boolean vẫn có thể tiết lộ thuộc tính cá nhân trong một số ngữ cảnh; cần bảo vệ đối tượng và mục đích nhận kết quả.

### Ví dụ: định vị nhân viên giao hàng

Mục đích “hiển thị vị trí nhân viên khi đang thực hiện đơn giao” không tự động đòi hỏi lưu vị trí chi tiết 24 giờ mỗi ngày. Có thể hạn chế thu thập khi đang làm việc, làm tròn/giảm độ chính xác, chỉ lưu lịch sử trong khoảng cần thiết và giới hạn người được xem. Đánh giá phải xem tác động giám sát nơi làm việc, không chỉ mục đích logistics.

## 10. Cơ sở xử lý, minh bạch và quyền của chủ thể dữ liệu

Một DPIA/PIA phải xác định **cơ sở xử lý hợp lệ theo luật áp dụng**, nhưng bản đánh giá **không tự tạo ra cơ sở xử lý**. Cũng không có quy tắc chung rằng “đã lấy đồng ý thì mọi hoạt động xử lý đều phù hợp”.

Các điểm cần đánh giá:

| Nội dung | Câu hỏi |
| --- | --- |
| Căn cứ xử lý | Hoạt động có cơ sở phù hợp, được xác định đúng cho loại dữ liệu và mục đích không? |
| Minh bạch | Cá nhân đã hoặc sẽ được thông báo rõ những gì về dữ liệu, mục đích, bên nhận và thời hạn? |
| Giới hạn mục đích | Dữ liệu có được dùng lại để lập hồ sơ, quảng cáo hoặc giám sát ngoài mục đích ban đầu? |
| Đồng ý/lựa chọn | Khi cần đồng ý, lựa chọn có thực chất, cụ thể, có khả năng thay đổi và rút lại theo luật không? |
| Quyền truy cập | Có thể xác định và cung cấp dữ liệu liên quan đúng người, đúng phạm vi không? |
| Quyền chỉnh sửa | Dữ liệu sai được sửa tại nguồn và các nơi đồng bộ như thế nào? |
| Quyền xóa/hạn chế | Quy trình xử lý dữ liệu ở bản sao, backup, đối tác và các ngoại lệ lưu giữ hợp lệ ra sao? |
| Khiếu nại/phản đối | Có đầu mối, kênh giải quyết và tài liệu hóa yêu cầu phù hợp không? |
| Quyết định tự động | Nếu hệ thống đưa ra kết luận ảnh hưởng cá nhân, có giải thích, kiểm tra, can thiệp hoặc khiếu nại theo nghĩa vụ không? |

Đối với hoạt động có nhiều quốc gia, cùng một luồng xử lý có thể chịu những nghĩa vụ khác nhau. DPIA/PIA cần ghi rõ **phạm vi pháp lý, nguồn yêu cầu đang có hiệu lực và người xác nhận**, thay vì lấy một mẫu chung áp dụng không kiểm tra.

Tại Việt Nam, tổ chức cần xác minh quy định hiện hành về đánh giá tác động xử lý dữ liệu cá nhân và các nghĩa vụ liên quan tại thời điểm triển khai. Không suy luận rằng mẫu DPIA của một hệ thống pháp luật khác tự động đáp ứng mọi yêu cầu tại Việt Nam.

## 11. Rủi ro quyền riêng tư được nhận diện như thế nào?

Để đánh giá chính xác, cần phân biệt bốn lớp:

1. **Hoạt động xử lý:** tổ chức làm gì với dữ liệu?
2. **Nguồn nguy cơ hoặc điều kiện:** quyền quá rộng, dữ liệu quá chi tiết, mô hình suy luận, đối tác, lỗi phân quyền, thời hạn lưu vô hạn...
3. **Tình huống ảnh hưởng:** hành vi, truy cập, tiết lộ, suy luận hoặc xử lý vượt mục đích cụ thể có thể xảy ra.
4. **Hậu quả đối với cá nhân:** lừa đảo, mất khả năng kiểm soát, phân biệt đối xử, bị theo dõi, lộ đời sống riêng, mất dịch vụ, thiệt hại tài chính...

Ví dụ diễn đạt yếu: “Có rủi ro lộ dữ liệu do bảo mật kém.”

Ví dụ rõ hơn:

> Khi một API đa tenant chỉ xác thực phiên mà không kiểm tra chủ sở hữu bản ghi, người dùng tenant A có thể đọc địa chỉ giao hàng của tenant B bằng cách đổi ID trong URL, dẫn đến tiết lộ vị trí và thông tin liên hệ của người nhận, tạo nguy cơ quấy rối hoặc lừa đảo.

Một phát biểu rõ giúp gắn **biện pháp cụ thể, cách kiểm thử và người chịu trách nhiệm**. Không nên chỉ điền “rủi ro: cao; giải pháp: mã hóa” mà không nói mã hóa chặn tình huống nào.

### Nhóm tác động thường gặp

- Mất bí mật: lộ email, định danh, số tài khoản, vị trí hoặc dữ liệu nhạy cảm.
- Mất toàn vẹn: thông tin sai dẫn đến quyết định bất lợi, xóa sai hoặc cập nhật trái phép.
- Mất sẵn có: dữ liệu cần thiết không sử dụng được, ảnh hưởng chăm sóc, dịch vụ hoặc quyền lợi.
- Giám sát và theo dõi: liên kết hoạt động, vị trí hay hành vi dài hạn ngoài kỳ vọng.
- Tái định danh và suy luận: kết hợp nhiều trường hoặc nguồn để suy ra cá nhân/thuộc tính nhạy cảm.
- Quyết định thiếu công bằng: phân loại, chấm điểm hoặc từ chối dịch vụ gây bất lợi không được giải thích phù hợp.
- Mất khả năng kiểm soát: không thể thay đổi lựa chọn, rút đồng ý, truy cập, sửa hay xóa dữ liệu theo quyền.
- Thiệt hại thứ cấp: mạo danh, lừa đảo, mất cơ hội, nguy hiểm cho an toàn cá nhân, tổn thương danh dự.

**Không phải mọi hậu quả đều xuất phát từ hacker.** Một hệ thống vận hành đúng chức năng nhưng thu thập liên tục và chia sẻ rộng vẫn có thể tạo rủi ro lớn với quyền riêng tư.

## 12. Đánh giá rủi ro: khả năng, hậu quả và mức không chắc chắn

Nhiều tổ chức sử dụng ma trận **khả năng xảy ra × mức độ tác động** để ưu tiên xử lý. Có thể dùng thang định tính:

| Khả năng | Diễn giải tham khảo |
| --- | --- |
| Thấp | Chỉ xảy ra trong điều kiện ít gặp và đã có kiểm soát đáng tin cậy |
| Trung bình | Có đường xảy ra thực tế; kiểm soát hoặc khả năng phát hiện còn hạn chế |
| Cao | Có thể xảy ra thường xuyên, diện tiếp xúc lớn hoặc đã có tín hiệu thực tế |

| Mức hậu quả | Diễn giải tham khảo |
| --- | --- |
| Thấp | Tác động có giới hạn, ngắn hạn, dễ khắc phục và không liên quan dữ liệu quá nhạy cảm |
| Trung bình | Có thể làm cá nhân mất kiểm soát thông tin, bị làm phiền, bị ảnh hưởng dịch vụ hoặc chịu bất lợi đáng kể |
| Cao | Có khả năng dẫn đến thiệt hại tài chính, phân biệt đối xử, mất an toàn cá nhân, tác động lâu dài hay khó khắc phục |

Một bảng ưu tiên đơn giản:

| Khả năng \ Hậu quả | Thấp | Trung bình | Cao |
| --- | --- | --- | --- |
| Thấp | Thấp | Thấp/Trung bình | Trung bình/Cao |
| Trung bình | Thấp/Trung bình | Trung bình | Cao |
| Cao | Trung bình | Cao | Cao |

Bảng này chỉ hỗ trợ **quản trị nội bộ**. Các mức và ngưỡng xử lý phải được tổ chức thống nhất, đối chiếu tiêu chí pháp lý phù hợp. Một rủi ro có hậu quả rất lớn không nên bị xem nhẹ chỉ vì chưa có sự cố tương tự trong quá khứ.

### Tác động và khả năng cần xét theo ngữ cảnh

- **Quy mô:** số cá nhân, số trường, khối lượng sự kiện, độ rộng chia sẻ.
- **Độ nhạy cảm:** hồ sơ y tế, định danh chính thức, lịch sử vị trí hoặc dữ liệu dễ suy luận.
- **Thời gian:** lưu trong vài phút hay nhiều năm, có thể tiếp tục theo dõi về sau không?
- **Nhóm bị ảnh hưởng:** trẻ em, người lao động, nhóm có nguy cơ bị tổn hại cao.
- **Khả năng liên kết:** bản ghi có thể ghép với tài khoản, dữ liệu công khai hay dữ liệu đối tác không?
- **Đối tượng truy cập:** ai có quyền xem, có nhóm người không được phép nhưng có khả năng tiếp cận?
- **Khả năng phục hồi:** chủ thể có thể sửa/xóa dữ liệu, phản đối kết luận hoặc giảm thiệt hại không?
- **Bằng chứng và bất định:** đã kiểm thử thực tế hay mới là giả định của nhà cung cấp?

Đánh giá cần nêu **mức tin cậy**, đặc biệt nếu số lượng người, hành vi bên nhận hoặc hiệu quả kiểm soát chưa được xác minh. “Chưa phát hiện rủi ro” không tương đương “không có rủi ro” khi bản đồ dữ liệu chưa hoàn chỉnh.

## 13. Risk register: biến nhận định thành hành động

Một risk register giúp tránh để đánh giá chỉ là mô tả dài mà không có hành động cụ thể.

| ID | Kịch bản và hậu quả | Rủi ro ban đầu | Biện pháp đề xuất | Owner | Rủi ro còn lại |
| --- | --- | --- | --- | --- | --- |
| R-01 | SDK gửi URL chứa mã khách hàng đến đối tác, tạo khả năng liên kết hành vi | Cao | Loại tham số nhạy cảm, giảm dữ liệu ở gateway, kiểm tra network request | Mobile lead | Trung bình nếu còn định danh theo phiên |
| R-02 | API báo cáo cho phép tải đơn của tenant khác, dẫn đến lộ địa chỉ | Cao | Server kiểm owner/tenant, test BOLA/IDOR, kiểm quyền export | API lead | Thấp sau test đạt |
| R-03 | Lưu lịch sử vị trí liên tục ngoài thời gian giao hàng, tạo nguy cơ giám sát | Cao | Chỉ thu lúc tác vụ đang hoạt động, giới hạn độ chính xác và thời hạn | Product owner | Trung bình |
| R-04 | Không thể xóa dữ liệu đã chia sẻ cho vendor sau yêu cầu hợp lệ | Cao | DPA/quy trình xóa, API hỗ trợ quyền dữ liệu, audit xác nhận | Vendor manager | Chưa xác định đến khi vendor xác nhận |
| R-05 | Nhân viên hỗ trợ xem toàn bộ log chứa ID và email | Trung bình/Cao | Redact từ nguồn, RBAC/ABAC và JIT, audit | Security owner | Thấp/Trung bình tùy hiệu quả |

Các mức chỉ mang tính minh họa; không thể đánh giá rủi ro còn lại “thấp” nếu biện pháp chỉ mới nằm trong backlog. Trạng thái cần tách **đề xuất**, **đã triển khai**, **đã kiểm chứng**.

Một bản ghi hữu ích nên có thêm: điều kiện kích hoạt, mức bất định, bằng chứng hỗ trợ, quyết định đối với rủi ro còn lại, người có thẩm quyền phê duyệt, thời hạn, kết quả kiểm thử, thời điểm đánh giá lại và liên kết ticket công việc.

## 14. Các biện pháp giảm thiểu: lựa chọn theo nguyên nhân

Không có một biện pháp duy nhất giải quyết mọi rủi ro. Nên ưu tiên thay đổi mục đích và dữ liệu ở nguồn khi có thể, sau đó dùng kiểm soát kỹ thuật/tổ chức phù hợp.

### 14.1. Giảm dữ liệu và mục đích

- Bỏ trường không cần thiết; thay dữ liệu cá nhân bằng kết quả tổng hợp khi đáp ứng đủ mục đích.
- Chỉ thu vị trí, ảnh hoặc dữ liệu hành vi trong lúc tác vụ thật sự cần.
- Giảm độ chính xác của thời gian, tọa độ, nhóm thông tin khi hợp lý.
- Tách sự kiện analytics sản phẩm khỏi dữ liệu dùng cho quảng cáo hoặc chống gian lận.
- Không giữ dữ liệu “đề phòng tương lai” mà chưa có mục đích cụ thể.

### 14.2. Kiểm soát truy cập và chia sẻ

- Kiểm tra quyền theo **bản ghi**, **trường**, **tenant**, mục đích và ngữ cảnh.
- Chỉ cấp quyền cho những dịch vụ thực sự cần giá trị gốc.
- Dùng tokenization/pseudonymization theo phạm vi khi có ích, không coi chúng là ẩn danh tuyệt đối.
- Áp dụng MFA, least privilege, quyền truy cập tạm thời và audit cho tác vụ nhạy cảm.
- Hợp đồng với bên xử lý phải xác định phạm vi dữ liệu, mục đích, retention, đối tác phụ và yêu cầu hỗ trợ quyền dữ liệu.

### 14.3. Bảo vệ kỹ thuật

- Mã hóa phù hợp khi truyền/lưu và quản lý khóa tách biệt.
- Loại dữ liệu nhạy cảm khỏi log, trace, crash report, URL và header.
- Giới hạn batch, query, export và quyền truy cập kho dữ liệu phụ trợ.
- Thiết kế TTL và xóa dữ liệu trên cache, backup, outbox, thiết bị và kho phân tích.
- Kiểm thử phân quyền, kiểm thử xâm nhập có phạm vi và giám sát sự cố.

### 14.4. Quyền lựa chọn, giải thích và kiểm soát của chủ thể

- Thông báo dễ hiểu về dữ liệu, mục đích, thời hạn và bên nhận.
- Khi cần đồng ý, thiết kế cơ chế đồng ý và rút lại có tác dụng thực tế.
- Cung cấp công cụ truy cập, sửa, xóa/hạn chế hoặc phản đối theo quyền áp dụng.
- Có cơ chế giải thích, kiểm tra con người hoặc khiếu nại với quyết định tự động khi yêu cầu.
- Tránh thiết kế buộc cá nhân phải từ bỏ quyền riêng tư không cần thiết mới dùng được một chức năng cơ bản, trong các bối cảnh điều kiện đó không phù hợp.

**Biện pháp phải xử lý đúng đường gây hại.** Ví dụ mã hóa database không ngăn đối tác được cấp quyền hợp lệ sử dụng dữ liệu cho mục đích vượt thỏa thuận. Vấn đề đó đòi hỏi giảm chia sẻ, ràng buộc mục đích, kiểm soát bên nhận và thực thi quản trị.

## 15. Rủi ro còn lại và quyết định chấp nhận

**Residual risk (rủi ro còn lại)** là rủi ro sau khi đã áp dụng và kiểm chứng những biện pháp giảm thiểu có liên quan. Nếu biện pháp chưa hoàn thành, đánh giá nên ghi nhận trạng thái giả định và không hạ rủi ro như thể đã có hiệu lực.

Ví dụ:

- Ban đầu, dữ liệu vị trí được thu thập liên tục, lưu 365 ngày, nhiều nhóm có quyền truy cập.
- Thiết kế mới chỉ thu trong chuyến giao hàng, dùng phạm vi tọa độ phù hợp, giữ trong thời hạn xác định và giới hạn vai trò xem.
- Rủi ro theo dõi giảm nhưng chưa bằng 0 nếu có thể liên kết lộ trình với danh tính hoặc người quản trị có quyền truy xuất lịch sử.

Báo cáo cần nêu rõ **rủi ro nào vẫn tồn tại, vì sao chưa thể loại bỏ và ai chấp nhận nó trên cơ sở gì**. Không dùng một chữ ký phê duyệt để biến hoạt động trái quy định thành hợp lệ.

### Khi rủi ro chưa được giải quyết

Một số lựa chọn có thể cần:

1. **Sửa thiết kế:** loại trường, thay thuật toán, giới hạn bên nhận hoặc chức năng.
2. **Giảm phạm vi:** thử nghiệm với dữ liệu tổng hợp, số lượng giới hạn hoặc thời hạn ngắn khi được phép.
3. **Bổ sung kiểm soát:** thực hiện kiểm thử, xác thực lại quyền, thu hồi quyền đối tác.
4. **Dừng hoặc hoãn triển khai:** khi thiếu cơ sở xử lý, chưa thể đáp ứng nghĩa vụ hoặc mức rủi ro không chấp nhận được.
5. **Tham vấn cơ quan có thẩm quyền trước xử lý**, nếu luật áp dụng yêu cầu trong hoàn cảnh rủi ro cao chưa giảm được.

Mức phê duyệt của tổ chức, vai trò người phụ trách quyền riêng tư và yêu cầu tham vấn bên ngoài phụ thuộc luật và cấu trúc quản trị. Không được dùng ma trận rủi ro nội bộ để bỏ qua nghĩa vụ pháp lý.

## 16. Ai chịu trách nhiệm thực hiện và phê duyệt?

| Vai trò | Trách nhiệm thường gặp |
| --- | --- |
| Chủ sản phẩm/đơn vị đề xuất | Mô tả mục đích, nhu cầu, phạm vi, phương án thay thế; chịu trách nhiệm thực hiện thay đổi thiết kế |
| Data owner/process owner | Xác nhận luồng dữ liệu, mục đích xử lý, quyền truy cập, lưu giữ và chia sẻ |
| Privacy/DPO hoặc đầu mối bảo vệ dữ liệu | Tư vấn phương pháp, nhận diện tác động, kiểm tra quyền và nghĩa vụ, theo dõi khuyến nghị |
| Security/architecture | Phân tích threat, thiết kế bảo mật, bằng chứng kiểm soát và thử nghiệm |
| Engineering/SRE | Mô tả thực tế hệ thống, triển khai biện pháp, cung cấp test và tài liệu vận hành |
| Legal/compliance | Xác nhận phạm vi pháp luật, căn cứ xử lý, thông báo, hợp đồng và nghĩa vụ tham vấn/báo cáo |
| Vendor management/procurement | Xác minh bên xử lý, nhà cung cấp phụ, chuyển dữ liệu và biện pháp của đối tác |
| Đại diện chủ thể hoặc nhóm bị ảnh hưởng | Góp ý về kỳ vọng, khả năng hiểu thông báo, tác động thực tế khi thích hợp |
| Người phê duyệt theo thẩm quyền | Xem rủi ro còn lại, các điều kiện chưa hoàn tất, quyết định triển khai hoặc hoãn |

Việc có bộ phận quyền riêng tư tư vấn **không tự chuyển mọi trách nhiệm khỏi bên chịu trách nhiệm hoạt động xử lý**. Mô hình phân công và nghĩa vụ pháp lý cụ thể phải được xác định theo luật và vai trò của tổ chức.

### Tham vấn chủ thể dữ liệu

Ý kiến người dùng/nhân viên hoặc đại diện của họ có thể giúp phát hiện tác động mà kỹ thuật chưa nhìn thấy, như sợ bị giám sát, khó hiểu cơ chế rút đồng ý hoặc bị thiệt thòi do hệ thống chấm điểm. Việc tham vấn cần phù hợp với loại xử lý, tính bảo mật và nghĩa vụ pháp lý, không mặc định phải công bố mọi cấu hình nội bộ nhạy cảm.

## 17. Ví dụ xuyên suốt: PIA/DPIA cho tính năng theo dõi vị trí khi giao hàng

### 17.1. Đề xuất ban đầu

Một doanh nghiệp muốn tối ưu tuyến giao hàng và cung cấp thời gian dự kiến cho khách. Nhóm sản phẩm đề xuất:

- Ứng dụng gửi tọa độ chính xác mỗi 10 giây.
- Thu thập liên tục kể cả ngoài ca làm.
- Lưu lịch sử 12 tháng để phân tích năng suất.
- Chia sẻ toàn bộ lịch sử với một đối tác công nghệ.
- Cho quản lý toàn công ty tìm lịch sử của mọi nhân viên.

Các thông số trên **chỉ là tình huống giả định**, dùng để đánh giá lý do cần thiết, tương xứng và quyền riêng tư.

### 17.2. Sàng lọc

Các dấu hiệu đáng chú ý: giám sát liên tục, vị trí chính xác, dữ liệu người lao động, lưu dài hạn, chia sẻ bên thứ ba và khả năng suy luận thói quen cá nhân. Nên thực hiện đánh giá chi tiết và kiểm tra nghĩa vụ theo pháp luật/quy định ngành áp dụng.

### 17.3. Mô tả mục đích và luồng

Mục đích hợp lệ giả định là tính ETA, phân công tuyến và điều tra sai lệch giao hàng khi cần. Các bên: nhân viên giao hàng, ứng dụng, API định vị, dịch vụ tính ETA, dashboard điều hành và nhà cung cấp định tuyến. Cần xác định ai quyết định mục đích và nhà cung cấp có được sử dụng dữ liệu cho mục đích riêng hay không.

### 17.4. Đánh giá cần thiết và phương án thay thế

| Thành phần | Đề xuất ban đầu | Phương án ít xâm nhập hơn |
| --- | --- | --- |
| Thời gian thu thập | 24/7 | Chỉ khi nhận và đang thực hiện chuyến giao, có trạng thái rõ |
| Độ chính xác | Tọa độ chính xác nhất tại mọi thời điểm | Độ chính xác theo nhu cầu ETA/định tuyến; có thể làm thô khi phù hợp |
| Tần suất | Mỗi 10 giây | Theo sự kiện, khoảng cách, thay đổi trạng thái hoặc chu kỳ được xác minh đủ dùng |
| Lưu dữ liệu | Lịch sử chi tiết 12 tháng | Giữ dữ liệu chi tiết ngắn theo mục đích, tổng hợp chỉ số cần thiết |
| Quyền quản lý | Mọi cấp quản lý xem mọi lộ trình | Phân quyền theo ca, đội, nhiệm vụ và lý do kiểm tra |
| Chia sẻ vendor | Toàn bộ lịch sử, mọi nhân viên | Dữ liệu đúng trường và thời gian cần cho định tuyến, hợp đồng giới hạn sử dụng |

Các phương án phải được thử về hiệu quả nghiệp vụ; không tự chọn con số retention hoặc tần suất từ thói quen mà thiếu bằng chứng.

### 17.5. Một số rủi ro

- **Rủi ro giám sát ngoài giờ:** thu tọa độ liên tục có thể suy ra nhà riêng, nơi sinh hoạt, thói quen cá nhân.
- **Rủi ro lạm dụng quyền quản lý:** người có quyền rộng tìm lịch sử cá nhân không có liên quan tới nhiệm vụ.
- **Rủi ro bên thứ ba:** nhà cung cấp có thể giữ dữ liệu lâu hoặc dùng cho phân tích khác.
- **Rủi ro rò rỉ:** nếu database/cache trên thiết bị hoặc API bị truy cập trái phép, lịch sử vị trí có thể gây nguy hiểm cho cá nhân.
- **Rủi ro chính xác:** định vị sai có thể dẫn đến đánh giá năng suất hoặc xử lý kỷ luật sai nếu hệ thống dùng dữ liệu cho quyết định nhân sự.

### 17.6. Biện pháp và quyết định

Thiết kế được sửa: chỉ thu khi tác vụ được bật theo mục đích đã xác định, giới hạn độ chính xác và dữ liệu lưu, phân quyền theo đội/ca, audit truy cập, contract vendor, minh bạch với người lao động và kiểm thử cơ chế tắt thu khi kết thúc ca. Nếu dùng dữ liệu cho đánh giá nhân sự, phải đánh giá riêng mục đích và tính công bằng.

**Kết quả DPIA/PIA mẫu** có thể là “chưa phê duyệt đến khi cơ chế giới hạn ngoài giờ và điều khoản với nhà cung cấp được triển khai, kiểm chứng”. Quyết định này có điều kiện và có cơ sở; không chỉ là “rủi ro cao nhưng đã ký”.

## 18. Ví dụ khác: phân tích hành vi với tracking pixel và fingerprinting

Một website bán hàng muốn tăng chuyển đổi, đề xuất sử dụng third-party pixel trên toàn bộ trang và fingerprint để nhận diện người dùng khi họ chặn cookie.

Từ góc nhìn DPIA/PIA:

1. **Mục đích:** đo tỷ lệ chuyển đổi, không mặc định cần theo dõi định danh dài hạn.
2. **Thu thập:** pixel có thể gửi IP, URL, thời điểm, metadata thiết bị và mã liên kết. Fingerprint có thể suy ra cùng thiết bị qua nhiều phiên.
3. **Tác động:** giảm khả năng kiểm soát, liên kết hành vi, dữ liệu nhạy cảm bị suy ra từ trang đã xem; khả năng theo dõi sau khi người dùng đã từ chối mục đích quảng cáo.
4. **Phương án thay thế:** analytics tổng hợp, attribution ít dữ liệu, giảm URL/referrer, không dùng fingerprint để né lựa chọn.
5. **Kiểm soát:** áp dụng cơ chế pháp lý phù hợp cho từng mục đích, chặn tích hợp trước điều kiện được phép, kiểm tra cả script/network/server-side, có quy trình rút đồng ý và xóa dữ liệu theo phạm vi áp dụng.
6. **Đối tác:** xác định trường thực tế gửi, mục đích đối tác và bên xử lý phụ, thời hạn lưu và quyền sử dụng thứ cấp.
7. **Residual risk:** xem liệu vẫn còn khả năng liên kết thông tin cá nhân và làm lộ hành vi nhạy cảm hay không.

Một câu trả lời “đã băm email nên không còn dữ liệu cá nhân” là không đủ. Email băm hoặc fingerprint ổn định vẫn có thể giúp liên kết đến người dùng, tùy phương pháp, mục đích và dữ liệu bổ sung.

## 19. Mẫu đề cương một báo cáo DPIA/PIA

Một báo cáo có thể được cấu trúc như sau:

```yaml
assessment:
  id: PIA-EXAMPLE-001
  title: "Đánh giá hoạt động phân tích sự kiện sử dụng ứng dụng"
  status: draft
  owner: "Product owner"
  reviewer_roles:
    - privacy
    - security
    - legal
  version: "0.1"
  reviewed_on: null

  processing:
    purposes:
      - "Phát hiện lỗi trong luồng thanh toán"
      - "Thống kê tỷ lệ hoàn thành đơn hàng"
    subject_groups:
      - "Khách hàng sử dụng ứng dụng"
    data_categories:
      - "Sự kiện tương tác"
      - "Mã tham chiếu phiên có giới hạn"
    recipients:
      - "Nhóm phân tích được phân quyền"
    retention_rule: "Chưa chốt - cần xác định theo mục đích"
    legal_basis: "Chờ bộ phận pháp lý xác minh"
    sources_and_flows: "Đính kèm sơ đồ và danh mục dữ liệu"

  screening:
    identified_triggers:
      - "Có thể liên kết các sự kiện theo phiên"
    detailed_assessment_required: true

  necessity:
    alternatives_evaluated:
      - "Chỉ báo cáo tổng hợp"
      - "Giữ sự kiện tối thiểu trong thời gian ngắn"

  risks:
    - id: R-01
      scenario: "Sự kiện vô tình chứa PII do ghi toàn bộ URL"
      initial_level: high
      controls:
        - "Allowlist trường sự kiện"
        - "Lọc query/referrer nhạy cảm"
        - "Kiểm thử network và log"
      control_owner: "Engineering lead"
      control_status: planned
      residual_level: undetermined

  decision:
    outcome: "Chưa phê duyệt triển khai"
    prerequisites:
      - "Xác nhận căn cứ xử lý và thời hạn lưu"
      - "Kiểm thử filtering/retention"
    approver: null
    next_review_trigger: "Thêm đối tác hoặc thay đổi mục đích"
```

Đây là **mẫu minh họa khái niệm**, chưa phải biểu mẫu pháp lý chính thức. Tổ chức cần điều chỉnh theo luật, ngành, phạm vi dự án và yêu cầu quản trị. Chú ý rằng `status: planned` của một kiểm soát **không được tính là đã giảm rủi ro** khi quyết định cho phép triển khai.

### Các tài liệu nên liên kết

- Sơ đồ luồng dữ liệu và danh mục trường.
- Tài liệu API/event schema, cấu hình SDK và kiến trúc chia sẻ.
- Mô tả vai trò các bên, hợp đồng bảo vệ dữ liệu và bên xử lý phụ.
- Thông báo quyền riêng tư, màn hình lựa chọn khi áp dụng và cách thực hiện quyền chủ thể.
- Threat model, báo cáo kiểm thử, kết quả review quyền truy cập.
- Chính sách lưu giữ, xóa, backup và phục hồi dữ liệu.
- Risk register, quyết định, phê duyệt và bằng chứng hoàn thành biện pháp.

## 20. Tích hợp DPIA/PIA vào quy trình phát triển phần mềm

DPIA/PIA có hiệu quả khi kết nối với công việc cụ thể trong thiết kế, phát triển và vận hành, thay vì đứng ngoài quy trình.

| Giai đoạn | Hoạt động tích hợp | Bằng chứng có thể kiểm tra |
| --- | --- | --- |
| Ý tưởng tính năng | Screening và xác định mục đích | Phiếu screening, owner, quyết định |
| Khám phá yêu cầu | Thống nhất trường dữ liệu, người nhận, vòng đời | Data inventory và sơ đồ luồng |
| Thiết kế | Đánh giá tính cần thiết và phương án | Quyết định kiến trúc và phương án loại bỏ dữ liệu |
| Xây dựng | Implement allowlist, auth, masking, TTL, quyền lựa chọn | Pull request, cấu hình, test |
| Kiểm thử | Chứng minh kiểm soát hoạt động ở mọi đường | API, mobile, browser, export, partner flow tests |
| Trước triển khai | Review residual risk và điều kiện phê duyệt | Quyết định sign-off, các hạng mục chưa hoàn tất |
| Vận hành | Theo dõi, xử lý yêu cầu chủ thể, kiểm tra đối tác | Audit, chỉ số, bằng chứng xóa, incident reviews |
| Thay đổi | Re-screening và cập nhật DPIA/PIA khi cần | Phiên bản đánh giá, changelog |

### Gắn vào PR hoặc yêu cầu thay đổi

Một checklist review kỹ thuật có thể hỏi:

- PR có thêm trường dữ liệu cá nhân, SDK, log, đối tác hoặc lưu giữ mới không?
- Quyền xem response có mở rộng cho vai trò/tenant nào không?
- Có thêm hoạt động liên kết hành vi, vị trí hoặc định danh mới không?
- Cơ chế xóa/retention đã bao trùm bản sao mới chưa?
- Đã có quyết định screening hoặc đánh giá lại tương ứng chưa?
- Nếu thay đổi làm tăng rủi ro, ai phụ trách biện pháp và điều kiện phát hành?

Mỗi thay đổi nhỏ không nhất thiết tạo một DPIA hoàn toàn mới; nhưng phải có quy tắc **khi nào đánh giá lại**. Nếu một thay đổi nhỏ mở thêm bên nhận hoặc mục đích nhạy cảm, nó có thể có tác động lớn hơn nhiều thay đổi kỹ thuật thông thường.

## 21. Theo dõi và đánh giá lại sau khi triển khai

Một DPIA/PIA phản ánh hiểu biết ở thời điểm thực hiện. Hệ thống, bên nhận và rủi ro có thể thay đổi. Cần xác định trigger đánh giá lại:

- Thêm loại dữ liệu, mục đích, nguồn hoặc nhóm chủ thể.
- Bổ sung SDK, nhà cung cấp, đối tác hoặc bên nhận.
- Tăng tần suất, độ chính xác, thời hạn lưu hoặc phạm vi truy cập.
- Chuyển dữ liệu sang quốc gia/khu vực khác hoặc thay đổi điều kiện pháp lý.
- Bổ sung hồ sơ, chấm điểm hoặc quyết định tự động.
- Phát hiện sự cố, khiếu nại, hành vi không dự kiến, lỗ hổng hoặc đánh giá rủi ro mới.
- Bằng chứng cho thấy kiểm soát không hoạt động (chẳng hạn rút đồng ý nhưng server vẫn gửi sự kiện).
- Kết quả kiểm thử xóa dữ liệu/backup/restore khác so với giả định.

### Xem xét hiệu quả kiểm soát

| Kiểm soát dự kiến | Cách xác minh |
| --- | --- |
| Không gửi dữ liệu nhạy cảm sang analytics | Kiểm tra payload network và server-side event trên dữ liệu thử |
| Chỉ đọc bản ghi đúng tenant | Test cross-tenant/cross-user, rà soát chính sách backend |
| Rút đồng ý có tác dụng | Kiểm thử trước/sau rút với script, SDK và API chuyển tiếp |
| Dữ liệu hết hạn được xóa | Kiểm tra TTL, job cleanup, backup, cache và đối tác khi phù hợp |
| Quyền truy cập được giới hạn | Kiểm thử role, field, purpose, export và audit |
| Nhà cung cấp đáp ứng yêu cầu xóa | Chạy quy trình thử, có xác nhận và log quyết định |
| Kết quả tự động không gây quyết định sai hệ thống | Đánh giá tính chính xác, tỷ lệ lỗi theo nhóm, cơ chế khiếu nại phù hợp |

Đánh giá lại phải có **người phụ trách và mốc dựa trên rủi ro/thay đổi**. Không chỉ đặt lịch “mỗi năm một lần” rồi bỏ qua sự kiện thay đổi lớn xảy ra ngay sau đợt review.

## 22. Những sai lầm phổ biến

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Làm PIA sau khi đã triển khai xong | Khó thay đổi kiến trúc, đánh giá thành thủ tục | Screening từ giai đoạn ý tưởng và thiết kế |
| Chỉ kiểm tra mã hóa, firewall và pentest | Bỏ qua theo dõi vượt mục đích, quyền lựa chọn và khả năng liên kết | Đánh giá cả rủi ro từ hoạt động đúng thiết kế |
| Coi đã lấy đồng ý là xong | Có thể vẫn thu quá mức hoặc chia sẻ/giữ dữ liệu không phù hợp | Đánh giá riêng tính cần thiết, minh bạch, quyền và cơ sở xử lý |
| Không vẽ dữ liệu tới vendor/SDK | Bỏ sót bên nhận, log và sao lưu | Lập sơ đồ end-to-end, xác minh payload thật |
| Viết “rủi ro mất dữ liệu” quá chung | Không có biện pháp hay kiểm thử cụ thể | Mô tả kịch bản, nguyên nhân, hậu quả với chủ thể |
| Đánh dấu rủi ro thấp khi kiểm soát mới dự kiến | Quyết định dựa trên giả định chưa đúng | Tách planned, implemented, verified |
| Dùng tokenization để tuyên bố đã ẩn danh | Vẫn có khả năng liên kết/tái nhận diện | Đánh giá phạm vi token, ánh xạ và dữ liệu phụ trợ |
| Không xem quyền truy cập/sửa/xóa | Tạo hệ thống không thể thực hiện quyền cá nhân | Thiết kế data subject rights trước triển khai |
| Copy báo cáo cũ không sửa luồng | Không phản ánh mục đích, công nghệ và đối tác mới | Cập nhật phiên bản, dữ liệu và bằng chứng |
| Một người tự viết, tự phê duyệt toàn bộ | Rủi ro thiếu phản biện và xung đột trách nhiệm | Phân công owner, reviewer và approver có thẩm quyền |
| Đánh giá mọi dữ liệu là rủi ro thấp vì chưa bị tấn công | Bỏ qua tính nhạy cảm, giám sát, tác động tích lũy | Đánh giá khả năng và hậu quả theo ngữ cảnh |
| Xem DPIA như giấy phép triển khai vô điều kiện | Bỏ qua rủi ro còn lại/điều kiện pháp lý | Ghi quyết định, điều kiện, kiểm chứng và nghĩa vụ tham vấn khi cần |

## 23. Checklist thực hành cho người triển khai DPIA/PIA

**Xác định phạm vi và mục đích**

- [ ] Có mô tả hoạt động xử lý cụ thể, chủ sở hữu và mục tiêu nghiệp vụ.
- [ ] Đã xác định cơ sở xử lý, điều kiện pháp lý áp dụng và nghĩa vụ đánh giá phù hợp.
- [ ] Có screening với lý do cần/không cần đánh giá chi tiết.
- [ ] Đã xác định các nhóm chủ thể, nhóm có nguy cơ bị tổn hại và quy mô.
- [ ] Có dữ liệu, hệ thống, bên nhận, thời gian lưu và luồng xóa rõ ràng.

**Đánh giá tính cần thiết và tác động**

- [ ] Đã cân nhắc giải pháp ít dữ liệu, ít định danh, ít liên kết hơn.
- [ ] Đã kiểm tra mục đích, tính tương xứng và sự minh bạch.
- [ ] Có mô tả cách thực hiện quyền và lựa chọn của chủ thể khi áp dụng.
- [ ] Đã ghi cả rủi ro do hệ thống bị tấn công lẫn rủi ro do vận hành đúng thiết kế.
- [ ] Rủi ro được mô tả theo tình huống, hậu quả đối với cá nhân và mức bất định.
- [ ] Có cách đánh giá khả năng/mức nghiêm trọng nhất quán.

**Biện pháp, quyết định và theo dõi**

- [ ] Mỗi rủi ro có biện pháp phù hợp, owner và cách kiểm chứng.
- [ ] Trạng thái planned/implemented/verified được phân biệt rõ.
- [ ] Rủi ro còn lại được đánh giá trên bằng chứng thực tế.
- [ ] Có phê duyệt theo thẩm quyền; nghĩa vụ tham vấn nếu có được xử lý.
- [ ] Các điều kiện chưa hoàn tất được gắn với việc cho phép triển khai.
- [ ] Có kế hoạch giám sát, xử lý sự cố và trigger đánh giá lại.
- [ ] Báo cáo, sơ đồ luồng, quyết định và tài liệu liên quan được quản lý phiên bản và phân quyền truy cập.

### Câu hỏi tự kiểm tra

1. DPIA và PIA đều đánh giá tác động gì? Vì sao tên gọi không đủ để chứng minh tuân thủ pháp luật?
2. Một tính năng chỉ thu dữ liệu vị trí khi người dùng bật chỉ đường có cần cùng mức đánh giá như hệ thống theo dõi vị trí 24/7 không? Cần xem yếu tố nào?
3. Vì sao kiểm thử an ninh đạt yêu cầu chưa chứng minh hoạt động xử lý đã tôn trọng quyền riêng tư?
4. Điều gì khác nhau giữa rủi ro ban đầu và rủi ro còn lại? Có thể hạ rủi ro khi biện pháp mới nằm trong backlog không?
5. Nếu sản phẩm thay analytics nội bộ bằng SDK gửi sự kiện cho bên thứ ba, cần cập nhật phần nào của DPIA/PIA?
6. Tại sao một token hoặc fingerprint ổn định vẫn có thể là dữ liệu cá nhân?
7. Nếu người dùng rút đồng ý nhưng các sự kiện server-side vẫn tiếp tục gửi, điều đó cho thấy vấn đề gì trong thiết kế và đánh giá?
8. Khi một rủi ro cao chưa thể giảm được, ai cần tham gia quyết định và có thể cần bước nào theo pháp luật áp dụng?

## 24. Kết luận

**DPIA/PIA là phương pháp đánh giá có cấu trúc giúp tổ chức hiểu cách một hoạt động xử lý dữ liệu có thể ảnh hưởng đến cá nhân, kiểm tra tính cần thiết và tương xứng, lựa chọn biện pháp giảm thiểu và đưa ra quyết định có trách nhiệm.** DPIA thường gắn với những yêu cầu bảo vệ dữ liệu trong khuôn khổ pháp lý cụ thể; PIA được dùng rộng rãi cho đánh giá tác động quyền riêng tư. Yêu cầu thực tế phải xác định từ pháp luật và chính sách áp dụng, không chỉ từ tên biểu mẫu.

Một đánh giá có giá trị khi dẫn đến thiết kế tốt hơn: **thu thập ít hơn, giới hạn mục đích, thông báo minh bạch, kiểm soát chia sẻ và quyền truy cập, lưu giữ và xóa phù hợp, hỗ trợ quyền của chủ thể dữ liệu, ghi rõ rủi ro còn lại và kiểm chứng trong vận hành**. DPIA/PIA cần bắt đầu sớm, được cập nhật khi thay đổi và kết nối với công việc phát triển thực tế để Privacy by Design trở thành một phần của hệ thống.
