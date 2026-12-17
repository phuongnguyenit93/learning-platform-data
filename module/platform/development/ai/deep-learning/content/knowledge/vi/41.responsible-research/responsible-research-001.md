# Kiểm tra quyền sử dụng dữ liệu, giấy phép và điều kiện chia sẻ mô hình

> **Học phần:** **AI_DEEP_LEARNING** — chương **Trách nhiệm nghiên cứu**. Một bộ dữ liệu có thể tải xuống được nhưng chưa chắc được phép dùng để huấn luyện; một mô hình có thể được huấn luyện hợp lệ nhưng chưa chắc được phép công bố trọng số hoặc chia sẻ dữ liệu gốc. Quyền tác giả, giấy phép dữ liệu, điều khoản hợp đồng, quyền riêng tư, bảo mật và giấy phép của mô hình nền là các lớp điều kiện khác nhau. Bài học xây dựng quy trình kiểm tra từ nguồn gốc dữ liệu đến artifact cuối, phân biệt quyền truy cập, quyền huấn luyện và quyền phân phối, lập hồ sơ bằng chứng, đánh giá rủi ro quyền riêng tư, và quyết định có thể chia sẻ dữ liệu, mã nguồn, trọng số, adapter hay chỉ cung cấp dịch vụ suy luận.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt quyền truy cập, quyền thu thập, quyền xử lý, quyền huấn luyện và quyền phân phối dữ liệu.
2. Nhận diện các lớp quyền liên quan đến dữ liệu AI: quyền tác giả, quyền cơ sở dữ liệu, hợp đồng, quyền riêng tư và bí mật kinh doanh.
3. Đọc giấy phép dữ liệu và phần mềm theo đúng phiên bản, phạm vi và điều kiện.
4. Phân biệt giấy phép của dataset, nội dung bên trong dataset, mã nguồn và model weights.
5. Kiểm tra điều khoản dịch vụ, API terms, data use agreement và điều kiện của nguồn dữ liệu.
6. Lập hồ sơ provenance cho từng nguồn, phiên bản, mục đích và phép biến đổi dữ liệu.
7. Đánh giá dữ liệu cá nhân, dữ liệu nhạy cảm, dữ liệu sinh trắc học và dữ liệu của trẻ em.
8. Phân biệt consent, lawful basis, copyright permission và contractual permission.
9. Xác định quyền được dùng dữ liệu cho nghiên cứu, huấn luyện thương mại và chia sẻ công khai.
10. Đánh giá riêng quyền chia sẻ dữ liệu gốc, embedding, checkpoint, trọng số, adapter và output.
11. Kiểm tra nghĩa vụ attribution, notice, share-alike, non-commercial, no-derivatives và use restrictions.
12. Nhận diện rủi ro khi dùng model nền, tokenizer, thư viện và dữ liệu bên thứ ba.
13. Thiết kế quy trình HOLD/CONDITIONAL/ALLOWED có bằng chứng và người phê duyệt.
14. Tạo manifest và checklist có thể kiểm toán, tái lập.
15. Trình bày giới hạn pháp lý và chuyển trường hợp chưa rõ cho bộ phận chuyên môn.

## 2. Bắt đầu bằng cách phân biệt các loại quyền

### 2.1. Tải được không có nghĩa là được phép sử dụng

Một tệp có thể truy cập công khai trên website, repository hoặc API. Điều đó chỉ cho biết tệp có thể được truy cập theo cách kỹ thuật tại thời điểm đó. Nó không tự chứng minh rằng người tải có quyền:
- sao chép hoặc lưu trữ lâu dài;
- tạo bản dẫn xuất hoặc chuẩn hóa;
- dùng làm dữ liệu huấn luyện;
- dùng trong sản phẩm thương mại;
- chia sẻ lại dữ liệu;
- phân phối model weights được huấn luyện từ dữ liệu đó.

Ví dụ, một trang web cho phép đọc bài viết công khai nhưng điều khoản của trang có thể giới hạn crawling, bulk download, commercial reuse hoặc redistribution. Cần kiểm tra nguồn, giấy phép và điều khoản áp dụng.

### 2.2. Năm câu hỏi phải tách riêng

| Câu hỏi | Nội dung cần xác minh |
| --- | --- |
| Access | Có quyền truy cập hoặc nhận dữ liệu từ nguồn này không? |
| Processing | Có quyền lưu, làm sạch, gắn nhãn, biến đổi và phân tích không? |
| Training/use | Có quyền dùng dữ liệu cho mục đích AI cụ thể không? |
| Commercial use | Có được dùng trong nghiên cứu thương mại hoặc sản phẩm có doanh thu không? |
| Sharing/distribution | Có được chia sẻ dữ liệu, bản dẫn xuất, mã, trọng số hoặc dịch vụ không? |

Một thỏa thuận có thể cho phép phân tích nội bộ nhưng cấm phân phối dữ liệu. Một giấy phép có thể cho phép sử dụng phi thương mại nhưng không cho phép triển khai sản phẩm thu phí. Không suy ra câu trả lời cho một câu hỏi từ câu trả lời của câu hỏi khác.

### 2.3. Quyền đối với dữ liệu không chỉ là copyright

Một tập dữ liệu có thể liên quan đến nhiều quyền hoặc nghĩa vụ:

- **Copyright/quyền tác giả:** ảnh, bài viết, bản ghi âm, video, mã nguồn, annotation hoặc cấu trúc sáng tạo.
- **Database rights/quyền đối với cơ sở dữ liệu:** có thể áp dụng cho việc trích xuất hoặc tái sử dụng một phần đáng kể cơ sở dữ liệu ở một số khu vực pháp lý.
- **Contract/điều khoản hợp đồng:** Data Use Agreement, NDA, API terms, click-through terms hoặc hợp đồng cung cấp dữ liệu.
- **Privacy/data protection:** quyền xử lý dữ liệu cá nhân, mục đích, căn cứ xử lý, quyền của chủ thể dữ liệu và chuyển dữ liệu.
- **Confidentiality/trade secrets:** dữ liệu nội bộ, bí mật kinh doanh hoặc thông tin bị ràng buộc bảo mật.
- **Personality/publicity/biometric interests:** hình ảnh, giọng nói, danh tính, likeness hoặc dữ liệu có thể nhận diện cá nhân.
- **Patent/trademark và quyền khác:** có thể liên quan tới nội dung, quy trình hoặc dấu hiệu thương mại trong dữ liệu.

Các quyền này có thể cùng tồn tại. Có giấy phép copyright không tự giải quyết quyền riêng tư, bí mật hợp đồng hoặc quyền đối với nhãn hiệu.

### 2.4. Tách quyền của từng thành phần

Một dataset ảnh có thể gồm:
- ảnh do nhiếp ảnh gia tạo;
- khuôn mặt của người xuất hiện trong ảnh;
- logo của doanh nghiệp;
- metadata do nền tảng tạo;
- annotation do đơn vị gán nhãn thực hiện;
- schema và database do nhà cung cấp tổ chức.

Giấy phép của một thành phần không nhất thiết bao phủ mọi thành phần còn lại. Cần xác định ai có quyền cấp phép và quyền đó bao phủ phần nào.

### 2.5. Quyền pháp lý, đạo đức và chính sách tổ chức

Ba lớp kiểm tra có liên quan nhưng khác nhau:

1. **Legal permission:** luật, giấy phép và hợp đồng cho phép gì?
2. **Ethical acceptability:** việc thu thập và sử dụng có gây hại, thiếu minh bạch hoặc tạo bất cân xứng không?
3. **Organizational policy:** tổ chức có cho phép nguồn, mục đích hoặc cách xử lý đó không?

Một hoạt động có thể được phép theo một giấy phép nhưng vẫn không phù hợp với chính sách nghiên cứu hoặc cam kết với người tham gia. Hồ sơ cần ghi nhận cả ba lớp.

## 3. Phân loại hoạt động trong vòng đời dữ liệu AI

### 3.1. Thu thập và tiếp nhận

Trước khi tải hoặc nhận dữ liệu, ghi:
- nguồn chính thức;
- người/đơn vị cung cấp;
- ngày tiếp nhận;
- phương thức thu thập;
- điều khoản tại thời điểm tiếp nhận;
- phiên bản dataset;
- mục đích đã thông báo;
- giới hạn về lưu trữ, truy cập và chia sẻ.

Không chỉ lưu đường dẫn URL vì nội dung website, license page hoặc terms có thể thay đổi.

### 3.2. Lưu trữ và làm sạch

Các thao tác như:
- sao chép sang storage khác;
- giải nén;
- chuyển định dạng;
- resize/crop;
- lọc dữ liệu;
- khử định danh;
- gắn nhãn;
- tạo bản cache;

đều cần được đối chiếu với quyền và hợp đồng. Quyền tải dữ liệu không tự động bao phủ mọi hoạt động tiếp theo.

### 3.3. Dùng cho huấn luyện và đánh giá

Xác minh mục đích được phép:
- exploratory analysis;
- academic research;
- internal model development;
- benchmark/evaluation;
- commercial product development;
- fine-tuning;
- distillation;
- red-teaming hoặc safety evaluation.

Một giấy phép có thể không đề cập cụ thể AI training. Không tự suy diễn rằng im lặng đồng nghĩa cho phép hoặc cấm. Cần đọc toàn bộ điều khoản, luật áp dụng và hỏi người có thẩm quyền khi phạm vi chưa rõ.

### 3.4. Tạo dữ liệu dẫn xuất

Dữ liệu dẫn xuất có thể gồm:
- resized/cropped images;
- normalized audio;
- tokenized text;
- embeddings;
- feature tables;
- synthetic samples;
- annotations;
- train/validation/test splits;
- cached activations.

Một phép biến đổi không tự động xóa quyền hoặc nghĩa vụ từ nguồn. Embedding hoặc dữ liệu đã khử định danh vẫn có thể chứa thông tin nhận diện hoặc bị ràng buộc bởi hợp đồng.

### 3.5. Lưu giữ và xóa

Ghi rõ:
- thời hạn lưu;
- lý do lưu;
- nơi lưu;
- ai có quyền truy cập;
- backup/replica;
- quy trình xóa;
- cách xử lý cache và checkpoint;
- quy trình thực hiện yêu cầu xóa hoặc rút consent nếu áp dụng.

Xóa file gốc nhưng giữ bản sao trong cache, backup hoặc training artifact có thể không đáp ứng nghĩa vụ xóa. Cần có data lineage để xác định nơi dữ liệu đã đi qua.

### 3.6. Chia sẻ và công bố

Tách riêng các loại artifact:
- raw dataset;
- cleaned/derived dataset;
- labels/annotations;
- embeddings/features;
- source code;
- training configuration;
- model checkpoints/weights;
- adapters/LoRA;
- tokenizer/vocabulary;
- evaluation examples;
- logs và demo outputs;
- hosted inference API.

Mỗi loại có quyền và rủi ro riêng. Không dùng một nhãn “open” chung cho toàn bộ pipeline.

## 4. Hồ sơ provenance và bằng chứng quyền sử dụng

### 4.1. Một nguồn dữ liệu cần có hồ sơ riêng

Tối thiểu ghi:

| Trường | Nội dung |
| --- | --- |
| Asset/source ID | Mã nguồn hoặc dataset duy nhất |
| Source owner/provider | Chủ thể cung cấp hoặc quản lý |
| Original URL/location | Địa chỉ nguồn gốc |
| Acquisition date | Ngày tiếp nhận |
| Dataset version/hash | Phiên bản và checksum nếu có |
| Rights holder | Chủ thể có quyền liên quan |
| License/contract | Tên, phiên bản, URL hoặc bản hợp đồng |
| Applicable terms | Điều khoản/API policy tại thời điểm nhận |
| Intended purpose | Nghiên cứu, huấn luyện, thương mại, đánh giá |
| Restrictions | Hạn chế, điều kiện và thời hạn |
| Privacy review | Kết quả rà soát dữ liệu cá nhân |
| Evidence | Bằng chứng được lưu và vị trí lưu |
| Reviewer/decision | Người xem xét và trạng thái |

### 4.2. Bằng chứng cần lưu

Ví dụ:
- bản license text đúng phiên bản;
- bản terms of service/API terms;
- hợp đồng hoặc Data Use Agreement đã ký;
- email xác nhận quyền từ rights holder;
- consent form hoặc notice đã dùng;
- tài liệu mô tả nguồn và cách thu thập;
- biên bản ethics/privacy review;
- bản ghi phê duyệt mục đích;
- hash của dataset snapshot;
- quyết định legal/compliance review.

Chụp màn hình hoặc lưu PDF có thể hữu ích để giữ bằng chứng về điều khoản tại thời điểm tiếp nhận. Ghi timestamp, URL và người lưu.

### 4.3. Không chỉ lưu tên license

Tên “Creative Commons” hoặc “open source” không đủ. Cần ghi:
- license identifier;
- version;
- URL đến văn bản chính thức;
- phạm vi asset được cấp phép;
- chủ thể cấp phép;
- ngày áp dụng;
- các ngoại lệ hoặc additional terms;
- attribution requirements;
- reviewer và kết luận.

Nếu license custom hoặc không xác định, lưu nguyên văn điều khoản và đưa vào HOLD để review.

### 4.4. Data lineage

Mỗi artifact cần truy ngược được:
- từ nguồn dữ liệu;
- qua phiên bản và phép biến đổi;
- tới tập train/validation/test;
- tới run huấn luyện;
- tới checkpoint/model version;
- tới release hoặc deployment.

Ví dụ:

~~~text
Source A / Source B
       |
       v
Ingestion snapshot + license evidence
       |
       v
Cleaning / filtering / annotation
       |
       v
Dataset version 3
       |
       +------> Train split
       |            |
       |            v
       |        Training run 42
       |            |
       |            v
       |        Model checkpoint
       |
       +------> Validation / calibration
       |
       +------> Test / evaluation
~~~

Nếu một nguồn bị rút quyền hoặc phát hiện có vi phạm, lineage giúp xác định dataset, run và artifact nào bị ảnh hưởng.

### 4.5. Nhiều license trong một dataset

Dataset tổng hợp từ nhiều nguồn có thể chứa:
- license khác nhau;
- điều khoản không tương thích;
- nguồn không rõ quyền;
- nội dung có license và nội dung chỉ được truy cập theo hợp đồng;
- dữ liệu cá nhân có căn cứ xử lý riêng.

Không gán một license chung cho dataset hỗn hợp nếu chưa xác định quyền của từng thành phần. Giữ manifest theo asset hoặc theo partition có provenance.

## 5. Đọc giấy phép dữ liệu

### 5.1. Các điều kiện phải tìm

Khi đọc license, tìm câu trả lời cho:
1. Ai là licensor và họ có quyền cấp phép không?
2. Đối tượng nào được cấp phép: file, nội dung, database, annotation hay toàn bộ package?
3. Mục đích nào được cho phép?
4. Có giới hạn commercial/non-commercial không?
5. Có được sửa đổi, chuyển đổi hoặc tạo derivative không?
6. Có được phân phối lại bản gốc hoặc bản dẫn xuất không?
7. Có nghĩa vụ attribution, notice hoặc share-alike không?
8. Có hạn chế về sublicensing hoặc transfer không?
9. Có điều kiện chấm dứt hoặc thu hồi không?
10. Có quyền khác không được cấp như privacy, trademark, patent hoặc publicity rights?

### 5.2. Creative Commons: đọc điều kiện, không chỉ logo

Các license Creative Commons có những biến thể và phiên bản khác nhau. Một số ví dụ phổ biến:

| License family | Điều kiện chính cần chú ý | Điểm cần kiểm tra với AI |
| --- | --- | --- |
| CC BY | Attribution; ghi nhận thay đổi khi áp dụng | Cách đáp ứng attribution cho dữ liệu lớn và bản phân phối |
| CC BY-SA | Attribution và share-alike đối với adaptation theo điều khoản | Phân tích liệu artifact dự kiến có thuộc phạm vi adaptation/covered material không |
| CC BY-NC | Giới hạn non-commercial | Mục đích nghiên cứu, tổ chức, tài trợ và triển khai có thực sự phi thương mại không |
| CC BY-ND | Hạn chế chia sẻ adaptation | Không giả định preprocessing, dataset transformation hoặc model weights chắc chắn nằm ngoài phạm vi |
| CC0 | Tuyên bố từ bỏ quyền trong phạm vi pháp luật cho phép và cơ chế dự phòng | Không tự xóa các quyền privacy, trademark, contract hoặc quyền khác |

Bảng này chỉ là định hướng đọc license, không phải kết luận rằng mọi license trong một family đều cho phép hoặc cấm một kỹ thuật AI cụ thể.

### 5.3. Attribution có thể gồm những gì?

Tùy license, attribution có thể yêu cầu:
- tên tác giả/creator;
- tên tác phẩm hoặc dataset;
- nguồn và link;
- license và link tới license;
- ghi chú các thay đổi;
- giữ copyright notice hoặc disclaimer.

Tạo một attribution manifest cho từng nguồn. Nếu dữ liệu có hàng triệu mục, xác định cách đáp ứng attribution theo license và điều kiện phân phối thực tế; không tự bỏ nghĩa vụ vì quy mô lớn.

### 5.4. Share-alike và derivative works

Share-alike có thể yêu cầu bản adaptation được phân phối theo cùng hoặc license tương thích. Tuy nhiên, việc một dataset được dùng để huấn luyện có làm cho weights, embeddings hoặc model trở thành adaptation/derivative hay không phụ thuộc luật, license text, cách tạo artifact và jurisdiction.

Không đưa ra kết luận chung cho mọi model. Khi điều khoản share-alike có thể áp dụng tới artifact định phát hành, cần legal review trước khi phân phối.

### 5.5. Non-commercial

“Non-commercial” không phải lúc nào cũng có cách hiểu giống nhau trong mọi tình huống. Các câu hỏi cần kiểm tra:
- nghiên cứu do doanh nghiệp tài trợ có thuộc mục đích thương mại không;
- mô hình được dùng trong dịch vụ thu phí không;
- tổ chức phi lợi nhuận có hoạt động kinh doanh không;
- kết quả được chuyển giao hoặc cấp phép cho bên thương mại không;
- dữ liệu được dùng để cải thiện sản phẩm có doanh thu không.

Không tự xác định chỉ dựa trên việc nhóm nghiên cứu không trực tiếp thu tiền từ dataset.

### 5.6. No-derivatives

License có điều kiện ND có thể tạo vấn đề khi dữ liệu được crop, dịch, chỉnh sửa, annotate hoặc kết hợp. Đối với model weights, việc có phải adaptation hay không có thể là câu hỏi pháp lý chưa có câu trả lời thống nhất giữa các trường hợp.

Nếu quyền tạo bản dẫn xuất không rõ, dừng chia sẻ artifact liên quan và xin review. Không dựa vào giả định “weights chỉ là số” để bỏ qua điều khoản.

### 5.7. License dữ liệu và database

Một database có thể được bảo vệ bởi quyền đối với database riêng với copyright của từng record. Cần xem:
- quyền trích xuất một phần đáng kể;
- quyền tái sử dụng;
- việc lặp lại và có hệ thống các phần nhỏ;
- nghĩa vụ attribution;
- share-alike hoặc điều kiện phân phối database dẫn xuất.

License như ODbL, PDDL hoặc ODC-By có phạm vi và điều kiện khác nhau. Đọc đúng văn bản và phạm vi database, không áp dụng điều kiện của một license cho mọi file bên trong.

### 5.8. Public domain và CC0

Public domain hoặc CC0 có thể làm giảm một số rào cản copyright trong phạm vi áp dụng. Nhưng chúng không tự động:
- cho phép xử lý dữ liệu cá nhân;
- xóa điều khoản hợp đồng đã chấp nhận;
- cấp quyền đối với nhãn hiệu;
- xóa bí mật kinh doanh;
- bảo đảm người tải có quyền từ bỏ mọi quyền của bên thứ ba.

Vẫn cần kiểm tra provenance và các quyền độc lập khác.

## 6. Giấy phép phần mềm, mã nguồn và model artifact

### 6.1. Phân biệt code license và data license

Mã nguồn training pipeline có thể dùng MIT, BSD, Apache-2.0 hoặc GPL; dataset đầu vào có license riêng; model weights có thể có license riêng. Không gộp các quyền này thành một license duy nhất.

### 6.2. Một số họ license phần mềm

| License | Điểm cần rà soát khi phân phối |
| --- | --- |
| MIT/BSD | Giữ copyright notice và license text theo điều khoản |
| Apache-2.0 | Giữ license/notice, xử lý NOTICE và patent provisions theo điều khoản |
| GPL family | Nghĩa vụ khi phân phối covered/derivative software; cần phân tích phạm vi kết hợp |
| LGPL | Điều kiện sử dụng/liên kết và phân phối thư viện theo phiên bản |
| AGPL | Điều kiện liên quan đến cung cấp dịch vụ qua mạng đối với covered software |
| Custom/proprietary | Phải đọc quyền được cấp, hạn chế, thời hạn và phạm vi |

Đây là bản đồ kiểm tra, không thay thế việc đọc license text và phân tích cách code được kết hợp/phân phối.

### 6.3. Model license có thể là custom license

Model repository có thể kèm:
- license file;
- acceptable-use policy;
- restricted-use policy;
- model-specific terms;
- access agreement;
- commercial license riêng;
- điều kiện cho hosted service.

Không suy ra model là “open source” chỉ vì weights có thể tải xuống. Cần xác định quyền sử dụng, sửa đổi, phân phối và triển khai thực tế.

### 6.4. Các thành phần của model artifact

Kiểm kê riêng:
- base model weights;
- fine-tuned weights;
- LoRA/adapters;
- tokenizer và vocabulary;
- config và generation settings;
- source code;
- training scripts;
- optimizer states;
- checkpoints;
- evaluation data;
- example prompts/outputs;
- logs và telemetry.

Một adapter nhỏ vẫn có thể chịu điều kiện từ model nền hoặc dữ liệu huấn luyện. Optimizer states, checkpoints và logs cũng có thể lưu thông tin nhạy cảm.

### 6.5. Model nền và fine-tuning

Trước khi fine-tune model bên thứ ba, kiểm tra:
- quyền tải và lưu model;
- quyền fine-tune;
- quyền dùng trong mục đích thương mại;
- quyền phân phối weights đã fine-tune;
- giới hạn người dùng hoặc use cases;
- attribution/notice;
- điều kiện áp dụng cho adapter;
- điều khoản của tokenizer và code đi kèm.

Fine-tuning không tự xóa điều kiện của model nền. Cũng không mặc định mọi điều kiện của base model áp dụng giống nhau cho mọi artifact; cần đọc đúng định nghĩa và phạm vi trong license.

### 6.6. Distillation và teacher models

Nếu student được huấn luyện từ logits, features hoặc outputs của teacher:
- xem license/terms của teacher;
- xem điều kiện sử dụng outputs;
- kiểm tra giới hạn distillation hoặc model extraction;
- xác định quyền chia sẻ student;
- lưu teacher version và distillation dataset provenance.

Một số terms có thể giới hạn việc dùng output để huấn luyện model cạnh tranh hoặc tạo model khác. Không giả định output luôn tự do sử dụng.

### 6.7. Dependency và runtime

Ngoài code chính, kiểm tra:
- Python packages;
- CUDA libraries;
- inference runtime;
- tokenizer libraries;
- custom kernels;
- pretrained components;
- container base images.

Lưu software bill of materials (SBOM) hoặc dependency inventory, version và license evidence. Một package được cài đặt miễn phí không đồng nghĩa không có nghĩa vụ khi phân phối.

## 7. Điều khoản dịch vụ, API và dữ liệu thu thập từ web

### 7.1. Terms of Service

Điều khoản dịch vụ có thể quy định:
- quyền tải hoặc crawl;
- rate limits;
- mục đích được phép;
- hạn chế automated access;
- hạn chế commercial use;
- giới hạn lưu trữ và retention;
- cấm chia sẻ lại;
- điều kiện chấm dứt truy cập.

Đọc phiên bản có hiệu lực tại thời điểm thu thập và kiểm tra điều khoản có thay đổi trước khi tiếp tục sử dụng.

### 7.2. API terms

Khi lấy dữ liệu qua API, lưu:
- API provider;
- endpoint/product;
- ngày truy cập;
- plan/tier;
- rate limits;
- data retention;
- training use restrictions;
- output reuse restrictions;
- redistribution rules;
- attribution requirements.

Quyền sử dụng API không nhất thiết đồng nghĩa quyền lưu lâu dài hoặc dùng output để huấn luyện.

### 7.3. Web scraping

Trước khi scrape, xem:
- điều khoản website;
- license của từng nội dung;
- quyền đối với database;
- chính sách truy cập tự động;
- robots.txt như một tín hiệu vận hành, không phải giấy phép đầy đủ;
- luật và hợp đồng áp dụng;
- dữ liệu cá nhân và yêu cầu opt-out nếu có.

Nội dung truy cập không cần đăng nhập vẫn có thể được bảo hộ hoặc bị ràng buộc bởi điều khoản khác. Không coi “publicly visible” là “free for any use”.

### 7.4. Data Use Agreement và NDA

Đọc các điều khoản về:
- mục đích được phép;
- người dùng được phép;
- địa điểm lưu trữ;
- subcontractor/cloud provider;
- cấm re-identification;
- cấm liên kết với nguồn khác;
- cấm phân phối hoặc thương mại hóa;
- thời hạn và xóa dữ liệu;
- audit rights;
- incident notification;
- publication review.

Nếu hợp đồng giới hạn “research use”, cần xác định cụ thể research project, sponsor, publication và chuyển giao kết quả có nằm trong phạm vi không.

### 7.5. Thay đổi điều khoản

Tạo snapshot hoặc lưu bản terms tại thời điểm nhận dữ liệu. Theo dõi:
- license version;
- URL và retrieval date;
- email notice về thay đổi;
- ngày hiệu lực;
- yêu cầu tái xác nhận.

Nếu terms thay đổi, không tự động áp dụng điều khoản mới hoặc cũ theo suy đoán; cần xác định hợp đồng/license quy định cách xử lý thay đổi và hỏi người phụ trách.

## 8. Quyền riêng tư và bảo vệ dữ liệu

### 8.1. Dữ liệu cá nhân

Dữ liệu cá nhân có thể nhận diện một người trực tiếp hoặc gián tiếp. Ví dụ:
- tên, email, số điện thoại;
- khuôn mặt, giọng nói;
- vị trí;
- ID thiết bị có thể liên kết cá nhân;
- lịch sử hành vi;
- dữ liệu y tế;
- tổ hợp thuộc tính hiếm có thể tái nhận diện.

Xóa tên không bảo đảm dữ liệu đã ẩn danh.

### 8.2. Consent không phải là câu trả lời duy nhất

Khi xử lý dữ liệu cá nhân, xác định:
- mục đích xử lý;
- căn cứ pháp lý phù hợp;
- notice đã cung cấp;
- phạm vi consent nếu dựa vào consent;
- quyền rút consent;
- quyền truy cập/chỉnh sửa/xóa;
- giới hạn retention;
- chuyển dữ liệu cho bên thứ ba;
- chuyển dữ liệu xuyên biên giới;
- trách nhiệm của controller/processor theo luật áp dụng.

Consent để tham gia một nghiên cứu cụ thể không tự động bao gồm huấn luyện mọi mô hình hoặc công bố dữ liệu công khai. Cần đối chiếu nội dung thông báo và phạm vi đã được chấp thuận.

### 8.3. Copyright permission và privacy basis là hai việc khác nhau

Có quyền sử dụng ảnh không đồng nghĩa có quyền xử lý dữ liệu khuôn mặt của người trong ảnh. Ngược lại, có căn cứ xử lý dữ liệu cá nhân không tự cấp quyền tác giả đối với bức ảnh.

Hai câu hỏi phải được trả lời độc lập:
1. Có quyền đối với nội dung/tài sản trí tuệ không?
2. Có căn cứ và điều kiện xử lý dữ liệu cá nhân không?

### 8.4. Dữ liệu nhạy cảm và sinh trắc học

Cần review tăng cường khi dữ liệu chứa:
- thông tin sức khỏe;
- sinh trắc học dùng để nhận dạng;
- dữ liệu trẻ em;
- thông tin tài chính hoặc vị trí chính xác;
- quan điểm/tín ngưỡng hoặc thuộc tính nhạy cảm khác theo luật áp dụng.

Ảnh khuôn mặt hoặc giọng nói không phải lúc nào cũng được phân loại giống nhau; mục đích và cách xử lý có thể ảnh hưởng phân loại pháp lý. Không tự kết luận chỉ từ định dạng file.

### 8.5. De-identification và pseudonymization

- **Pseudonymization:** thay định danh trực tiếp bằng mã, nhưng vẫn có thể liên kết lại bằng thông tin bổ sung.
- **Anonymization:** xử lý để cá nhân không còn có thể được nhận diện theo tiêu chuẩn luật áp dụng và rủi ro thực tế.

Một bảng mapping lưu riêng vẫn có thể làm dữ liệu pseudonymous. Ngay cả dữ liệu được gọi là anonymized cũng cần đánh giá khả năng re-identification trong bối cảnh kết hợp nguồn.

### 8.6. Data minimization

Chỉ thu thập và giữ:
- trường cần thiết cho mục tiêu;
- độ phân giải/thời lượng cần thiết;
- thông tin định danh ở mức tối thiểu;
- metadata cần thiết cho audit hoặc phân tích nhóm.

Loại bỏ trường không cần thiết trước khi chia sẻ. Không giữ raw data vô thời hạn chỉ vì storage rẻ.

### 8.7. Security controls

Xác định:
- encryption at rest/in transit;
- role-based access;
- least privilege;
- audit logs;
- secure deletion;
- key management;
- backup retention;
- approved cloud/subprocessors;
- incident response;
- data export controls.

Dữ liệu có quyền sử dụng hợp lệ vẫn có thể không được chia sẻ nếu biện pháp bảo mật không đáp ứng yêu cầu.

### 8.8. Dữ liệu cá nhân có thể đi vào model artifacts

Training có thể làm mô hình ghi nhớ ví dụ hiếm hoặc dữ liệu nhạy cảm. Trước khi release:
- kiểm tra memorization và regurgitation;
- red-team prompt extraction nếu phù hợp;
- đánh giá membership inference/privacy risk khi cần;
- loại sample hoặc retrain nếu có căn cứ;
- xem xét checkpoint, optimizer state và logs;
- không công bố ví dụ minh họa chứa dữ liệu cá nhân khi chưa được phép.

Không tuyên bố model “không chứa dữ liệu cá nhân” chỉ vì dữ liệu đầu vào đã được pseudonymize.

## 9. Đánh giá quyền tạo và chia sẻ dữ liệu dẫn xuất

### 9.1. Preprocessing không xóa provenance

Các thao tác crop, resize, normalize, tokenize, augment hoặc convert format thường vẫn tạo ra dữ liệu có nguồn gốc từ input. Lưu mapping từ derived asset về source asset.

### 9.2. Annotation và label

Annotation có thể do:
- nhân viên tạo;
- nhà thầu tạo;
- cộng đồng đóng góp;
- annotator thuê ngoài;
- model tự sinh.

Xác minh hợp đồng và quyền đối với annotation, hướng dẫn gán nhãn và bản tổng hợp. Quyền đối với ảnh không tự động cấp quyền đối với annotation do một bên khác tạo.

### 9.3. Embeddings và feature vectors

Embedding không phải lúc nào cũng vô hại:
- có thể tiết lộ nội dung;
- có thể hỗ trợ membership inference;
- có thể tái dựng một phần thông tin;
- có thể bị giới hạn bởi DUA;
- có thể chịu điều kiện từ dữ liệu nguồn.

Trước khi chia sẻ, đánh giá re-identification, inversion, access control và license/contract scope.

### 9.4. Synthetic data

Dữ liệu tổng hợp có thể giảm việc phân phối raw data, nhưng cần kiểm tra:
- model generator có ghi nhớ mẫu gốc không;
- output có chứa nội dung có bản quyền hoặc thông tin cá nhân không;
- synthetic dataset có thể tái nhận diện người không;
- license của generator có giới hạn output hoặc redistribution không;
- dữ liệu tổng hợp có thực sự đại diện và không tạo nhãn sai không.

Không mặc định synthetic nghĩa là không có quyền hoặc privacy risk.

### 9.5. Aggregates và statistics

Số liệu tổng hợp thường ít rủi ro hơn raw records, nhưng nhóm quá nhỏ hoặc rare combinations có thể tiết lộ cá nhân. Dùng threshold, suppression hoặc privacy-preserving methods khi phù hợp; đánh giá theo dữ liệu và threat model cụ thể.

## 10. Điều kiện chia sẻ mô hình

### 10.1. Training permission không tự động là release permission

Cần phân biệt:

- được dùng dataset để huấn luyện nội bộ;
- được dùng dataset để huấn luyện sản phẩm thương mại;
- được công bố kết quả tổng hợp;
- được chia sẻ raw dataset;
- được phân phối weights;
- được phân phối adapter;
- được cung cấp inference API;
- được cho bên thứ ba fine-tune hoặc distill.

Quyền dùng dữ liệu cho một hoạt động không tự động cấp quyền cho hoạt động khác.

### 10.2. Weights có phải derivative work không?

Đây là câu hỏi phụ thuộc:
- luật áp dụng;
- license text;
- nội dung được bảo hộ;
- cách mô hình được huấn luyện;
- mức độ weights tái hiện hoặc mã hóa nội dung;
- loại artifact và cách phân phối.

Không có một kết luận phổ quát rằng weights luôn là derivative hoặc luôn độc lập với dữ liệu huấn luyện. Khi license hoặc hợp đồng đặt điều kiện về derivatives, adaptation, redistribution hoặc outputs, cần review cụ thể trước release.

### 10.3. Kiểm tra model release theo từng nguồn dữ liệu

Với mỗi asset trong training set, hỏi:
- training use có được phép không;
- commercial training có được phép không;
- weights/model release có bị hạn chế không;
- có nghĩa vụ attribution/notice không;
- có share-alike hoặc non-commercial terms không;
- có privacy/consent limitation không;
- có nghĩa vụ xóa hoặc retention không;
- có điều khoản cấm transfer hoặc sublicensing không.

Nếu một nguồn có quyền training nhưng release weights chưa rõ, model release phải HOLD cho tới khi review xong hoặc loại trừ/retrain theo phương án được phê duyệt.

### 10.4. Model card và data provenance

Model card nên ghi:
- intended use và out-of-scope use;
- architecture và model version;
- training data sources ở mức có thể công bố;
- data collection and processing summary;
- evaluation datasets;
- subgroup performance;
- known limitations;
- license/terms;
- privacy/security considerations;
- contact/reporting process.

Không công bố thông tin nguồn bị NDA hoặc thông tin cá nhân. Có thể lưu hồ sơ nội bộ đầy đủ và tạo bản public đã được rà soát.

### 10.5. Attribution và notices trong model release

Khi license yêu cầu, chuẩn bị:
- THIRD_PARTY_NOTICES;
- dataset acknowledgements;
- model base acknowledgements;
- code dependency notices;
- license copies;
- change notices;
- attribution file;
- usage restrictions.

Giữ liên kết giữa mỗi notice và artifact mà nó áp dụng. Không đặt một license tổng quát làm mất notice của thành phần bên thứ ba.

### 10.6. Release channels

Các mức chia sẻ thường gặp:

| Mức | Artifact | Kiểm tra chính |
| --- | --- | --- |
| Internal only | Checkpoint, logs, raw data trong môi trường kiểm soát | Access control, purpose, retention, NDA |
| Restricted research | Dataset/model cho đối tác được duyệt | DUA, user eligibility, security, no onward sharing |
| API only | Hosted inference, không phân phối weights | API terms, input/output retention, abuse controls |
| Weights release | Model weights, adapters, tokenizer/config | Model/data licenses, privacy, notices, use restrictions |
| Dataset release | Raw hoặc derived dataset | Rights từng record, privacy, database rights, attribution |
| Public research package | Code, configs, metrics, selected examples | Dependency licenses, example rights, reproducibility and redaction |

API-only không tự loại bỏ mọi rủi ro: input/output, logs, service terms và quyền xử lý vẫn phải được xem xét.

## 11. Quy trình quyết định: ALLOWED, CONDITIONAL, HOLD hoặc PROHIBITED

### 11.1. Ý nghĩa trạng thái

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| ALLOWED | Đã có căn cứ và phê duyệt cho mục đích/phạm vi cụ thể | Dùng trong đúng phạm vi được duyệt |
| CONDITIONAL | Có thể dùng nếu hoàn thành điều kiện được ghi rõ | Chỉ tiếp tục sau khi điều kiện được xác minh |
| HOLD | Chưa đủ bằng chứng hoặc còn điểm chưa rõ | Dừng hoạt động liên quan, xin review |
| PROHIBITED | Có điều khoản/quyết định cấm mục đích đó | Không dùng hoặc phân phối cho mục đích đó |

ALLOWED luôn gắn với một mục đích và artifact cụ thể. “Được dùng” không có nghĩa “được dùng cho mọi việc”.

### 11.2. Các cổng review độc lập

Có thể dùng các gate:

1. **Source gate:** nguồn hợp lệ, provenance và quyền của licensor có bằng chứng.
2. **Processing gate:** được phép lưu, biến đổi, annotate và xử lý.
3. **Training gate:** được phép dùng cho task/mục đích AI cụ thể.
4. **Privacy gate:** có căn cứ xử lý, notice, minimization và security phù hợp.
5. **Commercial gate:** quyền thương mại được xác minh nếu có.
6. **Model release gate:** được phép chia sẻ artifact dự kiến.
7. **Publication gate:** được phép công bố dữ liệu, ví dụ và thông tin nguồn.
8. **Retention gate:** đáp ứng thời hạn lưu, xóa và yêu cầu rút quyền.

Một gate HOLD thì hoạt động phụ thuộc vào gate đó phải dừng. Không dùng điểm số tổng để bù trừ một điều kiện cấm.

### 11.3. Decision record

Mỗi quyết định cần ghi:
- asset/model ID;
- mục đích;
- artifact;
- jurisdiction hoặc phạm vi hợp đồng liên quan;
- evidence reviewed;
- assumptions;
- open questions;
- status;
- conditions;
- reviewer/approver;
- date;
- review/expiry date.

Nếu mục đích thay đổi, ví dụ từ internal research sang commercial release, phải review lại.

### 11.4. Khi nào cần chuyển legal/privacy review?

Chuyển review khi:
- license không rõ hoặc không có license;
- licensor không rõ quyền;
- terms mâu thuẫn;
- non-commercial/ND/share-alike có thể áp dụng;
- dữ liệu cá nhân/nhạy cảm/sinh trắc học/trẻ em;
- cross-border transfer;
- dữ liệu bị ràng buộc NDA/DUA;
- model weights hoặc adapter có thể bị điều kiện từ nguồn;
- có yêu cầu xóa/withdrawal;
- phát hiện data leak hoặc memorization;
- release thương mại hoặc public release có rủi ro đáng kể.

Người làm ML có thể chuẩn bị evidence và mô tả kỹ thuật, nhưng không tự thay thế kết luận của người có thẩm quyền.

## 12. Ví dụ thực hành: dataset ảnh tổng hợp từ ba nguồn

### 12.1. Bối cảnh

Một nhóm xây mô hình phân loại phương tiện từ ba nguồn giả định:

| Nguồn | Nội dung | Điều kiện đã biết |
| --- | --- | --- |
| Source A | Ảnh phương tiện do cộng đồng đóng góp | CC BY 4.0 được ghi cho ảnh; cần kiểm tra contributor có quyền cấp phép |
| Source B | Ảnh từ đối tác nghiên cứu | Data Use Agreement chỉ cho nghiên cứu trong phạm vi dự án; cấm phân phối raw data |
| Source C | Ảnh người dùng tải lên dịch vụ | Notice cho phép xử lý để cung cấp dịch vụ; chưa xác nhận quyền dùng cho training |

Đây là ví dụ giả định để luyện quy trình, không phải kết luận về một nguồn thật.

### 12.2. Quyết định training

- **Source A:** kiểm tra attribution, quyền của contributor, nội dung bên thứ ba trong ảnh và privacy. Chỉ chuyển ALLOWED khi reviewer xác nhận mục đích training phù hợp.
- **Source B:** có thể được phép dùng cho nghiên cứu trong phạm vi DUA, nhưng không suy ra quyền thương mại hoặc chia sẻ raw data. Nếu training nằm ngoài dự án, HOLD.
- **Source C:** notice hiện tại chỉ đề cập cung cấp dịch vụ; chưa có bằng chứng cho training. Đặt HOLD cho training cho tới khi có căn cứ và phê duyệt phù hợp.

Không gộp cả ba nguồn thành một dataset “CC BY” chỉ vì Source A có license đó.

### 12.3. Quyết định release weights

Ngay cả khi Source A và B được duyệt cho training:
- Source B có điều khoản cấm phân phối raw data; cần xem riêng việc release weights và điều khoản về derived artifacts.
- Source C chưa được duyệt training nên không được đưa vào training run dùng cho release.
- Cần xem khả năng model memorization, attribution, third-party logos và privacy risk.
- Cần review license của code, pretrained backbone và tokenizer.

Nếu quyền release weights chưa rõ, trạng thái release vẫn HOLD. Có thể chọn một tập train được duyệt riêng cho public model, hoặc chỉ công bố code/metrics đã rà soát.

### 12.4. Hồ sơ cần giữ

- source manifest A/B/C;
- license/DUA/notice snapshot;
- consent/privacy review;
- dataset version và source-to-sample mapping;
- training run ID và config;
- model hash;
- decision record cho internal training và public release;
- attribution/notice package;
- model card đã rà soát.

### 12.5. Câu hỏi tự giải

1. Nguồn nào đang có bằng chứng cho training?
2. Nguồn nào chưa đủ căn cứ?
3. Quyền chia sẻ raw data có giống quyền chia sẻ weights không?
4. Cần bổ sung bằng chứng gì trước public release?
5. Nếu bỏ Source C, có cần huấn luyện lại và tạo model hash mới không?

## 13. Manifest quyền sử dụng dữ liệu

### 13.1. Ví dụ schema dạng YAML

~~~yaml
dataset_id: vehicle-images-v3
purpose:
  - internal_research
  - model_training
sources:
  - asset_id: source-a
    source: community-contributors
    acquired_at: "2026-01-15"
    rights_holder: "contributors; authority not yet verified"
    license_or_contract:
      name: "CC BY 4.0"
      version: "4.0"
      url: "https://creativecommons.org/licenses/by/4.0/"
      scope: "contributed image files; verify contributor authority"
    training_decision: "HOLD"
    commercial_use: "UNKNOWN"
    raw_redistribution: "UNKNOWN"
    public_model_release: "HOLD"
    privacy_review: "HOLD"
    evidence:
      - "evidence/source-a/license-snapshot.pdf"
      - "evidence/source-a/contributor-record.csv"
    reviewer: null
    decision_date: null
    conditions:
      - "verify contributor rights"
      - "complete privacy review"
~~~

Các giá trị trong ví dụ chỉ minh họa cấu trúc. URL license phải được xác minh trong dự án thực tế; không dùng manifest mẫu làm bằng chứng đã được cấp phép.

### 13.2. Một asset có nhiều decision

Không nên chỉ có một field approved: true. Tách:
- processing;
- training;
- commercial training;
- internal model use;
- public weights release;
- raw data redistribution;
- publication;
- retention.

Quyền khác nhau theo hoạt động và artifact. Trạng thái có thể thay đổi khi mục đích hoặc điều khoản thay đổi.

### 13.3. Evidence không phải chỉ là URL

Mỗi evidence record nên có:
- evidence ID;
- file hoặc immutable location;
- hash;
- retrieval/signing date;
- issuer/owner;
- reviewer;
- liên kết tới asset và decision.

Nếu hợp đồng có nội dung mật, chỉ lưu tại kho được kiểm soát và tham chiếu ID; không đưa toàn văn hợp đồng vào public repository.

## 14. Python: kiểm tra tính đầy đủ của rights manifest

### 14.1. Validator không thay thế legal review

Mã dưới đây kiểm tra manifest có trường bắt buộc và trạng thái rõ ràng hay không. Nó không đọc license, không diễn giải luật và không tự kết luận rằng một nguồn được phép dùng. Người có thẩm quyền phải đặt decision sau khi xem evidence.

~~~python
from typing import Any


VALID_DECISIONS = {
    "ALLOWED",
    "CONDITIONAL",
    "HOLD",
    "PROHIBITED",
}

VALID_PERMISSION_VALUES = {
    "YES",
    "NO",
    "CONDITIONAL",
    "UNKNOWN",
}

REQUIRED_FIELDS = (
    "asset_id",
    "source",
    "acquired_at",
    "rights_holder",
    "license_or_contract",
    "training_decision",
    "commercial_use",
    "raw_redistribution",
    "public_model_release",
    "privacy_review",
    "evidence",
)


def validate_asset_record(record: dict[str, Any]) -> list[str]:
    errors = []

    for field in REQUIRED_FIELDS:
        value = record.get(field)
        if value is None or value == "" or value == []:
            errors.append(f"Missing required field: {field}")

    for field in (
        "training_decision",
        "public_model_release",
        "privacy_review",
    ):
        value = record.get(field)
        if value is not None and (
            not isinstance(value, str) or value not in VALID_DECISIONS
        ):
            errors.append(f"Invalid decision in {field}: {value}")

        if isinstance(value, str) and value in {
            "ALLOWED", "CONDITIONAL", "PROHIBITED"
        }:
            if not record.get("reviewer"):
                errors.append(f"{field} requires a named reviewer")
            if not record.get("decision_date"):
                errors.append(f"{field} requires a decision date")

    for field in (
        "commercial_use",
        "raw_redistribution",
    ):
        value = record.get(field)
        if value is not None and (
            not isinstance(value, str) or value not in VALID_PERMISSION_VALUES
        ):
            errors.append(f"Invalid permission value in {field}: {value}")

    if record.get("training_decision") == "CONDITIONAL":
        if not record.get("conditions"):
            errors.append(
                "Conditional training decision requires documented conditions"
            )

    if record.get("public_model_release") == "CONDITIONAL":
        if not record.get("release_conditions"):
            errors.append(
                "Conditional release decision requires documented conditions"
            )

    if record.get("training_decision") == "ALLOWED":
        if not record.get("evidence"):
            errors.append("Allowed training decision requires evidence")

    if record.get("public_model_release") == "ALLOWED":
        if not record.get("evidence"):
            errors.append("Allowed model release requires evidence")

    return errors


def validate_manifest(records: list[dict[str, Any]]) -> dict[str, Any]:
    if not records:
        return {
            "complete": False,
            "errors": ["Manifest contains no source records"],
        }

    errors = []
    asset_ids = [record.get("asset_id") for record in records]
    known_ids = [
        asset_id
        for asset_id in asset_ids
        if isinstance(asset_id, str) and asset_id
    ]
    if len(known_ids) != len(set(known_ids)):
        errors.append("Manifest contains duplicate asset_id values")

    for index, record in enumerate(records):
        for error in validate_asset_record(record):
            errors.append(f"records[{index}]: {error}")

    return {
        "complete": len(errors) == 0,
        "record_count": len(records),
        "errors": errors,
    }
~~~

### 14.2. Training gate cho mục đích cụ thể

~~~python
def training_gate(records, commercial=False):
    blockers = []

    if not records:
        blockers.append("No source records were supplied")

    for record in records:
        asset_id = record.get("asset_id", "<unknown>")

        decision = record.get("training_decision")
        if decision != "ALLOWED":
            blockers.append(
                f"{asset_id}: training decision is {decision!r}"
            )

        if commercial and record.get("commercial_use") != "YES":
            blockers.append(
                f"{asset_id}: commercial training permission is not YES"
            )

        if record.get("privacy_review") != "ALLOWED":
            blockers.append(
                f"{asset_id}: privacy review is not ALLOWED"
            )

    return {
        "ready_for_human_approval": len(blockers) == 0,
        "blockers": blockers,
        "note": (
            "Completeness gate only; final authorization remains with "
            "the designated legal/privacy/data owner."
        ),
    }
~~~

Hàm chỉ kiểm tra trạng thái đã được reviewer ghi nhận. Nó không chứng minh decision đó đúng về pháp lý. Nếu decision còn CONDITIONAL, HOLD hoặc UNKNOWN, không coi training gate là hoàn tất.

### 14.3. Public model release gate

~~~python
def public_release_gate(records, commercial=False):
    blockers = []

    if not records:
        blockers.append("No source records were supplied")

    for record in records:
        asset_id = record.get("asset_id", "<unknown>")

        if record.get("training_decision") != "ALLOWED":
            blockers.append(
                f"{asset_id}: training permission is not ALLOWED"
            )

        if record.get("public_model_release") != "ALLOWED":
            blockers.append(
                f"{asset_id}: public model release is not ALLOWED"
            )

        if record.get("privacy_review") != "ALLOWED":
            blockers.append(
                f"{asset_id}: privacy review is not ALLOWED"
            )

        if commercial and record.get("commercial_use") != "YES":
            blockers.append(
                f"{asset_id}: commercial permission is not YES"
            )

    return {
        "ready_for_human_approval": len(blockers) == 0,
        "blockers": blockers,
        "note": (
            "Also review base-model terms, code dependencies, notices, "
            "memorization risk and the final artifact before release."
        ),
    }
~~~

Không dùng hàm này như bộ máy tự cấp quyền. Một nguồn có thể được dùng để training nội bộ nhưng chưa được phép release weights; hai gate vì vậy được kiểm tra riêng.
Nếu public release phục vụ mục đích thương mại, gọi hàm với commercial=True để kiểm tra thêm quyền commercial use của từng nguồn.

### 14.4. Lưu decision record

~~~python
from datetime import datetime, timezone


def make_decision_record(
    asset_id,
    activity,
    artifact,
    status,
    reviewer,
    evidence_ids,
    conditions=None,
    assumptions=None,
):
    if status not in VALID_DECISIONS:
        raise ValueError(f"Unsupported status: {status}")

    if status == "CONDITIONAL" and not conditions:
        raise ValueError("CONDITIONAL requires explicit conditions")

    return {
        "asset_id": asset_id,
        "activity": activity,
        "artifact": artifact,
        "status": status,
        "reviewer": reviewer,
        "evidence_ids": list(evidence_ids),
        "conditions": list(conditions or []),
        "assumptions": list(assumptions or []),
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
~~~

Decision record phải gắn với phiên bản asset, mục đích và artifact cụ thể. Khi license, source, model version hoặc release channel thay đổi, tạo review record mới thay vì ghi đè lịch sử.

## 15. Ma trận quyết định chia sẻ artifact

### 15.1. Đánh giá từng loại artifact

| Artifact | Quyền cần kiểm tra | Rủi ro bổ sung |
| --- | --- | --- |
| Raw data | Copyright, database, contract, privacy | Re-identification, sensitive content |
| Cleaned/derived data | Quyền nguồn và quyền tạo derivative | Mapping có thể truy ngược |
| Labels/annotations | Quyền annotator/contract | Label leakage, sensitive inference |
| Embeddings | Data license/DUA và quyền nguồn | Inversion, membership inference |
| Source code | Software licenses, third-party notices | Secrets, credentials, proprietary code |
| Model weights | Data/model licenses, derivative/use restrictions | Memorization, extraction, misuse |
| Adapter/LoRA | Base model terms và training data rights | Có thể phụ thuộc model nền |
| Tokenizer/vocabulary | License của tokenizer/data và model | Nội dung nhạy cảm hoặc từ vựng proprietary |
| Logs/checkpoints | Contract, privacy, confidentiality | Prompt/record memorization |
| Hosted API | Processing basis, API terms, output rights | Input retention, abuse, cross-border transfer |

### 15.2. Public release review

Trước khi public release:
- xác định artifact chính xác và hash;
- rà soát mọi nguồn training/evaluation;
- xác minh quyền model nền và dependencies;
- kiểm tra privacy/memorization;
- loại bỏ secrets và dữ liệu cá nhân khỏi logs;
- chuẩn bị notices/attributions;
- rà soát model card;
- xác định acceptable-use và reporting channel;
- phê duyệt bởi owner có thẩm quyền.

### 15.3. Nếu không thể public weights

Có thể chọn phương án khác, tùy điều khoản và mục tiêu:
- chỉ công bố paper/metrics;
- công bố code không chứa dữ liệu hoặc weights bị hạn chế;
- cung cấp API trong phạm vi hợp đồng cho phép;
- chia sẻ checkpoint qua controlled access;
- tạo dataset/model mới từ nguồn đã được duyệt;
- huấn luyện lại sau khi loại nguồn không đủ quyền.

Phương án thay thế cũng cần review riêng; API hoặc synthetic data không mặc nhiên loại bỏ mọi hạn chế.

## 16. Quản trị thay đổi và yêu cầu xóa

### 16.1. Khi license hoặc contract thay đổi

Ghi:
- điều khoản cũ và mới;
- ngày hiệu lực;
- asset/version bị ảnh hưởng;
- hoạt động đang diễn ra;
- model runs đã dùng nguồn;
- quyết định tiếp tục, dừng hoặc thay thế.

Không tự suy luận hiệu lực hồi tố; kiểm tra điều khoản và hỏi người phụ trách.

### 16.2. Khi chủ thể dữ liệu rút consent hoặc yêu cầu xóa

Quy trình cần:
1. xác minh yêu cầu và phạm vi;
2. xác định dữ liệu/records liên quan;
3. truy vết bản sao, cache và derived data;
4. kiểm tra legal retention obligations;
5. đánh giá ảnh hưởng tới training datasets/checkpoints;
6. thực hiện xóa, hạn chế hoặc biện pháp phù hợp theo luật/quy trình;
7. ghi nhận kết quả và ngoại lệ;
8. cập nhật release/retention decision nếu cần.

Không hứa rằng xóa raw record tự động xóa mọi ảnh hưởng trong model. Có thể cần đánh giá retraining, unlearning hoặc biện pháp khác; tính khả thi và nghĩa vụ phụ thuộc trường hợp.

### 16.3. Incident và phát hiện nguồn không hợp lệ

Nếu phát hiện:
- dataset có nguồn không rõ;
- license giả hoặc sai;
- dữ liệu cá nhân bị thu thập ngoài mục đích;
- data leak;
- vi phạm DUA;
- model output tái hiện dữ liệu hạn chế;

hãy:
- dừng hoạt động chia sẻ liên quan;
- bảo toàn evidence;
- thông báo đúng đầu mối;
- xác định scope và artifacts bị ảnh hưởng;
- thực hiện incident response;
- ghi lại quyết định remediation.

Không xóa log hoặc bằng chứng để “làm sạch” lịch sử.

## 17. Quy trình kiểm tra quyền sử dụng và chia sẻ mô hình

1. **Xác định mục tiêu:** nghiên cứu nội bộ, commercial training, publication, weights release hay API.
2. **Liệt kê nguồn:** tạo asset IDs cho từng dataset, model nền, code và annotation.
3. **Thu thập provenance:** source, provider, date, version, hash và acquisition method.
4. **Lưu điều khoản:** license, contract, ToS/API terms, consent/notice và snapshot.
5. **Phân tích quyền:** access, processing, training, commercial use, derivative và redistribution.
6. **Rà soát privacy:** personal/sensitive data, basis, minimization, retention và security.
7. **Định nghĩa artifact:** raw data, derived data, weights, adapter, code, logs hoặc API.
8. **Chạy từng gate:** source, processing, training, commercial, privacy, release và retention.
9. **Ghi decision:** ALLOWED/CONDITIONAL/HOLD/PROHIBITED cùng evidence, conditions và approver.
10. **Kiểm tra dependencies:** base models, tokenizer, software packages, runtime và notices.
11. **Đánh giá model risk:** memorization, extraction, personal data leakage và misuse.
12. **Chuẩn bị release package:** license files, attribution, SBOM, model card và limitations.
13. **Phê duyệt:** owner dữ liệu, privacy/legal, security và model owner theo phạm vi.
14. **Theo dõi thay đổi:** license, terms, consent, retention và model versions.
15. **Lưu audit trail:** mọi nguồn, quyết định, artifact hash và thời điểm review.

### 17.1. Mẫu báo cáo rights review

| Hạng mục | Nội dung cần ghi |
| --- | --- |
| Project/model ID | ... |
| Intended use | ... |
| Commercial status | ... |
| Dataset/source IDs | ... |
| Provider/rights holder | ... |
| License/contract version | ... |
| Acquisition method/date | ... |
| Training permission | ... |
| Commercial permission | ... |
| Redistribution permission | ... |
| Public model release review | ... |
| Privacy basis/review | ... |
| Sensitive data assessment | ... |
| Retention/deletion policy | ... |
| Base model/dependency licenses | ... |
| Artifact types to share | ... |
| Attribution/notices | ... |
| Memorization/privacy testing | ... |
| Open issues/conditions | ... |
| Reviewer/approver/date | ... |
| Final status | ALLOWED/CONDITIONAL/HOLD/PROHIBITED |

## 18. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tải được nên coi là được huấn luyện | Bỏ qua license/contract | Kiểm tra từng hoạt động |
| Gán license của trang cho mọi nội dung | Bỏ sót quyền của contributor/bên thứ ba | Xác định rights holder từng thành phần |
| Chỉ lưu tên license | Không xác định version/scope | Lưu text, URL, version và snapshot |
| Dùng CC BY-NC cho sản phẩm mà không review | Có thể vi phạm điều kiện non-commercial | Phân tích mục đích và xin review |
| Giả định weights luôn không phải derivative | Bỏ qua điều khoản và jurisdiction | Review model release cụ thể |
| Cho rằng training permission bao gồm public release | Phân phối vượt quyền | Tách training và release gates |
| Cho rằng consent bao gồm mọi mục đích | Vượt phạm vi notice/consent | Kiểm tra mục đích và căn cứ xử lý |
| Copyright permission được coi là privacy basis | Thiếu căn cứ xử lý cá nhân | Review hai lớp độc lập |
| Xóa tên rồi gọi dữ liệu anonymous | Re-identification risk | Đánh giá khả năng liên kết và tái nhận diện |
| Bỏ qua API/ToS | Vi phạm hợp đồng hoặc giới hạn sử dụng | Lưu và rà soát terms |
| Gộp dữ liệu nhiều license | Mất nghĩa vụ theo nguồn | Manifest theo asset/partition |
| Chỉ kiểm tra code license | Bỏ sót model/data/tokenizer licenses | Lập inventory toàn bộ artifact |
| Không giữ attribution | Không đáp ứng nghĩa vụ notice | Tạo attribution/third-party notices |
| Chia sẻ embeddings vì không phải raw data | Có thể lộ nội dung hoặc bị hạn chế | Privacy/inversion và contract review |
| Cho rằng synthetic data luôn an toàn | Có thể ghi nhớ hoặc tái nhận diện | Kiểm tra leakage và nguồn |
| Không ghi retention | Không thực hiện được xóa/withdrawal | Lưu lịch retention và lineage |
| Chỉ có một trạng thái approved | Không phân biệt mục đích/artifact | Decision record theo activity |
| Thay đổi mục đích nhưng không review lại | Quyền cũ không bao phủ mục đích mới | Re-review trước khi thay đổi |
| Bỏ qua model nền/teacher | Vi phạm terms của component bên thứ ba | Kiểm tra base model và distillation terms |
| Không lưu evidence snapshot | Không chứng minh được điều khoản lúc thu thập | Lưu immutable evidence và timestamp |

## 19. Bài tập và tự đối chiếu

### 19.1. Đề bài

1. Phân biệt quyền truy cập, quyền huấn luyện và quyền phân phối.
2. Một dataset tải công khai nhưng không có license rõ ràng. Có thể mặc định dùng cho commercial training không?
3. Vì sao copyright permission không thay thế privacy basis?
4. Một license CC BY-NC được gắn cho ảnh. Nêu ba câu hỏi trước khi dùng trong một dự án có doanh nghiệp tài trợ.
5. Vì sao không thể khẳng định mọi model weights đều là derivative hoặc đều độc lập với dữ liệu?
6. Một DUA cho phép nghiên cứu nội bộ nhưng cấm redistribution raw data. Điều đó có tự động cấm hoặc cho phép public weights không?
7. Một dataset có ảnh, logo và khuôn mặt. Cần kiểm tra những quyền nào?
8. Phân biệt pseudonymization và anonymization.
9. Vì sao embedding có thể vẫn là dữ liệu rủi ro?
10. Nếu API terms cho phép inference nhưng cấm dùng outputs để train model khác, nhóm nghiên cứu cần làm gì?
11. Một model nền cho phép fine-tuning nhưng có use restrictions. Điều gì cần kiểm tra trước khi release adapter?
12. Vì sao cần lưu license snapshot và acquisition date?
13. Một người tham gia rút consent. Vì sao chỉ xóa file gốc có thể chưa đủ?
14. Phân biệt ALLOWED, CONDITIONAL, HOLD và PROHIBITED.
15. Vì sao synthetic data không tự động loại bỏ privacy/copyright risk?
16. Một nguồn được phép training nội bộ nhưng public model release chưa được review. Release gate nên là gì?
17. Nêu ít nhất năm thành phần cần kiểm tra ngoài model weights.
18. Đề xuất quy trình review cho dataset đa nguồn trước khi phát hành một model public.

### 19.2. Tự đối chiếu

1. Access cho phép truy cập; training/use cho phép dùng cho mục đích huấn luyện cụ thể; distribution cho phép chia sẻ artifact. Chúng là các quyền khác nhau.
2. Không. Cần xác minh quyền của rights holder, license/terms, luật áp dụng và mục đích. Chưa rõ thì HOLD.
3. Copyright điều chỉnh quyền đối với nội dung; privacy/data protection điều chỉnh xử lý thông tin cá nhân. Một ảnh có thể được cấp phép nhưng vẫn chứa dữ liệu cá nhân cần căn cứ xử lý.
4. Doanh nghiệp có được xem là mục đích thương mại theo điều khoản không; nghiên cứu có tạo ra sản phẩm/dịch vụ có doanh thu không; kết quả có được chuyển giao hoặc cấp phép cho bên thương mại không.
5. Kết luận phụ thuộc luật, license, nội dung, cách huấn luyện, mức độ tái hiện và artifact. Không có quy tắc phổ quát cho mọi trường hợp.
6. Không thể suy ra. DUA cấm raw redistribution nhưng public weights là câu hỏi riêng; phải đọc điều khoản về derivatives, outputs, model sharing và xin review.
7. Copyright của ảnh, quyền đối với logo/trademark, privacy/personality rights của người xuất hiện, contract/ToS của nguồn và quyền đối với metadata/annotation.
8. Pseudonymization thay định danh nhưng còn khả năng liên kết bằng thông tin bổ sung; anonymization yêu cầu không thể nhận diện theo tiêu chuẩn và bối cảnh áp dụng.
9. Embedding có thể chứa tín hiệu nhận diện, cho phép inversion/membership inference hoặc bị giới hạn bởi DUA/license của nguồn.
10. Không dùng output cho training bị cấm; ghi điều khoản vào manifest, giới hạn pipeline và xin review nếu mục đích/điều khoản chưa rõ.
11. Quyền phân phối adapter, use restrictions, commercial terms, attribution, base-model notices, training data permissions và privacy/memorization.
12. Để chứng minh nguồn và điều khoản áp dụng tại thời điểm tiếp nhận, hỗ trợ audit khi terms thay đổi.
13. Dữ liệu có thể còn trong cache, backup, derived data, logs hoặc checkpoints; cần lineage và đánh giá nghĩa vụ với từng artifact.
14. ALLOWED là đã được duyệt trong phạm vi cụ thể; CONDITIONAL cần hoàn tất điều kiện; HOLD là chưa đủ căn cứ; PROHIBITED là bị cấm cho mục đích đó.
15. Generator có thể ghi nhớ nội dung, tái hiện dữ liệu cá nhân hoặc chịu điều khoản của nguồn và model nền.
16. HOLD cho public release đến khi có quyết định riêng dựa trên evidence và artifact cụ thể.
17. Base model, tokenizer, adapter, source code, dependencies/runtime, optimizer states, checkpoints, logs, evaluation data, prompts và output examples.
18. Tạo source manifest; lưu license/DUA/terms và privacy evidence từng nguồn; tách training và release permissions; kiểm tra model/code dependencies; review privacy/memorization; chuẩn bị attribution/notices; chạy các gate; ghi approver và artifact hash trước khi release.

## 20. Checklist quyền sử dụng dữ liệu và chia sẻ mô hình

- [ ] Đã xác định mục đích cụ thể và phạm vi sử dụng.
- [ ] Đã tạo asset ID cho từng nguồn dữ liệu/model/code.
- [ ] Đã ghi provider, rights holder, acquisition method/date và version/hash.
- [ ] Đã lưu license/contract/ToS/API terms đúng phiên bản.
- [ ] Đã xác minh chủ thể cấp phép có quyền đối với asset.
- [ ] Đã tách quyền access, processing, training, commercial use và redistribution.
- [ ] Đã kiểm tra attribution, notice, share-alike, NC, ND và sublicensing.
- [ ] Đã kiểm tra database rights và quyền của nội dung bên thứ ba.
- [ ] Đã đánh giá personal/sensitive/biometric data và trẻ em.
- [ ] Đã ghi privacy basis, notice/consent và mục đích xử lý.
- [ ] Đã xác định retention, deletion và withdrawal process.
- [ ] Đã kiểm tra security, access control và cross-border transfer.
- [ ] Đã lưu provenance và mapping của derived data.
- [ ] Đã đánh giá embedding/synthetic data và re-identification risk.
- [ ] Đã kiểm tra base model, tokenizer, teacher và software dependencies.
- [ ] Đã tách training permission khỏi model release permission.
- [ ] Đã xác định artifact cụ thể sẽ chia sẻ: data, code, weights, adapter hay API.
- [ ] Đã đánh giá memorization, extraction và privacy leakage.
- [ ] Đã chuẩn bị attribution, license copies, notices và model card.
- [ ] Đã ghi ALLOWED/CONDITIONAL/HOLD/PROHIBITED theo từng activity.
- [ ] Đã lưu evidence, conditions, reviewer, approver và decision date.
- [ ] Đã kiểm tra quality/security/release gates trước public distribution.
- [ ] Đã lập lịch review khi terms, dataset, model hoặc mục đích thay đổi.

**Kết luận:** Quyền truy cập dữ liệu, quyền xử lý, quyền huấn luyện, quyền thương mại và quyền chia sẻ model là những quyết định riêng. Cần theo dõi provenance tới từng nguồn, đọc đúng license/contract version, đánh giá privacy và security, rồi kiểm tra riêng từng artifact như raw data, embeddings, weights, adapters, code và API. Training permission không tự động cấp quyền public release; model weights cũng không có một kết luận pháp lý chung cho mọi trường hợp. Một quy trình có thể kiểm toán phải giữ evidence, trạng thái ALLOWED/CONDITIONAL/HOLD/PROHIBITED, điều kiện và người phê duyệt, đồng thời chuyển các trường hợp chưa rõ cho legal/privacy owner trước khi sử dụng hoặc chia sẻ.
