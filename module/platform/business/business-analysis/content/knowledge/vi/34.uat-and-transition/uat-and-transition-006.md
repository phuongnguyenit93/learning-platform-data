# Ghi bằng chứng tái hiện lỗi và phân biệt mức ảnh hưởng với độ ưu tiên

Trong UAT, một phản hồi như “duyệt sai, cần sửa gấp” báo hiệu có vấn đề nhưng chưa đủ để người khác tái hiện, đánh giá hậu quả hoặc quyết định việc xử lý. Nhóm cần biết phiếu nào, đầu vào và trạng thái nào, điều gì đáng lẽ phải xảy ra, điều gì thực sự đã xảy ra và bằng chứng nằm ở đâu.

Sau khi ghi rõ vấn đề, còn hai quyết định cần tách biệt: **lỗi ảnh hưởng đến công việc đến mức nào** và **lỗi cần được xử lý trước hay sau những việc khác**. Mức ảnh hưởng dựa vào hậu quả đối với kết quả, quyền, dữ liệu và khả năng hoàn thành tác vụ. Độ ưu tiên là quyết định tổ chức xử lý, có xét mức ảnh hưởng cùng thời điểm sử dụng, phạm vi phơi bày, phụ thuộc và điều kiện nghiệm thu.

Bài học thuộc chương **Nghiệm thu và chuyển đổi** của BUSINESS_ANALYSIS, nối yêu cầu và quy tắc nghiệp vụ với UAT, đối soát và trách nhiệm xử lý. Các môi trường, mã lỗi, tệp bằng chứng, vai trò, số liệu và kết quả trong bài là **giả lập phục vụ học tập**. Không có hồ sơ được gửi cho một hệ thống quản lý lỗi thật; không có giao dịch hoặc đợt nghiệm thu thực tế được thực hiện.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Ghi một phát hiện để người khác tái hiện trong điều kiện tương ứng hoặc tiếp tục điều tra khi chưa tái hiện được.
- Tách kết quả mong đợi có căn cứ khỏi kết quả thực tế và giả thuyết nguyên nhân.
- Chọn bằng chứng đủ cho tiêu chí đang xét, gồm cả dữ liệu hoặc tác động không nhìn thấy trên giao diện.
- Phân biệt lỗi sản phẩm, dữ liệu/môi trường chưa sẵn sàng, thông tin chưa rõ và đề nghị thay đổi.
- Đề xuất mức ảnh hưởng và độ ưu tiên bằng lý do riêng, không dùng một nhãn “gấp” cho cả hai.
- Theo dõi từ ghi nhận qua phân loại, sửa, kiểm chứng lại đến xác nhận đóng mà vẫn giữ lịch sử.

## 2. Bốn lớp cần giữ riêng trong một báo lỗi

| Lớp | Nội dung | Ví dụ |
|---|---|---|
| Kỳ vọng | Kết quả phải có theo yêu cầu/tiêu chí có hiệu lực | Phiếu đủ điều kiện đúng 20.000.000 đồng chọn giám đốc |
| Quan sát | Dữ kiện đã nhìn thấy trong ca, trên phiên bản cụ thể | Cấp thực được lưu là trưởng bộ phận |
| Ảnh hưởng | Hậu quả đã có hoặc có khả năng xảy ra trong phạm vi nào | Phân công sai cấp; chưa có bằng chứng một người đã thực sự duyệt phiếu |
| Giả thuyết nguyên nhân | Giải thích tạm thời cần kiểm tra | Có thể sai dấu so sánh hoặc cấu hình ngưỡng; chưa được xác nhận |

Một ảnh có nhãn “trưởng bộ phận” có thể chỉ ra vấn đề hiển thị. Nếu muốn kết luận cấp thực đã được chọn sai, cần bằng chứng bản ghi phân công hoặc nguồn có thẩm quyền tương ứng. Ngược lại, một bản ghi đúng cấp không tự chứng minh người dùng thấy thông tin rõ để hoàn thành tác vụ.

Không ghi giả thuyết thành sự thật để làm báo lỗi có vẻ đầy đủ. Câu “đã chọn trưởng bộ phận tại ngưỡng” đủ giúp điều tra khi kèm dữ liệu, phiên bản và bước. Câu “lập trình viên dùng sai toán tử” cần bằng chứng bổ sung; báo lỗi không phải nơi suy đoán động cơ hoặc quy trách nhiệm cá nhân.

Nếu kỳ vọng còn thiếu nguồn hoặc hai tài liệu có hiệu lực mâu thuẫn, ghi điểm cần làm rõ. Có thể báo một rủi ro hoặc vấn đề sử dụng có thật, nhưng chưa tự tuyên bố một bên triển khai sai so với quy tắc tưởng tượng.

## 3. Một hồ sơ đủ để người khác bắt đầu tái hiện

| Trường | Cần ghi | Ví dụ điều dễ thiếu |
|---|---|---|
| Tiêu đề | Điều kiện kích hoạt và sai lệch cụ thể | Chỉ ghi “lỗi duyệt” |
| Phạm vi/phiên bản | Ứng dụng, bản xây dựng, cấu hình, môi trường, kênh và thiết bị khi liên quan | “Bản mới nhất” không thể xác định lại |
| Cơ sở kỳ vọng | Mã/phiên bản yêu cầu, quy tắc, AC hoặc quyết định | Chỉ dẫn một tin nhắn chưa có trạng thái xác nhận |
| Vai trò/quyền | Tài khoản thử hoặc hồ sơ quyền, đơn vị và điều kiện có hiệu lực | Tự suy mọi tài khoản có cùng quyền |
| Tiền điều kiện | Trạng thái ban đầu, chứng từ, phân công, dữ liệu liên quan | Dùng phiếu đã được gửi ở lần thử trước |
| Dữ liệu | Mã đối tượng, giá trị tiền, trạng thái chứng từ và nguồn xác nhận | Chỉ ghi “số tiền lớn” |
| Các bước | Thao tác đánh số, đủ ngắn để thực hiện và đủ rõ để phân biệt nhánh | “Bấm như bình thường” |
| Kết quả mong đợi | Phản hồi, trạng thái, dữ liệu và tác động theo tiêu chí | Mọi bước đều ghi “thành công” |
| Kết quả thực tế | Điều quan sát tại bước nào, có mốc và mã đối tượng | Chỉ đính kèm ảnh mà không mô tả |
| Bằng chứng | Mã/liên kết, nguồn, thời điểm, phạm vi bao phủ | Video dài không có đoạn hoặc ca liên quan |
| Khả năng tái hiện | Số lần đã thử, số lần thấy sai lệch và điều kiện khác nhau | “Luôn xảy ra” sau một lần thấy |
| Ảnh hưởng/ưu tiên | Hậu quả, phạm vi, lý do xử lý sớm và người xác nhận | Một trường “nghiêm trọng/gấp” không có căn cứ |
| Việc tiếp theo | Đầu mối, dữ kiện cần bổ sung, tiêu chí kiểm chứng lại/đóng | Ghi “IT xử lý” rồi mất người theo dõi |

Không cần đính kèm mọi log hoặc mọi bảng dữ liệu. Cần chọn đủ để nối từ điều kiện đến quan sát và tiêu chí. Khi thông tin chưa có, ghi chưa có và người/nguồn cần cung cấp; không điền một giá trị giả để đủ trường.

Tiêu đề tốt có thể là: **“Phiếu đủ chứng từ đúng 20.000.000 đồng được phân công trưởng bộ phận trên BUILD-A”**. Tiêu đề này chỉ ra trường hợp biên và hành vi, không khẳng định nguyên nhân hoặc hậu quả tài chính chưa được quan sát.

## 4. Viết các bước tái hiện có thể thực hiện lại

### 4.1. Bắt đầu từ trạng thái xác định

Một bước “mở phiếu” chưa cho biết phiếu mới hay đã có phân công. Với ca gửi mới, cần mã riêng chưa có cấp/phân công; với ca sửa cấp, phải có lịch sử ban đầu được chuẩn bị đúng.

Không dùng lại cùng một phiếu rồi bỏ qua tác động của lần gửi trước. Có thể tạo dữ liệu mới cho mỗi lượt hoặc có cơ chế đặt lại đã được xác nhận. Ghi cách đặt lại cùng phạm vi lịch sử được giữ; không xóa bằng chứng của lỗi chỉ để ca sau dễ chạy.

### 4.2. Tách hành động khỏi kỳ vọng

Ví dụ:

1. Mở phiếu TEST-200-A thuộc vai trò lập đã được chuẩn bị.
2. Xác nhận số tiền 20.000.000 đồng, chứng từ đủ, chưa có phân công theo dữ liệu đầu vào.
3. Thực hiện hành động gửi phiếu.
4. Khi thao tác hoàn tất theo tín hiệu đã được xác định, xem kết quả/cấp hiển thị và đối chiếu bản ghi phân công bằng cùng mã phiếu.
5. Lưu mốc thực hiện, phản hồi và lịch sử liên quan.

Kỳ vọng và thực tế được ghi ở trường riêng: giám đốc theo quy tắc, trưởng bộ phận theo quan sát giả lập. Không viết bước “kiểm tra lỗi chọn sai” vì bước đó đã ngầm coi lỗi chắc chắn có mặt.

Nếu xử lý bất đồng bộ, phải xác định tín hiệu hoàn tất và cửa sổ quan sát theo thiết kế đã xác nhận. Chờ tùy ý hai giây rồi chưa thấy bản ghi chưa đủ chứng minh hệ thống sẽ không tạo tác động về sau.

### 4.3. Thu nhỏ điều kiện mà vẫn giữ bằng chứng

Khi lỗi chỉ xảy ra trong một luồng dài, có thể tìm tập bước tối thiểu tái hiện cùng sai lệch. Giữ lại ca gốc và ghi rõ ca rút gọn đã thử hay mới đề xuất. Không tự bỏ bước đổi quyền, sửa dữ liệu hoặc gửi lại nếu chưa biết nó có góp phần kích hoạt lỗi không.

Nếu có nhiều trình duyệt/thiết bị, chỉ nêu những tổ hợp đã quan sát. Một lỗi thấy trên một thiết bị không tự là lỗi ở mọi thiết bị; một lần không thấy ở thiết bị khác cũng không bác bỏ bằng chứng gốc.

## 5. Chọn bằng chứng theo điều cần chứng minh

| Điều cần kết luận | Bằng chứng phù hợp | Giới hạn cần biết |
|---|---|---|
| Người dùng thấy thông báo gì | Ảnh/đoạn ghi thao tác, đầu vào, thời điểm, bản thử | Chưa chứng minh trạng thái phía xử lý |
| Cấp thực được chọn | Phản hồi và bản ghi/lịch sử phân công có nguồn rõ | Cần phân biệt cấp hiện tại với cấp ban đầu |
| Không chọn cấp trước bổ sung | Dấu vết thứ tự/tác động đủ bao phủ thao tác | Ảnh cuối không chứng minh chưa từng tạo cấp tạm |
| Thời gian chờ được tính đúng | Mốc phân công đầu, mốc bắt đầu thực, công thức và cửa sổ | Đồng hồ, dữ liệu thiếu hoặc mốc khác nghĩa có thể làm sai phép tính |
| Bản gửi lại tạo tác động lặp hay không | Mã ý định/sự kiện, từng lần truyền và kết quả cuối | Dòng báo cáo bị nhân không tự chứng minh tác động thực bị nhân |
| Tác vụ không hoàn thành | Bước người dùng thực hiện, phản hồi, điều kiện trợ giúp | Phải tách tự hoàn thành với hoàn thành sau trợ giúp |

### 5.1. Giữ khóa, mốc và phiên bản

Mã phiếu giúp nối ảnh, phản hồi, log và bản ghi đúng đối tượng. Mã từng lần gọi hoặc theo dõi kỹ thuật hỗ trợ tìm đường xử lý nhưng có thể khác mã nghiệp vụ. Ghi nghĩa của chúng khi liên kết; không nối chỉ vì số tiền và thời gian gần nhau.

Ghi ngày, giờ, múi giờ và nguồn của mốc. Thời điểm sự kiện nghiệp vụ, thời điểm bên nhận có dữ liệu và thời điểm người kiểm tra chụp màn hình không tự tương đương. Nếu nguồn chỉ có trạng thái hiện tại, cần lịch sử/ảnh chụp phù hợp để chứng minh tình trạng trước khi sửa.

### 5.2. Đủ dùng và đúng quyền

Dùng dữ liệu giả hoặc dữ liệu thử được phép, che thông tin không cần cho việc tái hiện. Không sao chép mật khẩu, thông tin xác thực hoặc toàn bộ dữ liệu khách hàng vào một báo lỗi. Việc người điều tra có mã giao dịch không tự cấp quyền xem mọi thông tin của giao dịch đó.

Các tên tệp bằng chứng trong bài chỉ là **tham chiếu khái niệm**, không phải yêu cầu tạo thêm tệp hay dấu hiệu tệp đã tồn tại. Trong dự án, bằng chứng được lưu ở nơi nhóm thống nhất, có quyền truy cập và đủ ổn định để kiểm chứng lại.

## 6. Tình huống xuyên suốt: quy tắc duyệt phiếu

Quy trình dùng đồng Việt Nam và phải giữ thứ tự:

1. Kiểm tra số tiền là **số nguyên dương**; không tự làm tròn số thập phân.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung **trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận, từ 20.000.000 đồng chọn giám đốc.
4. Cần đo chờ xử lý và tỷ lệ sai cấp.

Chọn đúng cấp chưa có nghĩa phiếu đã được duyệt hoặc người đang thao tác có quyền quyết định với phiếu đó. Chính sách quyền cá nhân, đơn vị và ủy quyền cần căn cứ riêng nếu thuộc phạm vi. Bài chỉ đánh giá cấp theo điều kiện tiền/chứng từ đã được cung cấp.

Giả định **RQ-PH 1.0** là cơ sở học tập đã diễn đạt quy tắc thành:

| Mã | Tiêu chí |
|---|---|
| AC1 | Tiền không nguyên dương dừng trước chọn/tạo cấp hoặc phân công |
| AC2 | Tiền hợp lệ, chứng từ thiếu: trả bổ sung trước chọn/tạo cấp hoặc phân công |
| AC3 | Đủ điều kiện, dưới 20.000.000 đồng chọn trưởng bộ phận |
| AC4 | Đủ điều kiện, từ 20.000.000 đồng chọn giám đốc |
| AC5 | Phản hồi phân biệt lỗi tiền, cần bổ sung và đã vào hàng đợi; không gọi chọn cấp là đã duyệt |

Mã/phiên bản và AC5 là phần làm rõ giả lập để thực hành hồ sơ, không khẳng định một tài liệu dự án thật đã được phê duyệt.

Trong tập ca, tiền là giá trị đã chuẩn hóa; dấu chấm tách hàng nghìn, 1,5 là số thập phân. Chứng từ đủ/thiếu có nguồn xác nhận trong dữ liệu thử. Mỗi ca dùng phiếu mới riêng chưa có cấp/phân công. Chuỗi nhập, loại chứng từ thật, quyền và tác động đồng thời cần được đặc tả bổ sung khi triển khai thực tế.

## 7. Hồ sơ mẫu: chọn sai cấp tại đúng ngưỡng

Đây là **một lần quan sát giả lập** để hướng dẫn cách ghi hồ sơ, không phải kết quả kiểm tra phần mềm thật.

| Trường | Nội dung mẫu DEF-01 |
|---|---|
| Tiêu đề | Phiếu đủ chứng từ đúng 20.000.000 đồng được phân công trưởng bộ phận trên BUILD-A |
| Cơ sở | RQ-PH 1.0, AC4: từ 20.000.000 đồng chọn giám đốc khi đủ điều kiện |
| Phiên bản/môi trường | BUILD-A 0.9, môi trường UAT riêng, cấu hình RULE-PH 1.0; không có tác động nghiệp vụ thật |
| Vai trò | Tài khoản thử người lập đã được xác nhận quyền tạo/gửi phiếu trong phạm vi ca; chưa kiểm tra quyền quyết định duyệt |
| Tiền điều kiện | TEST-200-A mới, chưa có cấp/phân công; chứng từ đủ được xác nhận theo bộ dữ liệu thử; không có thay đổi đồng thời |
| Dữ liệu | Số tiền chuẩn hóa 20.000.000 đồng, chứng từ đủ |
| Bước | Chuẩn bị đúng tiền điều kiện; mở/kiểm tra dữ liệu; gửi; chờ tín hiệu hoàn tất đã chốt; đối chiếu phản hồi và cấp thực theo mã phiếu |
| Kỳ vọng | Chọn giám đốc, ghi nhận phân công đầu theo mô hình; phản hồi không gọi đó là đã duyệt |
| Thực tế | Sau khi hoàn tất, phản hồi và bản ghi phân công đầu đều là trưởng bộ phận; chưa có quyết định duyệt trong ca |
| Bằng chứng tham chiếu | EV-01: dữ liệu/phiên bản/tiền điều kiện; EV-02: phản hồi; EV-03: lịch sử phân công gắn TEST-200-A; cùng nhật ký thời điểm của lần thực hiện |
| Khả năng tái hiện | Đã quan sát một lần trong đề; chưa có dữ kiện để nói mọi lần đều xảy ra |
| Ảnh hưởng | Vi phạm cấp bắt buộc ở đúng ngưỡng trong ca. Nguy cơ đưa phiếu đến cấp không phù hợp; chưa có bằng chứng phê duyệt tài chính sai hoặc phạm vi mọi phiếu bị ảnh hưởng |
| Nguyên nhân | Chưa xác định. Dấu so sánh, cấu hình hoặc đường xử lý là các hướng cần kiểm tra, chưa phải kết luận |
| Cần làm tiếp | Giao đầu mối kỹ thuật phân tích/sửa; kiểm chứng đúng biên và nhánh liên quan; người có trách nhiệm xác nhận mức ảnh hưởng, ưu tiên và điều kiện đóng |

Bằng chứng EV-03 làm rõ đây là sai cấp thực, không chỉ sai nhãn. Nếu hồ sơ chỉ có EV-02, người phân tích cần ghi thêm giới hạn và yêu cầu nguồn đối chiếu trước khi kết luận tầng dữ liệu.

### 7.1. Kế hoạch kiểm chứng lại

Sau khi có bản sửa xác định, chuẩn bị các ca độc lập với tiền 19.999.999; 20.000.000; 20.000.001 đồng, chứng từ đủ. Kỳ vọng lần lượt trưởng bộ phận, giám đốc, giám đốc. Kiểm tra nơi thực thi quy tắc và đầu ra, không chỉ cập nhật ảnh/nhãn.

Đánh giá hồi quy nhánh chứng từ và tiền không hợp lệ nếu thay đổi chạm thành phần dùng chung. Phạm vi hồi quy phải dựa vào thay đổi và ảnh hưởng; danh sách ba giá trị không tự là toàn bộ kiểm chứng hệ thống.

Nếu ai đề nghị sửa AC4 thành “trên 20 triệu” để BUILD-A đạt, đó là thay đổi ngữ nghĩa tại biên, trái dữ kiện bài. Giữ quy tắc từ ngưỡng và sửa phần thực thi. Không làm cho bằng chứng mất ý nghĩa bằng cách đổi kỳ vọng sau khi thấy kết quả.

### 7.2. Một hồ sơ khác cho lỗi chứng từ

Giả định **DEF-02**: phiếu TEST-DOC-A có tiền 19.999.999 đồng, chứng từ thiếu, chưa phân công. Bản thử tạo cấp trưởng bộ phận rồi mới trả bổ sung; lịch sử thể hiện rõ thứ tự, dù màn hình cuối không hiện cấp.

Kỳ vọng theo AC2 là chưa chọn/tạo cấp/phân công trước khi đủ chứng từ. DEF-02 chưa đạt AC2; không đóng vì cuối cùng cũng trả bổ sung. Bằng chứng cần giữ điều kiện, phản hồi và lịch sử tác động, không chỉ ảnh cuối.

DEF-01 và DEF-02 nên có kết luận riêng vì điều kiện/quy tắc bị vi phạm khác nhau. Chúng có thể cùng hoặc khác nguyên nhân, chưa biết trước điều tra. Có thể liên kết một nhóm sửa nếu có căn cứ, nhưng không gộp mất khả năng kiểm chứng từng nghĩa vụ.

## 8. Mức ảnh hưởng: đánh giá hậu quả của sai lệch

Mức ảnh hưởng, thường được gọi là severity trong công cụ quản lý lỗi, mô tả hậu quả đối với công việc và kết quả trong phạm vi được xét. Nhóm cần thống nhất thang riêng và người xác nhận; không suy ý nghĩa của một nhãn S1/S2 từ hệ thống khác.

Bài dùng thang **minh họa H1–H4**. Nó là quy ước học tập, không phải chuẩn dùng chung:

| Mức | Nghĩa minh họa | Câu hỏi cần kiểm tra trước khi gắn |
|---|---|---|
| H1 — ảnh hưởng rất lớn | Tác vụ thiết yếu không thể thực hiện trong phạm vi rộng, hoặc có nguy cơ tác động nghiêm trọng đến tiền/quyền/toàn vẹn dữ liệu mà cơ chế ngăn/phục hồi chưa đủ | Điều gì đã được quan sát, phạm vi nào, kiểm soát còn lại có thực sự bảo vệ không? |
| H2 — ảnh hưởng lớn | Một quy tắc hoặc kết quả nghiệp vụ quan trọng không được đáp ứng, hoặc một nhóm cần thiết không hoàn thành công việc trong phạm vi | Có đường thay thế được phép không, hậu quả và nhóm bị ảnh hưởng ra sao? |
| H3 — ảnh hưởng vừa | Một phần tác vụ bị cản trở nhưng có cách thực hiện khác đã được xác nhận, kết quả bắt buộc vẫn được bảo vệ trong điều kiện nêu | Đường thay thế có thực hiện được, cần công sức gì và có làm sai kiểm soát không? |
| H4 — ảnh hưởng nhỏ trong phạm vi quan sát | Vấn đề trình bày/diễn đạt hoặc tiện dụng chưa làm sai kết quả hay ngăn tác vụ trong ca đã xem | Đã kiểm tra nội dung, nhóm người dùng và khả năng nhận biết đủ chưa? |

Một lỗi giao diện không tự là H4. Nhãn nhầm “đã duyệt” có thể khiến người dùng thực hiện bước nghiệp vụ sai; mất dấu thập phân hoặc che lỗi có thể ảnh hưởng tiền. Một lỗi “kỹ thuật” cũng không tự là H1: cần mô tả hậu quả theo công việc, dữ liệu và phạm vi.

Với DEF-01, đề xuất H2 theo thang minh họa có căn cứ là vi phạm quy tắc cấp quan trọng trong ca. Nếu điều tra cho thấy lan rộng, vượt quyền thực sự hoặc có tác động nghiêm trọng khác, đánh giá lại với bằng chứng. Chưa được dùng một ca để khẳng định mọi phiếu bị sai hoặc đã có người duyệt trái quyền.

DEF-02 cũng có thể đề xuất H2 theo nghĩa vi phạm kiểm soát trình tự, nhưng mức xác nhận phải xét tác động thực, phạm vi và cơ chế còn lại. Không xếp nhỏ chỉ vì cấp tạm không hiện trên màn hình.

### 8.1. Hậu quả thực tế và hậu quả tiềm tàng

Ghi tách: “đã chọn sai cấp trong ca” là hậu quả quan sát; “có thể dẫn tới quyết định sai thẩm quyền nếu không có kiểm soát khác” là nguy cơ cần đánh giá. Không chờ có thiệt hại thật mới ghi mức ảnh hưởng đáng kể, nhưng cũng không trình bày thiệt hại tiềm tàng thành sự kiện đã xảy ra.

Nếu có cơ chế ngăn ở bước sau, kiểm chứng nó có áp dụng thật và phạm vi nào. Nó có thể giảm hậu quả nhưng không tự làm lỗi quy tắc trước đó biến mất. Ghi kiểm soát và phần nghĩa vụ vẫn chưa đáp ứng.

### 8.2. Cách làm thay thế phải được xác nhận

“Tải dữ liệu rồi tự sửa trong bảng” chưa tự là cách thay thế chấp nhận được. Cần xem đúng quyền, tính toàn vẹn, công sức, khả năng nhầm và cách đối soát. Nếu không có cơ chế được phép, không dùng giải pháp thủ công tưởng tượng để giảm mức ảnh hưởng.

Với sai cấp tại ngưỡng, cách sửa “đổi tiền thành 19.999.999 đồng để qua” làm sai dữ liệu, không phải cách thay thế hợp lệ. Sửa trực tiếp bản ghi cũng cần quyền và quy trình; không phải ai điều tra được là được phép sửa.

## 9. Độ ưu tiên: quyết định xử lý trong hoàn cảnh cụ thể

Độ ưu tiên, thường được gọi là priority, xác định việc nào cần được xử lý trước, với nguồn lực, phụ thuộc và mốc quyết định hiện tại. Nó cần có người hoặc nhóm được giao quyền tổ chức xử lý.

Thang **giả lập P0–P3**:

| Mức | Ý nghĩa tổ chức xử lý trong bài |
|---|---|
| P0 | Cần điều phối hành động ngay trong tình huống đang gây hoặc sắp gây hậu quả không thể chờ theo đánh giá có thẩm quyền |
| P1 | Phải xử lý/kiểm chứng hoặc có quyết định hợp lệ trước mốc chấp nhận/sử dụng phần liên quan |
| P2 | Đưa vào kế hoạch xác định sau khi đánh giá phụ thuộc và rủi ro; ghi người/mốc thực tế, không coi là đã chấp nhận |
| P3 | Xem xét trong danh sách công việc với căn cứ và thời điểm rà soát; không đồng nghĩa đóng hoặc bỏ nghĩa vụ |

Các nhãn chỉ minh họa. Một tổ chức khác có thể dùng P1 là mức khẩn nhất hoặc dùng tên khác. Trước khi đọc báo cáo, hiểu định nghĩa và quyền gắn nhãn tại nơi làm việc.

### 9.1. Căn cứ ưu tiên phải được viết riêng

Xem xét:

- Mức ảnh hưởng và độ chắc chắn của bằng chứng.
- Phần nào đang hoặc sắp được sử dụng, nhóm/dữ liệu phơi bày và thời điểm quyết định.
- Có đang chặn nhiều ca hoặc ngăn thu bằng chứng cho một tiêu chí bắt buộc không?
- Có phụ thuộc cần giải quyết trước, biện pháp tạm được phép hoặc cơ chế giới hạn phạm vi không?
- Nguồn lực và thời gian cần để phân tích, khắc phục, kiểm chứng lại; phần chưa ước tính phải ghi chưa có.

Mức ưu tiên thấp hơn trong kế hoạch không làm mức ảnh hưởng tự giảm. Ngược lại, việc cần xử lý sớm vì lịch kiểm chứng không làm một lỗi trình bày tự trở thành mất toàn vẹn dữ liệu.

### 9.2. Ví dụ hai trục độc lập

| Tình huống giả lập | Ảnh hưởng | Căn cứ ưu tiên riêng |
|---|---|---|
| DEF-01 sai cấp ở đúng ngưỡng; quyết định UAT phần này sắp diễn ra | Đề xuất H2 vì vi phạm quy tắc cấp | Đề xuất P1: chưa đủ cơ sở chấp nhận phần chọn cấp trước khi sửa/kiểm chứng; chưa có tác động thật để tự gọi P0 |
| Một lỗi ở chức năng chưa được đưa vào phạm vi sử dụng, được khóa truy cập bằng biện pháp đã kiểm chứng | Có thể vẫn H2 theo hậu quả nếu dùng | Có thể lập kế hoạch theo phạm vi có thẩm quyền; phải giữ biện pháp khóa, điều kiện mở và phần chưa kiểm chứng, không tuyên bố chức năng đã đạt |
| Liên kết bằng chứng UAT không mở được dù nội dung sản phẩm chưa phát hiện sai | Ảnh hưởng đến đánh giá sản phẩm chưa xác định | Việc khôi phục bằng chứng có thể cần trước mốc quyết định vì đang chặn kiểm chứng; không tự tăng severity sản phẩm |
| Một nhãn thiếu một ký tự nhưng người dùng vẫn hiểu, kết quả đúng; đã có bằng chứng phạm vi | Có thể H4 theo quy ước bài | Có thể xử lý sớm nếu sửa nhỏ trong cửa sổ phù hợp; điều đó không nâng hậu quả thành H1 |

Ưu tiên còn chịu giới hạn của nghĩa vụ bắt buộc. Không hạ DEF-01 xuống “để sau” rồi vẫn chấp nhận cùng phần chọn cấp và cùng phạm vi chưa sửa như đã đạt. Nếu thay phạm vi sử dụng, cần quyết định và bằng chứng cho biện pháp giới hạn; đó là một quyết định riêng.

## 10. Phân loại cùng nhau trước khi tranh luận nhãn

Phiên phân loại lỗi nên đi từ dữ kiện đến quyết định, thay vì bắt đầu bằng việc giảm hoặc tăng nhãn.

1. **Kiểm tra đủ thông tin:** có phiên bản, tình huống, mã đối tượng, tiêu chí và quan sát chưa?
2. **Xác nhận loại vấn đề:** lỗi so với cơ sở, điểm cần làm rõ, dữ liệu/môi trường, đề nghị thay đổi hay nhiều phần có liên kết?
3. **Xác định hậu quả:** đã thấy gì, có thể ảnh hưởng gì, phạm vi nào biết/chưa biết và kiểm soát nào đã kiểm chứng?
4. **Đề xuất/xác nhận mức ảnh hưởng:** theo thang của nhóm, kèm căn cứ; ghi ai có quyền xác nhận.
5. **Quyết định độ ưu tiên:** nêu mốc, phạm vi sử dụng, phụ thuộc và người tổ chức xử lý.
6. **Giao việc:** đầu mối phân tích/sửa, dữ kiện cần bổ sung, thời hạn thực tế và người kiểm chứng.
7. **Chốt điều kiện đóng:** cần bản nào, ca nào, bằng chứng gì và ai xác nhận.

Nếu đang bất đồng, ghi hai lập luận và dữ kiện cần bổ sung. Không lấy số người đồng ý hoặc chức danh cao hơn làm thay cho một quy tắc đã rõ. Người có quyền quyết định ưu tiên vẫn cần thấy giới hạn và nghĩa vụ chưa đáp ứng.

### 10.1. Các loại vấn đề cần phân biệt

| Dữ kiện | Phân loại có thể dùng | Việc tiếp theo |
|---|---|---|
| Quy tắc từ ngưỡng đã rõ, cấp thực bị chọn sai | Lỗi so với AC4 | Sửa/kiểm chứng sản phẩm; không đổi kỳ vọng để khớp |
| Chưa có quy tắc người thay thế khi người duyệt không có hiệu lực | Điểm cần làm rõ/ngoại lệ | Chủ quy trình xác nhận theo quyền; chưa tự cho chuyển xuống cấp thấp |
| Ca không đăng nhập được vì tài khoản thử chưa được cấp | Vấn đề chuẩn bị dữ liệu/quyền hoặc môi trường, tùy điều tra | Giao đầu mối cấp/kiểm tra; ghi ca bị chặn, không tự đạt/chưa đạt quy tắc cấp |
| Người dùng đề nghị thêm xuất báo cáo chưa có trong phạm vi | Đề nghị cần phân tích phạm vi | Kiểm tra yêu cầu hiện có, giá trị và ảnh hưởng trước quyết định |
| Thông báo có nhưng người dùng không thể hoàn thành tác vụ đã được yêu cầu | Có thể là lỗi khả năng sử dụng so với tiêu chí | Ghi tác vụ, quan sát, trợ giúp và dữ kiện; không bác bỏ chỉ vì “giao diện đúng mẫu” |
| Phản hồi đúng nhưng công cụ quan sát tác động bị mất dữ liệu | Thiếu bằng chứng cho ca, đồng thời có thể có lỗi công cụ riêng | Giữ trạng thái chưa đủ bằng chứng; sửa phương pháp/thu lại, không tự suy tác động |

Phân loại không nhằm chuyển vấn đề khỏi trách nhiệm của nhóm. Một ca bị chặn vẫn ảnh hưởng tiến độ UAT và cần đầu mối. Một yêu cầu chưa rõ vẫn có rủi ro sử dụng nếu không được quyết định.

### 10.2. Giao đến đầu mối đã tiếp nhận

Không chỉ ghi “kỹ thuật”, “nghiệp vụ” hoặc “đối tác”. Cần đầu mối được phân công và biết nhiệm vụ, cùng nhóm/vai trò khi phù hợp. Nếu chưa có người hoặc thời hạn, ghi chờ phân công và người có quyền cần tháo gỡ; không tạo cảm giác đã có cam kết.

Người hỏi/người ghi báo lỗi có thể cung cấp thêm điều kiện. Kỹ thuật phân tích nguyên nhân và bản sửa. Kiểm thử/người dùng đại diện kiểm chứng đúng phần theo vai trò. Chủ quy trình xác nhận nghĩa nghiệp vụ khi cần; người có quyền quyết định nghiệm thu hoặc sử dụng xem phần còn lại. Không tự suy tất cả quyền đó thuộc BA hoặc cấp duyệt phiếu.

## 11. Khi lỗi không xuất hiện lại ngay

Một lần không tái hiện được chưa phủ định một bằng chứng đã quan sát. Có thể trạng thái, quyền, cấu hình, dữ liệu, thời điểm hoặc xử lý đồng thời khác nhau. Cần thu hẹp khác biệt bằng các phép kiểm tra có mục đích.

### 11.1. Ghi tần suất theo những lần thật đã thử

Giả định một lỗi xuất hiện hai lần trong năm lượt dưới điều kiện đã ghi. Báo “2/5 lượt quan sát có sai lệch”, kèm danh sách mã/thời điểm. Không suy 40% mọi giao dịch tương lai sẽ lỗi hoặc rằng một thành phần cụ thể có xác suất hỏng 40%.

Nếu chỉ thử lại những phiếu đã bị ảnh hưởng, ghi đúng nhóm. Nếu mỗi lượt có đầu vào khác, không gộp thành một tần suất với tên “cùng điều kiện” mà không giải thích khác biệt.

### 11.2. Một kế hoạch điều tra có thể gồm

- Đối chiếu phiên bản ứng dụng, cấu hình quy tắc và danh mục người nhận giữa lượt lỗi/lượt không lỗi.
- Xem tiền điều kiện: phiếu mới, trạng thái chứng từ, lịch sử, quyền và dữ liệu có thay đổi không.
- Nối mã phiếu với từng lần gọi/nhận/xử lý, nhất là khi có timeout hoặc thử lại.
- Xem các hành động cùng thời điểm có thể tác động đến đối tượng; ghi giả thuyết trước khi kết luận.
- Chuẩn bị phép thử kiểm soát cho một khác biệt có ý nghĩa, giữ các điều kiện còn lại rõ ràng.

Đây là các hướng phân tích, không phải chỉ định phải thử mọi tổ hợp. Không thay đổi liên tục môi trường và dữ liệu rồi mất khả năng biết yếu tố nào khác. Nếu phép thử không tạo thêm thông tin, ghi điều chưa biết và chuyển đúng chuyên môn.

### 11.3. Trạng thái phù hợp khi chưa kết luận

Có thể ghi đang điều tra, chờ bổ sung, chưa tái hiện lại hoặc bị chặn, với bằng chứng cũ còn nguyên. Nếu quyết định đóng vì không còn áp dụng, được thay thế hoặc xác nhận không phải lỗi, cần lý do, căn cứ, phạm vi và người có quyền; không đóng chỉ vì một lượt sau không thấy.

Khi phát hiện đã sửa ở một bản khác, cần kiểm chứng đúng phiên bản được đề nghị chấp nhận. Không dùng việc lỗi không thấy trên máy phát triển để kết luận môi trường UAT đã có bản sửa.

## 12. Kiểm chứng lại và xác nhận đóng

Một vòng xử lý có thể đi qua: mới ghi nhận → đã phân loại/giao → đang phân tích/sửa → có bản sửa → chờ kiểm chứng → chờ xác nhận đóng → đã đóng. Trạng thái thực tế tùy công cụ, nhưng cần biết “có bản sửa” chưa bằng “đã đạt”.

### 12.1. Thực hiện lại đúng vấn đề gốc

Nhận mã bản sửa/cấu hình và mô tả thay đổi. Kiểm tra tiền điều kiện, dùng dữ liệu riêng hoặc đặt lại có kiểm soát, thực hiện ca gốc với phương pháp quan sát đáp ứng đúng tiêu chí.

Với DEF-02, nếu chỉ thấy phản hồi bổ sung đúng mà không có lịch sử đủ bao phủ thao tác, chưa thể xác nhận phần không tạo cấp/phân công. Cần nguồn quan sát đúng, không chỉ ảnh mới đẹp hơn.

Với DEF-01, nếu chỉ sửa nhãn hiển thị nhưng bản ghi vẫn chọn trưởng bộ phận, chưa xử lý lỗi cấp thực. Nếu bản ghi đúng nhưng màn hình sai, có thể phần gốc đã sửa và còn phát hiện phản hồi riêng; phải kiểm tra theo bằng chứng chứ không tự đóng mọi phần.

### 12.2. Đánh giá hồi quy theo ảnh hưởng

Một thay đổi trong bảng quy tắc dùng chung có thể ảnh hưởng cả dưới/đúng/trên ngưỡng và nhánh thiếu chứng từ. Một thay đổi chữ hiển thị có thể không cần mọi ca chức năng, nhưng cần xác nhận ngữ nghĩa/trạng thái không gây hiểu nhầm ở nhóm liên quan.

Nhóm chọn kiểm chứng tương xứng thay đổi và rủi ro, ghi phạm vi chưa chạy. Không chỉ chạy lại một trường hợp thuận lợi; cũng không tự đặt nghĩa vụ chạy mọi phép thử cho mọi sửa nhỏ.

### 12.3. Giữ lịch sử và điều kiện quyết định

Lưu kết quả trước/sau, phiên bản, bằng chứng, thời điểm, người thực hiện và người xác nhận. Nếu sửa quá hạn, giữ hạn cũ và mốc thực tế; nếu có gia hạn, lưu quyết định và lý do.

Đóng hồ sơ lỗi trong phạm vi ca không tự là nghiệm thu sản phẩm hoặc quyền đưa vào sử dụng. Báo cáo tổng hợp cần nêu lỗi còn mở, phần chưa kiểm chứng và điều kiện quyết định. Nếu có cơ chế chấp thuận có điều kiện, cần đúng người, phạm vi, điều kiện và giới hạn; bài không tự tạo một ngoại lệ cho quy tắc bắt buộc.

## 13. Bằng chứng sai số báo cáo và rủi ro quyết định

### 13.1. Bộ REP-DEF-01 giả lập

Đây là một bộ dữ liệu độc lập với các ca DEF-01/02, không phải kết quả một lần chạy của BUILD-A. Mỗi dòng là mã phiếu duy nhất. Chốt lúc **09:00**, cùng ngày/cùng múi giờ, tính phút lịch. A–D có tiền nguyên dương, chứng từ đủ. X có tiền không hợp lệ; Y có tiền hợp lệ nhưng thiếu chứng từ suốt cửa sổ.

| Mã | Tiền, đồng | Phân công ban đầu | Thay đổi | Tình trạng lúc 09:00 |
|---|---:|---|---|---|
| A | 10.000.000 | Trưởng bộ phận 08:00 | Không | Bắt đầu xem xét 08:10 |
| B | 20.000.000 | Trưởng bộ phận 08:05 | Sửa giám đốc 08:12 | Bắt đầu 08:25 |
| C | 25.000.000 | Giám đốc 08:15 | Không | Chưa bắt đầu |
| D | 5.000.000 | Trưởng bộ phận 08:20 | Không | Đã bắt đầu, thiếu mốc; trạng thái xác nhận từ nguồn riêng |
| X | 0, chứng từ đủ | Trưởng bộ phận 08:30 | Không | Chưa bắt đầu |
| Y | 9.000.000, chứng từ thiếu | Trưởng bộ phận 08:35 | Không | Chưa bắt đầu |

Trong mô hình học tập, định nghĩa đã được thống nhất:

    Chờ = mốc thực sự bắt đầu xem xét − mốc phân công ban đầu

    Sai cấp ban đầu = số phiếu đủ điều kiện chọn sai cấp lần đầu
                       / số phiếu đủ điều kiện đã phân công lần đầu

Sửa cấp không xóa lỗi hoặc đặt lại mốc. Không dùng hoàn tất thay bắt đầu; bổ sung trước đủ điều kiện vào hàng đợi là đoạn riêng nếu cần đo. Các định nghĩa này cần có nguồn xác nhận trong dự án thật, không chỉ tồn tại như suy luận của người làm báo cáo.

### 13.2. Kết quả kỳ vọng để làm căn cứ báo lỗi

- Nhóm đủ điều kiện A–D: **bốn phiếu**, B sai cấp lần đầu; tỷ lệ **1/4 = 25%**.
- A chờ **10 phút**, B chờ **20 phút** từ 08:05; trung bình của **hai phiếu đã bắt đầu và đủ mốc** là **15 phút**.
- C chưa bắt đầu: **một phiếu**, tuổi chờ **45 phút** tại 09:00.
- D đã bắt đầu nhưng thiếu mốc: **một trường hợp thiếu dữ liệu**, không phải pending hoặc không phút.
- X/Y là **hai lỗi kiểm soát đầu vào** báo riêng, không thêm vào mẫu số bốn phiếu để làm loãng tỷ lệ. Nếu mẫu số rỗng ở một nhóm khác, tỷ lệ chưa xác định, không tự là 0%.

Chưa có mục tiêu chờ hoặc hiện trạng trước thay đổi, nên chưa thể nói 15 phút là đạt/cải thiện. Thời gian chờ không tự là thời gian lao động tiết kiệm để đổi thành tiền.

### 13.3. Viết phát hiện từ quan sát báo cáo

Giả định một báo cáo chỉ dùng cấp hiện tại rồi hiển thị “0% sai cấp ban đầu”. Có thể ghi **DEF-REP-01**: theo REP-DEF-01 và công thức, B phải nằm trong tử số; đầu ra 0% không đáp ứng định nghĩa. Bằng chứng gồm dữ liệu nguồn, lịch sử B, bộ lọc/thời điểm và đầu ra báo cáo.

Nếu báo cáo còn loại C/D và gọi số trung bình là “chờ mọi phiếu”, ghi phát hiện phạm vi/diễn giải liên quan. Chúng có thể chung thay đổi nhưng tiêu chí và kết quả cần kiểm chứng riêng. Không gộp thành “báo cáo lỗi nặng” mà thiếu dòng dữ liệu làm căn cứ.

Ảnh hưởng là nguy cơ người quản lý không nhìn thấy sai cấp và hàng đợi. Mức độ phụ thuộc quyết định dùng báo cáo, nhóm người dùng, nguồn kiểm soát khác và phạm vi sử dụng; không mặc định mọi lỗi báo cáo là nhỏ hoặc đều gây mất tiền thực tế.

## 14. Hai ví dụ độc lập về bằng chứng tích hợp

### 14.1. Hoàn tiền: báo cáo lặp dòng khác với tác động lặp

Dữ kiện: đơn hàng **900.000 đồng**, hai lần hoàn **300.000 đồng** và **200.000 đồng**, yêu cầu thứ hai gửi trùng. Giả định RF-01/RF-02 là hai ý định hợp lệ riêng, bản sau vẫn cùng RF-02/cùng nội dung; cả hai hoàn tất đúng một lần, không có phí hoặc điều chỉnh khác.

Tổng hoàn đúng **500.000 đồng**, giá trị còn lại **400.000 đồng**. Nếu tính bản trùng thành khoản mới, số sai là **700.000/200.000 đồng**. Tổng sai vẫn dưới 900.000 đồng, nên chỉ kiểm tra không vượt đơn không đủ ngăn trùng.

Nếu một bảng nối lặp cùng mã giao dịch cuối qua hai lần gửi RF-02, nó có thể gây đếm lặp báo cáo mà chưa chứng minh đã có hai tác động tài chính. Báo lỗi cần ý định, từng lần gửi, mã kết quả cuối, trạng thái và nguồn xác nhận. Nếu nguồn thực cho hai kết quả khác nhau cùng ý định, ghi rõ bằng chứng và người có quyền điều tra/xử lý; không tự sửa sổ hoặc tạo giao dịch bù.

Timeout không chứng minh chưa hoàn. Không tự đổi mã ý định để thử lại hoặc quy kết đối tác hoàn hai lần từ một ảnh báo cáo. Mức ảnh hưởng được đánh giá theo sai lệch đã xác nhận và hậu quả có căn cứ, kèm phần còn chưa biết.

### 14.2. Giao hàng: chưa tìm thấy lúc chốt khác với mất vĩnh viễn

Bối cảnh đối soát sự kiện API đến khác thứ tự, trùng hoặc chưa thấy theo **mã vận đơn và mã sự kiện**. Trong một hợp đồng học tập có eventId ổn định và duy nhất trong vận đơn, cần dùng cặp khóa trong namespace đã chốt, không gộp eventId của các vận đơn khác.

Một báo lỗi “thiếu sự kiện” cần danh mục kỳ vọng độc lập, khóa còn thiếu, dữ liệu nhận đủ phạm vi và thời điểm chốt. Tổng bản nhận bằng số kỳ vọng vẫn có thể thiếu vì bản trùng che bản chưa đến. Không tự kết luận mất vĩnh viễn hoặc lỗi nguồn chỉ vì không thấy lúc chốt.

Một lỗi “trạng thái lùi khi nhận muộn” cần nội dung nguồn, thứ tự nghiệp vụ đã được xác nhận, thời điểm nhận/áp dụng và trạng thái trước/sau. Không tự đặt quy tắc luôn lấy bản đến cuối hoặc luôn lấy mã lớn nhất khi hợp đồng chưa bảo đảm nghĩa đó.

Hai ca này độc lập với phiếu duyệt và REP-DEF-01. Không áp dụng cấp duyệt 20.000.000 đồng vào hoàn tiền hoặc đưa sự kiện giao hàng vào mẫu số sai cấp. Fit-Gap hai phương án CRM và lựa chọn ba hồ sơ nhà cung cấp cũng độc lập, không cung cấp thêm dữ liệu cho hồ sơ lỗi của bài.

## 15. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu ở mục 16. Các nhánh dưới đây là dữ liệu học tập độc lập với lần quan sát DEF-01/02; không tự cộng chúng thành số lỗi hoặc tần suất sản phẩm thực tế.

### A. Viết lại một báo lỗi chưa đủ thông tin

Một người dùng ghi:

> Duyệt sai, hệ thống rất nghiêm trọng, ưu tiên cao nhất. Tôi nhập 20 triệu, thấy trưởng bộ phận. Có ảnh màn hình nhưng không biết bản thử, mã phiếu, chứng từ và chưa kiểm tra phân công. Chắc lập trình viên dùng sai dấu so sánh. Sửa ngay rồi đóng giúp.

Hãy:

1. Tách dữ kiện đã biết, thông tin thiếu, suy đoán và quyết định chưa có căn cứ.
2. Viết tiêu đề/hồ sơ nháp có trường chờ bổ sung, không tự bịa bản thử, trạng thái chứng từ hoặc nguyên nhân.
3. Nêu dữ kiện cần để phân biệt sai nhãn với sai cấp thực và xác định có đủ điều kiện áp dụng AC4 không.
4. Nêu một kế hoạch tái hiện trong môi trường thử và cách giữ bằng chứng gốc.
5. Đề xuất cách trao đổi về mức ảnh hưởng/ưu tiên khi chưa có đủ thông tin. Có nên bỏ qua phản hồi vì hồ sơ còn thiếu không?

### B. Tách mức ảnh hưởng và độ ưu tiên

Dùng thang H/P minh họa của bài, hoặc ghi cần làm rõ trước khi gắn mức nếu dữ kiện chưa đủ. Với mỗi tình huống, ghi lý do hậu quả và lý do lịch xử lý riêng:

| Nhánh | Dữ kiện giả lập |
|---|---|
| B1 | Cấp thực sai ở đúng ngưỡng như DEF-01. Phần chọn cấp đang chờ quyết định UAT, không có tác động thật trong môi trường thử |
| B2 | Một nhãn bị cắt một ký tự; đã quan sát người dùng vẫn hoàn thành đúng, dữ liệu/cấp đúng trong ca. Đội muốn sửa trong cửa sổ chỉnh giao diện hiện tại |
| B3 | Tác động quan trọng sai trong chức năng chưa thuộc phạm vi sử dụng đợt này. Biện pháp khóa truy cập đã được xác nhận, nhưng chưa có quyết định mở chức năng về sau |
| B4 | Công cụ lịch sử không thu được dữ liệu. Giao diện trả bổ sung đúng; chưa biết từng tạo cấp trước đó không. Lỗi công cụ đang chặn bằng chứng trước mốc xem xét |

Có thể bắt buộc hai trường H và P luôn có cùng số không? Với B3, điều gì phải được ghi để tránh phạm vi bị mở khi chưa có bằng chứng? Với B4, có thể gắn mức hậu quả sản phẩm cao nhất chỉ vì lịch nghiệm thu đang gần không?

### C. Phân loại kết quả và cách kiểm chứng lại

Giả định một lượt có **tám ca** trên một bản thử xác định:

- Năm ca có đầy đủ bằng chứng đáp ứng kỳ vọng trong phạm vi từng ca.
- Một ca tiền hợp lệ, chứng từ thiếu có lịch sử chọn/tạo cấp trước khi trả bổ sung.
- Một ca 20.000.000 đồng, chứng từ đủ, bản ghi phân công đầu chọn trưởng bộ phận.
- Một ca tiền hợp lệ, chứng từ thiếu có phản hồi bổ sung đúng nhưng mất nguồn lịch sử trong khoảng thực hiện.
- Chưa có quyết định nghiệm thu/sử dụng hoặc cơ chế miễn trừ nào được cung cấp.

Hãy đếm các trạng thái, ghi ba hồ sơ phù hợp cho các ca chưa kết luận đạt và đề xuất bằng chứng cần khi kiểm chứng lại. Có thể nói “đa số ca đạt nên hai lỗi còn lại không quan trọng” không? Có thể đổi AC4 để khớp ca sai không?

Nêu thêm: một người thử lại ba lần bằng dữ liệu mới và không thấy lỗi cũ. Có đủ cơ sở tự đóng không, cần đối chiếu những khác biệt nào?

### D. Báo lỗi từ REP-DEF-01

Dùng bộ dữ liệu ở mục 13. Giả định đầu ra báo cáo hiển thị:

- Sai cấp ban đầu: 0% vì chỉ đọc cấp hiện tại.
- Chờ B: 13 phút vì tính từ lúc sửa 08:12.
- C/D được ghi không phút và không có nhóm pending/thiếu dữ liệu.
- Mẫu số sai cấp được ghi sáu vì có cả X/Y.

Hãy:

1. Tính tử số/mẫu số và tỷ lệ đúng, chờ A/B, trung bình đúng phạm vi, tuổi chờ C và trạng thái D.
2. Viết hai hoặc nhiều phát hiện theo tiêu chí bị vi phạm, có dữ liệu/bằng chứng và điều kiện kiểm chứng lại; giải thích vì sao có thể liên kết chúng nhưng không làm mất từng kết quả.
3. Phân tích hậu quả đối với người dùng báo cáo và thông tin cần để xác nhận H/P.
4. Nêu vì sao số trung bình đúng không đủ kết luận đã giảm chờ hoặc tiết kiệm tiền.

### E. Tái hiện không ổn định

Trong năm lượt dùng phiếu mới có cùng cấu hình được ghi, người kiểm tra thấy phản hồi thiếu chứng từ không nhất quán ở hai lượt. Các lượt có mã/thời điểm riêng; chưa kiểm tra được mọi hành động đồng thời và chưa xác nhận nguyên nhân. Một thành viên đề nghị báo “40% mọi giao dịch sẽ sai” và đóng vì ba lượt còn lại không lỗi.

Hãy viết ghi nhận đúng, kế hoạch bổ sung bằng chứng và trạng thái theo dõi. Chỉ rõ điều gì là tần suất trong nhóm quan sát, điều gì chưa được phép suy rộng. Khi dữ kiện tương lai thay đổi kết luận, lịch sử năm lượt cần được giữ thế nào?

### F. Bằng chứng cho hai ca tích hợp độc lập

**Hoàn tiền:** dùng giả định ở mục 14. Có ba dòng truyền, RF-01 một dòng 300.000 đồng, RF-02 hai dòng 200.000 đồng cùng nối về một mã kết quả cuối đã thành công. Người dùng báo đối tác chắc chắn hoàn 700.000 đồng.

- Tính tổng đúng/giá trị còn lại.
- Nêu điều cần kiểm tra để phân biệt nhân dòng báo cáo với tác động thực lặp; có được tự ghi đã mất thêm 200.000 đồng không?
- Nêu cách ghi khi nguồn kết quả cuối chưa đủ hoặc một lời gọi timeout.

**Giao hàng:** nguồn kỳ vọng có ba cặp của một vận đơn S1/S2/S3. Tại 08:35, bên nhận có S1 và hai bản S3 cùng nội dung; S2 đến 08:40. Giả định eventId ổn định/duy nhất trong vận đơn và danh mục nguồn đầy đủ, các mốc cùng ngày/múi giờ.

- Tại 08:35 có bao nhiêu bản nhận, sự kiện duy nhất và cặp chưa thấy?
- Viết kết luận thiếu theo mốc; có thể nói mất vĩnh viễn không?
- Khi S2 đến, có sửa báo cáo cũ thành đã đủ ngay từ 08:35 không?

## 16. Gợi ý tự đối chiếu

### A. Chưa đủ để khẳng định sai cấp thực hoặc nguyên nhân

Đã biết người dùng thấy nhãn trưởng bộ phận khi họ mô tả đã nhập 20 triệu. Chưa biết giá trị chuẩn hóa, chứng từ, phiên bản, trạng thái ban đầu, quyền, mã phiếu, cấp thực hoặc các bước. “Sai toán tử” là giả thuyết; “cao nhất” chưa có căn cứ riêng cho hậu quả và lịch xử lý.

Một tiêu đề nháp có thể ghi: **“Người dùng thấy trưởng bộ phận khi gửi phiếu được mô tả là 20 triệu — chờ xác nhận dữ liệu, điều kiện và cấp thực”**. Tiêu đề còn chờ dữ kiện được cập nhật khi có căn cứ. Không tự viết “đủ chứng từ trên BUILD-A” nếu phản hồi này chưa cung cấp điều đó.

Cần mã/đầu vào đã chuẩn hóa, trạng thái chứng từ và phân công đầu; phiên bản/cấu hình; bước/thời điểm; phản hồi và nguồn cấp thực. Nếu đủ điều kiện và cấp thực là trưởng bộ phận thì đối chiếu AC4. Nếu chỉ nhãn sai, ghi vấn đề phản hồi và ảnh hưởng công việc; không tự coi nó không quan trọng.

Giữ ảnh gốc cùng ngữ cảnh, chuẩn bị phiếu thử mới và bước như mục 4, có nguồn quan sát phù hợp. Có thể tiếp nhận và ưu tiên làm rõ vì nghi vấn liên quan quy tắc cấp, nhưng mức ảnh hưởng/ưu tiên cuối cần căn cứ và đúng người. Hồ sơ chưa đủ không phải lý do bỏ phản hồi; đó là nhiệm vụ bổ sung có đầu mối.

### B. Hai căn cứ, hai quyết định

**B1:** có thể đề xuất H2 vì vi phạm quy tắc cấp quan trọng trong ca; P1 vì cần xử lý/kiểm chứng trước quyết định phần chọn cấp theo quy ước. Không tự P0 chỉ vì có chữ tài chính khi ca chưa có tác động thật; nếu có dữ kiện mới về phạm vi/nguy cơ tức thời, đánh giá lại.

**B2:** có thể H4 theo phạm vi đã quan sát, với điều kiện hậu quả/tác vụ thật sự như đề. Việc sửa trong cửa sổ hiện tại có thể được ưu tiên theo kế hoạch phù hợp, không làm hậu quả đổi thành H1. Không khẳng định mọi nhóm người dùng đều không bị ảnh hưởng từ một ca.

**B3:** hậu quả khi dùng có thể vẫn lớn. Ưu tiên được xét với phạm vi và biện pháp khóa đã xác nhận, đồng thời phải ghi điều kiện mở, đầu mối, thời hạn/kế hoạch và quyết định đúng quyền. Không ghi chức năng đã đạt hoặc tự mở khi chưa kiểm chứng; nếu biện pháp khóa không đủ, cần đánh giá lại ngay.

**B4:** sản phẩm chưa đủ bằng chứng cho tác động trong ca; chưa được gắn hậu quả cao nhất chỉ từ áp lực lịch. Việc khôi phục công cụ/bằng chứng có thể cần trước mốc quyết định, có đầu mối và ưu tiên riêng. Ca chưa được coi đạt; cũng chưa đủ dữ kiện nói chắc chắn đã tạo cấp.

Không buộc H và P cùng số. Định nghĩa thang, hậu quả, thời điểm và thẩm quyền khác nhau; ghi các lý do riêng làm cho quyết định có thể được đánh giá lại.

### C. Tám ca và kết luận có giới hạn

Có **năm đạt, hai chưa đạt, một chưa đủ bằng chứng**, tổng tám. Hai ca chưa đạt có căn cứ rõ ở AC2 và AC4. Ca mất nguồn quan sát cần hồ sơ thiếu bằng chứng/công cụ có liên kết, giữ đúng phạm vi chưa chứng minh; không tự gọi có lỗi tạo cấp nếu chưa quan sát được.

Với ca AC2, kiểm chứng bản sửa bằng dữ liệu thiếu chứng từ và lịch sử/tác động đủ để xác nhận thứ tự. Với AC4, kiểm tra cấp thực tại dưới/đúng/trên biên. Với ca thiếu bằng chứng, khôi phục phương pháp quan sát hoặc chạy lại trong điều kiện phù hợp, lưu lý do và kết quả cũ.

Đa số đạt không bù hai vi phạm bắt buộc. Không sửa AC4 thành “trên ngưỡng” để ca sai trở thành đạt; giữ dữ kiện từ 20.000.000 đồng là giám đốc. Chưa có quyết định chấp nhận trong đề nên không tự ghi đã nghiệm thu/sử dụng.

Ba lượt sau không thấy lỗi chưa tự đóng. Cần so phiên bản/cấu hình, tiền điều kiện, dữ liệu, quyền, đường thao tác, thời điểm và khả năng quan sát với ca gốc; xác nhận bản sửa và tiêu chí đóng nếu có. Giữ mọi kết quả và lý do quyết định, không xóa ca cũ.

### D. Kết quả REP-DEF-01 và ảnh hưởng quyết định

Nhóm đủ điều kiện A–D có bốn, B sai lần đầu; **1/4 = 25%**. A chờ **10**, B **20 phút** từ 08:05; trung bình hai phiếu đủ mốc **15 phút**. C chưa bắt đầu tuổi chờ **45 phút**; D một trường hợp đã bắt đầu thiếu mốc. X/Y hai lỗi đầu vào riêng.

13 phút của B chỉ đo từ mốc sửa, trái định nghĩa chờ. 0% vì đọc cấp hiện tại làm mất lỗi ban đầu. Thêm X/Y làm sai mẫu số dù hiện chưa được tính vào tử số; không được dùng lỗi đầu vào để làm tỷ lệ trông thấp hơn. Gán C/D bằng không làm sai nghĩa và che hai loại tình trạng khác nhau.

Có thể tạo phát hiện tỷ lệ/lịch sử và phát hiện phép đo/nhóm báo cáo; nếu cần tách mốc của B với cách trình bày C/D thì ghi rõ liên kết. Mỗi phát hiện cần bộ lọc/mốc, dòng dữ liệu nguồn, đầu ra, tiêu chí, cách kiểm chứng lại. Một bản sửa dùng chung chưa làm mất nhu cầu xác nhận từng kết quả.

Hậu quả tiềm tàng là người quản lý không nhận biết sai cấp, pending và dữ liệu thiếu. Để xác nhận mức ảnh hưởng/ưu tiên, cần biết ai dùng, quyết định nào dựa vào báo cáo, phạm vi sử dụng, mốc nghiệm thu và nguồn kiểm soát thay thế đã được xác nhận. Không tự gắn mọi lỗi báo cáo H4 hoặc khẳng định đã gây mất tiền.

Trung bình 15 phút chưa có ngưỡng/hiện trạng/điều kiện so sánh nên không chứng minh giảm chờ. Chưa có dữ liệu công sức và tài chính để quy đổi tiền tiết kiệm; chờ không tự là thời gian lao động.

### E. Năm lượt quan sát không là ước lượng mọi giao dịch

Ghi “hai trong năm lượt đã mô tả có sai lệch”, liệt kê mã/thời điểm, kết quả và những điều kiện đã kiểm tra. Chưa xác nhận đồng thời hoặc nguyên nhân; không suy 40% mọi giao dịch sẽ sai. Ba lượt không thấy không phủ định hai bằng chứng.

So khác biệt giữa các lượt, xác nhận nguồn quan sát, truy mã từng lần và chuẩn bị phép thử có mục đích cho giả thuyết có căn cứ. Giữ trạng thái đang điều tra/chờ thông tin hoặc chưa tái hiện ổn định với đầu mối/đầu ra rõ. Khi có nguyên nhân/bản sửa, liên kết kết quả mới, phạm vi và người xác nhận; lịch sử năm lượt vẫn được giữ.

### F. Bằng chứng tích hợp đúng cấp hạt

Hoàn tiền: **500.000 đồng**, còn **400.000 đồng** theo giả định hai ý định thành công đúng một lần. Ba dòng truyền gồm bản gửi lại RF-02 không tự là ba giao dịch cuối. Cần mã ý định, lần truyền, kết quả cuối, trạng thái/đơn vị và nguồn tài chính có thẩm quyền để phân biệt đếm lặp với tác động thực lặp.

Chưa đủ nguồn thì ghi chưa xác nhận tác động cuối/đang đối soát, không tự nói mất thêm tiền. Timeout chưa chứng minh chưa hoàn; giữ nhận dạng gốc, tra cứu/đối soát và quy tắc gửi lại được các bên xác nhận, không tự tạo ý định mới.

Giao hàng tại **08:35**: **ba bản nhận**, **hai sự kiện duy nhất** S1/S3, **một bản nhận lại** S3; **S2 chưa thấy** theo danh mục. Chưa được gọi mất vĩnh viễn hoặc quy lỗi cho bên cụ thể. Khi S2 đến **08:40**, cập nhật lượt mới thành ba sự kiện duy nhất, bốn bản nhận và giữ lịch sử nhận muộn; không viết lại rằng 08:35 đã đủ.

## 17. Mẫu báo lỗi và quyết định phân loại

| Phần | Nội dung cần điền |
|---|---|
| Nhận diện | Mã/tiêu đề, người ghi, ngày giờ/múi giờ, phiên bản và môi trường |
| Cơ sở | Yêu cầu/AC/quy tắc có hiệu lực, phạm vi và điểm chưa rõ |
| Điều kiện | Vai trò/quyền, dữ liệu, mã đối tượng, trạng thái đầu và cấu hình |
| Tái hiện | Bước, biến thể, cách đặt lại, số lượt thật đã thử và phạm vi |
| Kỳ vọng/thực tế | Kết quả/tác động phải có, quan sát ở đúng bước, nguồn và mốc |
| Bằng chứng | Mã/liên kết, loại nguồn, khóa nối, độ đầy đủ và giới hạn |
| Ảnh hưởng | Hậu quả đã quan sát/tiềm tàng tách riêng, phạm vi, kiểm soát và cách thay thế đã xác nhận |
| Mức ảnh hưởng | Thang áp dụng, đề xuất/xác nhận, lý do và người có quyền |
| Độ ưu tiên | Mốc/phạm vi sử dụng, phụ thuộc, lý do lịch xử lý và người quyết định |
| Điều chưa biết | Giả thuyết, dữ liệu cần thêm, người cung cấp và phần bị chặn |
| Thực hiện/kiểm chứng | Chủ xử lý đã tiếp nhận, bản sửa, ca gốc/hồi quy, hạn và bằng chứng |
| Đóng/lịch sử | Điều kiện, người xác nhận, kết quả trước/sau, quyết định thay thế và giới hạn |

Trước khi gửi hồ sơ cho người xử lý, kiểm tra họ có thể xác định đúng đối tượng và thực hiện lại tình huống hoặc biết dữ kiện nào còn thiếu. Trước khi quyết định lịch sửa, kiểm tra lý do mức ảnh hưởng và ưu tiên đã được viết riêng. Trước khi đóng, kiểm tra có bằng chứng đúng tiêu chí và đúng bản được đề nghị chấp nhận.

Bằng chứng rõ làm giảm thời gian đoán vấn đề; phân biệt hậu quả với ưu tiên làm quyết định xử lý minh bạch. Người thực hiện biết phải kiểm tra điều gì, người dùng biết kết quả nào chưa đáp ứng và người có thẩm quyền biết còn giới hạn nào trước khi chấp nhận.
