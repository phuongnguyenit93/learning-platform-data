# Lộ trình học Data Protection Privacy

> **Chương:** Định hướng quyền riêng tư  
> **Chủ đề:** `SECURITY_DATA_PROTECTION_PRIVACY`  
> **Đối tượng:** Người phát triển phần mềm, quản lý sản phẩm, vận hành hệ thống, phân tích dữ liệu và người tham gia quản trị rủi ro.  
> **Lộ trình gợi ý:** 8 tuần, khoảng 3–5 giờ/tuần; có thể điều chỉnh theo kinh nghiệm và quy mô hệ thống.

## 1. Vì sao cần một lộ trình học quyền riêng tư?

Bảo vệ quyền riêng tư không bắt đầu khi viết chính sách và cũng không kết thúc khi mã hóa cơ sở dữ liệu. Nó là chuỗi quyết định xuyên suốt **vòng đời dữ liệu cá nhân**: tại sao cần dữ liệu, thu thập bao nhiêu, sử dụng vào việc gì, ai được truy cập, có chia sẻ cho ai, lưu trong bao lâu, xử lý yêu cầu của cá nhân như thế nào và xóa ra sao khi không còn lý do chính đáng để giữ.

Chẳng hạn, một ứng dụng đăng ký hội thảo cần địa chỉ email để gửi vé tham dự. Nếu ứng dụng tự động lấy thêm ngày sinh, dùng email để gửi quảng cáo, chuyển danh sách sang một nhà cung cấp khác và giữ thông tin vô thời hạn, rủi ro quyền riêng tư xuất hiện ở nhiều điểm dù hệ thống chưa từng bị tấn công.

Lộ trình này hướng đến năng lực **thiết kế và vận hành xử lý dữ liệu có trách nhiệm**: xác định mục đích cụ thể, giảm thu thập, thông báo minh bạch, hỗ trợ quyền của chủ thể dữ liệu, áp dụng *Privacy by Design*, kiểm soát chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư (*Privacy Impact Assessment*, thường gọi là PIA; *Data Protection Impact Assessment*, DPIA, trong những bối cảnh pháp lý tương ứng).

Sau khi học, bạn có thể:

1. Phân biệt dữ liệu cá nhân, hoạt động xử lý, mục đích sử dụng, dữ liệu cần thiết và dữ liệu thu thập theo thói quen.
2. Vẽ được luồng dữ liệu qua giao diện, API, cơ sở dữ liệu, nhật ký, dịch vụ bên thứ ba, bản sao lưu và quy trình xóa.
3. Nêu được mục đích và căn cứ xử lý cần xác minh cho từng nhóm dữ liệu; nhận ra khi một mục đích mới đòi hỏi đánh giá lại.
4. Soạn thông báo quyền riêng tư dễ hiểu và mô tả quy trình tiếp nhận, xác minh, xử lý yêu cầu của chủ thể dữ liệu.
5. Chuyển nguyên tắc *Privacy by Design* thành yêu cầu sản phẩm, cấu hình mặc định, kiểm thử và kiểm soát truy cập cụ thể.
6. Đề xuất kiểm soát cho việc chia sẻ, lưu giữ, xóa và quản lý nhà cung cấp xử lý dữ liệu.
7. Thực hiện đánh giá tác động ở mức cơ bản, ghi nhận rủi ro còn lại và lập kế hoạch giảm thiểu.
8. Tập hợp được một bộ bằng chứng có thể dùng để thảo luận thiết kế với nhóm sản phẩm, kỹ thuật, an toàn thông tin và pháp chế/tuân thủ.

### Phạm vi và cách sử dụng

Đây là **lộ trình học và thực hành**, không phải kết luận về nghĩa vụ pháp lý của một tổ chức cụ thể. Khái niệm về căn cứ xử lý, quyền của chủ thể, thời hạn phản hồi, chuyển dữ liệu xuyên biên giới, đánh giá tác động và lưu giữ có thể khác nhau theo quốc gia, loại dữ liệu và vai trò của từng bên. Trong công việc thực tế, cần đối chiếu quy định áp dụng và tham vấn người phụ trách pháp chế/tuân thủ khi đưa ra quyết định.

Không cần biết trước toàn bộ luật bảo vệ dữ liệu. Nên có kiến thức cơ bản về cách một ứng dụng web hoặc dịch vụ nội bộ lưu, truyền và phân quyền truy cập dữ liệu. Nếu chưa quen hệ thống phần mềm, hãy dùng sơ đồ và bảng theo ví dụ xuyên suốt thay cho chi tiết kỹ thuật.

## 2. Bản đồ tư duy: đi theo vòng đời dữ liệu

```mermaid
flowchart LR
    A["Xác định mục đích<br/>và căn cứ xử lý"] --> B["Thiết kế và<br/>thu thập tối thiểu"]
    B --> C["Sử dụng và<br/>phân quyền"]
    C --> D["Chia sẻ /<br/>chuyển giao"]
    D --> E["Lưu giữ và<br/>rà soát"]
    E --> F["Xóa hoặc<br/>ẩn danh phù hợp"]
    G["Minh bạch, quyền của cá nhân,<br/>đánh giá tác động và giám sát"] -.-> A
    G -.-> C
    G -.-> E
    F -.-> H["Kiểm tra bản sao,<br/>nhật ký và bên nhận dữ liệu"]
```

Mỗi mũi tên là một câu hỏi cần trả lời. Dữ liệu nào đi qua bước này? Ai chịu trách nhiệm? Mục đích có thay đổi không? Có cơ chế kiểm soát và dấu vết chứng minh không? Khi luồng thay đổi, phải rà soát lại giả định ban đầu; vòng đời dữ liệu không phải quy trình chỉ thực hiện một lần.

### Các khái niệm nền tảng

| Khái niệm | Ý nghĩa thực hành | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Dữ liệu cá nhân** | Thông tin liên quan đến một người đã xác định hoặc có thể xác định, trực tiếp hay gián tiếp theo bối cảnh áp dụng. | Kết hợp mã thiết bị, lịch sử giao dịch và tài khoản có nhận ra một người không? |
| **Hoạt động xử lý** | Các thao tác như thu thập, ghi, lưu, phân tích, xem, chuyển, chỉnh sửa và xóa. | Dữ liệu được xử lý tại những hệ thống nào? |
| **Mục đích xử lý** (*purpose limitation*) | Lý do cụ thể, có thể giải thích và kiểm chứng cho một hoạt động xử lý. | Việc dùng email để gửi vé có đồng nghĩa được gửi quảng cáo không? |
| **Giảm thiểu dữ liệu** (*data minimization*) | Chỉ lấy và dùng dữ liệu phù hợp, cần thiết cho mục đích đã xác định. | Có thể hoàn thành chức năng mà không thu ngày sinh không? |
| **Minh bạch** (*transparency*) | Giải thích dễ hiểu về dữ liệu, mục đích, cách xử lý, bên nhận và quyền liên quan. | Người dùng có biết điều gì xảy ra trước khi cung cấp dữ liệu không? |
| **Căn cứ xử lý** | Lý do cho phép xử lý theo quy định áp dụng; **đồng ý chỉ là một khả năng**, không mặc định là căn cứ cho mọi tình huống. | Căn cứ nào áp dụng cho từng mục đích? Đã được người có thẩm quyền xác nhận chưa? |
| **Ẩn danh / bút danh** | Ẩn danh nhằm loại khả năng nhận dạng một cách phù hợp; bút danh thay định danh trực tiếp nhưng vẫn có thể liên kết lại khi có thông tin bổ sung. | Có còn bảng ánh xạ, khóa hoặc tập dữ liệu khác cho phép tái nhận dạng không? |
| **Bên quyết định / bên xử lý** | Các vai trò liên quan đến việc quyết định mục đích, phương tiện xử lý hoặc xử lý thay mặt bên khác; tên gọi và nghĩa vụ cụ thể phụ thuộc luật áp dụng. | Ai quyết định dùng dữ liệu để làm gì, và ai chỉ thực hiện theo chỉ dẫn? |

## 3. Lộ trình tám tuần với sản phẩm đầu ra rõ ràng

Học theo chu kỳ **đọc nguyên tắc → áp vào một sản phẩm → viết bằng chứng → tự kiểm tra**. Chọn một dịch vụ quen thuộc để sử dụng xuyên suốt; ví dụ dưới đây lấy **ứng dụng đăng ký hội thảo trực tuyến** làm mẫu.

| Tuần | Trọng tâm | Bài thực hành | Sản phẩm cần có |
| --- | --- | --- | --- |
| **1** | Nhận diện dữ liệu và mục đích | Phân loại trường dữ liệu; đặt câu hỏi “vì sao cần?” | Bảng mục đích và mức độ cần thiết |
| **2** | Kiểm kê và lập bản đồ luồng dữ liệu | Theo dấu dữ liệu từ biểu mẫu đến hệ thống phụ trợ | Sơ đồ luồng dữ liệu và danh mục nơi lưu |
| **3** | Minh bạch, căn cứ xử lý và quyền chủ thể | Soạn thông báo ngắn; mô phỏng yêu cầu xem/sửa/xóa | Bản thông báo và quy trình xử lý yêu cầu |
| **4** | *Privacy by Design* và mặc định bảo vệ quyền riêng tư | Rà soát form, API, quyền truy cập và tracking | Bộ yêu cầu thiết kế và ca kiểm thử |
| **5** | Chia sẻ, nhà cung cấp và bảo vệ dữ liệu | Đánh giá luồng gửi sang dịch vụ email và đo lường | Ma trận bên nhận và biện pháp kiểm soát |
| **6** | Lưu giữ, xóa và vòng đời dữ liệu | Thiết kế chính sách hết hạn và kiểm thử xóa | Bảng retention/deletion và biên bản kiểm thử |
| **7** | Đánh giá tác động quyền riêng tư | Chấm rủi ro, chọn biện pháp và ghi nhận quyết định | Bản PIA/DPIA mô phỏng và sổ rủi ro |
| **8** | Tích hợp và trình bày | Rà soát toàn bộ hành trình một người dùng | Hồ sơ quyền riêng tư đầu-cuối và buổi review |

**Mốc tiến độ:** Sau tuần 2 phải trả lời được “dữ liệu đi đâu?”; sau tuần 4 trả lời được “thiết kế nào hạn chế việc xử lý không cần thiết?”; sau tuần 6 chứng minh được “khi hết nhu cầu, dữ liệu được xử lý thế nào?”; sau tuần 8 trình bày được “rủi ro còn lại là gì và ai chấp nhận?”.

### Tuần 1 — Xác định dữ liệu, mục đích và mức độ cần thiết

Bắt đầu từ **chức năng**, không bắt đầu từ những trường đã tồn tại trong database. Viết một câu mục đích cho từng tác vụ: “Gửi xác nhận đăng ký đến người tham dự”, “Ngăn đăng ký tự động”, “Đo số lượt tham gia đã tổng hợp”. Tránh mục đích quá rộng như “nâng cao trải nghiệm” khi không giải thích được hành động cụ thể.

Với mỗi trường dữ liệu, ghi rõ: dữ liệu có phải của cá nhân không; có nhạy cảm trong ngữ cảnh này không; dữ liệu bắt buộc hay tùy chọn; có phương án ít dữ liệu hơn không; ai phê duyệt mục đích và căn cứ xử lý. Phân biệt dữ liệu cần thiết cho vận hành dịch vụ và dữ liệu chỉ hữu ích cho mục tiêu phụ như tiếp thị.

**Tự kiểm tra:** Có thể giải thích bằng một câu vì sao cần từng trường bắt buộc không? Nếu bỏ một trường thì chức năng nào thực sự không chạy được? Có mục đích nào đã bị gộp khiến người dùng khó hiểu không?

### Tuần 2 — Kiểm kê và vẽ luồng dữ liệu thực tế

Theo dấu một bản ghi từ trình duyệt, API, hàng đợi, cơ sở dữ liệu, công cụ phân tích, nhà cung cấp gửi email, dashboard, file xuất thủ công đến bản sao lưu. Đừng quên **log, trace, bộ nhớ đệm, môi trường thử nghiệm và tệp CSV**: dữ liệu có thể tiếp tục tồn tại ở đây sau khi người dùng đã xóa bản ghi chính.

Cho mỗi điểm trên sơ đồ, ghi **nguồn → đích → mục đích → loại dữ liệu → bên chịu trách nhiệm → nơi lưu → ai truy cập → thời gian giữ dự kiến**. Đánh dấu dữ liệu gửi ra ngoài tổ chức hoặc qua khu vực pháp lý khác để kiểm tra thêm về hợp đồng, căn cứ và nghĩa vụ chuyển giao nếu có.

**Tự kiểm tra:** Lấy bất kỳ một trường trong biểu mẫu, chỉ được tất cả nơi nhận và bản sao của nó. Nếu chưa rõ dịch vụ thứ ba có lưu dữ liệu không, ghi “chưa xác minh” cùng người phụ trách thay vì đoán.

### Tuần 3 — Minh bạch và thực thi quyền của chủ thể dữ liệu

Luyện viết một thông báo quyền riêng tư với ngôn ngữ mà người dùng bình thường hiểu được: tổ chức liên quan, các nhóm dữ liệu, mục đích, căn cứ theo quy định áp dụng, bên nhận, khoảng thời gian lưu hoặc cách xác định thời hạn, kênh liên hệ, các quyền và cách thực hiện quyền. Nơi thu thập dữ liệu nên dẫn tới thông tin phù hợp, đúng thời điểm.

Thiết kế quy trình xử lý yêu cầu gồm: **tiếp nhận → xác minh danh tính phù hợp với rủi ro → xác định phạm vi và điều kiện áp dụng → thực hiện trên các hệ thống liên quan → phản hồi → lưu bằng chứng**. Thử các tình huống xem dữ liệu, sửa dữ liệu sai, rút lại đồng ý (nếu đồng ý là căn cứ đang sử dụng), yêu cầu xóa hoặc hạn chế xử lý. Quyền và ngoại lệ cụ thể cần được xác minh theo luật áp dụng; không hứa xóa tất cả ngay lập tức khi có nghĩa vụ lưu giữ khác.

**Tự kiểm tra:** Người dùng tìm được kênh yêu cầu không? Quy trình có tránh tiết lộ dữ liệu cho người mạo danh không? Có cách kiểm tra việc thực hiện ở hệ thống phụ và nhà cung cấp liên quan không?

### Tuần 4 — Đưa Privacy by Design vào sản phẩm

*Privacy by Design* nghĩa là xem xét quyền riêng tư ngay từ lúc xác định yêu cầu, thiết kế luồng và lựa chọn kiến trúc; *Privacy by Default* nghĩa là cấu hình mặc định giới hạn dữ liệu và mức độ chia sẻ phù hợp với chức năng cần thiết.

Hãy chuyển nguyên tắc thành yêu cầu kiểm chứng được:

- **Thu thập ít:** Trường không cần thiết không có trong API, biểu mẫu hoặc sự kiện phân tích; trường tùy chọn được ghi nhãn rõ.
- **Tách mục đích:** Đăng ký hội thảo không tự động bật đăng ký nhận tin; lựa chọn cho mục đích phụ được thiết kế theo yêu cầu pháp lý áp dụng.
- **Quyền truy cập tối thiểu:** Nhân viên hỗ trợ chỉ xem dữ liệu phục vụ hỗ trợ; quyền xuất toàn bộ danh sách được giới hạn và có ghi nhận.
- **Bảo vệ dữ liệu:** Kiểm soát xác thực, phân quyền, truyền/lưu an toàn, hạn chế đưa dữ liệu cá nhân vào log và quản lý khóa/bí mật phù hợp.
- **Chủ động với quyền cá nhân:** Có đường dẫn thao tác hoặc kênh hỗ trợ rõ ràng; giao diện tránh gây hiểu lầm về lựa chọn.
- **Kiểm soát thay đổi:** Một trường mới, SDK mới, mục đích mới hoặc đối tác mới phải kích hoạt rà soát quyền riêng tư trước khi phát hành.

**Tự kiểm tra:** Viết ít nhất năm ca kiểm thử, ví dụ “khi không chọn nhận bản tin, email không đi vào danh sách marketing” hoặc “nhân viên không có quyền không thể xuất toàn bộ dữ liệu người tham dự”.

### Tuần 5 — Quản lý chia sẻ và nhà cung cấp

Phân biệt **truy cập nội bộ, xử lý thuê ngoài, chia sẻ cho bên thứ ba, công bố công khai** và việc chuyển dữ liệu qua biên giới. Với mỗi bên nhận, xác định lý do, trường dữ liệu tối thiểu, vai trò, quyền truy cập, cơ chế bảo vệ, thời hạn giữ, cách trả/xóa dữ liệu sau khi kết thúc dịch vụ và đường liên hệ khi có sự cố hoặc yêu cầu từ cá nhân.

Một nhà cung cấp gửi email thường chỉ cần địa chỉ email, mẫu thư và mã vé; không đương nhiên cần danh sách đầy đủ bao gồm lịch sử hoạt động. Việc ký hợp đồng, cơ chế kiểm tra nhà cung cấp và các điều kiện chuyển giao phải phản ánh rủi ro cũng như luật áp dụng. **Mã hóa đường truyền không thay thế việc xác định đúng mục đích và quyền của bên nhận.**

**Tự kiểm tra:** Có thể trả lời “đơn vị nào đang giữ bản sao dữ liệu của tôi?” không? Đã nêu được cách xử lý khi nhà cung cấp thay đổi hoặc chấm dứt hợp đồng chưa?

### Tuần 6 — Thiết kế thời hạn lưu giữ và xóa dữ liệu

Thời hạn giữ dữ liệu phải đi cùng **mục đích, điều kiện bắt đầu đếm, căn cứ duy trì và hành động khi hết hạn**. Có thể là xóa, ẩn danh theo cách phù hợp, hoặc tiếp tục lưu có giới hạn khi còn nghĩa vụ hợp lệ. Không nên đặt một thời hạn chung cho tất cả dữ liệu mà không giải thích sự khác biệt.

Quy trình cần xét đến database chính, bản sao chỉ mục, cache, file xuất, kho phân tích, log, backup và nhà cung cấp. Với backup không thể sửa từng bản ghi ngay, mô tả thời gian quay vòng, hạn chế truy cập và cơ chế **ngăn bản ghi bị khôi phục trở lại hệ thống hoạt động**. Đối với lệnh xóa bất đồng bộ, cần có trạng thái, thử lại khi lỗi, quan sát vận hành và bằng chứng hoàn tất.

**Tự kiểm tra:** Chọn một tài khoản giả lập, yêu cầu xóa theo tình huống được phép, theo dấu đến mọi nơi lưu và kiểm chứng cả tình huống job thất bại hoặc dữ liệu được khôi phục từ backup.

### Tuần 7 — Đánh giá tác động và rủi ro còn lại

Một đánh giá tác động tốt không chỉ là biểu mẫu đã điền. Nó cho thấy **mục đích và mức độ cần thiết của xử lý, nhóm người bị ảnh hưởng, luồng dữ liệu, nguy cơ đối với cá nhân, biện pháp giảm thiểu, người chịu trách nhiệm và quyết định còn tồn đọng**.

Thực hành đánh giá một thay đổi giả định: nhóm sản phẩm muốn dùng dữ liệu tham dự kết hợp với dữ liệu hành vi trên website để dự đoán sở thích. Hỏi liệu mục đích mới có phù hợp với thông báo và căn cứ hiện tại không; có cách sử dụng dữ liệu tổng hợp/ít định danh hơn không; có cần thông tin, lựa chọn, kiểm soát hoặc đánh giá theo yêu cầu pháp lý khác không. Ghi rủi ro trước và sau biện pháp, cùng người chấp nhận rủi ro còn lại.

PIA/DPIA có thể là yêu cầu pháp lý bắt buộc đối với một số hoạt động theo quy định liên quan; mức độ, mẫu biểu và thủ tục phải được xác định theo bối cảnh. **Không mặc định mọi hoạt động xử lý đều phải lập cùng một loại DPIA.**

**Tự kiểm tra:** Một người chưa tham gia dự án có hiểu được nguy cơ đối với cá nhân và lý do chấp nhận hoặc hoãn thay đổi không?

### Tuần 8 — Tổng hợp và bảo vệ quyết định thiết kế

Tổ chức một buổi review mô phỏng với bốn góc nhìn: sản phẩm hỏi về trải nghiệm; kỹ thuật hỏi luồng dữ liệu và khả năng triển khai; an toàn thông tin hỏi truy cập, rò rỉ và dấu vết; pháp chế/tuân thủ hỏi mục đích, quyền cá nhân và điều kiện áp dụng. Chuẩn bị hồ sơ gồm:

1. Danh mục dữ liệu và mục đích xử lý, kèm căn cứ cần xác minh.
2. Sơ đồ dữ liệu từ thu thập đến xóa, bao gồm bên thứ ba và bản sao.
3. Thông báo quyền riêng tư mẫu và quy trình yêu cầu của chủ thể dữ liệu.
4. Danh sách yêu cầu *Privacy by Design*, người phụ trách và ca kiểm thử.
5. Ma trận chia sẻ với nhà cung cấp, chính sách lưu giữ và phương án xóa.
6. Bản đánh giá tác động, sổ rủi ro, quyết định và các việc chưa hoàn tất.

**Tiêu chí hoàn thành:** Người đánh giá có thể chọn một dữ liệu bất kỳ, lần theo mục đích, căn cứ, luồng xử lý, quyền truy cập, bên nhận, thời hạn và cách xử lý yêu cầu liên quan; các chỗ chưa xác minh được nêu rõ, có chủ sở hữu và bước tiếp theo.

## 4. Ví dụ xuyên suốt: ứng dụng đăng ký hội thảo

Giả sử hệ thống cho phép người dùng đăng ký tham dự, nhận vé qua email và xem thông tin sự kiện. Bảng dưới đây là **quyết định thiết kế mẫu**, không phải thời hạn lưu giữ bắt buộc theo pháp luật.

| Dữ liệu / hoạt động | Mục đích dự kiến | Quyết định giảm thiểu | Lưu giữ minh họa và kiểm soát |
| --- | --- | --- | --- |
| Họ tên hiển thị | Xác nhận người đăng ký tại sự kiện | Chỉ yêu cầu tên cần cho kiểm tra vé; xem xét cho phép tên gọi | Xem xét xóa sau 90 ngày kể từ khi sự kiện kết thúc, trừ khi có lý do hợp lệ khác |
| Email | Gửi vé, thông báo thay đổi sự kiện | Không dùng mặc định để gửi tiếp thị | Tách danh sách đăng ký sự kiện khỏi danh sách bản tin; áp dụng thời hạn theo từng mục đích |
| Số điện thoại | Không cần cho quy trình đăng ký mẫu | **Không thu thập** | Không tạo cột, trường API hoặc sự kiện analytics chứa số điện thoại |
| Dấu thời gian và mã vé | Kiểm soát trùng đăng ký, kiểm tra vé | Dùng mã ngẫu nhiên thay vì đưa email vào URL | Hạn chế quyền truy cập; hết hạn theo vòng đời vé |
| Log an ninh | Phát hiện truy cập bất thường | Không ghi toàn bộ payload đăng ký hay token | Giữ 30 ngày trong ví dụ, đánh giá lại theo nhu cầu vận hành và nghĩa vụ liên quan |
| Danh sách gửi thư qua nhà cung cấp | Chuyển thông báo giao dịch | Chỉ truyền dữ liệu cần gửi; giới hạn sử dụng tiếp | Xác minh chính sách lưu/xóa, quyền truy cập, hợp đồng và cách xử lý yêu cầu |

Trong ví dụ, **90 ngày** và **30 ngày** là giả định luyện tập để học cách thiết kế chính sách, hoàn toàn không phải đề xuất thời hạn mặc định cho mọi hệ thống. Một thời hạn đúng phải xuất phát từ mục đích, yêu cầu vận hành có căn cứ và quy định áp dụng; đồng thời được phê duyệt và triển khai nhất quán.

### Một cấu hình lưu giữ tối giản

Ví dụ giả mã YAML minh họa cách biểu diễn quyết định lưu giữ trước khi tự động hóa:

```yaml
dataset: event_registration
purpose: event_registration_and_ticket_delivery
owner: event_operations
retention:
  starts_at: event_end
  days: 90 # Chi la gia dinh bai tap, khong phai yeu cau phap ly
on_expiry:
  primary_store: delete
  search_index: remove_related_records
  cache: invalidate
  downstream_processors: send_deletion_instruction_if_applicable
verification:
  record_job_result: true
  check_failed_jobs: true
  prevent_restored_data_from_becoming_active: true
```

Chưa có chính sách nào hoàn thiện nếu không làm rõ điều kiện ngoại lệ, dữ liệu ở bản sao lưu và quy trình xử lý lỗi. Mục `owner` chỉ người chịu trách nhiệm ra quyết định và theo dõi vận hành; nó không thể thay thế phê duyệt về pháp lý hoặc tuân thủ khi cần.

### Minh họa một yêu cầu từ chủ thể dữ liệu

Người tham dự gửi yêu cầu: “Tôi không còn tham gia, hãy xóa thông tin đăng ký của tôi”. Quy trình thực hành:

1. Ghi nhận yêu cầu theo kênh công bố, cấp mã theo dõi và xác minh danh tính ở mức phù hợp mà không thu thêm dữ liệu quá mức.
2. Tìm những dữ liệu liên quan trong hệ thống đăng ký, hệ thống gửi thư, tệp xuất và các nơi đã xác định trong bản đồ luồng.
3. Xác định phạm vi có thể xóa và những dữ liệu phải hoặc có thể tiếp tục giữ theo căn cứ hợp lệ; chuyển trường hợp chưa rõ cho người phụ trách.
4. Thực hiện thao tác tương ứng, gửi chỉ dẫn đến bên nhận khi cần, theo dõi tác vụ xóa bất đồng bộ và ngăn tái tạo bản ghi từ bản sao cũ.
5. Phản hồi trong thời hạn theo quy định áp dụng, mô tả rõ đã thực hiện gì và bất kỳ giới hạn hợp lệ nào; lưu tối thiểu bằng chứng để chứng minh đã xử lý yêu cầu.

Điểm học quan trọng: **yêu cầu xóa là một quy trình xuyên hệ thống**, không đơn thuần là câu lệnh `DELETE` trong một bảng.

## 5. Khung đánh giá tác động quyền riêng tư thực hành

Khi một chức năng mới được đề xuất, dùng bảy câu hỏi dưới đây trước khi phê duyệt thiết kế:

| Câu hỏi | Bằng chứng nên thu thập | Dấu hiệu cần rà soát sâu |
| --- | --- | --- |
| **1. Đang xử lý gì, vì sao?** | Mô tả chức năng, danh mục dữ liệu, mục đích và căn cứ cần xác minh | Mục đích mơ hồ, tái sử dụng ngoài dự kiến |
| **2. Ai có thể bị ảnh hưởng?** | Nhóm người dùng, bối cảnh, khả năng có dữ liệu nhạy cảm | Người dễ bị tổn thương, quy mô lớn, hệ quả nghiêm trọng |
| **3. Cần thiết và tương xứng không?** | Phương án dùng ít dữ liệu hơn, lý do chọn thiết kế | Thu thập thêm chỉ vì “có thể hữu ích” |
| **4. Dữ liệu đi đâu và ai tiếp cận?** | Sơ đồ luồng, bên nhận, phân quyền, hợp đồng | SDK không rõ đích, xuất file thủ công, chuyển giao chưa xác minh |
| **5. Cá nhân biết và kiểm soát được gì?** | Thông báo, lựa chọn phù hợp, quy trình quyền chủ thể | Không biết đang bị theo dõi, không có kênh yêu cầu |
| **6. Rủi ro và biện pháp là gì?** | Kịch bản rủi ro, khả năng, tác động, kiểm soát dự kiến | Tái nhận dạng, lộ dữ liệu, suy luận gây bất lợi, xử lý vượt mục đích |
| **7. Ai quyết định và theo dõi?** | Người phụ trách, rủi ro còn lại, ngày rà soát, kế hoạch kiểm thử | Không ai sở hữu quyết định hoặc kiểm soát chưa được kiểm chứng |

Có thể dùng thang **1–3** cho khả năng xảy ra và mức độ tác động đối với cá nhân, rồi tính điểm tham khảo `khả năng × tác động`. Đây chỉ là công cụ ưu tiên thảo luận; điểm thấp không tự chứng minh tuân thủ và điểm cao không tự quyết định hoạt động bị cấm. Cần nêu rõ giả định, đánh giá tác động thực tế lên người bị ảnh hưởng và xác định ai có quyền chấp nhận rủi ro theo quy trình tổ chức.

Một bản đánh giá cần lưu cả **phương án không thu dữ liệu**, biện pháp đã chọn, bằng chứng kiểm thử và quyết định cuối cùng. Nếu xuất hiện mục đích xử lý mới, quy mô tăng mạnh, loại dữ liệu mới hoặc nhà cung cấp mới, đánh giá lại thay vì dùng nguyên kết luận cũ.

## 6. Áp dụng theo vai trò công việc

| Vai trò | Ưu tiên đào sâu | Dấu hiệu đã thực hành được |
| --- | --- | --- |
| **Product / Business Analyst** | Mục đích, biểu mẫu tối thiểu, trải nghiệm minh bạch, quy trình quyền cá nhân | Mỗi yêu cầu tính năng có mục đích, loại dữ liệu, rủi ro và tiêu chí chấp nhận |
| **Backend / Data Engineer** | Phân quyền, API contract, log, data lineage, retention job, hệ thống phụ | Theo dấu và xóa hoặc hạn chế xử lý đúng phạm vi trên các kho dữ liệu liên quan |
| **Frontend / UX** | Thu thập tối thiểu, lựa chọn rõ ràng, mặc định bảo vệ, hỗ trợ quyền cá nhân | Không có trường hoặc tracking vượt nhu cầu; giao diện nói đúng cách dữ liệu được dùng |
| **Security / SRE / Operations** | Least privilege, giám sát truy cập, cấu hình dịch vụ, backup, phát hiện và xử lý sự cố | Kiểm soát và kiểm thử được truy cập, xuất dữ liệu, khôi phục và xóa |
| **Legal / Compliance / DPO hoặc đầu mối quyền riêng tư** | Luật áp dụng, căn cứ xử lý, vai trò của các bên, hợp đồng, DPIA và yêu cầu chủ thể | Quyết định được lập luận, ghi nhận và truyền đạt rõ để đội triển khai thực hiện |
| **QA / Tester** | Test case về mặc định, phạm vi chia sẻ, quyền truy cập và xóa | Bắt được lỗi ngay khi dữ liệu vượt mục đích, còn sót hoặc xuất hiện ở nơi không dự kiến |

Các vai trò này cần trao đổi với nhau. Một kỹ sư có thể triển khai cơ chế xóa chính xác nhưng không tự quyết định dữ liệu nào được phép xóa khi còn nghĩa vụ lưu giữ; người làm tuân thủ có thể xác định điều kiện nhưng cần người vận hành chứng minh hệ thống thực hiện được.

## 7. Những sai lầm nên nhận ra từ sớm

| Hiểu lầm | Điều cần ghi nhớ |
| --- | --- |
| “Mã hóa là đủ để bảo vệ quyền riêng tư.” | Mã hóa hỗ trợ an toàn thông tin, nhưng không giải quyết mục đích sai, thu thập quá mức hay chia sẻ không phù hợp. |
| “Đã có checkbox đồng ý thì dùng dữ liệu vào mọi mục đích.” | Phải xác định căn cứ và điều kiện áp dụng cho từng mục đích; cách xin ý kiến phải phù hợp với quy định liên quan. |
| “Bỏ tên và email là dữ liệu đã ẩn danh.” | Mã thiết bị, định danh bút danh và dữ liệu kết hợp vẫn có thể cho phép nhận dạng. |
| “Xóa tài khoản là dữ liệu biến mất ở tất cả hệ thống.” | Cần tính đến log, cache, công cụ phân tích, nhà cung cấp, backup và cơ chế khôi phục. |
| “Đã ký hợp đồng thì bên nhận dùng dữ liệu thế nào cũng được.” | Cần kiểm tra mục đích, phạm vi, bảo mật, thời hạn và giám sát thực tế. |
| “DPIA là tài liệu điền một lần trước khi phát hành.” | Đánh giá phải phản ánh xử lý thực tế và được cập nhật khi rủi ro hoặc thiết kế thay đổi. |
| “Chỉ dữ liệu nhạy cảm mới cần bảo vệ.” | Dữ liệu liên hệ, lịch sử hoạt động và siêu dữ liệu vẫn có thể ảnh hưởng đáng kể đến cá nhân tùy ngữ cảnh. |

## 8. Tự đánh giá sau lộ trình

Chấm từng năng lực **0 = chưa làm được, 1 = làm được khi có hướng dẫn, 2 = tự làm và giải thích được**:

| Năng lực | Minh chứng đạt mức 2 |
| --- | --- |
| Xác định mục đích, giảm thiểu | Tự loại bỏ được trường không cần, nêu hệ quả của mục đích phụ |
| Kiểm kê luồng dữ liệu | Sơ đồ bao quát nơi lưu chính, log, bản sao và bên thứ ba |
| Minh bạch và quyền cá nhân | Viết thông báo dễ hiểu, diễn tập yêu cầu với tình huống ngoại lệ |
| Privacy by Design | Có yêu cầu mặc định, phân quyền và ca kiểm thử có thể thực thi |
| Chia sẻ và nhà cung cấp | Lập ma trận bên nhận, mục đích, giới hạn và người phụ trách |
| Lưu giữ và xóa | Có điều kiện hết hạn, quy trình xóa, giám sát lỗi và kiểm tra khôi phục |
| Đánh giá tác động | Nhận diện nguy cơ đối với cá nhân và biện pháp giảm thiểu cụ thể |
| Quản trị bằng chứng | Tập hợp hồ sơ, ghi nhận quyết định và việc còn phải xác minh |

Điểm tối đa **16**. Có thể đặt mục tiêu học tập **từ 12/16 trở lên**, đồng thời không còn lỗ hổng chưa được giải thích ở ba phần cốt lõi: **mục đích xử lý, quyền của chủ thể và phương án lưu giữ/xóa**. Đây là ngưỡng tự học tham khảo, không phải chứng chỉ hoặc tiêu chuẩn chứng minh tuân thủ.

### Năm câu hỏi cuối khóa

1. Một tính năng đang lưu ngày sinh dù chỉ cần xác nhận đăng ký. Bạn hỏi gì và đề xuất thay đổi nào?
2. Đội marketing muốn dùng email đăng ký hội thảo để gửi thông tin sản phẩm. Vì sao cần đánh giá riêng mục đích và căn cứ xử lý?
3. Khi người dùng yêu cầu xóa, ngoài database chính cần tìm ở những nơi nào?
4. Nhà cung cấp gửi email thông báo cần nhận những dữ liệu nào và phải được ràng buộc/kiểm soát ra sao?
5. Một SDK phân tích mới được thêm vào ứng dụng. Những thay đổi nào khiến bạn phải cập nhật bản đồ dữ liệu, thông báo hoặc đánh giá tác động?

**Gợi ý tự đối chiếu:** Câu 1 kiểm tra giảm thiểu; câu 2 kiểm tra giới hạn mục đích và căn cứ; câu 3 kiểm tra vòng đời; câu 4 kiểm tra chia sẻ; câu 5 kiểm tra *Privacy by Design* và giám sát thay đổi. Nếu chưa thể trả lời bằng bằng chứng của một hệ thống cụ thể, hãy quay lại tuần tương ứng và làm lại bài thực hành.

## 9. Bước tiếp theo sau khi hoàn thành

Chọn một quy trình thật trong phạm vi được phép, ví dụ đăng ký người dùng, tạo tài khoản nhân viên, tiếp nhận yêu cầu hỗ trợ hoặc xuất báo cáo vận hành. Áp dụng lại hồ sơ tám tuần vào quy trình này, **khử dữ liệu cá nhân khỏi tài liệu luyện tập** và chỉ sử dụng dữ liệu mô phỏng khi chia sẻ bài làm. Mời các nhóm sản phẩm, kỹ thuật, an toàn thông tin và phụ trách quyền riêng tư phản biện bản đồ dữ liệu, thời hạn lưu và rủi ro còn tồn đọng.

Kết quả học tập có giá trị nhất là khả năng trả lời bằng **thiết kế và bằng chứng kiểm chứng được**: dữ liệu nào cần, vì sao được xử lý, ai được dùng, người có dữ liệu được thông tin và thực hiện quyền thế nào, khi nào xử lý kết thúc, và điều gì được cải thiện sau đánh giá tác động.
