# Audit sampling

Lấy mẫu kiểm toán (audit sampling) là việc chọn và kiểm tra một phần tử từ quần thể để thu thập bằng chứng, từ đó hình thành kết luận về đặc điểm của quần thể trong phạm vi và mục tiêu kiểm toán đã xác định. Kiểm toán nội bộ thường sử dụng lấy mẫu khi không cần thiết hoặc không khả thi để kiểm tra mọi giao dịch, tài khoản, thay đổi, lần sao lưu hay hoạt động kiểm soát.

Lấy mẫu giúp sử dụng thời gian và nguồn lực hiệu quả, nhưng kết luận luôn phụ thuộc vào cách xác định quần thể, phương pháp chọn mẫu, cỡ mẫu, tiêu chí kiểm tra và cách đánh giá sai lệch. Một mẫu được chọn từ danh sách thiếu hoặc được lựa chọn theo cách thiên lệch có thể dẫn đến kết luận sai dù từng phần tử trong mẫu được kiểm tra cẩn thận. Vì vậy, kiểm toán viên cần thiết kế mẫu trước khi kiểm tra, ghi lại cơ sở lựa chọn và giải thích giới hạn khi suy rộng kết quả.

Trong kiểm toán quản trị rủi ro và an toàn thông tin, lấy mẫu có thể được dùng để kiểm tra việc phê duyệt quyền truy cập, rà soát tài khoản, xử lý lỗ hổng, thay đổi cấu hình, sao lưu, ứng phó cảnh báo, đánh giá nhà cung cấp hoặc thực hiện các chính sách. Mục tiêu không chỉ là tìm lỗi trong một số trường hợp mà còn đánh giá liệu kiểm soát có vận hành nhất quán trong phạm vi cần kiểm toán hay không.

## Mục tiêu và nguyên tắc của lấy mẫu

Trước khi chọn mẫu, kiểm toán viên cần xác định câu hỏi kiểm toán muốn trả lời. Ví dụ:

- Các yêu cầu cấp quyền đặc quyền trong quý có được phê duyệt đúng thẩm quyền không?
- Các tài khoản thuộc phạm vi có được rà soát theo lịch và thu hồi quyền không còn cần thiết không?
- Các lỗ hổng nghiêm trọng có được xử lý trong thời hạn quy định không?
- Các lần chạy sao lưu thất bại có được phát hiện và khắc phục không?
- Các thay đổi khẩn cấp có được xem xét và phê duyệt hồi cứu theo quy trình không?

Mục tiêu quyết định loại quần thể, đơn vị lấy mẫu, tiêu chí kiểm tra và phương pháp suy rộng. Một cuộc kiểm toán nhằm xác nhận tỷ lệ tuân thủ của toàn bộ giao dịch cần cách thiết kế khác với cuộc kiểm toán nhằm tìm hiểu nguyên nhân của một sự cố cụ thể.

Các nguyên tắc quan trọng:

- **Phù hợp mục tiêu:** mỗi phần tử được chọn phải giúp trả lời câu hỏi kiểm toán.
- **Quần thể đầy đủ:** danh sách dùng để chọn mẫu phải bao phủ đúng phạm vi và thời kỳ.
- **Lựa chọn có căn cứ:** phương pháp chọn mẫu và cỡ mẫu phải dựa trên rủi ro, đặc điểm quần thể và mức đảm bảo cần thiết.
- **Không thiên lệch:** tránh chỉ chọn trường hợp dễ truy cập, có hồ sơ đẹp hoặc do đơn vị được kiểm toán đề xuất.
- **Tiêu chí nhất quán:** cùng một tiêu chí kiểm tra phải được áp dụng cho các phần tử tương đương.
- **Kết luận đúng giới hạn:** mức độ suy rộng phải phù hợp với phương pháp và thiết kế mẫu.
- **Có thể tái lập:** lưu cách xác định quần thể, cách chọn, phần tử được kiểm tra và kết quả.

## Các khái niệm cơ bản

| Khái niệm | Ý nghĩa | Ví dụ trong kiểm toán an toàn thông tin |
|---|---|---|
| Population (quần thể) | Toàn bộ phần tử thuộc phạm vi cần xem xét | Tất cả yêu cầu cấp quyền đặc quyền được xử lý trong quý 2 |
| Sampling frame (khung mẫu) | Danh sách hoặc nguồn dữ liệu thực tế dùng để chọn mẫu | Báo cáo ticket từ hệ thống quản lý dịch vụ |
| Sampling unit (đơn vị lấy mẫu) | Phần tử nhỏ nhất được chọn và kiểm tra | Một yêu cầu cấp quyền hoặc một tài khoản |
| Sample (mẫu) | Các phần tử được chọn từ quần thể | 40 yêu cầu cấp quyền được chọn để kiểm tra |
| Sampling method (phương pháp lấy mẫu) | Quy tắc chọn phần tử vào mẫu | Chọn ngẫu nhiên, hệ thống hoặc theo xét đoán |
| Sampling risk (rủi ro lấy mẫu) | Nguy cơ kết luận từ mẫu khác với kết luận nếu kiểm tra toàn bộ quần thể | Mẫu không phát hiện sai lệch dù quần thể có sai lệch đáng kể |
| Tolerable deviation (tỷ lệ sai lệch có thể chấp nhận) | Mức sai lệch tối đa mà kiểm toán viên vẫn có thể chấp nhận cho mục tiêu kiểm tra | Tỷ lệ yêu cầu cấp quyền thiếu phê duyệt tối đa được xác định trước |

Quần thể và khung mẫu không phải lúc nào cũng giống nhau. Quần thể là phạm vi thực tế cần kiểm toán; khung mẫu là dữ liệu được dùng để đại diện cho phạm vi đó. Nếu hệ thống ticket không ghi nhận các yêu cầu cấp quyền thực hiện ngoài luồng chính thức, khung mẫu có thể thiếu những trường hợp quan trọng.

## Xác định quần thể trước khi lấy mẫu

Quần thể phải được xác định trước khi chọn mẫu. Hồ sơ cần nêu:

1. **Đối tượng:** tài khoản, giao dịch, yêu cầu, thay đổi, tài sản, lần chạy tác vụ hay kỳ rà soát.
2. **Phạm vi tổ chức và công nghệ:** đơn vị, hệ thống, môi trường, địa điểm và nhà cung cấp nào được bao gồm.
3. **Khoảng thời gian:** ngày bắt đầu, ngày kết thúc và trường ngày dùng để xác định phần tử thuộc kỳ.
4. **Tiêu chí đưa vào:** loại trạng thái, giao dịch hoặc đối tượng nào thuộc phạm vi.
5. **Tiêu chí loại trừ:** trường hợp nào không thuộc phạm vi và căn cứ loại trừ.
6. **Nguồn dữ liệu:** hệ thống ghi nhận chính thức, báo cáo hoặc truy vấn được dùng để tạo khung mẫu.
7. **Đơn vị lấy mẫu:** phần tử nào sẽ được chọn và kiểm tra.

Ví dụ, nếu mục tiêu là kiểm tra phê duyệt cấp quyền trong quý, quần thể có thể bao gồm mọi yêu cầu cấp mới, thay đổi và nâng quyền được xử lý trong kỳ. Nếu chỉ lấy các yêu cầu đã hoàn tất thành công, kiểm toán viên có thể bỏ sót yêu cầu bị từ chối, hủy hoặc xử lý ngoại lệ. Cần xác định trạng thái nào thuộc phạm vi theo đúng mục tiêu kiểm toán.

### Kiểm tra tính đầy đủ và chính xác của khung mẫu

Trước khi chọn mẫu, kiểm toán viên nên:

- đối chiếu tổng số phần tử với báo cáo hoặc nguồn độc lập;
- kiểm tra bộ lọc, thời gian, múi giờ và trạng thái trong truy vấn;
- kiểm tra bản ghi trùng, thiếu mã định danh hoặc khoảng thời gian bị khuyết;
- chọn một số bản ghi từ nguồn gốc để đối chiếu với khung mẫu;
- tìm một số trường hợp từ nguồn gốc và xác nhận chúng có mặt trong khung mẫu;
- xác định các giao dịch ngoài hệ thống hoặc quy trình ngoại lệ;
- lưu bản trích xuất, tham số truy vấn và thời điểm tạo danh sách.

Nếu khung mẫu không đầy đủ, việc tăng cỡ mẫu không giải quyết được vấn đề. Kiểm toán viên cần bổ sung nguồn, tái lập quần thể hoặc nêu giới hạn và điều chỉnh phạm vi kết luận. Một mẫu lớn từ một danh sách thiếu vẫn có thể không đại diện cho quần thể thực tế.

## Lấy mẫu thống kê và phi thống kê

Hai cách tiếp cận thường gặp là lấy mẫu thống kê (statistical sampling) và lấy mẫu phi thống kê (non-statistical sampling).

### Lấy mẫu thống kê

Lấy mẫu thống kê sử dụng lý thuyết xác suất để chọn mẫu và đánh giá rủi ro lấy mẫu. Mỗi phần tử trong quần thể cần có cơ hội được chọn được xác định theo thiết kế. Khi các giả định và điều kiện phương pháp được đáp ứng, kiểm toán viên có thể ước lượng đặc điểm quần thể và lượng hóa mức độ không chắc chắn của kết luận.

Các đặc điểm thường có:

- phương pháp chọn mẫu có cơ sở xác suất;
- cỡ mẫu được xác định theo mức tin cậy, sai lệch kỳ vọng, sai lệch có thể chấp nhận và quy mô/đặc điểm quần thể;
- quy tắc đánh giá và suy rộng được xác định trước;
- kết quả được diễn giải cùng giới hạn thống kê và chất lượng dữ liệu.

Lấy mẫu thống kê hữu ích khi cần ước lượng tỷ lệ sai lệch hoặc giá trị sai sót của quần thể với mức rủi ro lấy mẫu được kiểm soát. Nó không tự động làm cho kết quả chính xác nếu quần thể thiếu, tiêu chí kiểm tra sai hoặc bằng chứng không đáng tin cậy.

### Lấy mẫu phi thống kê

Lấy mẫu phi thống kê dựa trên xét đoán chuyên môn và mục tiêu kiểm toán thay vì mô hình xác suất để suy rộng. Kiểm toán viên có thể chọn các trường hợp có rủi ro cao, ngoại lệ, giá trị lớn, hệ thống trọng yếu hoặc tình huống có dấu hiệu bất thường.

Phương pháp này phù hợp khi:

- mục tiêu là tìm hiểu nguyên nhân hoặc kiểm tra tình huống cụ thể;
- quần thể nhỏ và có thể kiểm tra toàn bộ;
- cần tập trung vào các trường hợp có rủi ro cao;
- dữ liệu không đáp ứng giả định của phương pháp thống kê;
- cần kiểm tra bổ sung ngoài mẫu thống kê.

Kết quả phi thống kê không nên được trình bày như một ước lượng xác suất chính xác cho toàn bộ quần thể. Nếu kiểm toán viên chọn các trường hợp rủi ro cao theo xét đoán, kết luận phù hợp là mô tả các trường hợp đã kiểm tra và rủi ro phát hiện, không tự động suy ra tỷ lệ sai lệch chung.

## Các phương pháp chọn mẫu

### Chọn mẫu ngẫu nhiên (random sampling)

Mỗi phần tử có cơ hội được chọn theo cơ chế ngẫu nhiên đã xác định. Có thể dùng bộ sinh số ngẫu nhiên để chọn mã phần tử từ khung mẫu. Cần lưu nguồn dữ liệu, danh sách phần tử, phương pháp tạo số và kết quả chọn để có thể tái lập.

Chọn ngẫu nhiên giúp giảm thiên lệch lựa chọn nhưng không bảo đảm mọi nhóm trọng yếu đều xuất hiện đủ trong một mẫu nhỏ. Nếu quần thể có các nhóm rất khác nhau, có thể cần phân tầng trước khi chọn.

### Chọn mẫu hệ thống (systematic sampling)

Kiểm toán viên chọn một điểm bắt đầu ngẫu nhiên rồi lấy mỗi phần tử thứ k theo khoảng chọn đã xác định. Ví dụ, từ danh sách 1.200 giao dịch cần chọn 60 phần tử, khoảng chọn dự kiến là 20; điểm bắt đầu được chọn ngẫu nhiên trong khoảng đầu tiên.

Phương pháp này dễ thực hiện nhưng cần kiểm tra xem thứ tự danh sách có chu kỳ trùng với khoảng chọn hay không. Nếu mỗi phần tử thứ 20 luôn là giao dịch của cùng một đơn vị hoặc cùng ngày, mẫu có thể bị thiên lệch.

### Chọn mẫu phân tầng (stratified sampling)

Quần thể được chia thành các tầng có đặc điểm tương đối đồng nhất, sau đó chọn mẫu trong từng tầng. Tiêu chí phân tầng có thể là mức đặc quyền, mức độ trọng yếu, đơn vị, loại giao dịch, giá trị, nhà cung cấp hoặc mức rủi ro.

Ví dụ, kiểm toán quyền truy cập có thể chia tài khoản thành tài khoản quản trị, tài khoản dịch vụ và tài khoản người dùng thông thường. Tài khoản quản trị có thể được kiểm tra toàn bộ hoặc lấy mẫu lớn hơn vì tác động tiềm tàng cao. Khi tổng hợp kết quả, cần xem xét quy mô từng tầng và cách thiết kế mẫu để tránh coi các tầng có trọng số như nhau nếu quy mô khác nhau.

### Chọn mẫu theo cụm (cluster sampling)

Quần thể được chia thành các cụm tự nhiên như chi nhánh, phòng ban hoặc nhóm hệ thống; kiểm toán viên chọn một số cụm để kiểm tra. Cách này có thể tiết kiệm chi phí khi phần tử phân tán theo địa điểm, nhưng các phần tử trong cùng cụm có thể giống nhau. Do đó, chọn một số cụm không nhất thiết cung cấp độ bao phủ tương đương với chọn ngẫu nhiên cùng số lượng phần tử trên toàn quần thể.

### Chọn mẫu theo xét đoán và theo rủi ro

Kiểm toán viên chủ động chọn các phần tử có khả năng chứa sai lệch hoặc có hậu quả lớn, như quyền đặc quyền, thay đổi khẩn cấp, lỗ hổng quá hạn hoặc nhà cung cấp trọng yếu. Đây là cách hữu ích để tìm vấn đề, nhưng cần ghi rõ tiêu chí lựa chọn và giới hạn suy rộng.

### Chọn mẫu theo đơn vị tiền tệ (monetary unit sampling)

Với quần thể có giá trị tiền tệ, phương pháp chọn mẫu theo đơn vị tiền tệ (MUS/PPS) lựa chọn các đơn vị tiền tệ trong tổng giá trị để tập trung nhiều hơn vào phần tử có giá trị lớn. Phương pháp có thể hữu ích khi kiểm toán khoản thanh toán hoặc chi phí liên quan đến an toàn thông tin, nhưng không phải lựa chọn mặc định cho kiểm tra kiểm soát nhị phân như “đã phê duyệt/chưa phê duyệt”. Cần sử dụng đúng thiết kế và phương pháp đánh giá kết quả.

## Chọn phương pháp phù hợp

| Phương pháp | Điểm mạnh | Hạn chế và lưu ý |
|---|---|---|
| Ngẫu nhiên | Giảm thiên lệch lựa chọn; phù hợp cho suy rộng thống kê khi thiết kế đúng | Cần khung mẫu đầy đủ và công cụ/quy trình tái lập |
| Hệ thống | Dễ thực hiện, phân bố mẫu theo danh sách | Có thể bị ảnh hưởng bởi chu kỳ hoặc thứ tự dữ liệu |
| Phân tầng | Bảo đảm xem xét các nhóm trọng yếu và khác biệt | Cần xác định tầng hợp lý và tổng hợp đúng trọng số |
| Theo cụm | Giảm chi phí khi đối tượng phân tán | Các phần tử trong cụm có thể tương đồng, làm giảm hiệu quả mẫu |
| Theo xét đoán/rủi ro | Tập trung vào trường hợp trọng yếu hoặc bất thường | Không tự hỗ trợ ước lượng thống kê cho toàn quần thể |
| Theo đơn vị tiền tệ | Tập trung vào giá trị lớn trong quần thể tiền tệ | Không phù hợp với mọi mục tiêu kiểm tra kiểm soát |

Không có phương pháp tốt nhất cho mọi cuộc kiểm toán. Lựa chọn phụ thuộc mục tiêu, quần thể, loại bằng chứng, rủi ro, nguồn lực và mức độ suy rộng cần thiết. Có thể kết hợp mẫu thống kê với kiểm tra mục tiêu theo xét đoán, nhưng cần báo cáo riêng phạm vi và ý nghĩa của từng nhóm kết quả.

## Xác định cỡ mẫu

Cỡ mẫu (sample size) là số phần tử cần kiểm tra. Không nên chọn một con số cố định cho mọi cuộc kiểm toán hoặc chỉ dựa trên thời gian sẵn có. Cỡ mẫu cần được xác định dựa trên mục tiêu, mức rủi ro lấy mẫu có thể chấp nhận, đặc điểm quần thể và phương pháp chọn.

Các yếu tố thường ảnh hưởng:

- **Mức đảm bảo cần có:** mức tin cậy cao hơn thường cần mẫu lớn hơn nếu các yếu tố khác không đổi.
- **Sai lệch kỳ vọng (expected deviation):** tỷ lệ sai lệch dự kiến càng cao, mẫu thường cần lớn hơn để đánh giá.
- **Sai lệch có thể chấp nhận (tolerable deviation):** mức sai lệch tối đa càng thấp, mẫu thường cần lớn hơn.
- **Quy mô quần thể:** có ảnh hưởng đến cỡ mẫu, đặc biệt khi quần thể nhỏ; tuy nhiên, cỡ mẫu không tăng tuyến tính theo quy mô quần thể trong mọi thiết kế.
- **Tính biến động:** quần thể càng không đồng nhất, có thể cần mẫu lớn hơn hoặc phân tầng.
- **Mức độ trọng yếu và rủi ro:** kiểm soát trọng yếu hoặc hậu quả lớn thường cần mức kiểm tra cao hơn.
- **Độ tin cậy của bằng chứng khác:** giám sát liên tục hoặc kiểm tra độc lập khác có thể ảnh hưởng đến phạm vi cần lấy mẫu, nếu chất lượng và phạm vi được xác minh.
- **Phương pháp chọn mẫu:** thiết kế thống kê, phân tầng hoặc theo cụm có yêu cầu cỡ mẫu khác nhau.

Với kiểm tra thuộc tính (attribute testing), kiểm toán viên thường quan tâm tỷ lệ phần tử không đáp ứng một tiêu chí, chẳng hạn yêu cầu cấp quyền thiếu phê duyệt. Cần xác định expected deviation rate, tolerable deviation rate và mức rủi ro lấy mẫu trước khi tính cỡ mẫu bằng phương pháp phù hợp.

Với kiểm tra giá trị (variables/substantive testing), mục tiêu có thể là ước lượng sai sót tiền tệ. Cỡ mẫu cần xem xét giá trị quần thể, biến động, sai sót kỳ vọng, sai sót có thể chấp nhận và rủi ro kiểm toán. Không nên áp dụng công thức của kiểm tra thuộc tính cho mục tiêu ước lượng giá trị.

Nếu không có dữ liệu đủ để ước lượng sai lệch kỳ vọng, kiểm toán viên có thể dùng thông tin từ kỳ trước, kết quả thử nghiệm sơ bộ hoặc phương pháp bảo thủ phù hợp; giả định cần được ghi rõ. Với quần thể nhỏ, có thể kiểm tra toàn bộ nếu chi phí hợp lý và việc đó phù hợp mục tiêu.

## Thực hiện kiểm tra từng phần tử

Trước khi kiểm tra, cần xác định tiêu chí đạt/không đạt và bằng chứng được chấp nhận. Ví dụ với yêu cầu cấp quyền đặc quyền, tiêu chí có thể gồm:

- người yêu cầu được xác định;
- nhu cầu nghiệp vụ và phạm vi quyền được mô tả;
- người phê duyệt có thẩm quyền và phê duyệt trước khi cấp quyền, trừ quy trình khẩn cấp được quy định;
- quyền thực tế khớp với quyền được phê duyệt;
- thời hạn quyền tạm thời được kiểm soát;
- hồ sơ và log được lưu theo yêu cầu.

Mỗi phần tử cần có kết quả kiểm tra, bằng chứng, người thực hiện và ngày kiểm tra. Nếu không thể thu thập bằng chứng, không nên tự động ghi phần tử là đạt. Cần phân loại rõ không có bằng chứng, không thể kiểm tra, ngoại lệ thực tế hoặc phần tử không thuộc phạm vi.

Kiểm toán viên cần tránh thay đổi tiêu chí giữa chừng để phù hợp với kết quả. Nếu phát hiện tiêu chí ban đầu không đúng hoặc không áp dụng được, cần ghi nhận lý do, đánh giá ảnh hưởng đến các phần tử đã kiểm tra và phê duyệt điều chỉnh phương pháp.

## Đánh giá sai lệch và ngoại lệ

Sai lệch (deviation) là trường hợp không đáp ứng tiêu chí kiểm tra. Một ngoại lệ có thể là vi phạm quy trình, bằng chứng không đầy đủ, phê duyệt sai thẩm quyền, kiểm soát thực hiện muộn hoặc kiểm soát không bao phủ đúng đối tượng.

Khi phát hiện sai lệch, cần:

1. xác minh dữ kiện và bằng chứng;
2. xác định tiêu chí nào không được đáp ứng;
3. phân biệt lỗi hồ sơ với lỗi thực hiện kiểm soát;
4. xác định nguyên nhân và phạm vi có thể bị ảnh hưởng;
5. xem xét sai lệch có mang tính hệ thống hay chỉ là trường hợp đơn lẻ;
6. đánh giá ảnh hưởng đến mục tiêu kiểm soát và rủi ro;
7. xem xét mở rộng mẫu hoặc kiểm tra toàn bộ nhóm liên quan;
8. trao đổi với chủ sở hữu và ghi nhận phản hồi;
9. đề xuất khắc phục, người chịu trách nhiệm và thời hạn.

Không phải mọi sai lệch đều có mức độ nghiêm trọng như nhau. Một yêu cầu thiếu chữ ký nhưng có bằng chứng phê duyệt điện tử hợp lệ có thể là vấn đề lưu hồ sơ; một quyền đặc quyền được cấp mà không có phê duyệt có thể là thất bại kiểm soát nghiêm trọng. Cần xem xét bản chất, hậu quả, khả năng lặp lại và các kiểm soát bù trừ.

## Suy rộng kết quả từ mẫu

Với mẫu thống kê, kết quả có thể được dùng để ước lượng tỷ lệ sai lệch hoặc giá trị sai sót của quần thể theo phương pháp đã chọn. Cần trình bày ước lượng cùng mức tin cậy, giới hạn sai số và giả định. Không nên chỉ báo cáo số sai lệch tìm thấy trong mẫu rồi khẳng định đó là tỷ lệ chính xác của toàn bộ quần thể.

Với mẫu phi thống kê, kiểm toán viên có thể đánh giá bản chất và mức độ phổ biến có khả năng của sai lệch dựa trên xét đoán, nhưng không nên trình bày một ước lượng xác suất chính xác nếu thiết kế không hỗ trợ. Có thể mở rộng kiểm tra, kiểm tra các nhóm tương tự hoặc yêu cầu chủ sở hữu thực hiện rà soát toàn bộ để hiểu phạm vi.

Khi suy rộng, cần xem xét:

- mẫu có được chọn đúng theo thiết kế không;
- quần thể có đầy đủ và phù hợp không;
- sai lệch có tập trung trong một tầng hoặc một nhóm không;
- có sai lệch mang tính hệ thống hoặc nguyên nhân chung không;
- các trường hợp không kiểm tra được có ảnh hưởng đến kết luận không;
- bằng chứng bổ sung có làm thay đổi mức tin cậy không.

Một ngoại lệ có thể rất quan trọng dù tỷ lệ thấp nếu liên quan đến tài khoản quản trị, dữ liệu nhạy cảm hoặc nghĩa vụ bắt buộc. Kết luận không nên chỉ dựa vào tỷ lệ; cần xem xét tính chất và tác động của sai lệch.

## Rủi ro lấy mẫu và rủi ro phi lấy mẫu

**Rủi ro lấy mẫu (sampling risk)** là khả năng kết luận từ mẫu khác với kết luận có thể đạt được nếu kiểm tra toàn bộ quần thể. Ví dụ, kiểm soát có tỷ lệ sai lệch đáng kể nhưng mẫu không tình cờ chọn trúng trường hợp sai. Ngược lại, mẫu có thể chứa nhiều ngoại lệ hơn mức phổ biến thực tế.

Trong kiểm toán kiểm soát, hai dạng rủi ro thường được quan tâm:

- **Rủi ro đánh giá quá cao mức tin cậy của kiểm soát:** mẫu cho thấy ít sai lệch và kiểm toán viên kết luận kiểm soát hiệu quả hơn thực tế. Điều này có thể khiến phạm vi kiểm tra bổ sung bị giảm không phù hợp.
- **Rủi ro đánh giá thấp mức tin cậy của kiểm soát:** mẫu có nhiều sai lệch hơn mức thực tế và kiểm toán viên kết luận kiểm soát kém hiệu quả hơn thực tế, dẫn đến công việc bổ sung không cần thiết.

**Rủi ro phi lấy mẫu (non-sampling risk)** phát sinh từ nguyên nhân khác, chẳng hạn hiểu sai tiêu chí, chọn sai quần thể, thực hiện thủ tục không đúng, diễn giải sai bằng chứng hoặc bỏ qua dấu hiệu bất thường. Tăng cỡ mẫu không tự khắc phục được rủi ro phi lấy mẫu. Cần đào tạo, hướng dẫn kiểm tra, giám sát chất lượng, rà soát chéo và quản lý bằng chứng.

## Tài liệu hóa hồ sơ lấy mẫu

Hồ sơ kiểm toán cần cho phép người rà soát độc lập hiểu cách mẫu được thiết kế và kết luận được hình thành. Hồ sơ nên lưu:

- mục tiêu, phạm vi, tiêu chí và thời kỳ kiểm toán;
- mô tả quần thể, đơn vị lấy mẫu và khung mẫu;
- nguồn dữ liệu, truy vấn, bộ lọc và kiểm tra tính đầy đủ;
- phương pháp chọn mẫu và lý do lựa chọn;
- cỡ mẫu, giả định và tham số dùng để xác định cỡ mẫu;
- cách tạo điểm bắt đầu hoặc số ngẫu nhiên nếu áp dụng;
- danh sách phần tử được chọn và các trường hợp thay thế/không kiểm tra được;
- tiêu chí kiểm tra và bằng chứng của từng phần tử;
- sai lệch, phân tích nguyên nhân và kết quả mở rộng mẫu;
- cách suy rộng, giới hạn và kết luận;
- người thực hiện, người rà soát và ngày hoàn thành.

Không nên thay thế phần tử khó kiểm tra bằng phần tử dễ hơn mà không ghi lý do và đánh giá ảnh hưởng. Nếu một phần tử không còn tồn tại hoặc không thể truy xuất, cần xác định đó là vấn đề của quần thể, vấn đề lưu giữ bằng chứng hay trường hợp ngoài phạm vi.

## Ví dụ: lấy mẫu kiểm toán rà soát quyền truy cập

Kiểm toán nội bộ muốn đánh giá việc rà soát quyền truy cập hằng quý đối với các ứng dụng trọng yếu trong sáu tháng. Mục tiêu là xác định chủ sở hữu ứng dụng có xem xét quyền, ghi nhận quyết định và bảo đảm quyền không còn cần thiết được thu hồi hay không.

Nhóm kiểm toán xác định quần thể là tất cả tài khoản đang hoạt động thuộc các ứng dụng trọng yếu tại mỗi kỳ rà soát, cùng các hồ sơ xác nhận của chủ sở hữu. Nhóm lấy danh sách ứng dụng từ CMDB, tài khoản từ IAM và hệ thống ứng dụng, sau đó đối chiếu để tìm tài khoản không xuất hiện trong IAM. Tài khoản quản trị, tài khoản dịch vụ và tài khoản người dùng thông thường được phân tầng.

Nhóm chọn toàn bộ tài khoản quản trị có số lượng nhỏ, sau đó chọn mẫu ngẫu nhiên trong các tầng còn lại. Với mỗi phần tử, kiểm toán viên kiểm tra người sở hữu, quyền thực tế, bằng chứng rà soát, quyết định giữ/thu hồi và thời gian hoàn tất hành động. Một số tài khoản dịch vụ không có chủ sở hữu được phát hiện; một số quyền của nhân viên chuyển vị trí chưa được điều chỉnh.

Nhóm xác minh ngoại lệ, phân tích nguyên nhân và mở rộng kiểm tra các tài khoản cùng ứng dụng. Kết quả cho thấy vấn đề không chỉ là thiếu hồ sơ mà còn có độ trễ trong tích hợp dữ liệu nhân sự với quy trình thu hồi quyền. Báo cáo ghi rõ số ngoại lệ trong mẫu, cách chọn mẫu, nhóm chịu ảnh hưởng, giới hạn suy rộng và khuyến nghị khắc phục. Nếu mẫu được chọn theo phương pháp phi thống kê, báo cáo không trình bày tỷ lệ ngoại lệ như một ước lượng thống kê cho toàn bộ quần thể.

## Những sai lầm thường gặp

- **Chọn mẫu trước khi xác nhận quần thể:** mẫu không bao phủ đúng phạm vi.
- **Dùng mẫu thuận tiện như mẫu đại diện:** các trường hợp dễ tìm có thể không phản ánh toàn bộ quần thể.
- **Không nêu đơn vị lấy mẫu:** nhầm tài khoản, lần rà soát và hồ sơ xác nhận.
- **Chọn cỡ mẫu cố định:** không xét rủi ro, sai lệch kỳ vọng và mức sai lệch có thể chấp nhận.
- **Coi mẫu phi thống kê là mẫu xác suất:** suy rộng tỷ lệ chính xác khi thiết kế không hỗ trợ.
- **Thay phần tử khó kiểm tra mà không ghi nhận:** tạo thiên lệch và làm mất dấu giới hạn bằng chứng.
- **Bỏ qua ngoại lệ nhỏ nhưng nghiêm trọng:** chỉ nhìn tỷ lệ mà không xem quyền, dữ liệu và hậu quả.
- **Tăng mẫu để xử lý mọi vấn đề:** không giải quyết được khung mẫu thiếu hoặc tiêu chí sai.
- **Không đánh giá nguyên nhân:** ghi nhận sai lệch nhưng không xác định phạm vi và khả năng lặp lại.
- **Không lưu cách chọn:** người khác không thể tái lập hoặc rà soát kết luận.

## Tự kiểm tra thiết kế mẫu kiểm toán

Trước khi kết luận, hãy xác nhận mục tiêu và tiêu chí kiểm toán rõ; quần thể, đơn vị lấy mẫu và khoảng thời gian được định nghĩa; khung mẫu có nguồn và đã kiểm tra tính đầy đủ; phương pháp chọn phù hợp với mục tiêu và khả năng suy rộng; cỡ mẫu có căn cứ; các tầng trọng yếu được xem xét; tiêu chí kiểm tra được áp dụng nhất quán; sai lệch được xác minh và đánh giá theo bản chất; rủi ro lấy mẫu và phi lấy mẫu được xem xét; cách suy rộng phù hợp với thiết kế; giới hạn và trường hợp không kiểm tra được được nêu; và hồ sơ đủ để tái lập lựa chọn cùng kết luận. Nếu không thể giải thích một phần tử được chọn như thế nào hoặc vì sao kết quả đại diện cho phạm vi, kết luận kiểm toán cần được giới hạn tương ứng.
