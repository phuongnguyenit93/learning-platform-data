# Nguồn gốc và quyền sử dụng dữ liệu trong Machine Learning và AI

## 1. Vì sao nguồn gốc dữ liệu quyết định tính hợp lệ của AI?

Một nhóm phát triển mô hình ngôn ngữ muốn thu thập dữ liệu từ website, kho mã nguồn mở, tài liệu nội bộ và bộ dữ liệu mua từ nhà cung cấp. Kỹ sư có thể tải các tệp về, chuẩn hóa chúng và bắt đầu huấn luyện. Tuy nhiên, việc **có thể truy cập hoặc tải xuống dữ liệu không tự chứng minh rằng tổ chức có quyền dùng dữ liệu đó để huấn luyện, tinh chỉnh, đánh giá hoặc cung cấp dịch vụ AI**.

Một tập dữ liệu có thể chứa thông tin cá nhân, nội dung có bản quyền, bí mật kinh doanh, dữ liệu được cung cấp theo điều khoản hạn chế hoặc thông tin đã được thu thập cho mục đích khác. Một website công khai có thể cho phép đọc nội dung nhưng không cho phép thu thập tự động quy mô lớn; một khách hàng gửi dữ liệu để được hỗ trợ có thể không kỳ vọng dữ liệu đó được dùng để huấn luyện mô hình cho các khách hàng khác.

**Nguồn gốc dữ liệu (data provenance)** là thông tin cho biết dữ liệu đến từ đâu, được thu thập hoặc tạo ra bằng cách nào, ai cung cấp, điều kiện nào áp dụng và các biến đổi quan trọng trong quá trình xử lý. **Quyền sử dụng dữ liệu (data usage rights)** xác định tổ chức có thể thực hiện hoạt động nào với dữ liệu, cho mục đích nào, trong phạm vi, thời hạn, địa điểm và điều kiện nào.

Trong module SECURITY_DATA_PROTECTION_PRIVACY, nội dung này kết nối việc xây dựng AI/ML với bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, minh bạch, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu, quyền của chủ thể và đánh giá tác động quyền riêng tư.

**Nguyên tắc cốt lõi:** trước khi đưa dữ liệu vào pipeline AI, phải trả lời được ít nhất ba câu hỏi:

1. **Dữ liệu đến từ đâu và có đáng tin không?**
2. **Tổ chức có quyền thực hiện chính xác hoạt động đang dự định không?**
3. **Có thể chứng minh, giới hạn và thực thi quyền đó trong toàn bộ vòng đời dữ liệu và mô hình không?**

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt nguồn gốc dữ liệu, lineage, quyền sở hữu, quyền truy cập và quyền sử dụng.
- Kiểm tra điều kiện dùng dữ liệu cá nhân cho thu thập, huấn luyện, tinh chỉnh, đánh giá, suy luận và chia sẻ output.
- Đánh giá dữ liệu từ website công khai, bộ dữ liệu mở, nhà cung cấp, khách hàng và dữ liệu nội bộ.
- Xây dựng hồ sơ provenance, data contract và metadata cho tập dữ liệu.
- Quản lý hạn chế giấy phép, mục đích, thời hạn, lãnh thổ, bên nhận và subprocessor.
- Thiết kế quy trình xử lý yêu cầu truy cập, chỉnh sửa, xóa hoặc rút quyền khi dữ liệu đã đi vào pipeline/model.
- Xác định rủi ro, bằng chứng và điểm kiểm soát cần đưa vào PIA/DPIA khi phù hợp.

## 2. Phân biệt các khái niệm nền tảng

Các thuật ngữ liên quan đến nguồn dữ liệu thường bị dùng thay thế cho nhau, nhưng chúng trả lời những câu hỏi khác nhau.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Data provenance | Dữ liệu đến từ đâu, bằng cách nào, qua những bước nào? | Tải từ kho dữ liệu của nhà cung cấp vào ngày xác định |
| Data lineage | Dữ liệu đã đi qua các hệ thống, phép biến đổi và phiên bản nào? | CSV → lọc PII → chuẩn hóa → dataset v3 |
| Data ownership | Ai nắm quyền hoặc trách nhiệm liên quan đến dữ liệu theo pháp luật/hợp đồng? | Tổ chức khách hàng, tác giả nội dung hoặc chủ thể dữ liệu |
| Data access | Ai được truy cập dữ liệu và trong điều kiện nào? | Data engineer có quyền đọc bucket được phân công |
| Data usage rights | Có thể dùng dữ liệu để làm gì và theo giới hạn nào? | Chỉ phân tích nội bộ, không huấn luyện mô hình thương mại |
| Data license | Điều khoản cấp phép cho phép hoặc hạn chế hành vi nào? | Cho phép sử dụng phi thương mại, yêu cầu ghi nhận tác giả |
| Legal basis / lawful basis | Căn cứ xử lý dữ liệu cá nhân nào áp dụng? | Căn cứ được xác định theo luật và hoàn cảnh cụ thể |
| Consent / permission | Cá nhân hoặc bên cấp dữ liệu đã đưa ra lựa chọn/cho phép gì? | Đồng ý cho một mục đích xử lý cụ thể khi cần |
| Data quality | Dữ liệu chính xác, đầy đủ, đại diện và phù hợp đến đâu? | Nhãn lỗi, dữ liệu cũ hoặc thiên lệch nguồn |
| Chain of custody | Bằng chứng về việc tiếp nhận, bảo quản và chuyển giao dữ liệu | Hash file, người nhận, thời điểm và bản ghi thao tác |

**Quyền sở hữu dữ liệu không đồng nghĩa mọi quyền sử dụng.** Một tổ chức có thể sở hữu cơ sở dữ liệu hoặc trả tiền mua bộ dữ liệu nhưng vẫn bị giới hạn bởi quyền của chủ thể, quyền tác giả, hợp đồng, bí mật hoặc quy định bảo vệ dữ liệu.

Tương tự, **quyền truy cập kỹ thuật không đồng nghĩa quyền xử lý hợp pháp**. Nhân viên có thể đọc được dữ liệu trong một bucket nhưng không có quyền đưa dữ liệu đó vào tập huấn luyện.

## 3. Các chiều của provenance cần ghi nhận

Một hồ sơ provenance có ích phải mô tả nguồn dữ liệu đủ cụ thể để một người khác có thể kiểm tra và đưa ra quyết định. Chỉ ghi “Internet”, “open data” hoặc “vendor” thường không đủ.

| Chiều thông tin | Nội dung cần ghi | Ví dụ |
| --- | --- | --- |
| Nguồn gốc | Tổ chức, website, hệ thống, bộ dữ liệu, người cung cấp | Cổng dữ liệu công khai của cơ quan X |
| Chủ thể cung cấp | Tác giả, khách hàng, đối tác, nhân viên, nhà cung cấp | Nhà cung cấp dữ liệu theo hợp đồng số V-123 |
| Phương pháp thu thập | API, upload, scraping, export, khảo sát, cảm biến | API có xác thực, lấy theo lịch |
| Thời điểm | Ngày nhận, kỳ dữ liệu, thời gian thu thập | Snapshot ngày 2026-11-30 |
| Phạm vi | Quốc gia, ngôn ngữ, nhóm cá nhân, loại bản ghi | Tài liệu kỹ thuật tiếng Việt |
| Mục đích ban đầu | Dữ liệu được thu thập ban đầu để làm gì | Xử lý yêu cầu hỗ trợ khách hàng |
| Điều kiện quyền | License, hợp đồng, thông báo, lựa chọn và hạn chế | Chỉ dùng để cung cấp dịch vụ |
| Nhóm dữ liệu | Cá nhân, nhạy cảm, công khai, bí mật, dữ liệu tổng hợp | Log có user ID và IP |
| Biến đổi | Làm sạch, lọc, gắn nhãn, khử định danh, kết hợp | Bỏ email, chuẩn hóa Unicode |
| Bên nhận | Nhóm nội bộ, nhà thầu, cloud, nhà cung cấp model | Cloud account của đội ML |
| Vòng đời | Lưu giữ, backup, cập nhật, xóa và ngừng sử dụng | Giữ dữ liệu thô theo chính sách được duyệt |
| Bằng chứng | Tài liệu nguồn, manifest, chữ ký, hash, phê duyệt | Hợp đồng, snapshot điều khoản, biên bản kiểm tra |

Ngày, thời hạn và tên phiên bản trong ví dụ chỉ minh họa cách ghi chép, không phải khuyến nghị thời gian chung.

### Vì sao phải ghi nguồn ở cấp bản ghi hoặc nhóm bản ghi?

Một file dataset lớn có thể chứa dữ liệu từ nhiều nguồn với các quyền khác nhau. Nếu chỉ gắn một license chung cho cả file, tổ chức có thể vô tình áp dụng quyền của nguồn A cho dữ liệu nguồn B.

Có thể theo dõi provenance theo các cấp:

- **Dataset-level:** nguồn chính, mục đích, hợp đồng, version, owner.
- **Record-level:** nguồn hoặc nhóm nguồn của từng bản ghi khi có thể và cần thiết.
- **Field-level:** nguồn của thuộc tính được lấy từ hệ thống khác hoặc được suy luận.
- **Transformation-level:** phép biến đổi, bộ lọc, mapping và phiên bản code.
- **Model-level:** các dataset/version đã tham gia huấn luyện, fine-tuning, evaluation hoặc retrieval.

Mức chi tiết phải cân bằng khả năng truy xuất với việc không tạo thêm kho dữ liệu cá nhân không cần thiết. Provenance có thể chứa ID liên kết đến cá nhân và bản thân nó cần được bảo vệ.

## 4. Quyền sử dụng phải được xác định theo từng hoạt động AI

Không có một nhãn “được phép dùng cho AI” áp dụng cho mọi bước. Một nguồn có thể cho phép phân tích thống kê nhưng không cho phép huấn luyện; cho phép huấn luyện nội bộ nhưng không cho phép chia sẻ dữ liệu hoặc mô hình cho bên khác.

### Vòng đời AI/ML và những quyền cần kiểm tra

| Hoạt động | Điều cần xác minh |
| --- | --- |
| Thu thập / acquisition | Có quyền truy cập và thu thập theo phương pháp, quy mô, nguồn và mục đích không? |
| Lưu trữ / staging | Có được lưu bản sao, cache, backup và lưu ở địa điểm dự định không? |
| Làm sạch / transformation | Có được xử lý, lọc, kết hợp, gắn nhãn hoặc tạo dẫn xuất không? |
| Feature engineering | Có thể sử dụng thuộc tính cá nhân để tạo đặc trưng, hồ sơ hoặc suy luận không? |
| Training / pre-training | Điều kiện có bao gồm huấn luyện mô hình, loại mô hình và mục đích triển khai không? |
| Fine-tuning / adaptation | Quyền có cho phép tinh chỉnh model, adapter, embedding hoặc checkpoint không? |
| Validation / evaluation | Có được dùng dữ liệu để kiểm thử, benchmark hoặc so sánh mô hình không? |
| Inference / retrieval | Có thể gửi prompt, context, truy vấn và dữ liệu cá nhân cho model/API không? |
| Output / distribution | Output có thể tiết lộ dữ liệu, nội dung có quyền hoặc bí mật không? |
| Sharing / commercialization | Có được cung cấp model, dataset, output hoặc dịch vụ cho bên khác không? |
| Retention / deletion | Có thời hạn và cơ chế xóa dữ liệu, bản sao, vector, checkpoint và model artifact không? |

### Ví dụ: dữ liệu khách hàng gửi để hỗ trợ

Khách hàng gửi một file chứa thông tin giao dịch vào ticket để đội hỗ trợ tìm lỗi.

- Quyền xử lý file để giải quyết ticket có thể nằm trong phạm vi dịch vụ và các điều kiện áp dụng.
- Việc tái sử dụng file để huấn luyện mô hình hỗ trợ mọi khách hàng là **một mục đích khác cần đánh giá riêng**.
- Việc ẩn tên nhưng giữ mã giao dịch có thể vẫn cho phép liên kết với một người.
- Việc dùng dữ liệu làm benchmark nội bộ hoặc gửi cho nhà cung cấp model cũng cần xem xét quyền và giới hạn tương ứng.

Không nên suy luận rằng dữ liệu đã được khách hàng gửi cho tổ chức thì tổ chức được tự do dùng cho mọi hoạt động AI.

## 5. Phân biệt căn cứ xử lý dữ liệu cá nhân, sự đồng ý và giấy phép nội dung

Ba khái niệm này thường cùng xuất hiện nhưng không thay thế lẫn nhau.

### 5.1. Căn cứ xử lý dữ liệu cá nhân

Cơ sở/căn cứ xử lý là điều kiện pháp lý cho hoạt động xử lý dữ liệu cá nhân theo khuôn khổ áp dụng. Việc xác định phải dựa trên luật, vai trò của tổ chức, mục đích cụ thể, loại dữ liệu, mối quan hệ với chủ thể và tình huống thực tế.

Một dataset có license bản quyền cho phép sao chép **không tự động tạo ra căn cứ xử lý hợp pháp đối với dữ liệu cá nhân chứa trong đó**.

### 5.2. Sự đồng ý hoặc lựa chọn của cá nhân

Khi đồng ý là căn cứ hoặc điều kiện cần thiết, cần xem sự đồng ý có cụ thể, có thông tin, tự nguyện và có thể được chứng minh hay không theo luật áp dụng. Phạm vi lựa chọn phải gắn với mục đích thực tế.

Một người có thể đồng ý cho tổ chức xử lý dữ liệu nhằm cung cấp dịch vụ nhưng chưa chắc đã đồng ý cho mục đích huấn luyện AI, quảng cáo hoặc chia sẻ cho bên thứ ba. Không dùng một ô đồng ý chung, mơ hồ để hợp thức hóa mọi mục đích tương lai.

### 5.3. Giấy phép bản quyền và điều khoản sử dụng

License hoặc điều khoản sử dụng có thể đặt điều kiện về sao chép, sửa đổi, phân phối, tạo tác phẩm phái sinh, ghi công, chia sẻ tương tự, hạn chế thương mại hoặc các nghĩa vụ khác. Cần đọc đúng phiên bản và phạm vi áp dụng.

Giấy phép sử dụng nội dung không tự giải quyết quyền riêng tư của người xuất hiện trong nội dung. Ngược lại, có cơ sở xử lý dữ liệu cá nhân cũng không tự cấp quyền tác giả hoặc quyền sở hữu trí tuệ đối với tác phẩm.

### 5.4. Quyền của bên cung cấp dữ liệu

Một nhà cung cấp có thể cam kết rằng họ “có quyền cung cấp dữ liệu”. Tổ chức vẫn cần xác định phạm vi cam kết, nguồn dữ liệu, quyền cấp lại, giới hạn và trách nhiệm nếu bảo đảm không đúng. Không nên coi một câu bảo đảm tổng quát là bằng chứng đầy đủ cho tất cả bản ghi.

### Ma trận ví dụ

| Điều kiện | Cho phép việc gì? | Không tự động cho phép |
| --- | --- | --- |
| Truy cập công khai | Xem dữ liệu theo cách được phép | Scrape, lưu lâu dài, huấn luyện hoặc phân phối lại |
| License nội dung | Hành vi được nêu trong license | Xử lý dữ liệu cá nhân ngoài căn cứ/điều kiện áp dụng |
| Hợp đồng mua dataset | Quyền được cấp trong phạm vi hợp đồng | Vượt mục đích, chia sẻ tiếp hoặc chuyển quyền ngoài hợp đồng |
| Đồng ý của chủ thể | Mục đích và phạm vi đã được đồng ý hợp lệ | Mọi mục đích AI khác không nằm trong lựa chọn |
| Dữ liệu tổng hợp/được khử định danh | Có thể giảm rủi ro nếu đạt tiêu chí thực chất | Tuyên bố vô danh khi vẫn có thể liên kết hoặc tái định danh |
| Quyền sở hữu cơ sở dữ liệu | Quyền của bên sở hữu theo phạm vi pháp luật | Quyền không giới hạn với mọi dữ liệu cá nhân bên trong |

## 6. Dữ liệu công khai, web scraping và bộ dữ liệu mở

Một trong những lỗi suy luận thường gặp là: “Thông tin nằm trên Internet nên ai cũng được dùng”. **Khả năng nhìn thấy công khai không đồng nghĩa không có quyền riêng tư hoặc không có hạn chế sử dụng.**

Khi thu thập dữ liệu từ website, cần xem xét:

- Điều khoản sử dụng tại thời điểm thu thập và phạm vi cấp phép.
- License của nội dung hoặc bộ dữ liệu; quyền tác giả và quyền cơ sở dữ liệu nếu có.
- Chính sách truy cập tự động, API, hạn chế tốc độ và quy tắc kỹ thuật áp dụng.
- Dữ liệu cá nhân, thông tin nhạy cảm và kỳ vọng hợp lý của cá nhân.
- Mục đích gốc và mục đích mới, quy mô, cách kết hợp và thời hạn lưu.
- Thông báo, quyền lựa chọn hoặc yêu cầu từ chối/loại trừ khi phù hợp.
- Rủi ro suy luận thông tin nhạy cảm từ các nội dung tưởng như vô hại.
- Khả năng truy cập lại nguồn, cập nhật và xóa khi cần.

### 6.1. robots.txt không phải giấy phép toàn diện

Tệp robots.txt là một cơ chế chỉ dẫn crawler về đường dẫn mà chủ website yêu cầu bot tuân thủ. Nó **không tự cấp giấy phép bản quyền, không tạo căn cứ xử lý dữ liệu cá nhân và không thay thế điều khoản dịch vụ**. Việc website không chặn một đường dẫn cũng không chứng minh mọi mục đích sử dụng đều được phép.

### 6.2. Website công khai vẫn có thể chứa dữ liệu cá nhân

Ví dụ một trang đăng danh bạ nhân viên công khai có tên và email công việc. Việc thu thập hàng triệu email rồi tạo mô hình suy đoán quan hệ công việc, vị trí hoặc khả năng tiếp cận của từng cá nhân có thể tạo tác động khác hẳn mục đích công bố ban đầu.

Tổ chức cần đánh giá việc thu thập theo quy mô, mục đích, căn cứ và kỳ vọng; không dùng cụm “publicly available” để bỏ qua mọi kiểm soát.

### 6.3. Bộ dữ liệu mở

Bộ dữ liệu mở có thể sử dụng license cụ thể. Cần kiểm tra:

- Tên license, phiên bản, chủ thể cấp và thời điểm.
- Các điều kiện ghi công, chia sẻ tương tự, giới hạn thương mại hoặc quyền phân phối.
- Dữ liệu của bên thứ ba được nhúng trong bộ dữ liệu.
- Điều khoản riêng của từng phần hoặc bản ghi nếu dataset tổng hợp từ nhiều nguồn.
- Phạm vi quyền đối với phiên bản cập nhật.
- Giới hạn về dữ liệu cá nhân, dữ liệu nhạy cảm hoặc dữ liệu được thu thập cho nghiên cứu.

Không chỉ ghi tên “Open Data” hoặc “Creative Commons”; cần xác định chính xác license và điều kiện của nó.

## 7. Dữ liệu do khách hàng, nhân viên và đối tác cung cấp

Các nguồn nội bộ không mặc nhiên là nguồn không có rủi ro.

### Khách hàng

Dữ liệu được gửi nhằm xử lý hợp đồng, giao dịch, support hoặc cung cấp dịch vụ. Cần đánh giá mục đích đã thông báo, phạm vi sử dụng thứ cấp, điều khoản hợp đồng và yêu cầu của khách hàng. Dữ liệu có thể bao gồm thông tin của người khác mà khách hàng tải lên, nên cần kiểm tra cả quyền cung cấp của người gửi.

### Nhân viên

Dữ liệu HR, đánh giá, ghi âm, hoạt động truy cập và hiệu suất công việc có thể nhạy cảm. Việc dùng dữ liệu cho AI chấm điểm nhân viên, dự đoán hành vi hoặc phân loại hiệu suất có thể tạo tác động lớn, đặc biệt trong quan hệ lao động có bất cân xứng quyền lực. Cần xem yêu cầu pháp lý, minh bạch, tính cần thiết và sự tham gia của các bên liên quan phù hợp.

### Đối tác

Một đối tác có thể gửi dữ liệu theo hợp đồng với giới hạn rõ. Cần kiểm tra quyền cấp lại, mục đích, bên nhận tiếp, địa điểm xử lý và nghĩa vụ hỗ trợ quyền chủ thể. Hợp đồng mua bán dữ liệu không nên được xem như giấy phép không giới hạn.

### Hệ thống vận hành và log

Dữ liệu log thường chứa IP, email, user ID, session ID, request payload, nội dung lỗi hoặc trace. Khi dùng log để huấn luyện mô hình phát hiện bất thường, cần:

- Xác định mục đích an ninh riêng biệt.
- Loại trường không cần, làm mờ hoặc giả danh khi phù hợp.
- Giới hạn người xem, thời hạn và môi trường.
- Tránh đưa token, bí mật, nội dung ticket hoặc URL nhạy cảm vào tập huấn luyện.
- Đánh giá việc liên kết log với tài khoản và khả năng tái nhận diện.

## 8. Dữ liệu bên thứ ba và chuỗi cung ứng dataset

Một vendor có thể mua dữ liệu từ nhiều nhà cung cấp khác. Việc vendor ký hợp đồng trực tiếp với tổ chức không chứng minh mọi nguồn trong chuỗi đều có quyền cấp cho mục đích AI dự định.

### Những câu hỏi cần đặt ra

1. Nguồn gốc cấp một của dữ liệu là gì?
2. Vendor có quyền thu thập, lưu, sửa đổi, ghép và cấp lại không?
3. Giấy phép có cho phép sử dụng cho huấn luyện AI/ML và sản phẩm thương mại cụ thể không?
4. Có dữ liệu cá nhân hoặc dữ liệu nhạy cảm không? Quyền xử lý được xác định ra sao?
5. Có subprocessor, data broker hoặc nguồn dữ liệu bên thứ ba khác không?
6. Có điều kiện ghi công, hạn chế phân phối hoặc yêu cầu xóa không?
7. Vendor có thể cung cấp manifest, lineage, version và chứng cứ theo nhóm nguồn không?
8. Nếu có khiếu nại về quyền, vendor có thể xác định và cách ly các bản ghi liên quan không?
9. Nếu một nguồn bị phát hiện không hợp lệ, có thể tìm các dataset, checkpoint và model bị ảnh hưởng không?
10. Hợp đồng quy định trách nhiệm cung cấp thông tin, hợp tác điều tra và xử lý thiệt hại ra sao?

### Manifest nguồn dữ liệu minh họa

```yaml
dataset:
  dataset_id: support-docs-v3
  name: "Tài liệu hỗ trợ đã được phê duyệt"
  owner: "ML Platform"
  created_at: "2026-11-30"
  version: "3.0"
  sources:
    - source_id: internal-kb-01
      source_type: internal_knowledge_base
      collection_method: approved_export
      purpose: "Trả lời câu hỏi hỗ trợ nội bộ"
      personal_data_status: reviewed
      rights_status: approved_with_scope
      permitted_uses:
        - retrieval_evaluation
        - internal_fine_tuning
      prohibited_uses:
        - public_dataset_release
      retention_rule: "Theo chính sách nguồn và quyết định đánh giá"
      evidence_ref: "evidence://vendor-or-source-review-001"
  transformations:
    - step: remove_unapproved_fields
      code_version: "pipeline-2.4.1"
    - step: deduplicate
      code_version: "pipeline-2.4.1"
  approval:
    reviewer_roles:
      - privacy
      - legal
      - data_owner
    status: "illustrative"
```

Đây là mẫu cấu trúc minh họa, không phải xác nhận một bộ dữ liệu hoặc quyền sử dụng thực tế. Manifest cần tham chiếu tới kho bằng chứng có phân quyền. Tránh nhúng trực tiếp hồ sơ cá nhân, nội dung hợp đồng bí mật hoặc bản sao giấy tờ vào file metadata phổ biến.

## 9. Đánh giá quyền sử dụng theo mục đích huấn luyện

Một quyền “được dùng dữ liệu” cần được phân rã thành câu hỏi có thể kiểm chứng.

| Hạng mục | Câu hỏi trước khi đưa vào training |
| --- | --- |
| Đối tượng dữ liệu | Có dữ liệu cá nhân của ai? Có thông tin người thứ ba hoặc trẻ em không? |
| Mục đích | Huấn luyện mô hình nào, để làm gì, phục vụ ai? |
| Căn cứ xử lý | Căn cứ nào áp dụng cho hoạt động cụ thể theo pháp luật? |
| Phạm vi quyền | Có cho phép ML training, fine-tuning, evaluation và thương mại hóa không? |
| Loại mô hình | Mô hình nội bộ, dịch vụ khách hàng, mô hình phân phối công khai hay foundation model? |
| Bên xử lý | Cloud, vendor, labeling service và human annotator nào tiếp cận? |
| Dẫn xuất | Embedding, feature, label, synthetic data có giữ khả năng liên kết không? |
| Retention | Dataset thô, cache, training shard và checkpoint được giữ bao lâu? |
| Quyền chủ thể | Có thể tìm và xử lý dữ liệu của cá nhân trong pipeline/model không? |
| Chia sẻ | Model, weights, output hoặc dataset dẫn xuất có được phân phối ra ngoài không? |
| Điều kiện giới hạn | Có cấm tái phân phối, yêu cầu xóa hoặc hạn chế lãnh thổ không? |
| Bằng chứng | Có thể chứng minh quyền đã được xem xét trước khi job chạy không? |

### Training và inference không phải một hoạt động duy nhất

- **Training:** mô hình điều chỉnh tham số từ dữ liệu. Dữ liệu có thể ảnh hưởng đến weights và biểu diễn học được.
- **Fine-tuning:** dùng dữ liệu để điều chỉnh một mô hình có sẵn; không tự loại bỏ vấn đề quyền từ model hoặc dữ liệu gốc.
- **Evaluation:** dùng dữ liệu đo hiệu năng. Dữ liệu evaluation cũng cần quyền truy cập, lưu giữ và bảo vệ.
- **Inference:** gửi prompt, file hoặc context cho model để tạo output. Dữ liệu vẫn được xử lý, kể cả khi mô hình không được cập nhật weights.
- **Retrieval-augmented generation (RAG):** dữ liệu được lưu trong kho tìm kiếm/embedding và truy xuất khi hỏi; đây vẫn là một luồng xử lý, không phải “không dùng dữ liệu cho AI”.
- **Model distribution:** phân phối weights, adapter, model endpoint hoặc output có thể tạo thêm bên nhận và quyền sử dụng mới.

Không thể kết luận một hoạt động hợp lệ chỉ vì nhà cung cấp nói “input không dùng để train”. Cần xem cả logging, human review, abuse monitoring, retention, support access, subprocessor và điều khoản của dịch vụ.

## 10. Quyền sử dụng có điều kiện và thời hạn

Một quyền có thể chỉ có hiệu lực:

- Cho một mục đích xác định.
- Trong thời hạn giấy phép hoặc hợp đồng.
- Tại một quốc gia/vùng lãnh thổ.
- Cho một loại mô hình hoặc nhóm người nhận nhất định.
- Với điều kiện không tái phân phối, không dùng cho quảng cáo hoặc phải ghi công.
- Khi đáp ứng một số yêu cầu bảo vệ, thông báo hoặc phê duyệt.
- Trong khoảng thời gian mà cơ sở xử lý và mục đích vẫn còn phù hợp.

### Ma trận quyền cho pipeline

| Dataset | Training nội bộ | Training thương mại | Evaluation | RAG nội bộ | Công bố dataset |
| --- | --- | --- | --- | --- | --- |
| A – Tài liệu nội bộ đã phê duyệt | Có điều kiện | Cần kiểm tra thêm | Có điều kiện | Có điều kiện | Không mặc định |
| B – Dữ liệu mua theo hợp đồng | Theo hợp đồng | Theo phạm vi hợp đồng | Theo hợp đồng | Cần xác nhận | Chỉ nếu quyền phân phối cho phép |
| C – Nội dung license mở | Theo điều kiện license | Theo điều kiện license | Theo điều kiện license | Theo điều kiện license | Theo điều kiện license |
| D – Ticket khách hàng | Chưa được phép mặc định | Chưa được phép mặc định | Có thể có phạm vi riêng | Chỉ cho xử lý ticket theo quyền | Không mặc định |
| E – Log sản xuất | Cần đánh giá mục đích/căn cứ và giảm dữ liệu | Không mặc định | Có thể dùng test an ninh với giới hạn | Không mặc định | Không |

Bảng chỉ gợi ý cấu trúc đánh giá. “Có điều kiện” không phải phê duyệt; phải ghi rõ điều kiện, người duyệt và bằng chứng. Nếu còn thiếu căn cứ hoặc quyền thiết yếu, trạng thái thích hợp là pending thay vì suy đoán cho phép.

## 11. Dữ liệu cá nhân, dữ liệu nhạy cảm và tái nhận diện

Một dataset có thể không chứa tên nhưng vẫn cho phép nhận diện khi kết hợp với dữ liệu khác. Những trường sau có thể có khả năng liên kết:

- Email băm hoặc số điện thoại đã chuyển dạng.
- ID cookie, ID thiết bị, IP, session ID ổn định.
- Tọa độ, dấu thời gian, lịch sử giao dịch.
- Embedding của giọng nói, khuôn mặt hoặc văn bản có đặc trưng cá nhân.
- Nội dung tự do có tên, trường học, nơi làm việc, sự kiện hiếm hoặc thông tin đời sống riêng.
- Tập thuộc tính hiếm đủ để phân biệt một người trong nhóm nhỏ.

### Pseudonymization khác anonymization

**Pseudonymization (giả danh hóa)** thay định danh trực tiếp bằng mã hoặc tách bảng ánh xạ. Nếu có thể tái liên kết bằng khóa, bảng phụ hoặc nguồn thông tin hợp lý, dữ liệu vẫn có thể là dữ liệu cá nhân theo khuôn khổ áp dụng.

**Anonymization (ẩn danh hóa)** nhằm làm cho cá nhân không còn nhận diện được bằng phương tiện hợp lý trong hoàn cảnh liên quan. Cần đánh giá khả năng tái nhận diện, dữ liệu phụ trợ, chi phí và công nghệ hiện có; không chỉ dựa vào việc bỏ tên.

**Hashing không phải một phép ẩn danh tự động.** Email có không gian giá trị dễ đoán có thể bị dò bằng từ điển nếu không dùng thiết kế thích hợp; và ngay cả khi không đảo ngược được, hash ổn định vẫn có thể liên kết các lần xuất hiện.

### Dữ liệu đã lọc PII vẫn cần provenance

Nếu một pipeline xóa cột email, cần ghi:

- Phiên bản nguồn trước lọc.
- Trường đã loại và quy tắc lọc.
- Bằng chứng kiểm tra các vị trí ẩn khác như URL, nội dung tự do và metadata.
- Phiên bản code/dataset sau lọc.
- Người phê duyệt và mục đích được phép.
- Giới hạn: có thể vẫn còn thông tin suy luận hoặc liên kết.

Không tuyên bố “không còn dữ liệu cá nhân” nếu chỉ kiểm tra vài cột cấu trúc.

## 12. Data lineage: theo dõi từ nguồn tới model artifact

Trong AI/ML, dữ liệu hiếm khi đi thẳng từ nguồn vào model. Nó có thể đi qua staging, làm sạch, gắn nhãn, sampling, feature store, embedding, training shards, checkpoint và kho model.

```mermaid
flowchart TD
    A[Source datasets] --> B[Source manifest / rights review]
    B --> C[Raw staging có kiểm soát]
    C --> D[Cleaning và filtering]
    D --> E[Curated dataset vN]
    E --> F[Labeling / feature engineering]
    F --> G[Training / fine-tuning / evaluation]
    G --> H[Checkpoint và model artifact]
    H --> I[Model registry / deployment]
    E --> J[Vector store / retrieval index]
    J --> K[Inference context]
    I --> K
    B --> L[Retention, rights và deletion rules]
    L --> M[Review / revoke / impact workflow]
```

### Manifest của mỗi lần chạy

Một training run nên có thể trả lời:

- Dataset ID và version nào đã dùng?
- Source ID nào tạo ra từng dataset?
- Quy tắc lọc, chuẩn hóa, deduplicate và gắn nhãn ở phiên bản nào?
- Model/base checkpoint và hyperparameters nào?
- Ai phê duyệt sử dụng dữ liệu, thời điểm và điều kiện nào?
- Có ngoại lệ về quyền hoặc nguồn chưa xác minh không?
- Model artifact, vector store và bản sao nào được tạo ra?
- Chính sách retention/deletion nào áp dụng?

Ví dụ manifest training:

```yaml
training_run:
  run_id: "run-ml-2026-118"
  model_id: "support-assistant-v5"
  base_model: "approved-base-model-v2"
  dataset_versions:
    - dataset_id: "support-docs-v3"
      version: "3.0"
      rights_review_ref: "review-2026-044"
    - dataset_id: "faq-public-v2"
      version: "2.1"
      rights_review_ref: "review-2026-031"
  transformations:
    pipeline_version: "pipeline-2.4.1"
  outputs:
    - "checkpoint-118"
    - "evaluation-report-118"
  approval:
    data_owner: "ML data owner"
    privacy_review: "approved_with_scope"
    legal_review: "completed"
  unresolved_sources: []
```

Mẫu chỉ minh họa metadata quản trị. Không lưu token, nội dung cá nhân thô hoặc bí mật hợp đồng trong manifest mở. Reference phải trỏ đến kho bằng chứng có quyền truy cập.

### Lưu ý về dữ liệu dẫn xuất

Embedding, vector index, feature, label, synthetic record hoặc checkpoint có thể tiếp tục chứa hoặc phản ánh thông tin về cá nhân. Việc chuyển đổi định dạng không tự làm mất nghĩa vụ quản lý nguồn gốc, quyền và retention. Cần đánh giá khả năng truy xuất, suy luận, liên kết và khôi phục thông tin theo cách sử dụng cụ thể.

## 13. Synthetic data và dữ liệu dẫn xuất có thay thế được dữ liệu gốc không?

**Synthetic data (dữ liệu tổng hợp)** được tạo ra bằng quy tắc hoặc mô hình để mô phỏng đặc điểm của dữ liệu nguồn. Nó có thể giảm nhu cầu dùng dữ liệu thật trong phát triển, test và chia sẻ, nhưng không tự động bảo đảm vô danh.

Rủi ro cần đánh giá:

- Mô hình tạo dữ liệu tổng hợp có thể ghi nhớ và tái tạo mẫu hiếm từ dữ liệu huấn luyện.
- Synthetic sample có thể giống một cá nhân thật quá mức.
- Phân phối dữ liệu tổng hợp có thể tiết lộ sự hiện diện hoặc thuộc tính của nhóm nhỏ.
- Dữ liệu dẫn xuất có thể vẫn mang bản quyền, bí mật hoặc hạn chế từ nguồn tùy pháp luật/hợp đồng.
- Quá trình tạo synthetic data cũng xử lý dữ liệu cá nhân và cần được đánh giá.

### Các bước kiểm chứng

1. Xác định nguồn và quyền sử dụng của dữ liệu đầu vào.
2. Mô tả mục đích tạo dữ liệu tổng hợp và người nhận.
3. Đánh giá độ tương tự, dữ liệu hiếm, rủi ro membership inference hoặc memorization khi phù hợp.
4. Kiểm tra khả năng tái nhận diện với dữ liệu phụ trợ hợp lý.
5. Kiểm soát output, lưu giữ và phân phối.
6. Ghi rõ giới hạn đánh giá, không gắn nhãn anonymous khi chưa đủ bằng chứng.

Synthetic data hữu ích để giảm rủi ro, nhưng **không phải lá chắn để bỏ qua quyền đối với nguồn dữ liệu hoặc trách nhiệm của quy trình tạo ra nó**.

## 14. Xử lý yêu cầu của chủ thể dữ liệu trong pipeline AI

Một cá nhân có thể yêu cầu truy cập, chỉnh sửa, xóa, hạn chế hoặc thực hiện quyền khác theo pháp luật áp dụng. Nếu dữ liệu của họ đã đi qua nhiều pipeline, việc xử lý không chỉ là xóa một dòng trong bảng nguồn.

### Những nơi có thể chứa bản sao

- Hệ thống thu thập ban đầu và raw staging.
- Dataset đã chuẩn hóa, bản train/validation/evaluation.
- Feature store, label store, vector database và search index.
- Cache, object storage, export, backup và kho annotation.
- Training shard, checkpoint, adapter, model registry.
- Log, audit trail, telemetry và ticket hỗ trợ.
- Nhà cung cấp AI/ML, labeling service và subprocessor.

Không phải mọi quyền trong mọi khuôn khổ đều được áp dụng giống nhau hoặc luôn dẫn tới xóa toàn bộ artifact. Cần xác minh căn cứ, phạm vi, ngoại lệ và khả năng thực hiện theo pháp luật thực tế.

### Quy trình xử lý có kiểm soát

1. **Xác minh yêu cầu:** nhận diện người yêu cầu bằng phương pháp phù hợp, hạn chế thu thêm dữ liệu.
2. **Xác định phạm vi:** tìm nguồn dữ liệu, bản ghi, mục đích và dataset/model version có liên quan.
3. **Phân loại nghĩa vụ:** xem quyền và ngoại lệ lưu giữ theo luật/hợp đồng.
4. **Ngăn tiếp tục xử lý ngoài phạm vi:** loại bản ghi khỏi pipeline/job tương lai nếu cần và khi được phép.
5. **Xử lý bản sao:** xóa, sửa, khóa hoặc giới hạn dữ liệu tại các hệ thống liên quan theo quyết định.
6. **Đánh giá artifact/model:** xem dữ liệu có đi vào training hay chỉ inference/retrieval; chọn biện pháp có căn cứ.
7. **Phối hợp bên nhận:** gửi yêu cầu và theo dõi xác nhận với vendor/subprocessor.
8. **Kiểm tra và tài liệu hóa:** bằng chứng kết quả, ngoại lệ, giới hạn và ngày hoàn thành.
9. **Phản hồi chủ thể:** thông tin rõ trong phạm vi nghĩa vụ, không tuyên bố xóa toàn bộ nếu chưa chứng minh.

### Training data khác với retrieval data

- Với RAG, dữ liệu có thể được xóa khỏi vector index hoặc kho nguồn và ngừng truy xuất, nhưng các bản sao/backup và log vẫn cần xem xét.
- Với training, dữ liệu có thể ảnh hưởng đến tham số mô hình. Xóa một bản ghi ở dataset hiện tại không chứng minh model đã “quên” thông tin đó.
- Với inference API, input có thể được ghi log hoặc giữ tại nhà cung cấp dù model không được huấn luyện lại.

**Không hứa rằng xóa dữ liệu nguồn đồng nghĩa xóa hoàn toàn ảnh hưởng trong model.** Cần đánh giá biện pháp phù hợp với mô hình và yêu cầu, như loại bỏ khỏi lần huấn luyện sau, retraining, machine unlearning hoặc biện pháp khác có thể kiểm chứng; tính khả thi và yêu cầu áp dụng phải được đánh giá riêng.

## 15. Khi nào cần xóa, loại trừ hoặc huấn luyện lại?

Một quyền sử dụng có thể bị chấm dứt do hết hạn license, thay đổi hợp đồng, rút lựa chọn khi áp dụng, phát hiện nguồn không hợp lệ hoặc yêu cầu hợp lệ của chủ thể. Tổ chức cần có **quy trình xử lý sự kiện mất quyền**.

| Tình huống | Bước cần đánh giá |
| --- | --- |
| License hết hạn | Ngừng hành vi bị giới hạn; xem dataset, output, model artifact theo điều khoản |
| Nhà cung cấp thông báo dữ liệu nguồn có vấn đề | Cách ly dataset/version và các run liên quan; xác minh phạm vi |
| Chủ thể yêu cầu xóa hợp lệ | Tìm dữ liệu nguồn/dẫn xuất và thực hiện theo nghĩa vụ |
| Phát hiện dữ liệu huấn luyện có PII ngoài dự kiến | Dừng sử dụng nguồn/bản ghi liên quan, đánh giá tác động và remediate |
| Điều khoản vendor thay đổi mục đích | Re-review quyền sử dụng, không tự chấp nhận thay đổi |
| Một subprocessor không còn được phê duyệt | Ngừng/điều chỉnh luồng và xử lý dữ liệu đã chuyển |
| Model output tái tạo thông tin nhạy cảm | Điều tra nguồn, đánh giá rò rỉ và biện pháp giảm/loại bỏ |
| Dataset gốc bị thay bằng phiên bản mới | Giữ lineage/version; không overwrite mất dấu dataset đã dùng |

### Retraining và machine unlearning

- **Retraining:** tạo model mới từ dataset đã điều chỉnh/loại trừ. Có thể tốn tài nguyên và không tự chứng minh toàn bộ bản sao/đầu ra cũ đã được xóa.
- **Machine unlearning:** kỹ thuật nhằm làm giảm hoặc loại ảnh hưởng của dữ liệu cụ thể trong model. Hiệu quả phụ thuộc phương pháp, kiến trúc, dữ liệu, tiêu chí và kiểm thử; không nên coi tên kỹ thuật là bảo đảm.
- **Model replacement/withdrawal:** thay model hiện hành hoặc ngừng cung cấp artifact khi không thể chứng minh quyền hoặc kiểm soát cần thiết.
- **Output restriction:** tạm giới hạn tính năng, truy vấn hoặc đường retrieval nếu phát hiện nguy cơ tiết lộ trong lúc điều tra.

Phải giữ lịch sử run, checkpoint và quyết định đủ để truy xuất tác động. Không ghi đè model registry khiến tổ chức mất khả năng biết artifact nào đã dùng dữ liệu có vấn đề.

## 16. Quản lý hạn chế license và nghĩa vụ ghi công

Một số license cho phép dùng dữ liệu với điều kiện cụ thể. Tổ chức phải chuyển điều kiện thành kiểm soát có thể thực thi.

Ví dụ các loại điều kiện có thể xuất hiện (cần đọc license cụ thể, không suy diễn chỉ từ tên):

- Ghi công tác giả/nguồn.
- Giữ nguyên thông báo bản quyền hoặc điều khoản khi phân phối.
- Chia sẻ tác phẩm/phần dẫn xuất theo điều kiện tương ứng.
- Không dùng cho mục đích thương mại.
- Không phân phối lại dataset hoặc bản sao đáng kể.
- Không xóa thông báo hoặc dấu hiệu nguồn gốc.
- Chỉ sử dụng trong phạm vi lãnh thổ/thời hạn hoặc loại dịch vụ nhất định.
- Cấm một số mục đích nhạy cảm hoặc yêu cầu phê duyệt riêng.

### License compatibility

Khi dataset kết hợp từ nhiều nguồn, cần xem các điều kiện có xung đột hay không. Ví dụ một nguồn hạn chế phân phối và nguồn khác yêu cầu chia sẻ dẫn xuất theo điều kiện riêng. Không nên gộp toàn bộ dataset và áp dụng nhãn license dễ nhất.

Một bảng tương thích nội bộ có thể ghi:

| Source | License/version | Commercial use | Redistribution | Attribution | AI training | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| Source A | License X, v1 | Theo điều khoản | Có điều kiện | Có | Cần xác minh phạm vi | Pending |
| Source B | Contract B-17 | Theo hợp đồng | Không mặc định | Theo hợp đồng | Chỉ fine-tune nội bộ | Conditional |
| Source C | Public domain claim | Cần xác minh nguồn/đối tượng | Theo căn cứ xác nhận | Có thể tự nguyện | Cần kiểm tra quyền riêng tư | Review |

Các giá trị trên hoàn toàn minh họa. **AI training không phải lúc nào cũng được nêu riêng trong license**, do đó cần phân tích điều khoản, luật sở hữu trí tuệ và hoàn cảnh cụ thể thay vì tự suy ra cho phép/cấm.

## 17. Kiểm tra chất lượng và tính toàn vẹn của provenance

Quyền sử dụng không chỉ cần được ghi trong tài liệu; phải bảo đảm dataset đang chạy đúng là dataset đã được đánh giá.

### Những kiểm tra kỹ thuật

- Hash hoặc fingerprint của file/snapshot để phát hiện thay đổi ngoài dự kiến.
- Manifest có dataset ID, version, source và transformation.
- Schema và field allowlist; ngăn thêm cột PII ngoài dự kiến.
- Kiểm tra duplicate, record counts, nulls, drift và dữ liệu bị lỗi.
- Kiểm tra tập dữ liệu có trường nhạy cảm trong nội dung tự do, metadata, URL, ảnh và OCR khi có xử lý.
- Đối chiếu pipeline/code version với hồ sơ phê duyệt.
- Kiểm soát quyền đọc/write vào raw dataset, curated dataset và model artifact.
- Audit các lần export hoặc sao chép dataset.
- Kiểm tra bản backup và cơ chế hết hạn/xóa.
- Duy trì liên kết giữa source manifest và training run.

### Dấu hiệu cần cách ly dataset

- Không xác định được nguồn hoặc bên cấp dữ liệu.
- Điều khoản cấp quyền không rõ phạm vi hoặc không có phiên bản lưu.
- Vendor không chứng minh được quyền cấp lại.
- Có dữ liệu cá nhân nhạy cảm ngoài dự kiến.
- Dataset hash/version không khớp với bản đã review.
- License hoặc hợp đồng đã hết hạn hoặc thay đổi.
- Có yêu cầu xóa/thu hồi liên quan chưa được xử lý.
- Xuất hiện bản ghi có vẻ là bí mật, thông tin xác thực hoặc dữ liệu người thứ ba không thuộc mục đích.

Khi cách ly, không xóa bằng chứng provenance cần cho điều tra; hạn chế truy cập và ngăn pipeline tiếp tục sử dụng cho đến khi có quyết định.

## 18. Rủi ro và biện pháp giảm thiểu

| Kịch bản | Tác động có thể có | Kiểm soát đề xuất |
| --- | --- | --- |
| Scraping dữ liệu công khai chứa thông tin cá nhân | Thu thập vượt kỳ vọng, theo dõi hoặc lập hồ sơ | Xác minh điều kiện, giảm thu thập, screening và PIA/DPIA khi phù hợp |
| Vendor không có quyền cấp lại dataset | Sử dụng dữ liệu ngoài phạm vi | Due diligence, bảo đảm hợp đồng và bằng chứng nguồn |
| Dữ liệu khách hàng được dùng lại để train | Mở rộng mục đích, mất kiểm soát | Tách mục đích, kiểm tra căn cứ/điều kiện, giới hạn pipeline |
| Dataset có email/ID ẩn trong log | Liên kết hoặc tái nhận diện | Scan schema/nội dung, redaction và allowlist |
| Không có lineage từ model về dataset | Không thể xác định model bị ảnh hưởng | Dataset versioning và training manifest |
| License hết hạn nhưng job tiếp tục | Tiếp tục sử dụng ngoài quyền | Quyền theo thời hạn, gate trước training và alert hết hạn |
| Subprocessor giữ prompt/dataset | Chia sẻ tiếp ngoài phạm vi | DPA, inventory, retention và test xóa |
| Yêu cầu xóa không thể định vị trong pipeline | Không xử lý được quyền chủ thể | Mapping ID/record provenance có kiểm soát và run lineage |
| Synthetic data ghi nhớ người thật | Tái tạo thông tin cá nhân | Membership/memorization assessment và hạn chế output |
| Model output tiết lộ dữ liệu huấn luyện | Lộ thông tin hoặc nội dung có quyền | Evaluation, red-team có phạm vi, output guardrails và xử lý nguồn |
| Dataset bị thay sau review | Model dùng dữ liệu chưa được đánh giá | Hash, version pinning, access control và re-approval |

Đánh giá cần xem cả **khả năng xảy ra và mức nghiêm trọng đối với cá nhân**, không chỉ tác động pháp lý hoặc chi phí cho tổ chức.

## 19. Vai trò và trách nhiệm trong quản trị dữ liệu AI

| Vai trò | Trách nhiệm |
| --- | --- |
| Data owner | Xác nhận nguồn, mục đích, nhóm dữ liệu và quyền dùng |
| Data steward | Duy trì metadata, provenance, quality, lineage và quy tắc dữ liệu |
| ML/data engineer | Xây pipeline có version, lọc trường, kiểm tra schema và thực thi điều kiện |
| Model owner | Quản lý model run, artifact, giới hạn sử dụng và đánh giá output |
| Privacy/DPO hoặc đầu mối quyền riêng tư | Đánh giá ảnh hưởng, mục đích, quyền chủ thể, minh bạch và DPIA khi phù hợp |
| Legal/IP | Xem xét license, hợp đồng, quyền tác giả, điều kiện chuyển giao và căn cứ pháp lý |
| Security | Kiểm soát IAM, secret, storage, audit, mã hóa và xử lý sự cố |
| Procurement/vendor manager | Due diligence, DPA, subprocessor, gia hạn và offboarding |
| Approver/risk owner | Quyết định phạm vi, điều kiện, rủi ro còn lại và ngoại lệ trong thẩm quyền |

Không nên giao toàn bộ quyền quyết định dataset cho một kỹ sư chỉ vì họ là người tải dữ liệu. Người tạo pipeline có thể xác nhận kỹ thuật, nhưng quyền và mục đích cần được chủ sở hữu dữ liệu, privacy/legal và các vai trò liên quan xem xét theo quy định tổ chức.

## 20. Tích hợp kiểm soát provenance vào pipeline

Một pipeline tốt kiểm tra quyền **trước khi dữ liệu được sử dụng**, không đợi audit sau khi mô hình đã phát hành.

```mermaid
flowchart TD
    A[Đăng ký nguồn/dataset] --> B[Kiểm tra provenance và bằng chứng quyền]
    B --> C{Đủ quyền cho mục đích và phạm vi?}
    C -->|Không rõ hoặc không| D[Quarantine / không đưa vào job]
    C -->|Có| E[Privacy screening và kiểm tra dữ liệu]
    E --> F{PIA/DPIA hoặc phê duyệt bổ sung cần thiết?}
    F -->|Có| G[Hoàn thành review và điều kiện]
    F -->|Không| H[Phê duyệt theo quy trình]
    G --> H
    H --> I[Pin dataset version và pipeline version]
    I --> J[Training/evaluation/inference]
    J --> K[Đăng ký model artifact và lineage]
    K --> L[Monitoring, retention, rights và deletion]
    D --> M[Điều tra/cập nhật bằng chứng]
    M --> B
```

### Pseudocode gate trước training

```text
start_training(run_request):
    dataset = registry.get(run_request.dataset_id, run_request.version)
    assert dataset.source_manifest_is_complete()
    assert dataset.integrity_hash_matches()
    assert dataset.rights_review_status == "approved"
    assert purpose_allowed(dataset.rights, run_request.purpose)
    assert model_use_allowed(dataset.rights, run_request.model_type)
    assert territory_and_recipient_allowed(dataset.rights, run_request.destination)
    assert retention_window_is_valid(dataset.rights)
    assert required_privacy_reviews_are_complete(dataset)
    assert no_unresolved_rights_or_deletion_hold(dataset)
    pin(dataset.version, dataset.hash)
    return launch_training_with_auditable_manifest(run_request, dataset)
```

Đây là mã giả nêu kiểm soát mong muốn, không phải thư viện triển khai. Trạng thái approved phải do quy trình đáng tin cậy cấp; không cho người gửi job tự khai. Các điều kiện cụ thể thay đổi theo nguồn, mục đích và luật áp dụng.

### Kiểm tra tại nhiều ranh giới

- Khi nhận file/API.
- Khi chuyển raw sang curated.
- Khi thêm nguồn/field mới.
- Khi tạo embedding hoặc feature.
- Khi launch training/fine-tuning/evaluation.
- Khi gửi dữ liệu cho cloud/vendor.
- Khi phát hành model hoặc dataset.
- Khi có yêu cầu quyền chủ thể, thay đổi license hoặc sự cố.

Một gate duy nhất lúc upload không đủ nếu dataset bị nối thêm nguồn hoặc thay đổi sau đó.

## 21. Đánh giá tác động quyền riêng tư (PIA/DPIA) cho nguồn và quyền dữ liệu AI

PIA/DPIA có thể cần xem xét khi hoạt động xử lý đạt các tiêu chí pháp lý hoặc có rủi ro đáng kể, chẳng hạn dữ liệu nhạy cảm, quy mô lớn, giám sát có hệ thống, lập hồ sơ hoặc công nghệ/mục đích mới. Điều kiện bắt buộc cụ thể phải được xác định theo luật áp dụng.

### Câu hỏi đánh giá

1. Nguồn có thể xác minh, quyền cấp và mục đích có rõ không?
2. Dữ liệu có được thu thập cho mục đích khác với hoạt động AI hiện tại không?
3. Cá nhân có thể dự đoán dữ liệu của họ sẽ được dùng theo cách này không?
4. Có thể đạt mục đích với dữ liệu tổng hợp, ít định danh hoặc ít chi tiết hơn không?
5. Có thể liên kết dữ liệu với danh tính hoặc suy ra thuộc tính nhạy cảm không?
6. Việc huấn luyện có thể ảnh hưởng đến cá nhân qua phân loại, chấm điểm hoặc quyết định tự động không?
7. Dữ liệu/embedding/checkpoint được chia sẻ tới ai và giữ bao lâu?
8. Có thể thực hiện quyền truy cập, chỉnh sửa, xóa và giới hạn sử dụng không?
9. Có thể truy xuất dữ liệu nào đã góp phần tạo model artifact không?
10. Rủi ro còn lại và các điều kiện phê duyệt là gì?

### Ví dụ mô tả rủi ro

Không nên ghi: “Dữ liệu không hợp pháp”.

Nên mô tả: “Pipeline thu thập hồ sơ công khai có email và chức vụ của cá nhân, sau đó liên kết các bản ghi theo ID ổn định để huấn luyện mô hình dự đoán quan hệ nghề nghiệp. Nếu không xác minh điều kiện sử dụng và mục đích, hoạt động có thể tạo hồ sơ về cá nhân vượt kỳ vọng, làm tăng khả năng tiếp thị không mong muốn hoặc suy luận thông tin nhạy cảm.”

Mô tả cụ thể giúp chọn biện pháp: loại bỏ nguồn, giới hạn mục đích, bỏ ID ổn định, giảm dữ liệu, thay bằng tổng hợp hoặc dừng hoạt động.

### Rủi ro còn lại

Rủi ro còn lại phải dựa trên kiểm soát đã triển khai và kiểm chứng. Một biện pháp “sẽ lọc PII” trong backlog chưa làm giảm rủi ro hiện tại. Nếu vẫn còn khả năng liên kết, tái nhận diện hoặc sử dụng thứ cấp, phải ghi rõ người quyết định, điều kiện, giới hạn và trigger đánh giá lại.

## 22. Mẫu review nguồn dữ liệu

Một form nội bộ có thể dùng cấu trúc sau để hướng dẫn đánh giá. Đây là ví dụ, cần tùy chỉnh theo tổ chức và pháp luật áp dụng.

```yaml
source_review:
  source_id: "SRC-ML-EXAMPLE-018"
  dataset_name: "Product documentation sample"
  owner: "ML data platform"
  source_url_or_reference: "approved-source-reference"
  collection_method: "documented_api"
  collected_at: "2026-11-30"
  dataset_version: "1.2"
  source_provenance:
    provider_identity: "verified"
    chain_of_sources: "documented"
    integrity_hash: "recorded"
  rights:
    license_name: "review_required"
    license_version: "recorded"
    contract_reference: null
    personal_data_processing_basis: "requires_legal_review"
    permitted_purposes:
      - "internal_evaluation"
    prohibited_uses:
      - "public_redistribution"
    expiry_or_review_trigger: "contract_or_terms_change"
  privacy:
    personal_data_present: "unknown"
    sensitive_data_present: "unknown"
    data_subject_groups: []
    screening_status: "pending"
    dpiA_pia_required: "to_be_assessed"
  operations:
    approved_dataset_version: null
    transformations: []
    recipients: []
    retention_rule: "pending"
    deletion_process: "pending"
  decision:
    status: "quarantined_pending_review"
    reviewer_roles:
      - "data_owner"
      - "privacy"
      - "legal_ip"
    unresolved_questions:
      - "Confirm rights for model training"
      - "Confirm personal data scope"
```

Mẫu này minh họa cách quản lý các trường **chưa biết** và tránh gán nhãn được phép khi chưa có bằng chứng. Các giá trị như pending và unknown không phải kết luận tiêu cực; chúng báo rằng pipeline chưa nên tự động sử dụng nguồn cho đến khi người có trách nhiệm đánh giá.

## 23. Checklist trước khi đưa dataset vào AI/ML

**Nguồn và provenance**

- [ ] Xác định được nguồn, pháp nhân/người cung cấp và phương pháp thu thập.
- [ ] Có ngày, phiên bản, phạm vi, hash/manifest và bằng chứng phù hợp.
- [ ] Xác định nguồn phụ, subprocessor và các bên nhận tiếp.
- [ ] Có lineage từ nguồn tới dataset đã biến đổi và model run.
- [ ] Có thể phân biệt bản ghi hoặc nhóm dữ liệu có điều kiện quyền khác nhau.

**Quyền và mục đích**

- [ ] Có căn cứ/điều kiện xử lý dữ liệu cá nhân phù hợp với luật áp dụng.
- [ ] Đã đọc license/hợp đồng và phiên bản tại thời điểm liên quan.
- [ ] Quyền bao phủ đúng mục đích và hoạt động: training, fine-tuning, evaluation, inference, chia sẻ hoặc thương mại hóa.
- [ ] Không suy diễn quyền từ việc dữ liệu công khai hoặc tải được.
- [ ] Điều kiện ghi công, giới hạn lãnh thổ, thời hạn và phân phối được ghi nhận.
- [ ] Sử dụng thứ cấp, huấn luyện mô hình và chia sẻ vendor đã được xem xét riêng.

**Privacy by Design và vòng đời**

- [ ] Đã phân loại dữ liệu cá nhân/nhạy cảm và khả năng tái nhận diện.
- [ ] Đã giảm trường, loại bí mật và dữ liệu không cần.
- [ ] Có minh bạch/cơ chế lựa chọn khi pháp luật và bối cảnh yêu cầu.
- [ ] Có TTL, backup, retention và xóa cho nguồn, dataset, embedding, log và vendor.
- [ ] Có quy trình quyền chủ thể và sự kiện mất quyền sử dụng.
- [ ] PIA/DPIA hoặc screening cần thiết đã được hoàn tất.
- [ ] Model artifact, vector store và training run có thể truy xuất nguồn.

**Phê duyệt và vận hành**

- [ ] Data owner, privacy/legal và các bên liên quan đã review.
- [ ] Bằng chứng và quyết định được lưu có phân quyền.
- [ ] Dataset version/hash được pin trước training.
- [ ] Pipeline từ chối nguồn chưa được phê duyệt hoặc có rights hold.
- [ ] Có trigger đánh giá lại khi license, nguồn, dữ liệu, mục đích hoặc subprocessor thay đổi.
- [ ] Có phương án cách ly, loại trừ, retraining hoặc xử lý model khi phát sinh vấn đề.

## 24. Tình huống thực hành và câu hỏi tự đánh giá

### Tình huống A: Thu thập bài viết công khai để huấn luyện chatbot

Một đội ML scrape hàng triệu bài viết công khai. Metadata chỉ ghi URL và thời điểm crawl; không có license/version, thông tin tác giả, điều khoản sử dụng hoặc sàng lọc dữ liệu cá nhân.

**Cần làm:** tạm cách ly nguồn chưa xác minh; xác định loại trang, license/terms theo nguồn và thời điểm, phương pháp thu thập, dữ liệu cá nhân/nhạy cảm, mục đích training và rủi ro liên kết. Phân nhóm nguồn, không áp dụng một nhãn quyền cho toàn bộ corpus. Đánh giá xem có thể loại nguồn rủi ro cao hoặc chuyển sang nguồn đã được cấp quyền rõ ràng.

### Tình huống B: Khách hàng yêu cầu xóa dữ liệu sau khi fine-tune

Một file hỗ trợ chứa thông tin cá nhân đã được đưa vào dataset và fine-tune model. Chủ thể gửi yêu cầu xóa hợp lệ theo cơ chế áp dụng.

**Cần làm:** xác minh yêu cầu và nghĩa vụ; tìm record qua provenance và lineage; xác định model run/checkpoint đã dùng file; xem các bản sao, embedding, output/log và vendor; cách ly khỏi lần huấn luyện tiếp; chọn xử lý phù hợp cho dữ liệu nguồn và model artifact, có kiểm thử và tài liệu về giới hạn. Không trả lời rằng “đã xóa file nên model chắc chắn quên”.

### Tình huống C: Nhà cung cấp tuyên bố dataset “fully anonymized”

Nhà cung cấp bỏ tên và email nhưng giữ ID ổn định, ngày sinh, mã bưu chính và lịch sử sự kiện.

**Cần làm:** kiểm tra nguy cơ liên kết/tái nhận diện, dữ liệu phụ trợ và độ hiếm của tổ hợp thuộc tính. Xác định đây là giả danh hay đã đạt tiêu chí ẩn danh theo bối cảnh pháp lý. Nếu vẫn liên kết được cá nhân, tiếp tục áp dụng kiểm soát dữ liệu cá nhân và quyền sử dụng tương ứng.

### Tình huống D: License chỉ cho dùng phi thương mại

Nhóm sản phẩm muốn dùng dataset này để xây một dịch vụ AI miễn phí lúc đầu, nhưng sau đó dự định đưa vào gói thuê bao.

**Cần làm:** không suy luận “sản phẩm miễn phí” đồng nghĩa mục đích phi thương mại; kiểm tra chính xác điều khoản, cấu trúc kinh doanh, phân phối và hoạt động dự định, yêu cầu legal/IP xác nhận trước khi mở rộng. Nếu không có quyền phù hợp, thay nguồn hoặc xin quyền mới.

### Câu hỏi tự đánh giá

1. Sự khác nhau giữa “có thể tải xuống”, “có quyền truy cập” và “có quyền dùng để huấn luyện” là gì?
2. Vì sao license nội dung không tự động giải quyết quyền xử lý dữ liệu cá nhân?
3. Một dataset công khai có thể tạo rủi ro quyền riêng tư nào sau khi được kết hợp và lập hồ sơ ở quy mô lớn?
4. Vì sao cần lưu version và hash của dataset trước mỗi training run?
5. Khi một vendor không tiết lộ subprocessor, nên ghi trạng thái review như thế nào?
6. Dữ liệu embedding hoặc synthetic có thể vẫn liên quan đến nguồn cá nhân ra sao?
7. Khác biệt giữa xóa dữ liệu khỏi RAG index và loại bỏ ảnh hưởng dữ liệu khỏi model đã huấn luyện là gì?
8. Vì sao một yêu cầu xóa cần truy xuất lineage tới dataset và model artifact?
9. Những điều kiện nào có thể khiến quyền sử dụng chỉ có hiệu lực trong một thời hạn hoặc một mục đích?
10. Nếu phát hiện dataset có nguồn không rõ sau khi model đã phát hành, những hệ thống và quyết định nào cần được rà soát?

## 25. Kết luận

**Nguồn gốc và quyền sử dụng dữ liệu là nền móng của một quy trình AI/ML có trách nhiệm.** Có dữ liệu trong tay hoặc truy cập được qua Internet không chứng minh tổ chức được quyền thu thập, huấn luyện, chia sẻ hay thương mại hóa. Phải xác định nguồn, bên cung cấp, điều kiện cấp quyền, căn cứ xử lý dữ liệu cá nhân, mục đích, người nhận, thời hạn và giới hạn sử dụng cho từng hoạt động.

Với **Privacy by Design**, hãy duy trì provenance và lineage từ nguồn đến model artifact; chỉ đưa vào pipeline dữ liệu đã được xem xét; giảm dữ liệu cá nhân không cần thiết; quản lý vendor, subprocessor và chuyển dữ liệu; xây quy trình đáp ứng quyền của chủ thể, retention và xóa; đánh giá rủi ro và kiểm chứng bằng bằng chứng. Khi nguồn hoặc quyền chưa rõ, ghi nhận khoảng trống và cách ly dữ liệu cho đến khi có quyết định có trách nhiệm. Đó là cách giúp hệ thống AI/ML có thể giải thích **đã dùng dữ liệu nào, vì sao được dùng và phải xử lý thế nào khi quyền hoặc mục đích thay đổi**.
