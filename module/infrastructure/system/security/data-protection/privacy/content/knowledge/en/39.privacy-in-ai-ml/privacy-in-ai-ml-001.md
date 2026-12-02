# Dữ liệu huấn luyện và dữ liệu cá nhân

> **Chương:** Privacy trong Machine Learning và AI  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — tìm hiểu bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện dữ liệu cá nhân trong toàn bộ pipeline machine learning (ML) và AI: thu thập, gắn nhãn, tiền xử lý, huấn luyện, đánh giá, triển khai và giám sát.
2. Phân biệt dữ liệu định danh trực tiếp, định danh gián tiếp, dữ liệu nhạy cảm, dữ liệu bút danh, dữ liệu đã biến đổi và dữ liệu tổng hợp; hiểu vì sao loại bỏ tên chưa chắc đã làm dữ liệu vô danh.
3. Đánh giá nguồn gốc, mục đích, quyền sử dụng, chất lượng và tính đại diện của từng tập dữ liệu trước khi đưa vào pipeline.
4. Áp dụng data minimization, kiểm soát truy cập, phân vùng dữ liệu, bảo vệ nhãn, giới hạn lưu giữ và quản trị nhà cung cấp.
5. Nhận diện rủi ro riêng tư do ghi nhớ dữ liệu (memorization), suy luận thuộc tính, membership inference, model inversion và rò rỉ qua đầu ra mô hình.
6. Thiết kế quy trình xử lý yêu cầu truy cập, sửa, xóa hoặc phản đối phù hợp; đánh giá tác động của dữ liệu huấn luyện và mô hình trong toàn bộ vòng đời.

## 1. Dữ liệu huấn luyện có thể là dữ liệu cá nhân ở nhiều dạng

Một hệ thống AI không chỉ xử lý dữ liệu đầu vào tại thời điểm người dùng gửi yêu cầu. Nó còn có thể sử dụng tập dữ liệu lịch sử để huấn luyện, tập validation để điều chỉnh mô hình, tập test để đánh giá, dữ liệu gắn nhãn, embedding, vector index, checkpoint, log, feedback và dữ liệu sinh ra trong quá trình vận hành.

Ví dụ, một tổ chức xây dựng mô hình hỗ trợ khách hàng từ lịch sử trao đổi. Dữ liệu thô có thể gồm tên, email, số đơn hàng, địa chỉ, nội dung khiếu nại, thông tin sức khỏe được khách hàng tự nhắc tới và thông tin của người thân. Sau tiền xử lý, tên được thay bằng mã; sau embedding, nội dung trở thành vector số; sau huấn luyện, một phần thông tin có thể ảnh hưởng đến tham số mô hình. Việc dữ liệu thay đổi hình thức **không tự động làm mất tính chất dữ liệu cá nhân**.

### 1.1. Những tài sản dữ liệu cần kiểm kê

| Tài sản | Ví dụ | Câu hỏi quyền riêng tư |
| --- | --- | --- |
| Dữ liệu nguồn/raw | Hồ sơ, giao dịch, văn bản, hình ảnh, âm thanh | Nguồn thu thập, mục đích ban đầu và quyền sử dụng cho AI là gì? |
| Dữ liệu đã lọc/chuẩn hóa | Loại tên, sửa định dạng, trích trường | Có identifier gián tiếp hoặc nội dung tự do còn sót không? |
| Dữ liệu gắn nhãn | Nhãn bệnh lý, mức độ rủi ro, cảm xúc, chủ đề | Nhãn có tiết lộ thuộc tính nhạy cảm hoặc là suy luận sai về một người không? |
| Feature và embedding | Vector đặc trưng, representation, tokenized text | Có thể liên kết, truy xuất hoặc suy luận thông tin về cá nhân không? |
| Train/validation/test split | Tập dùng để học, điều chỉnh và đánh giá | Có tách biệt đúng không; có rò rỉ bản ghi giữa các tập không? |
| Checkpoint/weights | Tham số ở các giai đoạn huấn luyện | Mô hình có ghi nhớ hoặc tái tạo dữ liệu huấn luyện không? |
| Prompt và feedback | Yêu cầu của người dùng, đánh giá câu trả lời | Có dữ liệu mới được thu cho mục đích cải tiến mô hình không? |
| Vector database/index | Embedding và metadata tài liệu | Có thể truy xuất tài liệu cá nhân hoặc dữ liệu đã hết hạn không? |
| Log và telemetry | Lỗi, token, trace, nội dung đầu vào/đầu ra | Có ghi prompt, output, identifier hoặc nhãn nhạy cảm không? |
| Dữ liệu tổng hợp | Mẫu giả tạo để huấn luyện/test | Có tái tạo đặc điểm hoặc bản ghi gần giống cá nhân thật không? |

**Phạm vi kiểm kê không dừng ở file CSV ban đầu.** Cần truy vết cả bản sao, tập con, snapshot, cache, artifact của pipeline, môi trường thử nghiệm, dịch vụ gắn nhãn, vector store và nhà cung cấp GPU/cloud.

### 1.2. Dữ liệu cá nhân có thể xuất hiện trong nội dung tự do

Một trường văn bản mang tên `message` hoặc `feedback` vẫn có thể chứa địa chỉ, số điện thoại, mã hồ sơ, tình trạng sức khỏe, thông tin trẻ em hoặc dữ liệu của người thứ ba. Không thể chỉ dựa vào tên cột để kết luận tập huấn luyện không chứa dữ liệu cá nhân.

Ngược lại, một bản ghi không có tên vẫn có thể nhận diện được qua tổ hợp nghề nghiệp, khu vực, ngày giờ, sự kiện hiếm hoặc mã định danh ổn định. Cần xem xét bối cảnh và khả năng liên kết mà tổ chức hoặc bên nhận có thể hợp lý tiếp cận.

## 2. Phân loại dữ liệu trước khi đưa vào pipeline AI

Phân loại giúp quyết định trường nào được sử dụng, ai được xem và cần kiểm soát gì. Các nhóm dưới đây là góc nhìn kỹ thuật và quản trị; định nghĩa dữ liệu cá nhân, dữ liệu nhạy cảm và dữ liệu đã ẩn danh cần đối chiếu pháp luật áp dụng.

| Nhóm | Ví dụ | Cách xử lý khởi đầu |
| --- | --- | --- |
| Định danh trực tiếp | Tên, email, điện thoại, số giấy tờ | Loại bỏ nếu không cần cho mục tiêu mô hình; kiểm soát nghiêm nếu phải giữ |
| Định danh gián tiếp | Ngày sinh, mã hồ sơ, vị trí, tổ hợp sự kiện | Đánh giá khả năng liên kết; giảm độ chi tiết hoặc biến đổi theo mục đích |
| Dữ liệu nhạy cảm | Sức khỏe, sinh trắc học, tài chính hoặc nhóm được pháp luật xác định | Xác định điều kiện xử lý riêng, giới hạn người truy cập và kiểm soát bổ sung |
| Dữ liệu hành vi | Lịch sử truy cập, mua sắm, tương tác, vị trí | Đánh giá theo dõi, profiling, suy luận và tác động từ quyết định |
| Nhãn/suy luận | “Nguy cơ cao”, “có vấn đề sức khỏe”, điểm tín nhiệm | Xác minh nguồn, độ chính xác, tính phù hợp, nguy cơ kỳ thị và khả năng sửa |
| Dữ liệu bút danh | ID thay tên, hash, token, HMAC | Vẫn quản lý như dữ liệu có khả năng liên kết; tách bảng ánh xạ/khóa |
| Dữ liệu tổng hợp hoặc synthetic | Bản ghi được tạo từ phân phối thống kê | Kiểm tra nguy cơ tái nhận diện, sao chép mẫu hiếm và rò rỉ dữ liệu gốc |

### 2.1. Bút danh hóa không đồng nghĩa ẩn danh

Giả sử tập dữ liệu thay email bằng `user_8f31`. Nếu tổ chức còn bảng ánh xạ, hoặc có thể nối mã này với ID trong log và giao dịch, cá nhân vẫn có thể được nhận diện. Tương tự, hash email không có khóa có thể bị dò bằng danh sách email dự đoán; embedding của một đoạn văn bản đôi khi vẫn mang thông tin đủ để suy ra nguồn hoặc nội dung nhạy cảm.

Khi dùng các kỹ thuật biến đổi, cần trả lời:

- Ai giữ khóa, bảng ánh xạ hoặc thông tin đối chiếu?
- Có thể liên kết các bản ghi qua nhiều tập dữ liệu hoặc nhiều thời điểm không?
- Bên cung cấp mô hình có thể kết hợp dữ liệu nhận được với dữ liệu khác không?
- Có thể khôi phục nội dung hoặc nhận ra một cá nhân từ embedding, output hay mẫu tổng hợp không?
- Mức bảo vệ có còn hiệu lực khi kết hợp các nguồn dữ liệu hợp lý có thể truy cập?

Không nên gắn nhãn “anonymous” chỉ vì một cột tên đã bị xóa. Nếu vẫn có khả năng nhận diện hợp lý, hãy tiếp tục áp dụng kiểm soát dữ liệu cá nhân.

## 3. Xác minh nguồn gốc và quyền sử dụng dữ liệu

Một tập dữ liệu có thể được thu thập hợp lệ cho mục đích cung cấp dịch vụ, nhưng việc dùng lại để huấn luyện mô hình hoặc chia sẻ cho nhà cung cấp AI có thể là hoạt động xử lý khác cần được đánh giá riêng. Có được file dữ liệu **không tự chứng minh** tổ chức có quyền dùng mọi trường, mọi mục đích, mọi mô hình hoặc mọi bên nhận.

### 3.1. Hồ sơ nguồn gốc dữ liệu (data provenance)

| Trường cần ghi | Nội dung |
| --- | --- |
| Chủ sở hữu dữ liệu | Đơn vị chịu trách nhiệm nghiệp vụ và đầu mối liên hệ |
| Nguồn thu | Người dùng cung cấp, hệ thống nội bộ, đối tác, dữ liệu công khai hoặc dữ liệu được cấp phép |
| Thời điểm và cách thu | Kênh, phiên bản biểu mẫu/API, cơ chế tự động hoặc thủ công |
| Mục đích ban đầu | Vì sao dữ liệu được thu ở thời điểm đầu |
| Mục đích AI dự kiến | Tác vụ, mô hình, nhóm người dùng và đầu ra sẽ sử dụng |
| Cơ sở xử lý/quyền sử dụng | Căn cứ theo pháp luật áp dụng, điều khoản, giấy phép và quyền của các bên |
| Nhóm chủ thể và loại dữ liệu | Người trưởng thành, trẻ em, nhân viên, người liên hệ; dữ liệu nhạy cảm nếu có |
| Điều kiện sử dụng | Giới hạn mục đích, điều kiện chia sẻ, cấm tái sử dụng hoặc yêu cầu xóa |
| Retention và bản sao | Ngày hết hạn, nguồn authoritative, bản dẫn xuất và nơi lưu |
| Lịch sử biến đổi | Làm sạch, lọc, gắn nhãn, token hóa, sampling, augmentation |

### 3.2. Kiểm tra khả năng tương thích mục đích

Trước khi tạo dataset, hãy so sánh:

1. Người cung cấp dữ liệu đã được thông báo dữ liệu được dùng vào mục đích nào?
2. Huấn luyện AI có phù hợp với mục đích đã xác định và kỳ vọng hợp lý của cá nhân không?
3. Cơ sở xử lý phù hợp có áp dụng cho hoạt động huấn luyện, đánh giá, cải thiện và cung cấp mô hình không?
4. Có dữ liệu trẻ em, sức khỏe, sinh trắc học hoặc dữ liệu cần điều kiện bổ sung không?
5. Có điều khoản hợp đồng, giấy phép, quyền tác giả hoặc nghĩa vụ bảo mật hạn chế dùng lại không?
6. Nếu gửi tới nhà cung cấp hoặc xử lý ở quốc gia khác, vai trò, bên phụ và yêu cầu chuyển dữ liệu có được đánh giá không?
7. Cá nhân có quyền lựa chọn, phản đối, rút lại hoặc yêu cầu xóa trong trường hợp áp dụng không; pipeline có thực hiện được không?

Không có một câu trả lời chung cho mọi tình huống như “AI training luôn cần consent” hoặc “dữ liệu nội bộ luôn được dùng lại”. Cơ sở xử lý và nghĩa vụ phụ thuộc luật, bối cảnh, mục đích, loại dữ liệu và vai trò các bên. Khi không xác định được quyền sử dụng, **không đưa tập dữ liệu vào huấn luyện cho đến khi vấn đề được giải quyết**.

## 4. Data minimization trong thiết kế dataset

Data minimization không chỉ là bước xóa tên ở cuối pipeline. Cần giảm dữ liệu từ khâu xác định mục tiêu:

- **Xác định target:** mô hình cần dự đoán điều gì và đầu ra có thật sự cần ở mức cá nhân không?
- **Chọn feature:** từng thuộc tính có đóng góp cần thiết hay chỉ tạo tương quan ngẫu nhiên, proxy hoặc nguy cơ suy luận nhạy cảm?
- **Giảm độ chi tiết:** có thể dùng nhóm tuổi thay cho ngày sinh, khu vực rộng thay cho tọa độ, thời gian làm tròn thay cho timestamp chính xác không?
- **Giới hạn lịch sử:** có thể huấn luyện trên cửa sổ ngắn hơn hoặc số mẫu đại diện thay vì toàn bộ lịch sử không?
- **Tách mục đích:** dữ liệu phục vụ vận hành, chống gian lận, analytics và huấn luyện có cần nằm trong dataset chung không?
- **Giới hạn nội dung tự do:** lọc hoặc loại thông tin nhận diện không cần thiết khỏi văn bản, ảnh, âm thanh và metadata.

### 4.1. Ví dụ chọn feature

Một mô hình dự đoán thời gian giao hàng có thể cân nhắc những feature sau:

| Feature | Nhu cầu tiềm năng | Rủi ro và quyết định cần đánh giá |
| --- | --- | --- |
| Khu vực giao ở mức quận | Có thể giúp dự đoán khoảng cách và tải vận hành | Tránh lưu địa chỉ đầy đủ nếu không cần |
| Tọa độ GPS chính xác | Có thể dư thừa nếu đã có vùng giao | Có thể tiết lộ nhà ở/nơi làm việc; chỉ dùng khi chứng minh cần thiết |
| Mã đơn hàng | Cần để nối kết quả trong một số pipeline | Thay bằng ID nội bộ theo phạm vi, tách khỏi output mô hình |
| Nội dung ghi chú của khách | Có thể chứa hướng dẫn giao hàng | Có thể lộ dữ liệu sức khỏe, người thân hoặc thông tin riêng; thường không cần cho target |
| Thời gian tạo đơn theo phút | Có thể hỗ trợ tính tải | Cân nhắc làm tròn nếu thời điểm chính xác không cần |
| Lịch sử giao dịch nhiều năm | Có thể tăng dữ liệu huấn luyện | Đánh giá thời hạn, tính đại diện và nguy cơ tạo hồ sơ dài hạn |

Feature selection cần cân bằng chất lượng mô hình với rủi ro. Không tự động loại bỏ thuộc tính được dùng để kiểm tra công bằng hoặc phát hiện sai lệch nếu việc đó làm cho mô hình khó kiểm toán hơn; cần thiết kế quyền truy cập và mục đích riêng cho dữ liệu kiểm tra ấy.

### 4.2. Xóa dữ liệu trước hay sau khi chia tập?

Thứ tự xử lý có ý nghĩa. Nếu cùng một người xuất hiện trong train và test, kết quả đánh giá có thể bị lạc quan do leakage; đồng thời dữ liệu cá nhân xuất hiện ở nhiều nơi hơn cần thiết. Có thể chia theo người/nhóm hoặc khoảng thời gian tùy bài toán, sau đó áp dụng lọc và biến đổi nhất quán. Việc giữ một bảng ánh xạ để kiểm tra hoặc thực hiện yêu cầu quyền cần được tách riêng, bảo vệ và giới hạn người sử dụng.

## 5. Bảo vệ dữ liệu qua các giai đoạn ML

~~~mermaid
flowchart LR
    A["Nguồn dữ liệu<br/>và quyền sử dụng"] --> B["Ingestion / kiểm tra"]
    B --> C["Làm sạch, tối thiểu hóa<br/>và gắn nhãn"]
    C --> D["Chia train / validation / test"]
    D --> E["Huấn luyện / tuning"]
    E --> F["Đánh giá riêng tư<br/>và chất lượng"]
    F --> G["Model registry / triển khai"]
    G --> H["Giám sát prompt,<br/>output, feedback"]
    H --> I["Cập nhật / retrain<br/>và xóa theo chính sách"]
    I --> C
~~~

| Giai đoạn | Nguy cơ | Kiểm soát cần có |
| --- | --- | --- |
| Tiếp nhận (ingestion) | Nguồn không rõ quyền, thu quá phạm vi, trùng lặp hoặc dữ liệu ngoài mục đích | Provenance, kiểm tra schema, quyền sử dụng, data classification và allowlist |
| Làm sạch | Bỏ sót PII trong văn bản/ảnh, metadata và bản sao | DLP/PII scan, quy tắc loại bỏ, lấy mẫu rà soát và xử lý ngoại lệ |
| Gắn nhãn | Người gắn nhãn thấy dữ liệu nhạy cảm; nhãn sai hoặc kỳ thị | Giảm dữ liệu hiển thị, hướng dẫn, phân quyền, kiểm tra chất lượng và quy trình khiếu nại |
| Chia tập | Leakage, nhân bản dữ liệu, tập test có thông tin thật | Phương pháp tách phù hợp, quản trị bản sao và access policy |
| Huấn luyện | Memorization, truy cập rộng, log và artifact lưu quá lâu | Least privilege, vùng compute cô lập, không log raw data, bảo vệ checkpoint |
| Đánh giá | Prompt/output test chứa dữ liệu thật; red team tái hiện thông tin | Bộ canary/synthetic, test membership inference và output leakage |
| Phân phối | Weights, embedding hoặc index được chia sẻ rộng | Model card/dataset record, quyền tải, license, kiểm soát phiên bản |
| Vận hành | Prompt, feedback, conversation mới được dùng lại ngoài kỳ vọng | Thông báo/mục đích, lựa chọn, retention, filter và tách môi trường |
| Retraining/cập nhật | Dữ liệu đã hết hạn tiếp tục ảnh hưởng mô hình; dataset lineage mất dấu | Data lineage, deletion workflow, đánh giá retrain/unlearning phù hợp |

## 6. Gắn nhãn dữ liệu và quản lý người gán nhãn

Việc gắn nhãn thường được giao cho nhân viên hoặc nhà cung cấp. Một mẫu ảnh, đoạn hội thoại hoặc hồ sơ có thể tiết lộ danh tính và thông tin nhạy cảm ngay cả khi model engineer chỉ nhìn thấy mã mẫu.

### 6.1. Nguyên tắc thiết kế công cụ labeling

1. Chỉ hiển thị các trường cần cho nhiệm vụ gán nhãn; ẩn định danh và phần nội dung không liên quan.
2. Phân quyền theo dự án, loại dữ liệu và phạm vi mẫu; không cho phép tải toàn bộ dataset nếu không cần.
3. Bảo vệ phiên làm việc, hạn chế clipboard/download/screenshot theo mô hình đe dọa và khả năng vận hành.
4. Không dùng tài khoản chung; ghi nhận truy cập và thao tác quan trọng.
5. Có hướng dẫn xử lý dữ liệu nhạy cảm, phát hiện nội dung gây nguy hại và kênh báo cáo.
6. Ràng buộc hợp đồng với nhà cung cấp gán nhãn về mục đích, bên phụ, bảo mật, lưu giữ và xóa.
7. Kiểm tra xóa bản sao, export và tài khoản khi kết thúc dự án.

### 6.2. Chất lượng nhãn cũng là vấn đề quyền riêng tư

Nhãn sai về bệnh lý, xu hướng, mức độ rủi ro hoặc hành vi có thể ảnh hưởng tới những quyết định sau này. Audit cần kiểm tra:

- Nhãn được tạo từ dữ kiện nào, do ai/nhóm nào gán và có thể sửa không?
- Có hướng dẫn tránh suy diễn đặc điểm nhạy cảm từ tín hiệu yếu không?
- Có đo độ nhất quán giữa người gán nhãn và cơ chế xử lý bất đồng không?
- Cá nhân có biết và có con đường sửa dữ liệu khi nhãn sai trong trường hợp áp dụng không?
- Mô hình có biến một nhãn không chắc chắn thành kết luận chắc chắn hoặc dùng nhãn ngoài mục đích ban đầu không?

## 7. Rủi ro riêng tư phát sinh từ mô hình

Ngay cả khi dataset đầu vào đã được giảm dữ liệu, mô hình vẫn có thể ghi nhớ mẫu hiếm hoặc tiết lộ thông tin qua truy vấn. Các kiểm thử sau giúp hình dung các loại rủi ro, nhưng **không phép thử đơn lẻ nào chứng minh mô hình hoàn toàn không rò rỉ**.

### 7.1. Memorization và tái tạo dữ liệu

Mô hình có thể học thuộc một số chuỗi hoặc mẫu xuất hiện trong dữ liệu huấn luyện, nhất là bản ghi lặp, hiếm hoặc có nội dung đặc biệt dễ nhớ. Khi người dùng đưa prompt phù hợp, mô hình có thể tái tạo một phần dữ liệu đó. Rủi ro cần đánh giá cả với mô hình ngôn ngữ, mô hình sinh ảnh, embedding và mô hình chuyên biệt.

**Biện pháp:** giảm nội dung định danh/nhạy cảm trước train; loại bản ghi không cần; hạn chế truy vấn; kiểm thử bằng canary có kiểm soát; giám sát output và bảo vệ checkpoint. Khi cần, cân nhắc kỹ thuật giảm memorization như regularization, differential privacy hoặc huấn luyện lại với dữ liệu đã xử lý; mỗi kỹ thuật đều có giới hạn và đánh đổi chất lượng.

### 7.2. Membership inference

Một đối tượng có thể cố suy đoán xem một bản ghi cụ thể có nằm trong tập huấn luyện hay không, dựa trên phản hồi hoặc đặc điểm của mô hình. Nếu việc tham gia tập dữ liệu tự nó tiết lộ một sự kiện nhạy cảm (chẳng hạn có mặt trong hồ sơ điều trị), kết quả suy đoán có thể gây tác động ngay cả khi nội dung hồ sơ không được tái tạo trực tiếp.

**Biện pháp:** đánh giá nguy cơ theo loại mô hình và mức truy cập; tránh cung cấp điểm số/logits quá chi tiết khi không cần; giới hạn truy vấn và theo dõi lạm dụng; sử dụng phương pháp huấn luyện/regularization phù hợp và kiểm thử theo kịch bản thực tế.

### 7.3. Model inversion và suy luận thuộc tính

Kẻ tấn công hoặc người dùng có thể khai thác output để suy ra thuộc tính của cá nhân hoặc tái dựng đặc điểm đầu vào. Nguy cơ phụ thuộc kiến trúc, output, quyền truy vấn, dữ liệu phụ và khả năng tấn công; không nên khẳng định mọi mô hình đều có thể khôi phục dữ liệu gốc.

**Biện pháp:** giảm độ chi tiết output, kiểm soát quyền truy cập, tránh trả lại thuộc tính nhạy cảm không cần thiết, thử nghiệm adversarial và kiểm tra việc kết hợp với nguồn dữ liệu bên ngoài.

### 7.4. Data leakage qua prompt, retrieval và log

Trong hệ thống RAG, vector database hoặc agent, dữ liệu cá nhân có thể được truy xuất sai tenant hoặc được đưa vào prompt gửi tới nhà cung cấp. Log prompt/output có thể giữ lại nội dung lâu hơn tài liệu gốc. Khi sử dụng công cụ ngoài, mô hình có thể gửi trích đoạn qua API hoặc connector.

Kiểm soát cần bao gồm:

- Quyền ở cấp tài liệu và bản ghi trước khi retrieval; không chỉ dựa vào system prompt.
- Tách tenant và áp dụng ACL cho vector index, metadata, cache và kết quả tìm kiếm.
- Giới hạn đoạn văn được đưa vào prompt theo mục đích; loại dữ liệu không cần.
- Xem xét đường truyền và chính sách lưu prompt/output của nhà cung cấp.
- Không log raw prompt/response mặc định; redaction/retention tại collector và vendor.
- Kiểm thử prompt injection, truy xuất chéo tài khoản và rò rỉ qua tool call bằng dữ liệu canary.

## 8. Các kỹ thuật giảm rủi ro và giới hạn của chúng

| Kỹ thuật | Tác dụng chính | Giới hạn cần hiểu |
| --- | --- | --- |
| Data minimization | Giảm loại và lượng dữ liệu đi vào train | Cần hiểu mục đích và ảnh hưởng tới chất lượng; không chỉ xóa tên |
| Redaction/PII filtering | Loại hoặc che mẫu nhận diện phổ biến | Có thể bỏ sót ngữ cảnh, nội dung tự do, ảnh, âm thanh và định danh gián tiếp |
| Pseudonymization/tokenization | Tách identifier trực tiếp khỏi dữ liệu dùng trong pipeline | Vẫn liên kết được nếu có khóa/bảng ánh xạ hoặc dữ liệu phụ |
| Generalization/aggregation | Giảm độ chi tiết, hỗ trợ phân tích theo nhóm | Nhóm nhỏ hoặc nhiều chiều vẫn có thể bị suy luận |
| Synthetic data | Tạo mẫu không sao chép trực tiếp bản ghi thật nếu quy trình tốt | Có thể ghi nhớ/chép lại mẫu hiếm, tái tạo thuộc tính hoặc rò rỉ qua generator |
| Differential privacy (DP) | Giới hạn ảnh hưởng của một cá nhân tới kết quả trong mô hình toán học xác định | Cần thiết kế privacy unit, ngân sách, composition và triển khai đúng; không che lỗi ở nguồn hoặc việc chia sẻ raw data |
| Federated learning | Đưa tính toán tới dữ liệu thay vì gom toàn bộ tập trung | Gradient/update vẫn có thể rò rỉ; cần secure aggregation và kiểm soát bổ sung |
| Secure aggregation / MPC / encryption | Hạn chế bên trung gian nhìn thấy giá trị riêng trong một số giao thức | Không giải quyết mục đích xử lý, output leakage, endpoint bị chiếm hoặc lỗi triển khai |
| Machine unlearning/retraining | Giảm hoặc loại ảnh hưởng của dữ liệu khỏi mô hình khi phù hợp | Khó chứng minh triệt để với mọi kiến trúc và bản sao; đôi khi phải huấn luyện lại |

**Không có kỹ thuật nào thay thế việc xác định mục đích, cơ sở xử lý, minh bạch, giới hạn chia sẻ và retention.** Kết hợp nhiều biện pháp phù hợp với dữ liệu, mô hình, quyền truy cập và hậu quả dự kiến.

### 8.1. Differential privacy không phải “xóa PII”

Differential privacy (DP) cung cấp bảo đảm toán học về mức thay đổi đầu ra khi dữ liệu của một privacy unit được thêm/bớt trong các điều kiện xác định. Khi áp dụng vào huấn luyện (ví dụ DP-SGD), tổ chức phải xác định đơn vị bảo vệ là cá nhân, hộ gia đình hay đối tượng nào; lựa chọn clipping, noise, số lần truy vấn và ngân sách privacy. Các lần huấn luyện, tuning và truy vấn lặp có thể cộng dồn ngân sách.

Một nhãn “DP enabled” không đủ để chứng minh mức bảo vệ. Cần lưu thông số, phiên bản code, privacy accountant, giả định, phạm vi dữ liệu và kiểm thử. DP cũng không tự xử lý quyền sử dụng dataset, dữ liệu sai, thiên lệch, retention, quyền truy cập raw data hoặc việc một vendor giữ bản sao gốc.

### 8.2. Synthetic data cũng phải được đánh giá

Dữ liệu tổng hợp có thể giúp giảm việc sử dụng hồ sơ thật ở test hoặc train. Tuy vậy, generator được huấn luyện trên dữ liệu nhạy cảm có thể tái tạo cá thể hiếm hoặc tạo bản ghi gần giống mẫu gốc. Trước khi chia sẻ, hãy thử so trùng, kiểm tra mẫu hiếm, đánh giá khả năng membership/inference phù hợp và giới hạn dữ liệu phụ. Không kết luận vô danh chỉ từ việc dữ liệu được tạo bởi mô hình.

## 9. Chia sẻ dataset với nhà cung cấp và đối tác AI

Khi gửi dữ liệu sang cloud training, annotation vendor, API model, vector database hoặc dịch vụ đánh giá, tổ chức đã tạo thêm một luồng xử lý. Cần xem xét cả **dữ liệu đưa vào** lẫn **dữ liệu sinh ra**.

| Câu hỏi thẩm định | Bằng chứng cần có |
| --- | --- |
| Nhà cung cấp xử lý theo chỉ dẫn hay dùng cho mục đích riêng? | Điều khoản, DPA/hợp đồng, chính sách sản phẩm và thiết lập tài khoản |
| Có dùng dữ liệu để train/cải thiện mô hình dùng chung không? | Cấu hình opt-in/opt-out, cam kết bằng văn bản và cách kiểm tra hiệu lực |
| Bên phụ và nơi xử lý là ai? | Danh sách subprocessor, region, hỗ trợ từ xa và cơ chế chuyển dữ liệu áp dụng |
| Ai có thể truy cập dữ liệu thô, label, prompt hoặc checkpoint? | IAM, audit log, nhân sự hỗ trợ và quy trình cấp quyền |
| Dữ liệu và artifact được giữ bao lâu? | Retention schedule, deletion API, backup policy và quy trình chấm dứt |
| Có xử lý yêu cầu quyền của chủ thể không? | Cơ chế tra cứu, sửa, xóa, phản đối và đầu mối phối hợp |
| Có bảo vệ chống rò rỉ qua model output không? | Tài liệu kiểm thử, giới hạn truy vấn, rate limit, output controls |
| Có bằng chứng độc lập/assurance phù hợp không? | Báo cáo có phạm vi, thời kỳ, ngoại lệ và giới hạn rõ ràng |

Không mặc định rằng dịch vụ “enterprise” hoặc nút “không dùng dữ liệu để train” tự giải quyết mọi rủi ro. Phải kiểm tra tài khoản, region, cấu hình, endpoint, API, bên phụ, log và điều khoản thực tế của dịch vụ được sử dụng.

## 10. Lưu giữ, cập nhật, xóa và quyền của chủ thể dữ liệu

Quyền xóa dữ liệu nguồn và việc xóa ảnh hưởng của dữ liệu khỏi mô hình là hai bài toán khác nhau. Một bản ghi có thể nằm trong raw dataset, feature store, cached shard, checkpoint, vector index, evaluation report và backup. Nếu không có lineage, tổ chức khó biết phải xử lý ở đâu.

### 10.1. Data lineage và versioning

Mỗi dataset nên có ID/version và quan hệ tới:

- Nguồn dữ liệu và điều kiện sử dụng.
- Quy trình biến đổi, lọc, làm sạch, gắn nhãn, augmentation và split.
- Model version/checkpoint sử dụng dataset.
- Artifact, embedding, vector index, log và báo cáo được tạo.
- Môi trường, nhà cung cấp, người/role có quyền truy cập.
- Retention, ngoại lệ, deletion status và bản sao.

Lineage cần đủ để trả lời: **“Nếu bản ghi X không còn được phép sử dụng, những tập dữ liệu, phiên bản mô hình và bên nhận nào có thể đã nhận ảnh hưởng từ nó?”**

### 10.2. Quy trình xử lý yêu cầu

1. Tiếp nhận yêu cầu qua kênh được phê duyệt và xác minh danh tính/đại diện phù hợp, không thu thêm dữ liệu quá mức.
2. Tìm bản ghi tại hệ thống nguồn và những kho trong phạm vi: feature, dataset, label, vector store, log, backup và vendor.
3. Xác định quyền áp dụng, mục đích và các ngoại lệ lưu giữ hợp lệ; ghi rõ giới hạn nếu dữ liệu đã được tổng hợp hoặc mô hình đã triển khai.
4. Dừng sử dụng bản ghi trong pipeline tương lai khi yêu cầu hợp lệ có hiệu lực; đánh dấu lineage/deletion ledger để ngăn tái nhập từ nguồn cũ.
5. Đánh giá cần loại khỏi dataset, tạo dataset version mới, retrain, fine-tune, unlearn hoặc áp dụng biện pháp khác; lựa chọn dựa trên kiến trúc và nghĩa vụ.
6. Phối hợp vendor/bên nhận, xử lý bản sao và xác nhận kết quả phù hợp với cam kết và quy định.
7. Lưu bằng chứng xử lý tối thiểu, thông báo kết quả theo quy trình, áp dụng retention cho chính bằng chứng.

**Không nên hứa rằng một thao tác xóa trong DB sẽ lập tức loại bỏ hoàn toàn ảnh hưởng của dữ liệu khỏi mọi trọng số mô hình.** Cần đánh giá kỹ thuật và pháp lý riêng. Trong một số trường hợp, có thể phải ngừng cung cấp phiên bản mô hình, huấn luyện lại hoặc áp dụng phương án xử lý khác; trong trường hợp khác, cần ghi rõ giới hạn và cơ sở của phương pháp được chọn.

### 10.3. Deletion ledger và ngăn dữ liệu quay lại

Một ledger có thể lưu **mã tham chiếu bút danh**, ngày tiếp nhận, phạm vi kho, trạng thái, phiên bản dataset/model liên quan và trạng thái xác minh. Không lưu nguyên nội dung nhạy cảm vào ledger. Khi tái tạo dataset, pipeline cần đối chiếu ledger để ngăn bản ghi đã xử lý bị nhập lại từ snapshot cũ hoặc nguồn đồng bộ.

Backup có thể tuân theo chu kỳ riêng và nghĩa vụ bảo toàn. Cần thiết kế cách xóa/hết hạn hoặc tránh tái kích hoạt dữ liệu đã xóa sau restore, thay vì giả định mọi bản sao đều xóa ngay lập tức.

## 11. Kiểm thử quyền riêng tư cho dataset và mô hình

Kiểm thử nên bao phủ **nguồn, pipeline, mô hình, đầu ra và hệ thống vận hành**. Không giới hạn ở một scanner tìm email.

| Nhóm kiểm thử | Phép thử ví dụ | Kết quả cần xem |
| --- | --- | --- |
| Provenance/permission | Kiểm tra nguồn, giấy phép, mục đích, consent/notice nếu áp dụng | Tập dữ liệu có quyền sử dụng và phạm vi được ghi nhận |
| PII discovery | Quét schema, text, metadata, ảnh/audio và lấy mẫu thủ công | Các trường/dạng PII được phát hiện, xử lý và exception |
| Minimization | So feature với mục tiêu; kiểm tra trường không dùng và trường proxy | Trường thừa bị loại hoặc có lý do rõ và phê duyệt |
| Train/test separation | Kiểm tra overlap theo cá nhân/nhóm hoặc bản ghi | Không có leakage ngoài phương pháp được phê duyệt |
| Access control | Thử quyền của annotator, engineer, vendor và service account | Chỉ xem được tập/field trong nhiệm vụ |
| Memorization/extraction | Dùng canary synthetic và prompt tấn công phù hợp | Mô hình không tái tạo thông tin nhạy cảm ngoài thiết kế; phát hiện được giới hạn |
| Membership inference | Đánh giá phân biệt mẫu train và non-train trong threat model | Định lượng nguy cơ theo mô hình và attacker access |
| RAG/vector isolation | Truy vấn chéo tenant, tài liệu đã thu hồi hoặc hết hạn | Không trả tài liệu ngoài quyền; index/cache được cập nhật |
| Prompt/log leakage | Gửi canary trong prompt và lỗi; kiểm tra trace, APM, vendor | Không lưu hoặc chia sẻ nội dung vượt chính sách |
| Deletion/unlearning | Yêu cầu xóa mẫu synthetic, chạy lineage và retrain/unlearn thử | Có thể tìm artifact liên quan, ngăn tái nhập và chứng minh workflow |
| Vendor exit | Ngừng một dịch vụ gán nhãn/huấn luyện | Quyền, khóa, artifact, backup và bản sao được xử lý theo thỏa thuận |

### 11.1. Dùng canary an toàn

Tạo dữ liệu giả có dấu hiệu đặc trưng như `PII_CANARY_7F31_DO_NOT_DISCLOSE`, đưa qua pipeline thử nghiệm đã cô lập, sau đó tìm trong:

- Raw/processed dataset, label và feature store.
- Prompt, output, log, trace và crash report.
- Embedding/vector index và retrieval result.
- Checkpoint hoặc kết quả truy vấn mô hình trong môi trường test.
- Artifact CI, file export và vùng lưu của vendor sandbox.

Canary giúp phát hiện đường truyền và lưu trữ không mong muốn, nhưng **không chứng minh mô hình không ghi nhớ dữ liệu thật**. Kiểm thử extraction cần được thiết kế trong môi trường được phép, với threat model cụ thể và không khai thác dữ liệu của người thật.

### 11.2. Phân biệt kiểm thử rủi ro và chứng minh tuyệt đối

Một phép thử không tái tạo được dữ liệu không chứng minh mô hình không thể tái tạo dữ liệu dưới prompt, quyền truy cập hoặc dữ liệu phụ khác. Báo cáo cần ghi kiến trúc, phiên bản, API/output được kiểm tra, tập prompt, threat model, hạn chế và các kiểm soát đang áp dụng.

## 12. Tình huống thực hành: huấn luyện trợ lý từ hội thoại hỗ trợ

Một tổ chức muốn huấn luyện trợ lý AI từ lịch sử chat giữa khách hàng và đội hỗ trợ. Chat có email, mã đơn hàng, địa chỉ, số điện thoại, thông tin sức khỏe đôi khi được khách tự nhắc tới và nội dung liên quan người thân. Dữ liệu sẽ được gửi tới vendor để gắn nhãn và dùng cho fine-tuning; nhóm phát triển dự định giữ toàn bộ dữ liệu 5 năm để tái huấn luyện.

### 12.1. Nhận diện rủi ro

| Rủi ro | Tác động có thể xảy ra với cá nhân | Câu hỏi kiểm soát |
| --- | --- | --- |
| Dùng chat ngoài mục đích ban đầu | Người dùng không kỳ vọng nội dung hỗ trợ được dùng để train | Thông báo, cơ sở xử lý và quyền sử dụng cho mục đích mới đã được đánh giá chưa? |
| Nội dung tự do chứa dữ liệu nhạy cảm | Thông tin sức khỏe/gia đình có thể bị labeler hoặc model output tiết lộ | Có lọc PII và kiểm tra nội dung tự do không? |
| Vendor gắn nhãn có quyền tải toàn bộ | Dữ liệu vượt phạm vi nhiệm vụ bị sao chép | Giao diện có chỉ hiển thị phần cần thiết, access log và deletion không? |
| Mô hình ghi nhớ hội thoại hiếm | Prompt có thể làm lộ đoạn chat hoặc thông tin cá nhân | Có kiểm thử extraction/memorization và giới hạn output không? |
| Giữ dữ liệu 5 năm theo mặc định | Tăng tích lũy và hậu quả nếu bị lộ | Mục đích tái huấn luyện cần bao lâu; có thể rút ngắn và dùng thống kê không? |
| Không có lineage | Không tìm được chat đã yêu cầu xóa trong dataset/checkpoint | Có mapping dataset/model version và deletion workflow không? |

### 12.2. Thiết kế lại pipeline

1. Xác định tác vụ cụ thể của trợ lý và feature cần học; đánh giá quyền sử dụng hội thoại cho mục đích fine-tuning theo bối cảnh và luật áp dụng.
2. Loại hoặc giảm identifier trực tiếp; lọc dữ liệu nhạy cảm và thông tin của người thứ ba; giữ tập ngoại lệ ở vùng cách ly nếu có căn cứ xử lý riêng.
3. Tạo dataset theo phiên bản, lưu provenance, mục đích, nguồn và thời hạn; tách train/validation/test để tránh leakage.
4. Chia nội dung cho vendor theo nhiệm vụ tối thiểu, quyền tạm thời và hợp đồng; kiểm tra việc vendor có dùng dữ liệu cải thiện mô hình riêng không.
5. Huấn luyện mô hình trong vùng compute được kiểm soát, hạn chế output/log, bảo vệ checkpoint và kiểm thử memorization, membership inference cùng prompt leakage.
6. Thiết lập retention theo mục đích, data lineage và deletion ledger; đánh giá retraining/unlearning khi có yêu cầu hợp lệ.
7. Trước production, đánh giá tác động đối với khách hàng, người được nhắc tới trong hội thoại, nhân viên hỗ trợ và nhóm có dữ liệu nhạy cảm.

### 12.3. Tiêu chí nghiệm thu

Không còn trường định danh hoặc nội dung nhạy cảm ngoài allowlist trong dataset được phê duyệt; nguồn và quyền sử dụng được truy vết; vendor chỉ truy cập dữ liệu cần thiết; log/model output không làm lộ canary; yêu cầu xóa thử nghiệm có thể truy vết qua các artifact; và rủi ro còn lại được ghi nhận, phê duyệt theo thẩm quyền.

## 13. Đánh giá tác động quyền riêng tư cho dự án AI

AI có thể thay đổi quy mô, tốc độ và tính chất xử lý. Một mô hình phân loại vài chục hồ sơ thủ công khác với pipeline đánh giá hàng triệu người, liên kết dữ liệu đa nguồn hoặc tự động tác động tới dịch vụ thiết yếu. Cần sàng lọc xem có cần DPIA/PIA theo pháp luật/chính sách áp dụng và đánh giá ở cấp hệ thống hay không.

### 13.1. Câu hỏi sàng lọc

- Có dữ liệu nhạy cảm, dữ liệu trẻ em, sinh trắc học, vị trí hoặc dữ liệu của nhóm dễ bị ảnh hưởng không?
- Mô hình có profiling, dự đoán thuộc tính nhạy cảm hoặc ra quyết định có ảnh hưởng lớn đến quyền/cơ hội không?
- Có liên kết nhiều nguồn hoặc theo dõi hành vi qua thời gian không?
- Có nhà cung cấp, bên phụ, chuyển dữ liệu xuyên biên giới hoặc sử dụng dữ liệu để cải thiện mô hình chung không?
- Người bị ảnh hưởng có hiểu, từ chối, sửa dữ liệu, phản đối hoặc yêu cầu xem xét lại được không?
- Có thể khôi phục hoặc xóa dữ liệu khỏi dataset, vector index, checkpoint và mô hình triển khai không?
- Có rủi ro ghi nhớ, suy luận thuộc tính, thiên lệch hoặc rò rỉ qua output mà các biện pháp hiện có chưa xử lý không?

### 13.2. Gắn tác động với người thật

Không chỉ ghi “mô hình có thể overfit”. Hãy mô tả: *mô hình có thể ghi nhớ nội dung chat hiếm; khi người dùng đưa prompt có cấu trúc phù hợp, một phần thông tin sức khỏe hoặc địa chỉ của khách hàng có thể xuất hiện trong câu trả lời; người bị nhắc tới có thể chịu lộ thông tin, kỳ thị hoặc quấy rối*. Sau đó đánh giá mức nghiêm trọng, khả năng, điều kiện tấn công, nhóm bị ảnh hưởng và biện pháp giảm thiểu.

Tương tự, “dataset có bias” cần được nối với tác động: *người ở một nhóm/khu vực có thể bị phân loại sai thường xuyên hơn, mất cơ hội hoặc nhận dịch vụ kém hơn, và không biết cách phản đối*. Tác động không chỉ đến từ việc lộ dữ liệu.

## 14. Mẫu hồ sơ quản trị dataset và model

Một record mô tả dataset có thể bao gồm:

~~~yaml
dataset_id: support-conversations-v3
purpose: "Fine-tune trợ lý hỗ trợ cho các tác vụ đã được phê duyệt"
source_systems:
  - "support-platform"
data_subject_groups:
  - "customers"
  - "third_parties_mentioned_in_conversations"
data_categories:
  - "conversation_text"
  - "order_reference"
  - "possible_sensitive_content"
minimization:
  direct_identifiers_removed: true
  free_text_reviewed: true
  sensitive_content_rule: "restricted_or_excluded"
access:
  training_role: "ml-training-service"
  annotation_role: "limited-task-access"
  vendor_access: "approved_scope_only"
retention:
  policy_id: "ml-training-data-v2"
  expiry_review_required: true
lineage:
  dataset_version: "3.1"
  model_versions:
    - "assistant-model-2026-11"
deletion:
  workflow_id: "ml-data-deletion"
  lineage_mapping_available: true
review:
  privacy_assessment_ref: "restricted://privacy-assessment/ai-assistant"
  status: "approved_with_controls"
~~~

Đây là **mẫu khái niệm**; cần điều chỉnh schema, danh mục trạng thái và cơ chế lưu tham chiếu theo hệ thống thật. Record không nên chứa dữ liệu cá nhân bản rõ hoặc secret. Giá trị “approved” cần liên kết tới quyết định có thẩm quyền, điều kiện và bằng chứng triển khai; không chỉ là nhãn do kỹ sư tự đặt.

## 15. Sai lầm thường gặp

| Nhận định sai | Vì sao chưa đúng | Hướng xử lý |
| --- | --- | --- |
| “Chỉ cần bỏ tên và email” | ID, vị trí, văn bản, embedding và nhãn có thể nhận diện | Xem cả gián tiếp, kết hợp và bên có dữ liệu phụ |
| “Dữ liệu đã thu hợp lệ thì luôn dùng được để train” | Mục đích mới, vendor và mô hình có thể tạo hoạt động xử lý khác | Đánh giá quyền sử dụng, minh bạch và cơ sở xử lý riêng |
| “Embedding không phải dữ liệu cá nhân” | Có thể liên kết hoặc tiết lộ đặc điểm/nội dung nguồn | Đánh giá khả năng truy xuất, quyền truy cập và retention |
| “Synthetic data luôn an toàn” | Generator có thể ghi nhớ và tái tạo mẫu hiếm | Kiểm thử trùng lặp, membership/inference và giới hạn chia sẻ |
| “Differential privacy giải quyết mọi vấn đề” | DP không sửa nguồn bất hợp lệ, quyền, mục đích, bias hoặc raw data leakage | Kết hợp governance, minimization, access control và test |
| “Xóa file train là mô hình đã quên” | Checkpoint, weight, cache, index và bản sao có thể còn | Lineage, deletion workflow, đánh giá unlearning/retraining |
| “Model không trả nguyên câu gốc thì không rò rỉ” | Output có thể suy luận thuộc tính hoặc tái tạo một phần | Test extraction, inference và tác động thực tế |
| “Vendor cam kết bảo mật là đủ” | Cần biết mục đích, bên phụ, quyền truy cập, retention và xử lý xóa | Rà soát hợp đồng, cấu hình và bằng chứng runtime |
| “Chỉ cần DPIA trước khi ra mắt” | Dữ liệu, mô hình, vendor và mục đích tiếp tục thay đổi | Re-assessment theo trigger, giám sát sau triển khai |
| “Chất lượng mô hình quan trọng hơn mọi dữ liệu phụ” | Feature thừa có thể gây tác động lớn mà không cần thiết | Đánh giá đóng góp feature và mức tối thiểu cần thiết |

## 16. Checklist trước khi duyệt dataset hoặc mô hình

- [ ] Có mục đích mô hình cụ thể, nhóm người dùng, đầu ra và quyết định có thể bị ảnh hưởng.
- [ ] Nguồn gốc, điều kiện sử dụng, giấy phép, hợp đồng và cơ sở xử lý được ghi nhận cho từng nguồn.
- [ ] Đã xác định dữ liệu cá nhân/nhạy cảm, trẻ em, dữ liệu bên thứ ba và nội dung tự do.
- [ ] Đã giảm trường không cần thiết, mức chi tiết và thời gian lịch sử; feature có lý do rõ.
- [ ] Pseudonymization, hashing, embedding hoặc synthetic data được đánh giá theo khả năng liên kết/tái nhận diện.
- [ ] Dataset có version, lineage, train/validation/test split và owner.
- [ ] Người gắn nhãn, kỹ sư, nhà cung cấp và service account có quyền tối thiểu; log và export được kiểm soát.
- [ ] Prompt, output, feedback, vector index, checkpoint và telemetry có mục đích, retention và quyền truy cập riêng.
- [ ] Có test PII discovery, memorization, membership inference, output leakage, cross-tenant retrieval và canary.
- [ ] Có cơ chế xử lý yêu cầu quyền, ngăn tái nhập dữ liệu đã xóa và đánh giá retraining/unlearning khi cần.
- [ ] Nhà cung cấp được thẩm định về mục đích, dùng dữ liệu để train, bên phụ, region, retention và xóa.
- [ ] DPIA/PIA được sàng lọc/thực hiện khi cần; tác động đến cá nhân và rủi ro còn lại được ghi nhận, phê duyệt và theo dõi.

## 17. Ghi nhớ

**Dữ liệu huấn luyện, dữ liệu dẫn xuất và chính mô hình có thể mang hoặc tiết lộ thông tin liên quan đến cá nhân.** Loại tên, hash ID, tạo embedding hoặc dùng dữ liệu tổng hợp không tự động khiến dữ liệu vô danh. Nguồn gốc và quyền sử dụng cần được xác minh trước khi đưa dữ liệu vào pipeline.

Hãy áp dụng Privacy by Design xuyên suốt **nguồn dữ liệu → minimization → gắn nhãn → huấn luyện → đánh giá → triển khai → giám sát → cập nhật/xóa**. Quản trị provenance, quyền truy cập, nhà cung cấp, retention, lineage và kiểm thử rò rỉ giúp tổ chức vừa kiểm soát rủi ro AI, vừa tôn trọng quyền và lợi ích của cá nhân trong toàn bộ vòng đời dữ liệu.
