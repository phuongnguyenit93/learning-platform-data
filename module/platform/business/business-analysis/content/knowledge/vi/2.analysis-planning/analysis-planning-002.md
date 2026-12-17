# Đánh giá độ phức tạp, mức bất định và rủi ro phân tích

Một thay đổi có ít màn hình vẫn có thể khó phân tích nếu nhiều bộ phận hiểu khác nhau về quy tắc, dữ liệu nằm ở nhiều hệ thống và chưa có người đủ thẩm quyền xác nhận. Ngược lại, một danh sách yêu cầu dài có thể tương đối dễ tổ chức nếu nội dung quen thuộc, nguồn thông tin rõ và các phần ít phụ thuộc nhau.

Trong chương **Lập kế hoạch phân tích** của module **BUSINESS_ANALYSIS**, đánh giá độ phức tạp, bất định và rủi ro giúp BA lựa chọn việc cần làm trước, mức chi tiết cần có và bằng chứng cần thu. Kết quả phải tác động đến kế hoạch khảo sát, BPMN, DMN, Fit–Gap, đặc tả, nghiệm thu, đối soát SQL và đánh giá sau thay đổi. Một bảng xếp hạng không dẫn đến hành động chỉ tạo thêm thủ tục.

IIBA cũng đưa việc đánh giá độ phức tạp, quy mô và yếu tố rủi ro vào năng lực lập cách tiếp cận phân tích nghiệp vụ. Bài học dưới đây đề xuất cách thực hành bằng tình huống giả lập, không sử dụng một công thức chấm điểm bắt buộc. [Nguồn: IIBA – CCBA Competencies, Plan Business Analysis Approach](https://www.iiba.org/business-analysis-certifications/ccba/ccba/).

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt quy mô, độ phức tạp, mức bất định, rủi ro và vấn đề đã xảy ra.
- Đánh giá những yếu tố làm công việc BA khó hơn bằng bằng chứng cụ thể.
- Chuyển một điều chưa biết thành câu hỏi nghiên cứu hoặc hành động xác minh.
- Viết rủi ro phân tích theo nguyên nhân, sự kiện có thể xảy ra và hậu quả.
- Chọn hành động ứng phó, người theo dõi và điều kiện đánh giá lại.

## 2. Năm khái niệm cần tách rõ

Trong phạm vi bài học, dùng các cách hiểu vận hành sau:

| Khái niệm | Điều cần xem xét | Ví dụ |
|---|---|---|
| Quy mô | Khối lượng hoặc độ rộng công việc. | Bao nhiêu luồng, nhóm người dùng, bộ dữ liệu cần phân tích? |
| Độ phức tạp | Mức độ tương tác, phụ thuộc và khó phối hợp giữa các thành phần. | Một thay đổi trạng thái ảnh hưởng đồng thời đến vận hành, báo cáo và hai hệ thống. |
| Mức bất định | Điều chưa biết, chưa có đủ bằng chứng hoặc có nhiều cách hiểu chưa phân xử. | Chưa rõ ai xác nhận “đủ chứng từ” và dựa trên tiêu chí nào. |
| Rủi ro phân tích | Khả năng một diễn biến làm giảm chất lượng, hiệu quả hoặc tính kịp thời của hoạt động và kết quả BA. | Thiếu đại diện kiểm soát khiến quy tắc được đặc tả sai hoặc thiếu. |
| Vấn đề hiện hữu | Điều đã xảy ra và cần giải quyết. | Hai tài liệu đang ghi hai cách xử lý chứng từ khác nhau. |

Một vấn đề hiện hữu có thể tạo rủi ro cho bước tiếp theo. Ví dụ, “chưa có dữ liệu bắt đầu xử lý” là một thiếu hụt đã xác nhận; rủi ro là nhóm vẫn cam kết báo cáo thời gian chờ rồi phải sửa cách đo hoặc bổ sung dữ liệu muộn.

### 2.1. Có quan hệ nhưng không đồng nghĩa

- Nhiều hệ thống làm tăng số quan hệ cần xem xét, nhưng nếu hợp đồng dữ liệu rõ thì mức bất định có thể thấp.
- Một quy tắc chỉ có hai nhánh có thể ít phức tạp, nhưng vẫn có rủi ro cao nếu chọn sai cấp duyệt gây hậu quả đáng kể.
- Một giao diện mới có thể chưa rõ cách dùng, nhưng có thể tìm hiểu an toàn bằng nguyên mẫu trước khi vận hành.
- Không có bằng chứng về lỗi không đồng nghĩa có bằng chứng hệ thống đang đúng.

Vì vậy, không nên gộp tất cả thành một nhận xét “dự án khó” rồi dùng nó để tăng thời gian dự phòng mà không biết cần xử lý điều gì.

## 3. Đánh giá độ phức tạp theo những mối quan hệ phải hiểu

Bảng dưới đây là khung câu hỏi do bài học đề xuất. Chỉ dùng các chiều liên quan đến phạm vi đang phân tích.

| Chiều đánh giá | Câu hỏi khảo sát | Bằng chứng cần tìm |
|---|---|---|
| Quy trình và ngoại lệ | Có bao nhiêu điểm bàn giao, vòng trả lại, xử lý lại hoặc trường hợp đặc biệt? | Luồng thực tế, nhật ký, ví dụ ngoại lệ và người chịu trách nhiệm. |
| Quy tắc và quyết định | Quy tắc có phụ thuộc nhau không? Thứ tự kiểm tra có ảnh hưởng kết quả không? | Nguồn quy tắc, bảng quyết định, ca biên và xác nhận thẩm quyền. |
| Các bên liên quan | Ai có nhu cầu khác nhau, ai được quyết định và ai thường bị bỏ sót? | Danh sách vai trò, bất đồng và cơ chế ra quyết định. |
| Dữ liệu | Có mã định danh, chất lượng và ý nghĩa dữ liệu thống nhất không? | Từ điển dữ liệu, mẫu dữ liệu, khóa đối chiếu và quy tắc tính. |
| Hệ thống và tích hợp | Trạng thái hoặc dữ liệu đi qua những hệ thống nào? | Sơ đồ bối cảnh, hợp đồng trao đổi, sở hữu dữ liệu và luồng khôi phục. |
| Tổ chức thực hiện | Các nhóm có cùng lịch, khả năng phản hồi và cách làm không? | Lịch tham gia, đầu mối, điểm chờ quyết định và phụ thuộc. |
| Thay đổi cách làm | Người dùng phải thay thao tác hoặc trách nhiệm đến đâu? | Quan sát hiện trạng, phản hồi dùng thử và nhu cầu chuyển đổi. |

Không dùng số lượng đơn thuần thay cho phân tích tương tác. Ba bên liên quan có quyền quyết định chồng lấn có thể khó phối hợp hơn mười người dùng cùng thực hiện một tác vụ ổn định.

### Ví dụ: quy tắc ngắn nhưng thứ tự có ý nghĩa

Với phiếu chi, trước tiên kiểm tra số tiền là số nguyên dương; nếu hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung trước khi chọn cấp; chỉ phiếu hợp lệ và đủ chứng từ mới đi đến trưởng bộ phận dưới 20 triệu đồng hoặc giám đốc từ 20 triệu đồng.

Độ phức tạp không nằm ở số dòng mô tả. Nó nằm ở việc phải giữ nhất quán điều kiện tiếp nhận, trạng thái trả lại, quyết định cấp duyệt, thông báo và dữ liệu đo. Nếu một phần bỏ qua thứ tự, cả luồng có thể cho kết quả sai.

## 4. Đánh giá bất định bằng câu hỏi và mức tin cậy

Một danh sách “chưa rõ” hữu ích cần có hướng giải quyết. Có thể dùng bảng sau:

| Nội dung | Điều đã biết | Điều chưa biết | Cách tìm bằng chứng | Ai xác nhận? |
|---|---|---|---|---|
| Số tiền | Phải là số nguyên dương, đơn vị đồng. | Cách dữ liệu đầu vào được biểu diễn và kiểm tra trên các kênh. | Xem mẫu dữ liệu, thử ca biên. | Chủ quy trình xác nhận nghiệp vụ; kỹ thuật xác nhận cách biểu diễn. |
| Chứng từ | Thiếu thì trả lại trước chọn cấp. | Tiêu chí đầy đủ và người có quyền xác nhận. | Workshop trên hồ sơ mẫu. | Người sở hữu quy tắc và đơn vị kiểm tra. |
| Cấp duyệt | Dưới 20 triệu và từ 20 triệu có hai cấp khác nhau. | Có cơ chế thay người hoặc ủy quyền trong phạm vi này không? | Xác nhận phạm vi và nguồn quy định. | Người có thẩm quyền. |
| Thời gian chờ | Cần đo sau thay đổi. | Có lưu thời điểm bắt đầu xử lý không? | Kiểm tra dữ liệu và nhật ký thực tế. | Vận hành, kỹ thuật và người sở hữu chỉ số. |

Không được tự thêm quy tắc ủy quyền khi chưa có dữ kiện. Câu hỏi đó giúp làm rõ phạm vi; không làm thay đổi ngưỡng hay thứ tự kiểm tra đã được cung cấp.

### 4.1. Có thể dùng mức định tính, nhưng phải có căn cứ

Một quy ước học tập đơn giản:

- **Đã đủ căn cứ cho quyết định hiện tại:** có nguồn phù hợp, người có thẩm quyền xác nhận và ví dụ kiểm tra nhất quán.
- **Còn điều kiện cần xác minh:** có cách hiểu sơ bộ nhưng thiếu một phần dữ liệu hoặc xác nhận.
- **Chưa đủ căn cứ:** có cách hiểu mâu thuẫn hoặc thiếu thông tin ảnh hưởng trực tiếp đến quyết định.

Mức này áp dụng cho từng nội dung và từng quyết định. Một quy tắc có thể đủ rõ để mô hình hóa nhưng chưa đủ dữ liệu để tự động kiểm tra toàn bộ. Không suy từ “đã xác nhận quy tắc” thành “đã chứng minh giải pháp vận hành đúng”.

### 4.2. Phân biệt hai kiểu thiếu hiểu biết

Có điều chưa rõ vì chưa hỏi đúng người; có điều chỉ rõ hơn khi dùng thử hoặc quan sát dữ liệu thật. Cách xử lý cần khác nhau:

- Chưa rõ quyền quyết định: xác minh phân công và cơ chế quản trị.
- Chưa rõ người dùng có hiểu thông báo: thử nhiệm vụ trên nguyên mẫu.
- Chưa rõ dữ liệu có đầy đủ: kiểm tra mẫu, phạm vi và nhật ký.
- Chưa rõ xử lý API đến muộn: thống nhất quy tắc trạng thái rồi dùng bộ sự kiện thử để kiểm chứng.

Viết thêm tài liệu trên cùng một giả định không tự làm giảm bất định.

## 5. Viết rủi ro phân tích có thể hành động

Một cấu trúc hữu ích là:

```text
Do [nguyên nhân hoặc điều kiện], có khả năng [sự kiện],
dẫn đến [hậu quả đối với công việc hoặc kết quả BA].
```

Ví dụ: “Do chưa có đại diện kiểm tra chứng từ tham gia, có khả năng nhóm diễn đạt thiếu tiêu chí đầy đủ, dẫn đến phải sửa luồng và tiêu chí nghiệm thu sau khi đã phát triển.”

So với “rủi ro thiếu yêu cầu”, câu trên chỉ rõ nguồn phát sinh và hành động có thể làm: bổ sung đúng người, phân tích hồ sơ mẫu và xác nhận tiêu chí trước khi xây phần liên quan.

### 5.1. Phân biệt nguyên nhân, rủi ro và hậu quả

| Thành phần | Ví dụ |
|---|---|
| Nguyên nhân đã quan sát | Hai nhóm dùng khác nghĩa của trạng thái “đã nhận”. |
| Sự kiện có thể xảy ra | Yêu cầu tích hợp dùng một nghĩa trong khi bên đối tác dùng nghĩa khác. |
| Hậu quả | Kiểm thử thất bại hoặc trạng thái vận đơn bị diễn giải sai. |
| Hành động giảm khả năng | Thống nhất nghĩa trạng thái và dùng cùng bộ ví dụ trao đổi. |
| Hành động khi xảy ra | Tạm dừng cập nhật phần bị ảnh hưởng, đối soát và khôi phục theo trách nhiệm đã định. |

Nếu lỗi đã xuất hiện, cần quản lý việc xử lý lỗi như vấn đề hiện hữu. Vẫn có thể ghi rủi ro lặp lại hoặc lan sang dữ liệu khác.

### 5.2. Đánh giá khả năng và tác động

Có thể thảo luận định tính:

- **Khả năng:** đã từng xảy ra trong điều kiện tương tự chưa, nguyên nhân còn tồn tại không, biện pháp hiện có đã được kiểm chứng chưa?
- **Tác động:** nếu xảy ra, phải sửa những gì, chậm quyết định nào, ảnh hưởng đến dữ liệu hoặc giá trị ra sao, có dễ khôi phục không?

Nếu chưa có dữ liệu đủ để ước lượng xác suất, hãy ghi rõ. Không tự đưa ra “70% khả năng xảy ra” chỉ vì cảm thấy rất có thể.

Điểm tổng, nếu tổ chức sử dụng, chỉ là công cụ sắp thứ tự theo quy ước. Một điều kiện bắt buộc chưa được giải quyết không được bù bằng nhiều điểm thuận lợi khác. Cần xem riêng những rủi ro có hậu quả không chấp nhận được trong bối cảnh đó.

## 6. Sổ rủi ro phân tích tối thiểu

Một mục rủi ro nên cho biết:

| Trường | Mục đích |
|---|---|
| Mã và mô tả | Nhận diện, theo dõi và phân biệt với vấn đề khác. |
| Nguồn bằng chứng | Tránh đánh giá chỉ theo cảm giác. |
| Khả năng, tác động và căn cứ | Giúp thống nhất mức ưu tiên. |
| Hành động và đầu ra cần có | Chuyển đánh giá thành việc thực hiện. |
| Người theo dõi và người quyết định | Phân biệt điều phối với quyền chấp nhận rủi ro. |
| Mốc cần xử lý | Gắn với quyết định hoặc phần việc bị ảnh hưởng. |
| Dấu hiệu cảnh báo | Cho biết khi nào cần kích hoạt ứng phó hoặc nâng mức. |
| Trạng thái và đánh giá còn lại | Xác nhận sau hành động còn điều gì chưa được xử lý. |

“Đã gửi email hỏi” là trạng thái hành động, chưa phải bằng chứng rủi ro đã giảm. Phải xem câu trả lời có đủ thẩm quyền, đủ rõ và được dùng nhất quán hay chưa.

BA có thể duy trì sổ và điều phối xử lý, nhưng người sở hữu quy trình, dữ liệu hoặc hệ thống phải tham gia quyết định phần thuộc trách nhiệm của họ. Không mặc định BA là người được chấp nhận mọi hậu quả kinh doanh.

## 7. Tình huống chính: lập kế hoạch phân tích phiếu chi

### 7.1. Dữ kiện bắt buộc

Doanh nghiệp muốn đo thời gian chờ và tỷ lệ sai cấp. Quy tắc áp dụng:

1. Kiểm tra số tiền là **số nguyên dương**, theo đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Nếu số tiền hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.

Các quy tắc này đã được cung cấp, không phải giả định có thể tự thay trong lúc lập kế hoạch.

### 7.2. Điều kiện giả lập bổ sung để thực hành đánh giá

Chỉ trong bài tập này, giả sử:

- Người lập phiếu và người kiểm tra chưa thống nhất tiêu chí “đủ chứng từ”.
- Cấp duyệt thực tế có lưu trong dữ liệu, nhưng chưa kiểm tra độ đầy đủ.
- Hệ thống có thời điểm gửi phiếu, chưa xác minh có thời điểm vào hàng chờ và bắt đầu xử lý.
- Nhóm có thể tổ chức một buổi làm việc với chủ quy trình và một buổi kiểm tra dữ liệu cùng kỹ thuật.

Chưa có số lượng phiếu, mức sai cấp hiện tại hoặc thời gian chờ hiện tại. Không suy ra một đường cơ sở từ các điều kiện trên.

### 7.3. Sổ rủi ro khởi đầu minh họa

| Mã | Rủi ro và căn cứ | Hành động ưu tiên | Đầu mối và điểm kiểm tra |
|---|---|---|---|
| R01 | Tiêu chí chứng từ chưa thống nhất có thể dẫn đến mô hình tiếp nhận sai và phải sửa muộn. | Làm việc trên mẫu hồ sơ, xác nhận tiêu chí và người kiểm tra. | BA điều phối, chủ quy trình quyết định; trước khi chốt phần kiểm tra chứng từ. |
| R02 | Chưa xác minh dấu thời gian có thể khiến nhóm cam kết chỉ số chờ không tính được. | Kiểm tra cấu trúc và mẫu dữ liệu, lập yêu cầu ghi sự kiện nếu thiếu. | Kỹ thuật và dữ liệu kiểm tra, chủ quy trình xác nhận ý nghĩa đo; trước khi chốt yêu cầu báo cáo. |
| R03 | Ca đúng 20 triệu đồng dễ bị diễn đạt thành “trên 20 triệu”, dẫn đến thiếu hoặc sai cấp ở mốc. | Bảng quyết định và ca kiểm thử dưới mốc, đúng mốc. | BA soạn, nghiệp vụ xác nhận, kiểm thử đối chiếu; trước phát triển và nghiệm thu. |
| R04 | Dữ liệu cấp thực tế thiếu có thể làm tỷ lệ sai cấp thấp giả tạo nếu loại bỏ bản ghi không đánh giá được. | Kiểm tra độ đầy đủ, báo riêng phần không đánh giá được. | Nhóm dữ liệu và chủ chỉ số; trước kết luận hiện trạng hoặc trước–sau. |

Không thể xếp mức xác suất chính xác của bốn rủi ro từ dữ kiện đã cho. Có thể ưu tiên R01 và R02 cho hai buổi làm việc vì chúng đang chặn quyết định quan trọng. R03 được xử lý song song bằng một bộ ca nhỏ có chi phí thấp. R04 cần nằm trong nội dung kiểm tra dữ liệu.

## 8. Chuyển đánh giá thành kế hoạch phân tích

Kế hoạch cần thay đổi ở những điểm cụ thể:

| Phát hiện | Điều chỉnh hoạt động BA |
|---|---|
| Quy tắc chứng từ có nhiều cách hiểu | Ưu tiên đúng người, hồ sơ mẫu và quyết định xác nhận; chưa tự động hóa trên một tiêu chí chưa chốt. |
| Thứ tự kiểm tra ảnh hưởng định tuyến | Dùng luồng BPMN hoặc bảng quyết định đủ rõ; kiểm tra cả việc chưa chọn cấp khi thiếu điều kiện. |
| Dữ liệu đo chưa chắc có | Đưa kiểm tra dữ liệu lên sớm; ghi yêu cầu quan sát thay vì để đến cuối mới làm báo cáo. |
| Người quyết định ít thời gian | Chuẩn bị câu hỏi và lựa chọn trước buổi làm việc; tập trung vào điểm cần quyết định. |
| Phụ thuộc nhiều hệ thống | Làm rõ hợp đồng thông tin, đầu mối, ví dụ và cách khôi phục trước kiểm thử tích hợp. |
| Người dùng khó hình dung thao tác | Dùng nguyên mẫu hoặc mô phỏng nhiệm vụ và ghi phản hồi có cấu trúc. |

Một kế hoạch có thể kết hợp xác nhận sớm phần quy tắc với các vòng dùng thử giao diện. Việc chọn cách làm phải xuất phát từ phát hiện cụ thể. Không mặc định phức tạp cao luôn cần thêm tài liệu hoặc luôn cần rút ngắn vòng làm việc.

### 8.1. Khi chưa thể ước lượng chắc chắn

Có thể tách phần đã biết với phần cần khám phá. Ví dụ: lập bảng quyết định cho số tiền và cấp duyệt có đầu vào rõ; phân tích chứng từ cần một buổi xác nhận trước khi ước lượng phần tự động hóa chi tiết.

Nếu dùng khoảng ước lượng, phải nêu giả định và điều kiện cập nhật. Thêm một tỷ lệ dự phòng vào mọi việc không thay thế được hành động xử lý nguồn bất định.

## 9. Rủi ro làm sai ý nghĩa chỉ số

Cần thống nhất định nghĩa trước khi đo:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý duyệt − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp ở lần định tuyến đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần xác định tính theo giờ liên tục hay giờ làm việc, cách xử lý lượt gửi lại và cách báo cáo phiếu còn chờ. Phiếu thiếu điều kiện nhưng vẫn vào hàng chờ là vi phạm điều kiện tiếp nhận, cần theo dõi riêng.

Rủi ro thường gặp là dùng thời điểm quyết định cuối thay cho bắt đầu xử lý, hoặc chỉ xem phiếu đã xong rồi bỏ qua phiếu còn chờ lâu. Một rủi ro khác là bản ghi thiếu cấp thực tế bị bỏ khỏi báo cáo mà không nêu giới hạn. BA cần thiết kế cách đối chiếu và cách công bố phần dữ liệu chưa đánh giá được.

Chỉ số chưa đo được không đồng nghĩa quy trình đang tốt hay xấu. Đó là giới hạn bằng chứng cần giải quyết hoặc công bố.

## 10. Nhận diện rủi ro trong các tình huống khác

### 10.1. Hoàn tiền và yêu cầu gửi trùng

Đơn hàng 900.000 đồng có hai lần hoàn 300.000 đồng và 200.000 đồng; yêu cầu thứ hai gửi trùng. Bất định cần xử lý là cách nhận diện một yêu cầu và bản gửi lại của cùng yêu cầu, không phải phép cộng số tiền.

Rủi ro phân tích: nếu đặc tả chỉ mô tả luồng gửi một lần, nhóm có thể bỏ sót hành vi khi nhận trùng. Cần làm rõ mã nhận diện, kết quả mong đợi và ca đối soát. Nếu hai lần hoàn hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn lại 400.000 đồng.

### 10.2. Fit–Gap và lựa chọn nhà cung cấp

Bài Fit–Gap so sánh hai phương án CRM; rủi ro là đánh giá “đáp ứng” dựa trên lời mô tả mà chưa kiểm tra tình huống cần thiết.

Bài lựa chọn nhà cung cấp có ba hồ sơ độc lập với bài Fit–Gap. Cần loại bên chưa chứng minh đủ điều kiện trước chấm điểm. Rủi ro là dùng tổng điểm để che việc thiếu bằng chứng điều kiện bắt buộc. Cách ứng phó là tách cổng xét điều kiện với bước chấm và ghi rõ căn cứ của từng kết luận.

### 10.3. API giao hàng

Sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Cần đối chiếu theo mã vận đơn và mã sự kiện. Độ phức tạp nằm ở quan hệ giữa trạng thái, sự kiện, các hệ thống và cách khôi phục. Bất định có thể nằm ở nguồn kỳ vọng và trách nhiệm từng bên.

Rủi ro phân tích: nếu chỉ mô tả chuỗi sự kiện thuận, nhóm có thể coi sự kiện đến cuối là trạng thái đúng hoặc đếm bản gửi lại như sự kiện mới. Cần bộ ví dụ có bất thường, nguồn đối chiếu và người xác nhận quy tắc xử lý. Muốn kết luận thất lạc phải có căn cứ về sự kiện kỳ vọng và thời hạn chờ đã thống nhất, không chỉ vì chưa thấy một bản ghi tại thời điểm kiểm tra.

## 11. Bài thực hành: đánh giá rồi chọn việc làm trước

### 11.1. Đề bài

Dùng quy tắc và điều kiện giả lập mục 7. Có sáu phiếu để thảo luận:

| Phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| A01 | -1 | Đủ |
| A02 | 19.999.999 | Đủ |
| A03 | 20.000.000 | Đủ |
| A04 | 25.000.000 | Thiếu |
| A05 | 20.000.000,5 | Đủ |
| A06 | 8.000.000 | Thiếu |

Dấu chấm phân tách hàng nghìn; dấu phẩy biểu thị phần thập phân. A05 không phải số tiền nguyên.

Thực hiện trước khi xem tự đối chiếu:

1. Nêu hai yếu tố phức tạp và hai điều bất định từ tình huống; không gọi chúng chung là “rủi ro cao”.
2. Viết ba rủi ro theo nguyên nhân – sự kiện – hậu quả; với mỗi rủi ro, đề xuất hành động và người cần quyết định.
3. Chọn nội dung cho hai buổi làm việc đang có; giải thích việc nào có thể làm song song.
4. Xác định kết quả đúng của sáu phiếu và chọn những ca có giá trị kiểm chứng cao.
5. Nêu bằng chứng cần có để giảm hoặc đóng R01, R02; tránh dùng “đã họp” làm điều kiện duy nhất.

### 11.2. Tự đối chiếu

Hai yếu tố phức tạp có thể là quan hệ giữa điều kiện tiếp nhận với chọn cấp và sự phối hợp giữa người gửi, kiểm tra, người duyệt, kỹ thuật, dữ liệu. Hai bất định rõ là tiêu chí đủ chứng từ và khả năng có đủ dấu thời gian đo.

Buổi với chủ quy trình nên tập trung tiêu chí chứng từ, quyền xác nhận và các điểm nghiệp vụ chưa rõ. Buổi kỹ thuật và dữ liệu nên kiểm tra dấu thời gian, cấp thực tế và độ đầy đủ. Có thể đồng thời soạn bảng quyết định cho những quy tắc đã biết và chuẩn bị ca biên, nhưng phải ghi phần tiêu chí chứng từ còn chờ xác nhận.

| Phiếu | Kết quả đúng | Điều được kiểm chứng |
|---|---|---|
| A01 | Không hợp lệ; chưa chọn cấp duyệt. | Số tiền phải dương. |
| A02 | Chuyển trưởng bộ phận. | Sát dưới mốc 20 triệu đồng. |
| A03 | Chuyển giám đốc. | Đúng mốc từ 20 triệu đồng. |
| A04 | Trả lại bổ sung; chưa chọn cấp duyệt. | Thiếu chứng từ được xử lý trước chọn cấp. |
| A05 | Không hợp lệ; chưa chọn cấp duyệt. | Số tiền phải nguyên. |
| A06 | Trả lại bổ sung; chưa chọn cấp duyệt. | Quy tắc chứng từ áp dụng cả dưới ngưỡng. |

A02 và A03 giúp kiểm tra ranh giới. A04 phát hiện cách triển khai kiểm tra ngưỡng trước chứng từ. A01 và A05 kiểm tra hai kiểu vi phạm điều kiện số tiền. Các ca này bổ sung cho nhau; một ca thành công không thay thế toàn bộ các ca còn lại.

R01 chỉ được giảm hoặc đóng theo tiêu chí đã thống nhất khi có quy tắc chứng từ được đúng thẩm quyền xác nhận, ví dụ được xử lý nhất quán và nội dung đã cập nhật vào mô hình liên quan. R02 cần bằng chứng về dữ liệu thực tế và định nghĩa đo khả thi. Nếu thiếu sự kiện, việc ghi nhận yêu cầu bổ sung mới là hành động tiếp theo, chưa chứng minh dữ liệu đã có.

Sau ứng phó vẫn có thể còn giới hạn: mẫu dữ liệu chưa đại diện đủ ngoại lệ hoặc quy tắc mới chưa được kiểm chứng khi vận hành. Phần còn lại cần được ghi nhận cùng người chấp nhận hoặc kế hoạch kiểm tra tiếp.

## 12. Khi nào đánh giá lại?

Đánh giá ban đầu là một bức tranh tại thời điểm có thông tin. Cần xem lại khi:

- Phát hiện quy tắc hoặc nguồn dữ liệu mâu thuẫn.
- Bổ sung hệ thống, bên liên quan hoặc phạm vi mới.
- Người có quyền xác nhận không tham gia theo kế hoạch.
- Dùng thử hoặc đối soát bác bỏ giả định quan trọng.
- Hành động ứng phó không tạo được bằng chứng mong đợi.
- Điều kiện vận hành hoặc cách đo thay đổi.

Mỗi lần cập nhật cần chỉ ra điều gì thay đổi, bằng chứng mới là gì và kế hoạch chịu tác động ra sao. Trong hồ sơ năng lực BA, một ví dụ nhận diện đúng bất định, tổ chức việc xác minh và điều chỉnh kế hoạch có thể thể hiện năng lực phân tích tốt hơn một sổ rủi ro dài nhưng không được sử dụng.