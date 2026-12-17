# Xác định phạm vi và rủi ro cho kiểm thử chấp nhận của người dùng (UAT)

Một đợt UAT có thể thực hiện nhiều ca nhưng vẫn bỏ sót công việc quan trọng: người lập không biết bổ sung chứng từ ở đâu, phiếu đúng ngưỡng tiền đi sai cấp hoặc một nhóm người dùng không thể tiếp cận phiếu thuộc trách nhiệm. Nếu chỉ đưa mọi tính năng vào một danh sách rồi chia đều thời gian, nhóm dễ có báo cáo nhiều ca đạt nhưng chưa đủ cơ sở quyết định sử dụng thay đổi.

Xác định phạm vi UAT là làm rõ **nhóm người dùng nào cần chấp nhận kết quả gì, với dữ liệu, quy trình và điều kiện nào**. Phân tích rủi ro giúp chọn mức bao phủ và thứ tự kiểm chứng dựa trên hậu quả nếu kết quả sai hoặc công việc không hoàn thành. Hai hoạt động này phải đi cùng nhau trước khi chốt người tham gia, môi trường, dữ liệu và lịch thực hiện.

Bài học thuộc chương **Nghiệm thu và chuyển đổi** của BUSINESS_ANALYSIS. Nội dung nối nhu cầu, mô hình quy trình/quy tắc và đặc tả với bằng chứng nghiệm thu, trách nhiệm quyết định và chuẩn bị chuyển đổi. Mọi tên nhóm, mã, mức ưu tiên, phân công và dữ liệu bổ sung dưới đây đều là **giả lập phục vụ học tập**; không phản ánh một đợt UAT, kiểm thử hoặc phê duyệt đã diễn ra trong thực tế.

## 1. UAT cần trả lời câu hỏi gì?

UAT, hay kiểm thử chấp nhận của người dùng, cung cấp bằng chứng để những người có trách nhiệm đánh giá giải pháp có hỗ trợ công việc và đáp ứng yêu cầu chấp nhận trong phạm vi đã xác định hay không. Người dùng đại diện thực hiện tác vụ và đánh giá kết quả theo tiêu chí có căn cứ; BA, kiểm thử, kỹ thuật và vận hành hỗ trợ chuẩn bị, quan sát, phân tích và xử lý vấn đề.

UAT không chỉ là hỏi người dùng có thích giao diện hoặc yêu cầu họ xác nhận sản phẩm “không còn lỗi”. Một phiên có ích phải cho biết tác vụ nào đã được thực hiện, với vai trò và dữ liệu nào, kết quả ra sao và phần chưa có đủ bằng chứng.

| Loại bằng chứng | Câu hỏi chính | Quan hệ với UAT |
|---|---|---|
| Kiểm tra thành phần/chức năng | Một cơ chế hoặc hành vi có thực hiện đúng đặc tả trong các ca đã thử không? | Là đầu vào để biết chất lượng và giới hạn trước UAT |
| Kiểm chứng tích hợp | Các hệ thống có trao đổi và áp dụng dữ liệu đúng nghĩa không? | UAT sử dụng kết quả và có thể kiểm tra hành trình liên quan; không mặc định thay toàn bộ phép thử tích hợp |
| Kiểm chứng chất lượng | Hiệu năng, quyền, phục hồi hoặc thuộc tính khác đạt trong điều kiện nào? | Cần bằng chứng chuyên môn cho phần thuộc phạm vi chấp nhận |
| UAT | Người dùng có hoàn thành công việc và nhận kết quả phù hợp trong phạm vi chấp nhận không? | Tập trung vào tác vụ, quy tắc, dữ liệu, phản hồi và hậu quả nghiệp vụ |
| Quyết định đưa vào sử dụng | Có đủ điều kiện thực hiện thay đổi trong phạm vi nào không? | Dùng bằng chứng UAT cùng các đầu vào chuyển đổi/vận hành và đúng thẩm quyền |

Các loại hoạt động có thể giao nhau. Một ca UAT chọn cấp sai vừa phát hiện lỗi chức năng vừa ảnh hưởng chấp nhận nghiệp vụ. Không cần tranh luận để chuyển lỗi sang đội khác rồi bỏ qua tác động; cần ghi đúng người xử lý và bằng chứng kiểm chứng lại.

Kết thúc UAT hoặc tất cả ca trong một danh sách đều đạt chưa tự tạo quyền đưa vào sử dụng. Quyền quyết định, điều kiện chuyển đổi, hỗ trợ và các rủi ro còn lại phải được xác định theo cơ chế quản trị thực tế.

## 2. Kết quả cần có sau khi xác định phạm vi và rủi ro

Một bộ hồ sơ đủ để chuẩn bị UAT nên chỉ ra:

- Mục tiêu chấp nhận và phiên bản thay đổi đang xét.
- Công việc, vai trò, đơn vị, dữ liệu, kênh và trạng thái thuộc phạm vi.
- Quy tắc/tiêu chí bắt buộc, các điểm chưa rõ và bằng chứng đầu vào cần có.
- Rủi ro, căn cứ ưu tiên và các tình huống được chọn để kiểm chứng.
- Phần chưa kiểm tra trong UAT, lý do và nguồn bằng chứng hoặc quyết định xử lý tương ứng.
- Người dùng đại diện, người cung cấp dữ liệu/môi trường, người xử lý vấn đề và người có quyền chấp nhận.
- Điều kiện bắt đầu, điều kiện kết thúc và cách ghi phần chưa đạt/chưa đủ bằng chứng.

Hồ sơ không cần dài bằng mọi tài liệu dự án cộng lại. Nó phải giúp một người ngoài cuộc họp biết nhóm sẽ kiểm chứng điều gì, vì sao đủ cho quyết định đang cần và phần nào vẫn còn rủi ro chưa được giải quyết.

## 3. Tình huống xuyên suốt: nghiệm thu quy trình duyệt phiếu

### 3.1. Dữ kiện nghiệp vụ bắt buộc

Tình huống sử dụng đồng Việt Nam, với thứ tự:

1. Kiểm tra số tiền là **số nguyên dương**. Không tự làm tròn số thập phân để biến thành hợp lệ.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với phiếu có số tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn cấp trưởng bộ phận; từ 20.000.000 đồng chọn cấp giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp chưa phải ghi nhận quyết định đã duyệt. Chọn đúng cấp cũng chưa chứng minh một cá nhân cụ thể được quyền thực hiện. Danh tính, phạm vi đơn vị và ủy quyền nếu cần phải có quy tắc riêng được người có thẩm quyền xác nhận; bài không tự bổ sung một chính sách quyền.

### 3.2. Bối cảnh bổ sung để thực hành lập phạm vi

Giả định kế hoạch đang đề xuất một đợt UAT cho phiên bản **APP-PH 0.9**, tại môi trường thử riêng, với người dùng đại diện của **đơn vị DV-A**. Các đầu vào sau là giả định học tập:

- Phần thay đổi chính gồm tiếp nhận phiếu, trả bổ sung, chọn cấp, hiển thị hàng đợi và báo cáo chờ/sai cấp.
- Các vai trò cần xem xét gồm người lập, người duyệt ở hai cấp, người xem báo cáo và đầu mối hỗ trợ/vận hành. Quyền cụ thể của mỗi người chưa được mặc định từ tên vai trò.
- Không thực hiện một quyết định tài chính thật hoặc chuyển tiền thật trong UAT. Các thao tác và dữ liệu được cách ly theo thiết kế môi trường thử được xác nhận trước khi chạy.
- Đợt đề xuất chưa có quyết định mở rộng sử dụng sang DV-B hoặc toàn tổ chức. Nếu có dữ liệu/quan hệ giữa đơn vị, cần kiểm tra tác động ranh giới và quyền tương ứng; không bỏ qua chỉ vì DV-B chưa là người dùng thử chính.
- Danh mục chứng từ, ma trận quyền, nguồn sự kiện bắt đầu xem xét và tình trạng các phiếu đang xử lý khi chuyển đổi cần được làm rõ. Không coi chúng đã được xác nhận trong dữ kiện gốc.

Đây là một đề xuất để người học phân tích, không phải kế hoạch đã được chủ quy trình phê duyệt. Tên và phiên bản chỉ tạo điểm truy vết cho bài.

### 3.3. Mục tiêu UAT giả lập

| Mã | Mục tiêu chấp nhận | Công việc phải nhìn thấy |
|---|---|---|
| U1 | Người lập đưa phiếu đi đúng nhánh và hiểu bước tiếp | Phát hiện tiền sai, bổ sung khi thiếu, gửi phiếu đủ điều kiện |
| U2 | Phiếu đủ điều kiện đến đúng cấp, trong đúng quyền đã xác nhận | Dưới/đúng/trên ngưỡng, người duyệt tiếp cận và xử lý phần thuộc trách nhiệm |
| U3 | Người quản lý có thể giải thích chờ/sai cấp từ dữ liệu đáng tin | Xem phân công đầu, lịch sử sửa, nhóm chưa bắt đầu và dữ liệu thiếu |
| U4 | Những tình huống không hoàn tất bình thường có đầu mối xử lý | Hiểu kết quả chưa rõ, lỗi phụ thuộc, ngoại lệ người duyệt và hỗ trợ |

Chưa có dữ liệu hiện trạng hoặc mục tiêu giảm chờ trong tình huống. UAT có thể kiểm tra công thức và khả năng sử dụng báo cáo; chưa thể khẳng định đã giảm chờ hoặc tiết kiệm một lượng chi phí sau thay đổi.

Các ca hoàn tiền, Fit-Gap hai phương án CRM, lựa chọn ba hồ sơ nhà cung cấp và sự kiện giao hàng là những tình huống độc lập trong bối cảnh học tập. Chúng không tự trở thành chức năng của APP-PH 0.9. Ở mục riêng, bài dùng một vài ví dụ độc lập để minh họa rủi ro; không cộng số liệu hoặc ghép chúng vào phạm vi UAT phiếu.

## 4. Vẽ phạm vi theo nhiều chiều

Chỉ liệt kê màn hình hoặc tên chức năng chưa đủ để biết công việc được bao phủ. Có thể dùng bảng phạm vi với các chiều sau:

| Chiều phạm vi | Điều cần xác định | Ví dụ câu hỏi |
|---|---|---|
| Hành trình/tác vụ | Điểm bắt đầu, kết thúc, bàn giao và nhánh khác | Phiếu bị trả bổ sung rồi gửi lại có được kiểm tra đến kết quả không? |
| Vai trò/quyền | Ai thao tác, ai xem, ai chịu trách nhiệm ở mỗi bước? | Người ngoài đơn vị có nhìn hoặc duyệt được phiếu không, theo chính sách nào? |
| Đơn vị/nhóm người dùng | Nhóm đại diện và ranh giới tổ chức | Đợt DV-A có đụng dữ liệu DV-B hay danh mục dùng chung không? |
| Dữ liệu/quy tắc | Hợp lệ, không hợp lệ, biên và dữ liệu thiếu | Đúng 20.000.000 đồng có nằm trong tập ca? |
| Trạng thái/thời gian | Mới, đang chờ, đã sửa, chưa hoàn tất, quá hạn hoặc thiếu mốc | Sửa cấp có làm mất lịch sử ban đầu không? |
| Kênh/thiết bị/tiếp cận | Cách người dùng thực sự làm việc | Người cần bàn phím/công nghệ hỗ trợ có nằm trong nhóm cần kiểm chứng không? |
| Hệ thống/phụ thuộc | Đường đi giữa các thành phần và nguồn dữ liệu | Danh mục người duyệt không khả dụng thì người lập thấy gì? |
| Chuyển đổi/vận hành | Dữ liệu và công việc đi qua thời điểm thay đổi | Phiếu đang chờ trước chuyển đổi tiếp tục ở đâu và ai chịu trách nhiệm? |

Không cần thử mọi tổ hợp có thể có. Cần chọn các tổ hợp có căn cứ, bao phủ nghĩa vụ và rủi ro, rồi ghi phần chưa kiểm chứng. Một vai trò chưa có đại diện hoặc một kênh bị loại phải có lý do và người xem xét ảnh hưởng; không tự coi nó không quan trọng vì khó bố trí.

### Bảng phạm vi đề xuất

| Nhóm | Phạm vi đề xuất cho UAT phiếu | Phần phải quản lý thêm |
|---|---|---|
| SC-01 | Nhập/gửi với tiền không hợp lệ, chứng từ đủ/thiếu | Định dạng và giới hạn đầu vào cần xác nhận |
| SC-02 | Trả bổ sung và gửi lại sau bổ sung | Danh mục đủ chứng từ, dữ liệu được giữ và trách nhiệm |
| SC-03 | Chọn cấp dưới/đúng/trên ngưỡng | Quyền cá nhân, phạm vi đơn vị, người nhận có hiệu lực |
| SC-04 | Tìm/mở phiếu thuộc trách nhiệm và phản hồi kết quả | Ma trận quyền và kênh/thiết bị cần được chốt |
| SC-05 | Lịch sử sửa cấp và báo cáo chờ/sai cấp | Sự kiện bắt đầu, nguồn mốc, mẫu số và chất lượng dữ liệu |
| SC-06 | Ngoại lệ không có người nhận, lỗi phụ thuộc hoặc chưa rõ kết quả | Quy tắc ngoại lệ/đầu mối còn phải xác nhận |
| SC-07 | Đánh giá phiếu đang xử lý qua thời điểm chuyển đổi | Trước hết xác định có dữ liệu như vậy trong đợt thật không; nếu có, cần kế hoạch riêng liên kết UAT |

SC-07 là câu hỏi phạm vi có điều kiện, chưa khẳng định dự án có một chương trình di chuyển dữ liệu cụ thể. Bài không tự đặt một cấu trúc dữ liệu chuyển đổi. Nếu thật sự không có phiếu cũ trong phạm vi sử dụng, ghi căn cứ; nếu có, không bỏ qua vì không nằm trong danh sách màn hình mới.

## 5. Phân biệt rủi ro, lỗi và điểm chưa biết

**Rủi ro** là khả năng một điều không mong muốn xảy ra và ảnh hưởng đến mục tiêu. **Lỗi/phát hiện** là điều đã được quan sát không đáp ứng tiêu chí trong một phiên bản/điều kiện. **Điểm chưa biết** là thông tin thiếu khiến chưa xác định được cách đánh giá hoặc hành động.

Ví dụ:

- Rủi ro: phiếu đúng ngưỡng có thể đi sai cấp do dấu so sánh bị hiểu khác nhau.
- Phát hiện: ca tiền 20.000.000 đồng trên một bản thử đã chọn trưởng bộ phận.
- Điểm chưa biết: chưa xác nhận ai được nhận phiếu khi người duyệt danh mục không có hiệu lực.

Một phát hiện làm rõ rằng rủi ro đã biểu hiện trong phạm vi quan sát. Một điểm chưa biết có thể làm tăng mức không chắc chắn và là điều kiện cần giải quyết trước khi chạy hoặc ra quyết định. Không nên biến thông tin thiếu thành điểm rủi ro thấp chỉ vì chưa có lỗi được báo.

### Cách viết một dòng rủi ro

> Do **nguồn/điều kiện**, có thể xảy ra **sự kiện không mong muốn**, làm ảnh hưởng **công việc/kết quả**; cần **cách kiểm chứng hoặc biện pháp**, với **người chịu trách nhiệm** và **bằng chứng**.

Ví dụ:

> Do ngưỡng có thể được diễn đạt thành “đến 20 triệu”, phiếu đúng 20.000.000 đồng có thể được chọn trưởng bộ phận, làm sai cấp bắt buộc. Cần đối chiếu bảng quy tắc và ca UAT đúng biên, kiểm tra kết quả thực và lịch sử, giao người xử lý nếu có sai lệch.

Dòng này không tự xác nhận lỗi đã tồn tại hoặc nguyên nhân kỹ thuật là một câu lệnh cụ thể. Nó chỉ ra rủi ro có căn cứ để chọn tình huống.

## 6. Ưu tiên rủi ro bằng căn cứ, không chỉ bằng phép nhân điểm

Nhóm có thể dùng đánh giá định tính hoặc một thang điểm để hỗ trợ trao đổi. Điểm chỉ hữu ích nếu các bên hiểu mức nào có nghĩa gì, nguồn đánh giá là gì và trường hợp nào vẫn bắt buộc kiểm chứng dù điểm tổng không cao.

Trong bài, dùng khung **giả lập** gồm:

| Yếu tố | Câu hỏi cần trả lời | Cách dùng |
|---|---|---|
| Hậu quả | Nếu sai, có thể ảnh hưởng quyền, tiền, dữ liệu, công việc hoặc quyết định ra sao? | Xác định nghĩa vụ và mức ảnh hưởng cần được người có trách nhiệm xem xét |
| Mức phơi bày | Tình huống xuất hiện ở nhóm, kênh, dữ liệu nào và bao rộng? | Chọn nhóm/tổ hợp cần đại diện; chưa tự là xác suất thống kê |
| Bằng chứng/độ không chắc chắn | Có gì đã kiểm chứng, có thay đổi mới hoặc mâu thuẫn nào? | Tăng nhu cầu làm rõ hoặc kiểm chứng khi thiếu cơ sở |
| Khả năng phát hiện/phục hồi | Nếu sai, có dễ biết trước khi tạo hậu quả và có cách sửa được phép không? | Thiết kế quan sát, đầu mối và kịch bản lỗi/khôi phục |

Không cộng hoặc nhân các yếu tố khác đơn vị rồi gọi kết quả là “xác suất mất tiền”. Nếu dùng thang 1–3 hoặc ma trận, đó là công cụ xếp thứ tự theo quy ước đã thống nhất, không phải một mô hình thống kê đã được kiểm định.

### Ba nhóm ưu tiên học tập

- **Bắt buộc có bằng chứng trước quyết định liên quan:** quy tắc cứng, ranh giới quyền hoặc rủi ro có hậu quả không thể bỏ qua trong phạm vi sử dụng. Chưa có bằng chứng thì phải nêu phần bị chặn/chưa đủ cơ sở, không bỏ chỉ vì ít gặp.
- **Ưu tiên kiểm chứng theo mức ảnh hưởng:** tình huống hỗ trợ tác vụ, dữ liệu và vận hành cần chọn mức bao phủ tương xứng. Không đồng nghĩa được chấp nhận nếu chưa thử.
- **Có thể sắp xếp sau trong kế hoạch:** chi tiết ít ảnh hưởng hơn với căn cứ rõ. Người có quyền vẫn cần thấy phần hoãn, lý do và cách xử lý rủi ro còn lại.

Đây là cách tổ chức bài, không phải chính sách cho mọi dự án. Một chi tiết giao diện có thể trở thành rủi ro cao nếu khiến người dùng quyết định nhầm hoặc không thể hoàn thành tác vụ; không xếp thấp chỉ vì nó thuộc giao diện.

### Không để “ít gặp” xóa một nghĩa vụ bắt buộc

Ca đúng 20.000.000 đồng có thể hiếm hơn số tiền phổ biến, nhưng vẫn quyết định dấu biên của quy tắc. Phiếu thiếu chứng từ có thể không có trong vài giao dịch gần nhất, nhưng quy tắc yêu cầu bổ sung trước chọn cấp vẫn phải được kiểm chứng.

Khi chưa có dữ liệu tần suất, ghi đánh giá theo ý kiến/giả định và người cung cấp; không tự đưa phần trăm. Cần xem xét thêm khi có dữ liệu vận hành, thay đổi phạm vi hoặc phát hiện mới.

## 7. Sổ rủi ro UAT mẫu cho quy trình phiếu

Sổ dưới đây là đề xuất giả lập để minh họa liên kết rủi ro với phạm vi. Mức ưu tiên cần được chủ quy trình và các bên có trách nhiệm xác nhận trong một kế hoạch thật.

| Mã | Rủi ro và hậu quả | Phạm vi/kịch bản cần có | Ưu tiên đề xuất và căn cứ | Điểm còn thiếu hoặc bằng chứng cần |
|---|---|---|---|---|
| RK-01 | Tiền 0, âm hoặc thập phân đi tiếp, tạo phiếu không hợp lệ | SC-01, dữ liệu không hợp lệ kết hợp đủ/thiếu chứng từ | Bắt buộc: vi phạm điều kiện đầu vào rõ | Kiểm tra phản hồi và việc không có cấp/phân công, kể cả đường gửi thuộc phạm vi |
| RK-02 | Chọn cấp trước khi đủ chứng từ, dù trạng thái cuối là bổ sung | SC-02, phiếu tiền hợp lệ thiếu chứng từ | Bắt buộc: sai thứ tự kiểm soát | Cần quan sát lịch sử/tác động, không chỉ ảnh cuối |
| RK-03 | Đúng ngưỡng bị chọn trưởng bộ phận | SC-03, dưới/đúng/trên 20.000.000 đồng | Bắt buộc: sai quy tắc cấp | Cấp thực, phiên bản bảng quy tắc và ca biên |
| RK-04 | Người không có quyền xem/duyệt phiếu hoặc người có quyền không làm được | SC-03/04, đúng quyền và ngoài phạm vi | Bắt buộc trước chấp nhận phần quyền: hậu quả nghiệp vụ đáng kể | Ma trận quyền chưa có, cần xác nhận trước khi đặt kỳ vọng chi tiết |
| RK-05 | Sửa cấp xóa lỗi ban đầu hoặc đặt lại mốc chờ | SC-05, có phân công sai rồi sửa trong dữ liệu thử | Bắt buộc với mục tiêu báo cáo: làm sai quyết định | Lịch sử đầu, lần sửa, mốc bắt đầu và phép tính |
| RK-06 | Người lập không hiểu phải sửa tiền hay bổ sung, gửi lại sai | SC-01/02, tác vụ từ phản hồi đến hoàn tất | Ưu tiên theo tác vụ; có thể chặn chấp nhận nếu không làm được | Người dùng đại diện, thông điệp, đường đi và điều kiện trợ giúp |
| RK-07 | Không có người nhận hoặc phụ thuộc lỗi, phiếu mất đầu mối | SC-06, ngoại lệ và kết quả chưa rõ | Cần làm rõ bắt buộc trước dùng đường ngoại lệ | Quy tắc ngoại lệ, trạng thái, trách nhiệm và bằng chứng còn mở |
| RK-08 | Phiếu đang xử lý mất trạng thái/quyền/trách nhiệm sau chuyển đổi | SC-07 nếu có phiếu như vậy | Theo hậu quả và dữ liệu thực; chưa được bỏ khi chưa xác định | Danh mục đang xử lý, kế hoạch chuyển đổi và đối soát |
| RK-09 | Nhóm người dùng hoặc kênh cần thiết không được đại diện | SC-01–06 theo nhóm thực tế | Ưu tiên theo nhu cầu hoàn thành công việc | Chọn đại diện, thiết bị, tiếp cận và giới hạn mẫu |
| RK-10 | Ca bị chặn/thiếu bằng chứng bị báo đạt để đủ lịch | Toàn đợt | Bắt buộc quản lý: quyết định dựa trên bằng chứng sai nghĩa | Quy tắc trạng thái, điều kiện kết thúc và quyền xác nhận |

Sổ này không tự tạo ra mười lỗi của APP-PH 0.9. Nó giúp biết cần chuẩn bị gì và chọn ca nào để có bằng chứng. Nếu có phát hiện cụ thể, tạo hồ sơ phát hiện liên kết RK, yêu cầu, phiên bản và kết quả quan sát.

### Rủi ro còn lại sau kiểm thử

Một nhóm ca đạt làm tăng cơ sở cho phạm vi đã kiểm tra, nhưng không chứng minh rủi ro bằng không. Ghi các điều kiện chưa được đại diện, nguồn giả lập, giới hạn mẫu và thay đổi sau khi chạy. Người có quyền xem xét rủi ro còn lại theo phạm vi, thay vì BA tự kết luận đã hết rủi ro.

Khi một lỗi được sửa, đánh giá ca cần chạy lại và ảnh hưởng các nhánh khác. Nếu có bằng chứng mới cho thấy phạm vi ban đầu thiếu, cập nhật phạm vi/rủi ro có quyết định; không giữ kế hoạch cũ chỉ vì đã bắt đầu UAT.

## 8. Chuyển rủi ro thành kịch bản công việc

Kịch bản UAT nên bắt đầu từ mục đích của người dùng và đi đến kết quả có ý nghĩa. Những kiểm tra giá trị có thể là các biến thể trong kịch bản, không cần giả làm một hành trình kinh doanh riêng cho từng số.

| Kịch bản | Vai trò/tác vụ | Kết quả cần chứng minh | Liên kết |
|---|---|---|---|
| UAT-01 | Người lập gửi với số tiền không hợp lệ | Hiểu lỗi tiền; không chọn/tạo cấp hoặc phân công | U1, SC-01, RK-01/RK-06 |
| UAT-02 | Người lập gửi phiếu hợp lệ nhưng thiếu chứng từ, rồi bổ sung theo quy tắc đã chốt | Bổ sung trước chọn cấp; dữ liệu đúng; biết bước tiếp và kết quả gửi lại | U1/U2, SC-02, RK-02/RK-06 |
| UAT-03 | Gửi phiếu đủ điều kiện ở dưới/đúng/trên ngưỡng | Cấp đúng; người duyệt được phép tiếp cận phần thuộc trách nhiệm | U2, SC-03/04, RK-03/RK-04 |
| UAT-04 | Người kiểm soát truy lại một lần sửa cấp trong dữ liệu thử | Nhìn được đầu/sau, không mất lỗi và mốc đầu | U3, SC-05, RK-05 |
| UAT-05 | Người quản lý xem các phiếu đã bắt đầu, chưa bắt đầu và thiếu mốc | Hiểu số đo đúng nhóm; không có số không giả hoặc mẫu số bị làm loãng | U3, SC-05, RK-05 |
| UAT-06 | Người lập/đầu mối hỗ trợ gặp ngoại lệ người nhận hoặc kết quả chưa rõ | Có thông tin đúng mức chắc chắn, đầu mối và hành động được phép | U4, SC-06, RK-07 |
| UAT-07 | Kiểm tra các phiếu đang xử lý qua mốc chuyển đổi, nếu có | Trạng thái, dữ liệu và trách nhiệm tiếp tục đúng; có đối soát | U2/U4, SC-07, RK-08 |

UAT-02 chưa thể có kết quả chi tiết về “đủ chứng từ” nếu danh mục/nguồn xác nhận còn thiếu. UAT-03 chưa đủ để thử quyền cá nhân khi chưa có ma trận quyền. UAT-06 cần quy tắc ngoại lệ; không tự trả lời bằng cách chuyển xuống cấp thấp hơn hoặc đánh dấu thành công.

Trong thời gian chờ, có thể chuẩn bị ca quy tắc lõi với dữ liệu được xác định rõ. Phần còn thiếu được gắn trạng thái và người làm rõ; chưa được biến thành giả định đã được người dùng chấp nhận.

### Phân biệt kịch bản và ca chi tiết

Một kịch bản “người lập gửi phiếu đủ điều kiện” có thể cần nhiều ca để bao phủ số tiền, chứng từ, vai trò và dữ liệu. Mỗi ca ghi tiền điều kiện, dữ liệu, thao tác, kỳ vọng và bằng chứng. Sau khi thực hiện mới ghi kết quả thực tế, trạng thái, lỗi và lần kiểm chứng lại.

Người dùng đại diện nên hiểu mục đích và kết quả công việc. Các bước kỹ thuật sâu để xác nhận không có tác động ẩn có thể do kiểm thử/kỹ thuật hỗ trợ cung cấp, với nguồn bằng chứng liên kết. Không yêu cầu người dùng tự đọc mọi bảng log mới được tham gia UAT; cũng không bỏ kiểm soát vì họ chỉ nhìn màn hình.

## 9. Chọn dữ liệu theo phân lớp và trường hợp biên

### 9.1. Bộ 14 ca quy tắc lõi dự kiến

Chọn bảy giá trị tiền **0; -10; 1,5; 1; 19.999.999; 20.000.000; 20.000.001**, kết hợp chứng từ **đủ/thiếu**. Trong bộ này, giá trị đã được chuẩn hóa thành số; 1,5 là số thập phân, dấu chấm tách hàng nghìn.

| Nhóm | Giá trị và trạng thái | Số ca | Kỳ vọng |
|---|---|---:|---|
| Tiền không hợp lệ | 0, -10, 1,5 × đủ/thiếu | 6 | Dừng do tiền; không tự làm tròn và không chọn/tạo cấp/phân công |
| Tiền hợp lệ, thiếu chứng từ | 1, 19.999.999, 20.000.000, 20.000.001 × thiếu | 4 | Trả bổ sung trước chọn cấp |
| Đủ điều kiện, dưới ngưỡng | 1; 19.999.999 × đủ | 2 | Chọn trưởng bộ phận |
| Đủ điều kiện, tại/trên ngưỡng | 20.000.000; 20.000.001 × đủ | 2 | Chọn giám đốc |

Tổng **14 ca dự kiến**. Bốn ca thiếu chứng từ không được chọn cấp trước chỉ vì có thể suy cấp từ tiền. Những ca tiền không hợp lệ dừng ở kiểm tra tiền; chứng từ đủ không làm chúng trở nên hợp lệ.

Đây là một tập kiểm tra quy tắc trong UAT-01 đến UAT-03, không phải toàn bộ phạm vi UAT. Chưa chạy nên không ghi “14 ca đạt”. Nó cũng chưa bao phủ định dạng nhập, quyền, tác vụ bổ sung toàn hành trình, lịch sử, lỗi phụ thuộc, nhóm người dùng hoặc chuyển đổi.

### 9.2. Dữ liệu ở những trạng thái khác nhau

Để kiểm tra báo cáo và hỗ trợ, cần phiếu đã bắt đầu, chưa bắt đầu, sửa phân công, đã bắt đầu nhưng thiếu mốc và đầu vào sai. Các trạng thái lỗi được tạo trong môi trường thử nhằm kiểm tra nhận biết/giải thích, không phải hành vi được cho phép trong luồng thật.

Định nghĩa trong mô hình học tập:

    Thời gian chờ = thời điểm thực sự bắt đầu xem xét
                     − thời điểm phân công ban đầu vào hàng đợi

    Tỷ lệ sai cấp ban đầu = số phiếu đủ điều kiện chọn sai cấp lần đầu
                            / số phiếu đủ điều kiện đã phân công lần đầu

Giữ mã phiếu duy nhất và cùng nhóm/cửa sổ. Sửa cấp không xóa lỗi hoặc đặt lại mốc. Phiếu chưa bắt đầu được báo số lượng và tuổi chờ; phiếu đã bắt đầu nhưng thiếu mốc được báo thiếu dữ liệu. Không thay bắt đầu bằng hoàn tất hoặc gán không phút.

Phiếu tiền không hợp lệ hoặc thiếu chứng từ mà vẫn phân công là lỗi kiểm soát đầu vào, báo riêng, không đưa vào mẫu số phiếu đủ điều kiện. Mẫu số bằng không là chỉ số chưa xác định. Thời gian bổ sung trước khi đủ điều kiện vào hàng đợi được đo riêng nếu cần đánh giá toàn hành trình.

### 9.3. Nhóm người dùng cần đại diện

Chọn người theo công việc, phạm vi quyền, mức quen thuộc, thiết bị, nhu cầu tiếp cận và những khác biệt có thể làm thay đổi cách hoàn thành tác vụ. Không chỉ chọn người sẵn thời gian hoặc người đã tham gia thiết kế.

Một người có kinh nghiệm giúp phát hiện vấn đề sâu nhưng chưa đại diện đương nhiên cho người ít quen hệ thống. Một nhóm nhỏ cung cấp quan sát có giá trị; chưa cho một ước lượng chính xác về tỷ lệ mọi người dùng tương lai sẽ thành công. Ghi điều kiện trợ giúp, tác vụ và giới hạn mẫu khi kết luận.

Nếu người điều phối phải hướng dẫn mới hoàn thành, ghi đúng là hoàn thành sau trợ giúp, không gộp thành tự hoàn thành. Phản hồi hài lòng là một loại thông tin, không thay quan sát làm đúng việc hoặc đáp ứng quy tắc.

## 10. Chuẩn bị điều kiện đầu vào theo rủi ro

UAT không nên trở thành nơi đầu tiên phát hiện hệ thống chưa đăng nhập được hoặc luồng chính không thể thực hiện, trừ khi mục tiêu phiên đã được xác định khác. Cần đầu vào đủ để người dùng tập trung vào chấp nhận công việc, cùng thông tin trung thực về lỗi còn tồn tại.

| Điều kiện cần kiểm tra | Bằng chứng/đầu ra mong đợi | Nếu chưa có |
|---|---|---|
| Yêu cầu/tiêu chí đủ rõ cho phần đang thử | Phiên bản, quy tắc, kết quả kỳ vọng và điểm mở | Làm rõ phần ảnh hưởng, chưa tự đặt tiêu chí trong lúc chạy |
| Bản xây dựng và cấu hình xác định | Mã phiên bản, cấu hình quy tắc/danh mục và giới hạn | Chưa biết đang kiểm tra bản nào thì chưa thể ra kết luận ổn định |
| Kiểm chứng trước UAT phù hợp phạm vi | Kết quả chức năng/tích hợp/chất lượng liên quan, lỗi còn mở | Đánh giá ảnh hưởng và điều kiện, không mặc định toàn bộ đều đạt |
| Môi trường và dữ liệu có kiểm soát | Vai trò thử, dữ liệu, cách khôi phục trạng thái và cách ly tác động thật | Phần cần môi trường/dữ liệu đó bị chặn |
| Người dùng/đầu mối đã tiếp nhận | Vai trò, quyền, thời gian và hỗ trợ cần thiết | Ghi chưa phân công/tiếp nhận đủ thay vì tự đánh dấu sẵn sàng |
| Cách ghi và xử lý vấn đề | Trạng thái, mức ảnh hưởng, người xử lý, tiêu chí kiểm chứng lại | Chốt trước khi báo cáo dùng làm căn cứ quyết định |
| Người có quyền và tiêu chí kết thúc | Phạm vi quyết định, điều kiện bắt buộc, rủi ro còn lại | Chưa suy quyền phê duyệt từ một cuộc họp đã được lên lịch |

Không phải mọi lỗi nhỏ đều buộc hủy toàn bộ UAT. Cần xem lỗi ảnh hưởng ca nào, có làm sai bằng chứng hoặc ngăn hoàn thành tác vụ không, phần nào có thể tiếp tục và ai có quyền chấp thuận cách tổ chức đó. Một lỗi bắt buộc chưa sửa không được che bằng một tỷ lệ ca đạt chung.

Khi thiếu thông tin thiết yếu, có thể giữ phiên ở mức làm rõ hoặc chuẩn bị thay vì gọi đó là UAT nghiệm thu hoàn chỉnh. Tên hoạt động cần phản ánh bằng chứng và quyền quyết định đang có.

## 11. Thực hành xác định rủi ro từ một báo cáo mẫu

### 11.1. Bộ UAT-MEASURE-01 giả lập

Bộ này độc lập với 14 ca quy tắc lõi; không cộng các phiếu của hai bộ vào cùng mẫu số. Mỗi dòng là một mã phiếu duy nhất, mọi thời điểm cùng ngày/cùng múi giờ, chốt lúc **09:00**, tính phút lịch. C1–C6 có tiền nguyên dương và đủ chứng từ. X1 có tiền không hợp lệ, X2 có tiền hợp lệ nhưng thiếu chứng từ trong toàn bộ cửa sổ. Không có thay đổi dữ liệu đầu vào khác ngoài sửa cấp C2 đã nêu.

| Mã | Số tiền, đồng | Phân công ban đầu | Thay đổi | Tình trạng lúc 09:00 |
|---|---:|---|---|---|
| C1 | 10.000.000 | Trưởng bộ phận, 08:00 | Không | Bắt đầu xem xét 08:10 |
| C2 | 20.000.000 | Trưởng bộ phận, 08:05 | Sửa sang giám đốc 08:15 | Bắt đầu 08:25 |
| C3 | 25.000.000 | Giám đốc, 08:20 | Không | Bắt đầu 08:35 |
| C4 | 8.000.000 | Trưởng bộ phận, 08:20 | Không | Chưa bắt đầu |
| C5 | 30.000.000 | Giám đốc, 08:35 | Không | Chưa bắt đầu |
| C6 | 5.000.000 | Trưởng bộ phận, 08:40 | Không | Đã bắt đầu nhưng thiếu dấu thời gian; trạng thái được xác nhận từ nguồn riêng |
| X1 | 0, chứng từ đủ | Trưởng bộ phận, 08:10 | Không | Chưa bắt đầu |
| X2 | 7.000.000, chứng từ thiếu | Trưởng bộ phận, 08:25 | Không | Chưa bắt đầu |

Đây là dữ liệu có lỗi được chuẩn bị để kiểm chứng báo cáo và khả năng giải thích. Nó không phải kết quả đã chạy APP-PH 0.9, không chứng minh sản phẩm đang có những lỗi này và không cho phép luồng thật tạo phiếu sai để phục vụ đo lường.

### 11.2. Kỳ vọng của kịch bản UAT-04/05

Người xem báo cáo cần phân biệt:

- Nhóm đủ điều kiện C1–C6 có **sáu phiếu**. C2 sai cấp ban đầu, nên tỷ lệ **1/6 ≈ 16,67%**. Việc sửa sang giám đốc không xóa lỗi ban đầu.
- Chờ tính được: C1 = 10 phút; C2 = 20 phút từ 08:05; C3 = 15 phút. Tổng 45 phút, trung bình của **ba phiếu đủ điều kiện đã bắt đầu và đủ mốc** là **15 phút**.
- Hai phiếu đủ điều kiện chưa bắt đầu: C4 tuổi chờ **40 phút**, C5 **25 phút** tại 09:00.
- C6 là **một trường hợp thiếu mốc**, không phải chưa bắt đầu hoặc không phút.
- X1 và X2 là **hai lỗi kiểm soát đầu vào** báo riêng; không đưa vào mẫu số sáu phiếu đủ điều kiện.

Một ca UAT không chỉ hỏi người xem thấy được số 15 hay không. Cần xem họ có hiểu số đó thuộc nhóm nào, tìm được hai phiếu đang chờ và nhận biết trường hợp thiếu dữ liệu không. Nếu màn hình gọi 15 phút là “chờ chung mọi phiếu” hoặc chỉ hiện cấp hiện tại, nó có thể gây quyết định sai dù số tính ở một nhóm con đúng.

Chưa có mục tiêu giảm chờ, dữ liệu trước thay đổi hoặc điều kiện so sánh. Không dùng bộ này để kết luận đạt một ngưỡng chờ, đã cải thiện quy trình hoặc tiết kiệm tiền. Thời gian chờ cũng không tự là thời gian thao tác lao động được tiết kiệm.

### 11.3. Tác động đến phạm vi và ưu tiên

Bộ dữ liệu làm rõ RK-05 và kịch bản UAT-04/05 cần lịch sử, nguồn mốc và nhóm trạng thái. Nếu kế hoạch chỉ có các ca gửi phiếu mới rồi kết thúc, mục tiêu U3 chưa được bao phủ.

Nếu nguồn chưa ghi đáng tin sự kiện bắt đầu, không tự dùng thời điểm hoàn tất để hoàn thành UAT. Ghi điểm mở, ảnh hưởng đến chỉ số và đầu mối cần làm rõ. Có thể kiểm tra các phần báo cáo đã đủ dữ kiện, nhưng chưa chấp nhận phần phép đo thiếu nguồn.

## 12. Ghi phần hoãn hoặc không thực hiện trong UAT

Phạm vi có giới hạn là điều bình thường; rủi ro nằm ở việc giới hạn không được nhìn thấy hoặc bị hiểu thành không cần bằng chứng. Mỗi phần hoãn/không thực hiện cần có lý do, ảnh hưởng và cách xử lý.

| Nội dung | Cần ghi | Cách ghi dễ gây hiểu sai |
|---|---|---|
| Không chạy lại toàn bộ phép thử kỹ thuật chuyên sâu trong UAT | Bằng chứng trước UAT được dựa vào, phiên bản/điều kiện và giới hạn | “Kỹ thuật đã kiểm tra hết” nhưng không có nguồn |
| Chưa mở rộng người dùng sang DV-B | Phạm vi DV-A, ảnh hưởng ranh giới dữ liệu/quyền và điều kiện xem xét mở rộng | “DV-B ngoài phạm vi nên không cần kiểm tra quyền giữa đơn vị” |
| Chưa có một kênh/thiết bị trong phiên | Nhóm bị ảnh hưởng, lý do, bằng chứng khác hoặc kế hoạch bổ sung | Coi nhóm đó đã được đại diện bởi một người trên thiết bị khác |
| Chưa có dữ liệu phiếu đang xử lý qua chuyển đổi | Chưa xác định có hay không, người cung cấp và ảnh hưởng | “Không có lỗi chuyển đổi” khi chưa có dữ liệu để xem |
| Hoãn một chi tiết trình bày | Vì sao ít ảnh hưởng hơn, người có quyền xem xét, kế hoạch và điều kiện | Gọi mọi vấn đề giao diện là nhỏ dù người dùng không hoàn thành tác vụ |

### Ba cách quản lý phần chưa kiểm chứng

1. **Bổ sung bằng chứng phù hợp:** dùng kết quả kiểm chứng khác nếu đúng phiên bản, phạm vi và điều kiện, với giới hạn rõ.
2. **Bổ sung vào một lượt UAT/kiểm chứng tiếp:** có đầu mối, điều kiện và mốc; ghi bước quyết định nào còn bị chặn.
3. **Thu hẹp phạm vi sử dụng hoặc trình rủi ro còn lại:** cần người có thẩm quyền và cơ chế thực tế; không tự tạo ngoại lệ cho nghĩa vụ bắt buộc.

Không phải rủi ro nào cũng được phép chấp nhận hoặc hoãn trong mọi hoàn cảnh. Khi có chính sách/hợp đồng/quy tắc bắt buộc, phải làm rõ giới hạn thẩm quyền. Bài không tự viện một quy định pháp lý chưa được cung cấp để thêm yêu cầu, cũng không tự cho phép miễn trừ.

Nếu không đủ nguồn lực để bao phủ, ghi tác động và trình lựa chọn cụ thể: thêm nguồn lực, chia phạm vi, đổi lịch hoặc giới hạn sử dụng. Không chỉ giảm danh sách ca mà giữ nguyên tuyên bố “đã nghiệm thu toàn bộ”.

## 13. Trách nhiệm trong lập phạm vi, thực hiện và quyết định

| Vai trò | Trách nhiệm cần làm rõ | Phạm vi không tự suy ra |
|---|---|---|
| Chủ quy trình/chủ nghiệp vụ | Xác nhận mục tiêu, quy tắc, hậu quả và ngoại lệ trong quyền được giao | Tự có quyền quyết định mọi cấu hình kỹ thuật hoặc phát hành |
| Người dùng đại diện | Thực hiện tác vụ, quan sát kết quả và cung cấp phản hồi/bằng chứng | Có quyền thay đổi quy tắc hoặc ký chấp nhận toàn tổ chức chỉ vì tham gia |
| BA | Kết nối yêu cầu–rủi ro–kịch bản, làm rõ nghĩa, duy trì điểm mở và kết luận | Tự thay người có quyền chấp nhận rủi ro/ngoại lệ |
| Kiểm thử | Chuẩn bị ca/dữ liệu, hỗ trợ ghi bằng chứng, kiểm tra độ bao phủ và kiểm chứng lại | Tự quyết định nghiệp vụ đúng theo một kỳ vọng chưa được xác nhận |
| Kỹ thuật/thiết kế | Cung cấp bản xây dựng, giải thích cơ chế, phân tích và sửa vấn đề | Âm thầm đổi quy tắc để một bản sai trở thành đạt |
| Dữ liệu/vận hành/hỗ trợ | Chuẩn bị nguồn, danh mục, quyền thử, cách khôi phục và xử lý ngoại lệ | Chỉ được ghi tên trong kế hoạch nhưng không có đầu mối nhận việc |
| Người có thẩm quyền chấp nhận | Xem bằng chứng, phần chưa đạt/chưa kiểm chứng và quyết định đúng phạm vi | Mọi quyết định sử dụng, chuyển đổi hoặc tài chính đều tự nằm trong cùng quyền |

Nếu cần nhiều người xác nhận các phần khác nhau, ghi phạm vi của từng người. Danh sách người dự họp không thay danh sách người có quyền. Một người dùng có thể xác nhận tác vụ đã thực hiện đúng với dữ kiện của họ, trong khi quyết định chấp nhận toàn bộ cần một người khác.

### Rủi ro còn lại cần một quyết định có căn cứ

Hồ sơ nên nêu điều gì còn chưa chứng minh, hậu quả, phạm vi phơi bày, biện pháp và người theo dõi. Nếu có quyết định chấp thuận có điều kiện theo cơ chế thực tế, cần hoạt động được phép, điều kiện đóng, bằng chứng, thời hạn và người xác nhận.

“Cơ bản đồng ý” không đủ để biết được mở phạm vi đến đâu. Nếu chưa có xác nhận, trạng thái là chờ quyết định. Không lấy im lặng, đã xem tài liệu hoặc hết giờ họp làm phê duyệt ngầm khi chưa có cơ sở quy trình phù hợp.

## 14. Theo dõi phát hiện và điều chỉnh phạm vi trong UAT

Trong khi thực hiện, ghi kết quả theo ca và phiên bản. Tách tối thiểu:

- **Đạt trong phạm vi ca:** bằng chứng đáp ứng kỳ vọng đã xác nhận.
- **Chưa đạt:** có quan sát mâu thuẫn với tiêu chí.
- **Chưa đủ bằng chứng:** chưa có cách quan sát hoặc nguồn đủ để kết luận.
- **Bị chặn/chưa thực hiện:** chưa thể chạy hoặc chưa chạy, kèm lý do và đầu vào cần có.

Không tính ca chưa chạy, bị chặn hoặc thiếu bằng chứng thành đạt. Nếu báo tỷ lệ, ghi tử số/mẫu số và các nhóm trạng thái; một tỷ lệ đẹp không bù được lỗi chọn sai cấp hoặc ngoài quyền.

### Ví dụ phát hiện có ảnh hưởng phạm vi

Giả định trong một phiên thử học tập, người dùng không tìm được bước bổ sung vì thông báo chỉ ghi “không hợp lệ”. Cần ghi ca, điều kiện, thao tác, phản hồi và ảnh hưởng đến U1. Không kết luận nguyên nhân duy nhất là màu nút hoặc năng lực người dùng nếu chưa có bằng chứng.

Nếu phát hiện này làm lộ nhu cầu chưa được mô tả cho một nhóm người dùng, BA phân tích cùng các bên xem đó là lỗi so với tiêu chí hiện có, điểm cần làm rõ hay đề nghị thay đổi. Cập nhật ca và phạm vi có liên kết, không thêm vô hạn hoặc bác bỏ mọi phản hồi với nhãn “ngoài phạm vi”.

Nếu thiết kế chọn cấp trước chứng từ nhưng cuối cùng trả bổ sung, ghi vi phạm quy tắc trình tự. Đừng đóng vì màn hình cuối đã đúng hoặc người dùng không thấy bản ghi tạm. Kiểm chứng lại cần quan sát đúng tác động sau sửa.

### Kiểm chứng lại và rủi ro hồi quy

Giữ kết quả cũ, nhận đúng bản sửa, xem phần thay đổi và chọn ca kiểm chứng lại/hồi quy theo ảnh hưởng. Sửa dấu ngưỡng cần đúng biên và nhánh lân cận; sửa luồng chứng từ có thể ảnh hưởng tiền không hợp lệ hoặc tác động tạo phân công. Không mặc định mọi sửa cần chạy lại mọi ca, cũng không mặc định chỉ một ảnh mới là đủ.

Một điểm được đóng khi đúng điều kiện, bằng chứng và người xác nhận đã chốt. Người xử lý báo “đã sửa” là đầu ra để kiểm chứng, chưa tự là quyết định chấp nhận.

## 15. Áp dụng cách lập phạm vi cho các ca độc lập

Các ví dụ sau minh họa cách đổi trọng tâm rủi ro khi công việc thay đổi. Chúng không mở rộng phạm vi APP-PH 0.9 hoặc thêm giao dịch vào UAT-MEASURE-01.

### 15.1. Hoàn tiền: rủi ro tác động lặp

Dữ kiện: đơn hàng **900.000 đồng**, hai lần hoàn **300.000 đồng** và **200.000 đồng**, yêu cầu thứ hai gửi trùng. Giả định học tập RF-01/RF-02 là hai ý định hợp lệ khác nhau, bản trùng giữ cùng RF-02, cả hai hoàn tất đúng một lần và không có phí/điều chỉnh khác.

Kết quả đúng: tổng hoàn **500.000 đồng**, còn lại **400.000 đồng**. Nếu tính bản trùng thành lần mới, tổng sai **700.000 đồng**, còn lại **200.000 đồng**. Tổng sai vẫn dưới 900.000 đồng, nên kiểm tra không vượt đơn chưa đủ chống trùng.

Phạm vi UAT của một quy trình hoàn tương ứng cần tác vụ tạo/theo dõi hoàn, nhận biết kết quả chưa rõ, đối soát và xử lý hỗ trợ; cần bằng chứng chuyên môn cho nhận dạng/gửi lại/đồng thời. Khóa nút giao diện không tự chứng minh không hoàn hai lần qua đường khác. Timeout không chứng minh chưa hoàn; không tự tạo ý định mới cho cùng công việc khi chưa có căn cứ.

Rủi ro về tiền không được giảm ưu tiên chỉ vì bản gửi lại ít xuất hiện trong vài ca thuận lợi. Cũng không tự áp dụng ngưỡng cấp duyệt 20.000.000 đồng của phiếu vào hoàn tiền.

### 15.2. Giao hàng: rủi ro thiếu dữ liệu và sai thứ tự

Bối cảnh cần đối soát sự kiện API đến khác thứ tự, gửi trùng hoặc chưa tìm thấy theo **mã vận đơn và mã sự kiện**. Trong một ca học tập có hợp đồng xác nhận eventId ổn định và duy nhất trong vận đơn, nhiều bản cùng cặp/cùng nội dung là nhiều lần nhận của một sự kiện, không phải nhiều lần giao.

Phạm vi chấp nhận công việc có thể gồm người theo dõi biết trạng thái mới nhất, nhìn được lịch sử/độ đầy đủ và chuyển đúng đầu mối khi còn thiếu. Cần nguồn kỳ vọng độc lập để biết cái phải có; đếm tổng bản nhận chưa đủ nếu bản trùng che một sự kiện thiếu.

Cần làm rõ thứ tự nghiệp vụ, quy tắc cập nhật với sự kiện muộn/xung đột và trách nhiệm sau tiếp nhận. Không tự lấy bản đến cuối để ghi đè trạng thái hoặc kết luận “mất vĩnh viễn” chỉ vì chưa thấy lúc chốt. Những kịch bản này tạo rủi ro khác với lỗi chọn cấp của phiếu, nên cần kế hoạch riêng nếu giao hàng là thay đổi đang được nghiệm thu.

### 15.3. Fit-Gap và lựa chọn nhà cung cấp

Bài Fit-Gap so sánh hai phương án CRM. Bài lựa chọn nhà cung cấp dùng ba hồ sơ độc lập và loại bên chưa chứng minh đủ điều kiện trước khi chấm điểm. Không dùng điểm số/lựa chọn của hai ca đó làm bằng chứng sản phẩm đã đáp ứng UAT, và không ghép hai tập hồ sơ với nhau.

Nếu giải pháp được chọn sau đó cần UAT, phạm vi phải dựa trên công việc, yêu cầu và rủi ro của bản cấu hình/triển khai thực tế. Một lời hứa hoặc điểm Fit-Gap chưa tự là bằng chứng người dùng đã hoàn thành tác vụ trên sản phẩm được bàn giao.

## 16. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu ở mục 17. Dùng đúng dữ kiện quy trình phiếu, bối cảnh giả lập DV-A và UAT-MEASURE-01. Các ví dụ hoàn tiền/giao hàng ở mục 15 độc lập, không phải chức năng được tự thêm vào APP-PH 0.9.

### A. Rà soát một đề xuất phạm vi thiếu rủi ro

Một kế hoạch nháp ghi:

> UAT chỉ cần người lập có kinh nghiệm của DV-A gửi thành công một phiếu 1.000.000 đồng đủ chứng từ. Người duyệt thấy phiếu là đạt. Không cần đúng 20 triệu vì ít gặp; tiền sai và thiếu chứng từ là việc kỹ thuật; báo cáo chỉ cần hiện số trung bình. DV-B ngoài phạm vi nên không cần xem quyền ranh giới. Nếu có phiếu cũ thì vận hành xử lý sau. Cuối buổi ai không phản đối coi là đồng ý mở toàn tổ chức.

Hãy:

1. Chỉ ra các chỗ bỏ sót mục tiêu, quy tắc, vai trò, dữ liệu hoặc thẩm quyền.
2. Đề xuất bảng phạm vi ngắn, có liên kết U1–U4, SC và RK.
3. Nêu các nội dung phải làm rõ trước khi xác định kỳ vọng chi tiết.
4. Phân biệt phần có thể dựa vào bằng chứng trước UAT với phần vẫn cần kiểm tra hành trình người dùng.
5. Viết lại kết luận phạm vi mà không tự tạo một quyết định mở rộng sử dụng.

### B. Chọn ưu tiên và cách xử lý nguồn lực

Nhóm có danh sách công việc:

- B1: gửi phiếu đủ chứng từ 1.000.000 đồng.
- B2: dưới, đúng và trên 20.000.000 đồng.
- B3: tiền 0, âm và thập phân, kết hợp chứng từ đủ/thiếu.
- B4: tiền hợp lệ thiếu chứng từ, phản hồi và việc chưa tạo cấp/phân công.
- B5: quyền cá nhân và ranh giới đơn vị; ma trận quyền còn thiếu.
- B6: truy lại sửa cấp, chờ, phiếu chưa bắt đầu và thiếu mốc.
- B7: người dùng trên kênh/thiết bị cần thiết khác với nhóm đang được mời; chưa biết có đại diện không.
- B8: phiếu đang xử lý qua chuyển đổi; chưa có danh mục để biết số lượng/trạng thái.

Lịch hiện tại chưa đủ để thực hiện tất cả. Không có quyết định chấp nhận rủi ro hoặc thu hẹp sử dụng đã được xác nhận.

Hãy lập bảng rủi ro/ưu tiên cho từng mục, căn cứ hậu quả và thông tin thiếu. Với B5/B7/B8, ghi đầu vào và vai trò cần cung cấp. Đề xuất các lựa chọn tổ chức công việc để trình quyết định; không tự loại phần bắt buộc hoặc giữ tuyên bố “nghiệm thu toàn bộ” sau khi bỏ ca.

Yêu cầu thêm: giải thích vì sao không thể chỉ nhân một điểm “ít gặp” với một điểm hậu quả rồi bỏ ca đúng ngưỡng.

### C. Chuẩn bị dữ liệu quy tắc lõi

Dùng bảy giá trị 0; -10; 1,5; 1; 19.999.999; 20.000.000; 20.000.001, kết hợp chứng từ đủ/thiếu.

1. Tính tổng số ca và từng nhóm kết quả kỳ vọng.
2. Với phiếu 20.000.000 đồng thiếu chứng từ, có chọn giám đốc trước rồi trả bổ sung không? Nêu căn cứ.
3. Vì sao chỉ xem trạng thái cuối “cần bổ sung” chưa đủ chứng minh đúng trình tự?
4. Liệt kê ít nhất bốn phần phạm vi UAT chưa được 14 ca này bao phủ.
5. Nêu cách ghi trong kế hoạch khi tập ca đã được thiết kế nhưng chưa thực hiện.

### D. Sử dụng UAT-MEASURE-01

Người phụ trách nháp báo cáo đề xuất:

> C2 hiện đúng cấp nên không còn lỗi. Tính chờ C2 từ 08:15; C4/C5/C6 cho bằng không. Mẫu số sai cấp có cả X1/X2 vì đã có phân công. Người dùng nhìn thấy một số trung bình là đủ để nghiệm thu báo cáo.

Hãy:

1. Xác định mẫu số/tử số và tỷ lệ sai cấp ban đầu đúng.
2. Tính chờ C1/C2/C3 và trung bình đúng phạm vi.
3. Trình bày C4/C5/C6, X1/X2 đúng nhóm.
4. Nêu rủi ro đối với công việc và kịch bản UAT cần có để phát hiện cách hiểu sai.
5. Có thể kết luận đã đạt mục tiêu chờ, cải thiện quy trình hoặc tiết kiệm tiền không? Nêu dữ liệu còn thiếu.

### E. Đọc kết quả và quyền quyết định

Đây là một nhánh kết quả **giả lập độc lập với dữ liệu UAT-MEASURE-01**. Giả định 14 ca lõi đã được thực hiện trên một bản thử xác định:

- 11 ca có đầy đủ bằng chứng đáp ứng kỳ vọng trong phạm vi từng ca.
- Một ca tiền hợp lệ thiếu chứng từ có bằng chứng đã tạo cấp/phân công trước khi trả bổ sung.
- Một ca đúng 20.000.000 đồng, đủ chứng từ, chọn trưởng bộ phận.
- Một ca thiếu chứng từ có phản hồi bổ sung nhưng công cụ thu lịch sử lỗi, chưa đủ bằng chứng về tác động tạo cấp.
- Chưa thực hiện các kịch bản quyền, báo cáo, sử dụng trên nhóm khác hoặc ngoại lệ cần thiết. Chưa có người có thẩm quyền xác nhận nghiệm thu.

Hãy phân loại trạng thái; viết kết luận về phạm vi đã thử và phần chưa đủ cơ sở. Có được báo “đa số đạt, UAT đã xong và được mở toàn tổ chức” không? Chỉ ra việc cần làm tiếp và người có quyền cần được xác định, không tự bịa một xác nhận.

### F. Ghi một phần hoãn có thể xem xét

Chọn một trong các phần: nhóm thiết bị/người dùng khác, phiếu đang xử lý qua chuyển đổi hoặc phép thử kỹ thuật chuyên sâu không chạy lại trong UAT.

Viết: lý do/giới hạn phạm vi, rủi ro, bằng chứng có thể dựa vào nếu có, thông tin còn thiếu, lựa chọn bổ sung/thu hẹp, vai trò cần xem xét và điều kiện để ra quyết định tiếp. Nếu người nhận/thời hạn chưa được giao, ghi đúng tình trạng đó.

Không tự đặt phần chọn là “rủi ro thấp” chỉ vì muốn hoãn. Không coi UAT đã nghiệm thu một nội dung chỉ vì đã có kế hoạch bổ sung sau này.

## 17. Gợi ý tự đối chiếu

### A. Phạm vi một luồng thuận lợi chưa đủ cho các mục tiêu

Kế hoạch nháp bỏ tiền không hợp lệ, thiếu chứng từ, đúng ngưỡng, quyền, lịch sử/báo cáo, ngoại lệ và chuyển đổi nếu có. Chỉ một người có kinh nghiệm chưa đại diện cho mọi nhóm cần dùng. “Người duyệt thấy phiếu” cũng chưa xác nhận đúng quyền, cấp, tác vụ hoặc trạng thái.

Quy tắc kỹ thuật đã kiểm chứng là đầu vào hữu ích, nhưng UAT vẫn cần kiểm tra hành trình và kết quả công việc trong phạm vi. Không cần lặp mọi phép thử kỹ thuật chuyên sâu để người dùng tự làm, song cần biết nguồn bằng chứng/phiên bản và không bỏ qua tác động của lỗi chức năng vào chấp nhận nghiệp vụ.

Một phạm vi ngắn có thể gồm SC-01/02 cho U1, SC-03/04 cho U2, SC-05 cho U3 và SC-06 cho U4; SC-07 được xác định sau khi làm rõ có phiếu đang xử lý nào đi qua chuyển đổi. Liên kết RK-01 đến RK-10 theo sổ mẫu và bổ sung phát hiện/nhóm đại diện thực tế khi có.

Cần xác nhận danh mục chứng từ, quyền cá nhân/ranh giới đơn vị, sự kiện bắt đầu, ngoại lệ người nhận, nhóm thiết bị/tiếp cận và dữ liệu chuyển đổi. Chưa có chúng thì ghi điểm mở/điều kiện phần liên quan, không tự tạo chính sách để chạy cho xong.

Một kết luận phạm vi phù hợp:

> Đề xuất UAT cho APP-PH 0.9 tại DV-A bao phủ công việc người lập, người duyệt, xem báo cáo và hỗ trợ theo U1–U4, với các quy tắc bắt buộc và nhóm dữ liệu nêu trong kế hoạch. Các đầu vào về chứng từ, quyền, nguồn mốc và ngoại lệ còn cần xác nhận; phần chuyển đổi phụ thuộc danh mục phiếu đang xử lý. Chưa có quyết định mở rộng sử dụng; phạm vi, bằng chứng và quyền quyết định được ghi riêng, không suy từ im lặng sau cuộc họp.

### B. Ưu tiên không thay thế nghĩa vụ hoặc thẩm quyền

B1 cần làm để có đường công việc thuận lợi, nhưng không thay B2/B3/B4. Các mục sau bảo vệ quy tắc bắt buộc; việc ít gặp chưa cho phép bỏ. B6 cần cho mục tiêu U3; nếu bỏ thì không được kết luận báo cáo/mục tiêu đó đã chấp nhận.

B5 cần chủ quy trình/quản lý quyền cung cấp ma trận có hiệu lực, dữ liệu người đúng/ngoài quyền và điều kiện ngoại lệ; chưa có cơ sở thì chưa đặt kỳ vọng chi tiết về chính sách tưởng tượng. B7 cần chủ sản phẩm/người dùng cùng các vai trò liên quan xác định nhóm/kênh/nhu cầu tiếp cận thuộc sử dụng, đại diện và bằng chứng. B8 cần chủ dữ liệu/vận hành/chủ quy trình cung cấp danh mục phiếu đang xử lý, trạng thái, trách nhiệm và kế hoạch; chưa biết không đồng nghĩa không có rủi ro.

Các lựa chọn trình người có quyền có thể là bổ sung nguồn lực/lịch, chia các đợt với phạm vi rõ hoặc thu hẹp phạm vi sử dụng kèm kiểm soát/bằng chứng phù hợp. Mọi lựa chọn phải nêu phần chưa kiểm chứng và ảnh hưởng. Không tự bỏ mục rồi giữ quyền mở toàn tổ chức.

Một điểm “ít gặp” là đánh giá cần căn cứ, chưa phải xác suất thống kê. Phép nhân điểm không xóa quy tắc đúng ngưỡng hoặc thẩm quyền. Nếu dùng ma trận, giữ các điều kiện bắt buộc kiểm chứng và lý do ưu tiên bên cạnh điểm.

### C. Bao phủ quy tắc không phải bao phủ toàn UAT

Tổng **14 ca**: sáu tiền không hợp lệ, bốn tiền hợp lệ thiếu chứng từ, hai đủ điều kiện dưới ngưỡng chọn trưởng bộ phận và hai tại/trên ngưỡng chọn giám đốc.

Phiếu đúng 20.000.000 đồng thiếu chứng từ **trả bổ sung trước chọn cấp**. Ngưỡng chỉ được dùng sau khi đủ điều kiện. Không tạo một cấp tạm hoặc phân công rồi xóa/ẩn để coi là chưa chọn.

Ảnh cuối chỉ chứng minh phản hồi đang hiển thị. Cần lịch sử hoặc nguồn quan sát tác động đủ tin cậy để biết đã từng tạo cấp/phân công trước đó không. Người dùng có thể được kiểm thử/kỹ thuật hỗ trợ thu bằng chứng; không cần họ tự truy vấn mọi nguồn.

Những phần chưa bao phủ gồm quyền cá nhân/đơn vị, tác vụ bổ sung toàn hành trình, nhóm người dùng/kênh/tiếp cận, lịch sử/báo cáo, lỗi phụ thuộc, kết quả chưa rõ và chuyển đổi nếu có. Các mức chất lượng cũng cần bằng chứng phù hợp điều kiện. Ghi “ca dự kiến/chưa thực hiện” khi mới thiết kế, không điền đạt.

### D. Kết quả đúng nghĩa của UAT-MEASURE-01

Nhóm đủ điều kiện là C1–C6, tổng sáu. C2 sai cấp ban đầu; tỷ lệ **1/6 ≈ 16,67%**. X1/X2 là hai lỗi kiểm soát đầu vào, báo riêng, không làm mẫu số thành tám.

Chờ C1 = **10 phút**, C2 = **20 phút** từ mốc 08:05, C3 = **15 phút**. Tổng **45 phút**, trung bình **15 phút** của ba phiếu đủ điều kiện đã bắt đầu và có đủ mốc. Tính C2 từ lúc sửa sẽ làm mất mười phút đã chờ và trái định nghĩa.

C4/C5 chưa bắt đầu, tuổi chờ tại 09:00 là **40/25 phút**. C6 đã bắt đầu nhưng thiếu mốc, báo **một trường hợp thiếu dữ liệu**; không biến thành chưa bắt đầu hoặc không phút. Các nhóm ba đủ mốc, hai chưa bắt đầu và một thiếu mốc bao phủ sáu phiếu đủ điều kiện.

Rủi ro là người quản lý tưởng không còn sai cấp, không thấy nhóm đang chờ và đánh giá thời gian từ dữ liệu không đủ. UAT-04/05 cần người xem giải thích đúng số trung bình, tìm được pending/thiếu dữ liệu và truy lại C2, cùng bằng chứng nguồn. Không chỉ kiểm tra một biểu đồ xuất hiện.

Chưa có mục tiêu chờ, dữ liệu trước/điều kiện so sánh, công sức lao động hay dữ liệu tài chính để nói đã đạt/cải thiện/tiết kiệm. Giữ kết luận ở khả năng báo đúng và sử dụng dữ liệu trong bộ kiểm chứng, không suy hiệu quả sau thay đổi.

### E. Phân loại kết quả và giữ phạm vi

Có **11 ca đạt**, **hai ca chưa đạt** và **một ca chưa đủ bằng chứng** trong 14 ca lõi. Ca tạo cấp trước bổ sung vi phạm trình tự; ca đúng ngưỡng chọn trưởng bộ phận vi phạm quy tắc cấp. Ca thiếu nguồn quan sát không tự đạt chỉ vì phản hồi cuối đúng, và cũng chưa đủ dữ kiện để khẳng định chắc chắn có tác động sai.

Đa số đạt chưa chấp nhận được hai vi phạm bắt buộc. Phạm vi quyền, báo cáo, nhóm khác và ngoại lệ còn chưa kiểm chứng, nên không được ghi UAT hoàn tất toàn bộ hoặc mở toàn tổ chức.

Một kết luận ngắn:

> Trên bản thử và 14 ca lõi đã ghi, có 11 ca đủ bằng chứng đạt, hai ca chưa đạt ở trình tự bổ sung và đúng ngưỡng, một ca thiếu bằng chứng tác động. Cần sửa/kiểm chứng lại và bổ sung nguồn quan sát. Các kịch bản ngoài phần lõi còn chưa thực hiện nên chưa đủ cơ sở kết luận mục tiêu UAT toàn phạm vi. Người có thẩm quyền xem xét quyết định sau khi hồ sơ được bổ sung; chưa có xác nhận trong dữ kiện bài.

BA điều phối phát hiện, phân loại và truy vết; kỹ thuật/thiết kế xử lý phần sai; kiểm thử/người dùng đại diện kiểm chứng theo vai trò. Chủ quy trình làm rõ nghĩa nghiệp vụ và người có quyền nghiệm thu/quyết định sử dụng phải được xác định theo cơ chế thực tế. Không tự điền một người đã ký hoặc dùng các cấp duyệt phiếu để suy thẩm quyền nghiệm thu sản phẩm.

### F. Hoãn phải nhìn thấy hậu quả và điều kiện

Một phần hoãn cần nói rõ công việc/nhóm nào chưa được đại diện, vì sao chưa làm và ảnh hưởng nếu sử dụng khi chưa có bằng chứng. Nếu dựa vào một phép kiểm chứng khác, dẫn phiên bản, điều kiện, mức phù hợp và giới hạn; không chỉ ghi “đã có đội khác lo”.

Nếu chưa có dữ liệu phiếu cũ, trạng thái là cần xác định dữ liệu/phạm vi, không phải chuyển đổi đã đạt. Nếu nhóm thiết bị khác có trong nhu cầu thực, cần đại diện hoặc lựa chọn giới hạn sử dụng được xem xét đúng quyền, không âm thầm loại họ khỏi báo cáo.

Ghi chủ trách nhiệm và thời hạn khi đã được giao; nếu chưa, ghi chờ phân công/xác nhận, đầu ra và phần quyết định còn bị ảnh hưởng. Có kế hoạch kiểm chứng sau không tự chứng minh nội dung đã được nghiệm thu ở hiện tại.

## 18. Mẫu phạm vi UAT và điều kiện kết thúc

### 18.1. Mẫu hồ sơ phạm vi/rủi ro

| Trường | Nội dung cần ghi |
|---|---|
| Mục tiêu và quyết định | UAT cần cung cấp bằng chứng cho kết quả/hoạt động nào? |
| Đối tượng/phiên bản | Yêu cầu, quy trình, quy tắc, bản xây dựng, cấu hình và dữ liệu |
| Phạm vi công việc | Hành trình, điểm đầu/cuối, nhánh, vai trò, đơn vị, kênh và trạng thái |
| Tiêu chí bắt buộc | Điều kiện đầu vào, quy tắc, kết quả và giới hạn không được tự bỏ |
| Rủi ro/căn cứ | Hậu quả, mức phơi bày, điều chưa biết, phát hiện/phục hồi và nguồn đánh giá |
| Kịch bản/dữ liệu | Ca ưu tiên, biên, không hợp lệ, pending/thiếu dữ liệu, lỗi và đại diện sử dụng |
| Bằng chứng trước UAT | Phần được dựa vào, phiên bản, điều kiện và giới hạn |
| Phần hoãn/không chạy | Lý do, rủi ro, bằng chứng khác/kế hoạch bổ sung và quyết định cần có |
| Điểm mở/giả định | Nội dung, ảnh hưởng, người làm rõ, hạn và phần bị chặn |
| Người tham gia/trách nhiệm | Đại diện tác vụ, chuẩn bị, xử lý, kiểm chứng và người có quyền |
| Điều kiện bắt đầu | Đầu vào rõ, môi trường/dữ liệu/bản thử, cách quan sát, người đã tiếp nhận |
| Điều kiện kết thúc | Kết quả theo tiêu chí, phạm vi chưa kiểm chứng, lỗi/rủi ro còn lại và xác nhận |
| Thay đổi/lịch sử | Phạm vi/bản sửa mới, lý do, ảnh hưởng, bằng chứng và quyết định thay thế |

### 18.2. Đặt điều kiện kết thúc theo bằng chứng

Trước khi chạy, các bên cần thống nhất thế nào là đủ cơ sở xem xét chấp nhận. Có thể yêu cầu các kịch bản bắt buộc trong phạm vi đã có kết quả và bằng chứng phù hợp; phát hiện có ảnh hưởng được giải quyết/kiểm chứng hoặc có quyết định xử lý đúng thẩm quyền; phần còn thiếu và rủi ro còn lại được trình rõ; tài liệu/phạm vi sử dụng và đầu mối chuyển tiếp đã được xác định.

Đây là khung cần hoàn thiện theo cơ chế thực tế, không phải một ngưỡng ca đạt dùng chung. Không đặt “đạt 95% là xong” rồi để một lỗi ngoài quyền hoặc sai cấp bắt buộc nằm trong 5% còn lại mà không được xem xét. Cũng không hứa UAT chứng minh không còn bất kỳ lỗi nào trong mọi tình huống.

Khi chưa đáp ứng điều kiện, ghi đúng trạng thái: cần xử lý, chưa đủ bằng chứng, phạm vi bị chặn hoặc chờ quyết định. Nếu hoạt động tiếp theo là chuyển đổi/đưa vào sử dụng, cần cả đầu vào liên quan ngoài UAT và đúng người có quyền; một báo cáo ca không tự thay tất cả các quyết định đó.

### 18.3. Tự kiểm tra trước khi chốt kế hoạch

Người đọc cần trả lời được: người dùng nào sẽ làm công việc gì, vì sao các kịch bản được chọn đủ ý nghĩa cho phạm vi đề xuất, điều bắt buộc nào chưa được chứng minh và ai chịu trách nhiệm cho bước tiếp. Nếu câu trả lời còn là “mọi người kiểm tra rồi ký”, kế hoạch vẫn cần làm rõ.

Phạm vi và rủi ro UAT có ích khi chúng hướng nỗ lực đến đúng kết quả công việc và giữ phần chưa biết nhìn thấy được. Nhờ đó, quyết định chấp nhận dựa trên bằng chứng có giới hạn rõ ràng, với trách nhiệm xử lý phần còn lại được giao cụ thể.
