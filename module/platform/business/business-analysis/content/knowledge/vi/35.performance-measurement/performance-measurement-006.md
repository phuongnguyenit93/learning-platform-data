# Xác định nguồn dữ liệu, chủ sở hữu và chất lượng đo lường

Một công thức đúng vẫn cho kết quả sai nếu lấy nhầm nguồn, nối sai đối tượng hoặc dùng giá trị hiện tại thay lịch sử. Một báo cáo có đầy đủ ô dữ liệu cũng chưa chứng minh các giá trị phản ánh đúng thực tế. Để số đo có ích, BA cần làm rõ **dữ kiện đến từ đâu, ai chịu trách nhiệm về ý nghĩa và chất lượng, và phép đo được tin tới mức nào**.

Bài học tập trung vào việc nối yêu cầu đo với nguồn dữ liệu, trách nhiệm, đường đi của dữ liệu và bằng chứng chất lượng. Đây là nền tảng để đối soát bằng SQL hoặc công cụ phân tích, lập KPI và đánh giá giá trị sau thay đổi; chưa yêu cầu một công nghệ hay mô hình tổ chức cụ thể.

Các mã, tập dữ liệu, vai trò minh họa và kết quả bổ sung trong bài là **giả lập để học**. Không có tên hệ thống thật, cấu trúc cơ sở dữ liệu thật, SLA, ngưỡng chất lượng được phép, lịch báo cáo, thời hạn lưu hoặc quyền sửa dữ liệu được cung cấp. Cần xác định những điều đó theo bối cảnh thực tế, không lấy ví dụ thành chính sách.

## 1. Kết quả học tập

Sau bài này, người học có thể:

- Từ câu hỏi đo lường, xác định các dữ kiện bắt buộc và nguồn thích hợp cho từng dữ kiện.
- Phân biệt nguồn quy tắc, đầu vào, hành vi thực tế, bản sao và dữ liệu suy ra.
- Ghi đường đi từ nguồn tới chỉ số để truy ngược kết quả.
- Phân định trách nhiệm định nghĩa chỉ số, trách nhiệm dữ liệu và trách nhiệm xử lý kỹ thuật.
- Thiết kế kiểm tra chất lượng theo mục đích sử dụng, có mẫu số và mức bao phủ rõ.
- Phân biệt vi phạm nghiệp vụ với lỗi dữ liệu, và phân biệt dữ kiện chưa biết với giá trị âm tính.
- Báo kết quả đo cùng giới hạn thay vì tự gán dữ liệu thiếu thành đúng hoặc bằng 0.
- Tổ chức xử lý vấn đề chất lượng mà không làm mất lịch sử.

## 2. Bắt đầu từ câu hỏi đo, rồi mới tìm nguồn

### 2.1. Một chỉ số cần những dữ kiện nào?

Ví dụ, yêu cầu “đo tỷ lệ sai cấp” cần nhiều hơn một cột cấp duyệt:

| Dữ kiện cần | Vì sao cần? |
|---|---|
| Định danh phiếu | Đếm đúng đối tượng, nối dữ liệu và tránh đếm bản sao |
| Tiền và đơn vị | Xác định điều kiện và nhánh cấp đúng |
| Tình trạng chứng từ có căn cứ | Biết có được tới bước chọn cấp không |
| Phiên bản đầu vào tại lúc giao | Không dùng tiền/chứng từ được sửa sau để đánh giá hành động trước |
| Quy tắc áp dụng | Xác định cấp phải giao, không lấy hệ tự làm chuẩn |
| Cấp giao đầu thực tế | Biết đã xảy ra gì, kể cả khi sau đó chuyển đúng |
| Bằng chứng và trạng thái xác minh | Phân biệt đã biết với suy đoán |
| Phạm vi/kỳ và mốc chốt | Xác định những phiếu được đưa vào báo cáo |

Tương tự, “thời gian chờ” cần biết chờ từ mốc nào tới mốc nào, mốc đó được ghi khi sự kiện gì xảy ra, và làm gì nếu chưa có bằng chứng bắt đầu.

Không thể kết luận nguồn đủ chỉ vì bảng có các cột trùng tên. Cột “người duyệt” có thể là người dự kiến, người hiện tại hoặc người đã xử lý cuối; chúng không trả lời cùng câu hỏi.

### 2.2. Năm loại căn cứ thường bị trộn

| Loại | Trả lời câu hỏi gì? | Ví dụ trong bài |
|---|---|---|
| Nguồn quy tắc | Phải làm gì? | Từ 20 triệu, đủ điều kiện thì giám đốc |
| Nguồn đầu vào | Đã tiếp nhận thông tin gì ở phiên bản đang xét? | Tiền, chứng từ của phiếu lúc giao |
| Nguồn hành vi thực tế | Đã làm gì? | Bằng chứng cấp giao đầu và lúc bắt đầu |
| Nguồn sao chép/tổng hợp | Đã chuyển hoặc tính được gì tới mốc nào? | Kho dữ liệu/báo cáo có phạm vi bao phủ |
| Dữ kiện suy ra | Kết quả tính từ các nguồn là gì? | Cấp đúng, sai/đúng cấp, số phút chờ |

Một bản sao có thể dùng cho đo nếu giữ đủ ý nghĩa, lịch sử và bằng chứng bao phủ. Nhưng nó không tự là một sự kiện nghiệp vụ mới, và thời điểm sao chép không tự là thời điểm sự kiện xảy ra.

Một kết quả tính “giám đốc” từ quy tắc chưa chứng minh đã phân công giám đốc thật. Nếu dùng cùng giá trị đó làm cả kỳ vọng và hành vi, tỷ lệ sai có thể bằng 0 chỉ vì phép đo tự so với chính mình.

### 2.3. Được chỉ định làm nguồn không có nghĩa luôn đúng

Nguồn có trách nhiệm rõ vẫn có thể thiếu hoặc sai. Việc chỉ định nguồn giúp biết nơi ghi nhận, nơi làm rõ và ai chịu trách nhiệm; nó không loại nhu cầu kiểm chứng.

Nếu bằng chứng thật cho thấy phiếu đã giao sai cấp, nguồn hành vi đang phản ánh một việc sai nghiệp vụ. Không sửa dữ kiện đó thành cấp đúng để làm báo cáo đẹp. Nếu có bằng chứng bản ghi cấp giao bị ghi nhầm so với hành động thật, đó mới là vấn đề dữ liệu cần hiệu chỉnh theo cơ chế có căn cứ.

### 2.4. “Một nguồn chuẩn cho tất cả” thường chưa đủ cụ thể

Cần ghi nguồn theo:

- Loại dữ kiện.
- Đối tượng hoặc nhóm trong phạm vi.
- Giai đoạn trước/sau chuyển đổi nếu có.
- Thời điểm/phiên bản áp dụng.
- Quyền ghi và trách nhiệm.
- Cách xử lý bất đồng.

Ví dụ: quy tắc do nguồn nghiệp vụ xác nhận; tiền/chứng từ từ hồ sơ đầu vào; cấp giao đầu từ lịch sử phân công; mốc bắt đầu từ bằng chứng thực hiện; báo cáo lấy các bản sao đã đối soát. Không bắt buộc chúng cùng ở một hệ.

Nguồn khác nhau phải nối về cùng đối tượng và phiên bản có nghĩa. Ghép tiền hiện tại với cấp giao cũ có thể tạo một tổ hợp chưa từng tồn tại tại thời điểm cần đo.

## 3. Lập danh mục nguồn và từ điển dữ kiện

### 3.1. Danh mục nguồn để trả lời câu hỏi thực tế

Một bản ghi nguồn có thể gồm:

| Mục | Nội dung cần xác định |
|---|---|
| Tên/định danh nguồn | Nơi nhận diện được, không chỉ “bên kỹ thuật” |
| Phạm vi và mục đích | Dữ liệu gì, phục vụ câu hỏi nào |
| Chủ thể ghi nhận | Ai/hệ nào tạo hoặc cập nhật |
| Trách nhiệm ý nghĩa/chất lượng | Ai giải thích, ai tiếp nhận vấn đề |
| Đơn vị bản ghi | Một phiếu, một lần giao, một phiên bản hay một lần truyền |
| Khóa | Khóa nghiệp vụ, khóa kỹ thuật và phạm vi duy nhất |
| Thời gian | Thời điểm nghiệp vụ, tiếp nhận, cập nhật và tiến độ bao phủ |
| Lịch sử | Giữ lần đầu, phiên bản và thay đổi hay chỉ trạng thái cuối |
| Cách tiếp cận | Truy cập, trích xuất hoặc cung cấp theo cơ chế được phép |
| Giới hạn | Dữ kiện thiếu, trễ, không được ghi hoặc chưa xác minh |
| Phụ thuộc | Ánh xạ, nguồn khác và biến đổi cần có |
| Phiên bản | Cấu trúc/định nghĩa/cách cung cấp và thay đổi có liên quan |

Danh mục không cần là một nền tảng lớn. Một bảng được quản lý rõ có thể đủ để bắt đầu. Không tự tạo tên người hay quyền hạn cho đủ ô; ghi điều còn cần xác định.

### 3.2. Từ điển ở mức trường dữ kiện

Ví dụ học tập, chưa phải tên cột thật:

| Dữ kiện | Định nghĩa cần giữ | Nguồn/bằng chứng cần tìm | Rủi ro nếu chỉ nhìn tên |
|---|---|---|---|
| Tiền tại lần giao đầu | Giá trị và đơn vị áp dụng cho hành động đầu | Phiên bản hồ sơ có căn cứ | Lấy số đã sửa sau |
| Chứng từ đầy đủ | Kết quả xác nhận theo nguồn áp dụng | Hồ sơ/xác nhận có dấu vết | Ô trống thành thiếu hoặc đủ |
| Cấp giao đầu | Cấp thực tế được phân công lần đầu | Lịch sử phân công | Nhầm cấp hiện tại/cuối |
| Lúc giao đầu | Mốc sự kiện phân công đầu thật | Bằng chứng sự kiện | Nhầm giờ nạp dữ liệu |
| Lúc người nhận đầu bắt đầu | Mốc hành động bắt đầu theo định nghĩa | Nguồn thực hiện phù hợp | Nhầm mở màn hình hoặc duyệt xong |
| Chưa bắt đầu tại chốt | Có căn cứ trạng thái chưa bắt đầu tại mốc chốt | Nguồn bao phủ phù hợp | Không có dòng log bị coi chưa bắt đầu |
| Mức xác minh | Dữ kiện đã biết, chưa biết hoặc xung đột | Hồ sơ kiểm tra | Bị che trong một giá trị rỗng |

Nếu hệ chỉ giữ cấp hiện tại, không tự suy cấp đầu từ nó. Cần tìm nguồn lịch sử khác hoặc ghi chưa có khả năng đo đủ. Nếu không có nguồn xác nhận mốc bắt đầu, không tự dùng lần đăng nhập gần nhất làm thay.

### 3.3. Chọn nguồn theo câu hỏi và bằng chứng

Khi có hai nguồn A/B khác nhau, có thể đối chiếu:

1. Chúng có cùng đối tượng, phiên bản và loại dữ kiện không?
2. Nguồn nào ghi sự kiện thật, nguồn nào sao chép hoặc tính lại?
3. Có ánh xạ định nghĩa/đơn vị/thời gian được xác nhận không?
4. Phạm vi tiếp nhận/áp dụng của mỗi nguồn tới đâu?
5. Có lịch sử thay đổi hoặc bằng chứng độc lập không?
6. Ai có trách nhiệm xác minh và quyết định cách dùng?
7. Cần giữ giới hạn gì nếu chưa giải quyết?

Không tự chọn giá trị lớn hơn, mới hơn hoặc thuận lợi hơn. “Mới hơn” có thể là thời điểm sao chép một sự kiện cũ, không phải sự kiện nghiệp vụ mới.

### 3.4. Khi chưa có nguồn

Có thể đề xuất bổ sung ghi nhận tại điểm phát sinh, xây ánh xạ, thu mẫu có quy tắc hoặc dùng bằng chứng thay thế được xác nhận. Trước khi dùng, cần đánh giá chi phí, độ tin cậy, tác động và cách tiếp cận.

Một khảo sát người dùng có thể bổ sung hiểu biết nhưng không tự thay lịch sử phân công trong phép đo sai cấp đầu. Một mẫu thủ công phải nêu cách chọn, người xác minh và phạm vi kết luận; không gọi mẫu thuận tiện là toàn bộ hoạt động.

Nếu chưa có nguồn đủ, kết quả hợp lý là **chưa đo được đầy đủ theo định nghĩa**, kèm việc cần làm. Không thu một cột dễ có rồi đổi tên thành dữ kiện mong muốn.

## 4. Xác định trách nhiệm mà không gom mọi việc cho người làm báo cáo

### 4.1. Chủ sở hữu là trách nhiệm, không chỉ nơi cất dữ liệu

Mô hình data ownership của GOV.UK phân biệt trách nhiệm về dữ liệu, quản lý nghiệp vụ hằng ngày và thực hiện kỹ thuật qua các vai trò owner, steward, custodian. Đây là một cách tham khảo để tránh đồng nhất người quản trị hệ với người quyết định ý nghĩa dữ liệu; không áp nguyên cơ cấu hay thẩm quyền của Chính phủ Anh vào tình huống học tập. [GOV.UK — Data ownership model](https://www.gov.uk/government/publications/data-ownership-in-government/data-ownership-model).

Trong dự án thực tế, tên vai trò có thể khác hoặc một người làm nhiều phần. Điều cần rõ là **công việc nào, phạm vi nào, ai có trách nhiệm và ai được quyết định theo cơ chế hiện có**.

### 4.2. Tách các trách nhiệm của phép đo

| Phần việc | Câu hỏi trách nhiệm cần trả lời |
|---|---|
| Giữ định nghĩa chỉ số | Ai xác nhận tử số/mẫu số, mốc thời gian, phiên bản và cách diễn giải? |
| Giữ ý nghĩa dữ kiện | Ai xác nhận “đầy đủ”, “giao đầu”, “bắt đầu” thực sự có nghĩa gì? |
| Quản lý chất lượng tại nguồn | Ai tiếp nhận thiếu/sai, điều phối kiểm chứng và cải thiện ghi nhận? |
| Thực hiện kỹ thuật | Ai biết trích xuất, ánh xạ, nối, lưu và vận hành bước xử lý? |
| Xác minh nội dung thực tế | Ai có thể đối chiếu hồ sơ/hành động làm bằng chứng? |
| Phát hành báo cáo | Ai ghi mốc chốt, phiên bản và giới hạn sử dụng? |
| Dùng kết quả để quyết định | Ai đọc số, tiếp nhận hành động và quyết định theo quyền? |

Người có khả năng viết SQL chưa tự có quyền đổi định nghĩa nghiệp vụ. Người giữ quy tắc chưa tự biết mọi chi tiết ghi log. BA giúp nối hai bên và giữ các điểm chưa rõ thành công việc có người nhận.

### 4.3. Gắn trách nhiệm tới sản phẩm và vấn đề cụ thể

Thay “IT chịu trách nhiệm dữ liệu”, có thể ghi:

| Sản phẩm/vấn đề | Cần xác định |
|---|---|
| Định nghĩa sai cấp đầu | Người xác nhận quy tắc và người giữ định nghĩa đo |
| Trường chứng từ chưa rõ nghĩa | Đầu mối nghiệp vụ giải thích và nguồn xác nhận |
| Thiếu lịch sử phân công | Bên giữ nguồn, bên kỹ thuật và người đánh giá giới hạn chỉ số |
| Phép nối làm tăng số phiếu | Bên thực hiện biến đổi và bên xác minh đơn vị đếm |
| Báo cáo thay số do dữ liệu tới muộn | Bên phát hành, giữ phiên bản và người nhận thông tin |
| Cần hiệu chỉnh dữ liệu thật | Người có quyền và cơ chế xác minh/ghi dấu vết thực tế |

Cần có xác nhận nhận trách nhiệm, không chỉ điền tên nhóm. Nếu vấn đề vượt một nguồn hoặc nhiều hệ, chỉ rõ ai điều phối; tránh chuyển qua lại mà không ai giữ toàn cảnh.

### 4.4. Chủ nguồn và chủ bản tổng hợp không thay thế nhau

Bên nguồn cần giải thích ý nghĩa và chất lượng phần họ ghi nhận. Bên tạo tập tổng hợp cần chịu trách nhiệm về phạm vi nhận, ánh xạ, biến đổi và cách phát hành trong phần mình làm.

Ví dụ nguồn phân công đúng nhưng bước tổng hợp chỉ lấy cấp hiện tại: vấn đề nằm ở cách dùng dữ liệu. Ngược lại, phép tổng hợp đúng logic không tự làm một mốc bị ghi sai tại nguồn trở nên đúng.

Nếu báo cáo ghép nhiều nguồn, cần giữ liên hệ tới từng nguồn và trách nhiệm ở điểm nối. Không tuyên bố “dữ liệu của bên khác” để bỏ qua lỗi do chính cách nối/tính.

### 4.5. Thiếu trách nhiệm là một giới hạn vận hành

Nếu chưa biết ai giải quyết xung đột cấp giao đầu, báo cáo không chỉ thiếu một ô liên hệ; nó thiếu cơ chế giữ phép đo đáng tin qua thời gian.

Cần nêu phần đang chưa được nhận, tác động đến chỉ số và cách trình xác định trách nhiệm theo tổ chức. Không tự gán thẩm quyền cho BA hoặc người đang được hỏi nhanh nhất.

## 5. Ghi đường đi từ dữ liệu gốc tới kết quả đo

### 5.1. Truy nguyên dữ liệu cần đủ để giải thích một con số

Bài dùng “đường đi dữ liệu” hoặc **lineage** cho mô tả nguồn, điểm chuyển và cách biến đổi tạo ra kết quả. Mục tiêu thực hành là từ một số báo cáo truy lại được đối tượng, dữ kiện và quy tắc đã dùng.

```text
Căn cứ quy tắc ───────────────────────────────────┐
                                                 v
Hồ sơ đầu vào ──> định danh/phiên bản ──> cấp đúng theo nguồn
        |                                        |
        v                                        v
Lịch sử phân công ──> cấp giao đầu ──────────> đúng/sai cấp
        |
        +──> mốc giao đầu ──┐
                            v
Bằng chứng bắt đầu ──> phân loại chờ ──> số phút / mở / chưa biết
                            |
                            v
Tập chỉ số có phạm vi + mốc chốt + chất lượng + phiên bản
```

Sơ đồ không khẳng định các nguồn đang có sẵn hoặc nằm trong cùng cơ sở dữ liệu. Cần xác minh từng mũi tên bằng cách hiểu thực hiện và bằng chứng phù hợp.

### 5.2. Mỗi bước biến đổi có thể đổi nghĩa

| Bước | Cần giữ gì? | Lỗi có thể xảy ra |
|---|---|---|
| Chọn phạm vi | Quy tắc chọn đối tượng/kỳ và phần bị loại | Chỉ lấy phiếu dễ hoặc đã hoàn tất |
| Trích xuất | Nguồn, phiên bản, mốc và mức bao phủ | Thiếu phần phát sinh nhưng báo đủ |
| Ánh xạ | Đơn vị, mã, nghĩa trạng thái và căn cứ | Mã “chưa rõ” thành “đủ” |
| Nối | Khóa, phiên bản và quan hệ một-một/một-nhiều | Một phiếu biến thành nhiều dòng |
| Chọn sự kiện đầu | Lịch sử đủ và quy tắc thứ tự có căn cứ | Lấy sự kiện đến kho đầu tiên thay hành động đầu |
| Tính | Công thức và trạng thái chưa biết | Thiếu mốc thành 0 |
| Tổng hợp | Đơn vị đếm, mẫu số và nhóm | Trung bình nhóm sai trọng số |
| Phát hành | Phiên bản, mốc chốt và giới hạn | Người đọc so hai định nghĩa khác nhau |

Không cần dùng một công cụ lineage chuyên biệt cho mọi bài toán. Một bảng nguồn–trường–biến đổi–kiểm tra–trách nhiệm được quản lý tốt có thể giúp bắt đầu.

### 5.3. “Đầu tiên” cần căn cứ thứ tự

Nếu chỉ sắp xếp giờ tiếp nhận vào kho, một sự kiện nghiệp vụ tới muộn có thể bị coi là hành động sau. Nếu cùng một thời điểm có hai dòng khác nhau, cần nguồn để phân biệt trùng, nhiều sự kiện hợp lệ hay xung đột.

Không tự chọn dòng có mã lớn nhất/nhỏ nhất để có kết quả khi mã chưa được xác nhận mang nghĩa thứ tự. Nếu lịch sử chưa đủ hoặc có xung đột chưa giải quyết, giữ trạng thái chưa xác minh cấp/mốc đầu trong phép đo.

Chỉ lấy thời điểm nhỏ nhất cũng chưa đủ nếu tập đã bị thiếu phần đầu, đồng hồ sai hoặc mốc đó là giờ sao chép. Thuật toán không tự cung cấp bằng chứng cho nghĩa của trường.

### 5.4. Phép nối đúng cú pháp vẫn có thể sai đơn vị đếm

**Ví dụ giả lập độc lập:** một phiếu có ba dòng chứng từ và hai sự kiện phân công. Nếu nối trực tiếp hai tập theo mã phiếu, có thể tạo **3 × 2 = 6 dòng**.

Sáu dòng không phải sáu phiếu, cũng không phải sáu lần giao. Trước tổng hợp cần:

- Xác định đơn vị ở mỗi tập.
- Chọn/khái quát dữ kiện cần cho chỉ số theo căn cứ.
- Kiểm tra quan hệ khóa trước và sau nối.
- Báo đối tượng không nối được hoặc nối nhiều ngoài dự kiến.
- Đối chiếu mẫu tới nguồn.

Đếm DISTINCT mã phiếu có thể sửa một phép đếm nhưng chưa chắc sửa tổng thời gian hoặc số lần giao đã nhân lên. Không dùng khử trùng ở cuối để che quan hệ nối chưa được hiểu.

### 5.5. Lịch sử nguồn và phiên bản tính đều cần giữ

Có thể cần nhận diện:

- Dữ liệu có hiệu lực ở lúc hành động.
- Mốc trích xuất/tiếp nhận và phạm vi đã bao phủ.
- Quy tắc dùng để tính kỳ vọng.
- Phiên bản biến đổi/công thức.
- Bộ ánh xạ danh mục.
- Mốc chốt và phiên bản báo cáo.
- Điều chỉnh sau phát hành cùng lý do.

Không lấy quy tắc mới nhất áp cho mọi lịch sử nếu chưa có căn cứ hiệu lực. Trong tình huống của bài, ngưỡng từ 20 triệu đã được cung cấp; không tự bịa một quy tắc cũ giao trưởng bộ phận đúng ngưỡng để giải thích lỗi.

## 6. Chất lượng dữ liệu phải phù hợp mục đích đo

### 6.1. Sáu chiều để đặt câu hỏi

Government Data Quality Framework dùng các chiều đầy đủ, duy nhất, nhất quán, kịp thời, hợp lệ và chính xác. Khung cũng nhấn mạnh chất lượng phụ thuộc mục đích sử dụng; dữ liệu có đủ trường chưa chắc phản ánh đúng thực tế. [GOV.UK — The Government Data Quality Framework](https://www.gov.uk/government/publications/the-government-data-quality-framework/the-government-data-quality-framework).

Áp dụng vào phép đo trong bài:

| Chiều | Câu hỏi kiểm tra mẫu |
|---|---|
| Đầy đủ | Có đủ phiếu kỳ vọng và các mốc cần để đo chờ không? |
| Duy nhất | Một phiếu/lần giao có bị nhân do bản sao hoặc phép nối không? |
| Nhất quán | Hai nguồn cùng nói về cấp giao đầu có mâu thuẫn chưa giải thích không? |
| Kịp thời | Dữ liệu đã bao phủ mốc cần cho quyết định chưa? |
| Hợp lệ | Mốc thời gian có đúng kiểu/quy ước và quan hệ cần có không? |
| Chính xác | Cấp ghi nhận có phản ánh cấp đã giao thật không? |

Một kiểm tra không bao phủ mọi chiều. Ngày đúng định dạng chưa chứng minh ngày đúng thực tế. Hai nguồn cùng giá trị có thể cùng sao từ một nguồn sai. Một khóa duy nhất cũng có thể chứa nội dung sai.

### 6.2. Vi phạm nghiệp vụ khác lỗi dữ liệu

Đây là phân biệt rất quan trọng khi đo:

| Quan sát | Có thể kết luận gì? | Không được tự làm |
|---|---|---|
| Phiếu nhập tiền 0 được ghi đúng là 0 | Yêu cầu không đạt số nguyên dương; bản ghi có thể phản ánh đúng đầu vào | Xóa phiếu hoặc đổi tiền để “hợp lệ dữ liệu” |
| Thiếu chứng từ nhưng đã giao cấp thật | Hành vi vi phạm điều kiện; bản ghi giao có thể chính xác | Đổi lịch sử thành chưa giao |
| Đúng 20 triệu giao đầu trưởng bộ phận thật | Sai cấp nghiệp vụ; giữ để đo | Ghi đè thành giám đốc |
| Bản ghi nói đã giao trưởng bộ phận, bằng chứng hành động xác minh giám đốc | Có xung đột/khả năng ghi sai dữ kiện | Chọn giá trị tùy tiện trước xác minh |
| Mốc bắt đầu trước mốc giao trong cùng quy ước đã xác nhận | Dữ kiện thời gian không phù hợp phép đo đang xét | Lấy trị tuyệt đối hoặc gán 0 |

Một hệ tiếp nhận có thể chủ động lưu yêu cầu bị từ chối để theo dõi. Vì vậy, “tiền nguyên dương” là điều kiện nghiệp vụ để đi tiếp, không có nghĩa mọi bản ghi quan sát phải bị xóa nếu chứa tiền không hợp lệ.

Nếu cột tiền bị chuyển đơn vị sai, đó là vấn đề dữ liệu khác với người dùng thật nhập số tiền không hợp lệ. Cần bằng chứng nguồn để phân biệt.

### 6.3. Thiếu dữ liệu có nhiều nghĩa

- Trường không áp dụng cho đối tượng.
- Chưa xảy ra sự kiện.
- Đã xác nhận chưa xảy ra tới mốc chốt.
- Chưa tiếp nhận hoặc chưa áp dụng được dữ liệu.
- Có sự kiện nhưng chưa ghi.
- Chưa xác minh nên không biết.
- Có xung đột giữa các nguồn.

Không dồn tất cả thành rỗng rồi tự gán cùng một nghĩa. Có thể lưu trạng thái xác minh riêng cùng giá trị và nguồn bằng chứng theo thiết kế thực tế.

Ví dụ thiếu mốc bắt đầu không tự là đang mở. Muốn báo tuổi chờ mở phải có căn cứ người nhận đầu chưa bắt đầu tại mốc chốt. Nếu chưa biết thì báo chưa xác định.

### 6.4. Kịp thời không chỉ là “tệp vừa được cập nhật”

Một tệp được tạo lúc 10:00 có thể chỉ chứa phần dữ liệu tới trước đó. Cần biết tiến độ tiếp nhận/áp dụng và các khoảng thiếu. Thấy một sự kiện mang giờ 09:59 không chứng minh mọi sự kiện trước 09:59 đã có đủ.

Với các luồng khác nhau, mức bao phủ có thể khác nhau. Phải ghi mốc và phạm vi có ý nghĩa; không tự dùng một giá trị lớn nhất chung để tuyên bố toàn báo cáo đủ.

Nếu chưa có SLA độ trễ hoặc mục tiêu chất lượng, có thể mô tả mức bao phủ đã biết và giới hạn quyết định. Không tự gắn nhãn “đúng hạn” chỉ vì dữ liệu vừa xuất hiện.

### 6.5. Không ép mọi kiểm tra thành một điểm chất lượng

Một tập có 99% trường có giá trị vẫn có thể không đo được cấp giao đầu nếu trường còn thiếu nằm đúng ở dữ kiện trọng yếu. Một điểm trung bình sáu chiều có thể che lỗi định danh hoặc thay đổi mẫu số.

Nên báo theo dữ kiện và phép đo bị ảnh hưởng: thiếu gì, số đối tượng nào, mức bao phủ bao nhiêu, ảnh hưởng kết luận thế nào và ai tiếp nhận. Tình huống chưa có ngưỡng chất lượng được phép để tự đánh dấu đạt.

## 7. Ví dụ tự chứa: kiểm tra dữ liệu trước khi tính chỉ số

### 7.1. Căn cứ nghiệp vụ và phép đo

Dữ kiện học tập:

1. **Kiểm tra tiền là số nguyên dương trước tiên.**
2. Tiền hợp lệ nhưng thiếu chứng từ: **trả lại bổ sung trước khi chọn cấp**.
3. Hợp lệ và đủ chứng từ:
   - Dưới **20.000.000 VND**: trưởng bộ phận.
   - Từ **20.000.000 VND**, gồm bằng ngưỡng: giám đốc.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Bài chưa có danh mục chứng từ, cách ánh xạ người nhận, SLA hoặc kết quả duyệt cuối. Các trạng thái đủ/thiếu trong tập dưới đã được giả định xác minh như ghi trong bảng.

**Định nghĩa đo dùng cho ví dụ:**

- Tỷ lệ sai cấp đầu: mẫu số là phiếu tiền nguyên dương, đã xác nhận đủ chứng từ, có cấp giao đầu thực tế đã xác minh; tử số là các phiếu trong mẫu số giao đầu khác cấp đúng.
- Giữ lỗi đầu dù sau đó chuyển đúng.
- Vi phạm tiền/chứng từ báo riêng.
- Chờ hoàn tất: người nhận đầu bắt đầu − phân công lần đầu, trên nhóm tiền nguyên dương và đủ chứng từ.
- Cần hai mốc có căn cứ và phù hợp quy ước; đang mở đã xác minh và chưa biết báo riêng.
- Mẫu số 0 không phải 0% sai.

Hai phép đo có thể có tập đủ bằng chứng khác nhau. Một phiếu có cấp giao đầu đã xác minh nhưng thiếu mốc vẫn có thể tham gia sai cấp, trong khi chưa dùng được cho thời gian chờ.

### 7.2. Tập dữ liệu đã đối soát định danh

**Giả lập, cùng ngày/cùng quy ước thời gian, mốc chốt 10:00.** Mỗi dòng là một phiếu nghiệp vụ duy nhất. Giá trị tiền và đơn vị trong bảng được giả định phản ánh đúng đầu vào; cấp/mốc chỉ được xác minh khi dòng ghi rõ.

| Phiếu | Tiền VND | Chứng từ | Cấp giao đầu | Giao đầu | Bằng chứng người nhận đầu bắt đầu |
|---|---:|---|---|---|---|
| K01 | 19.999.999 | Đủ | Trưởng bộ phận, đã xác minh | 09:00 | Bắt đầu 09:06 |
| K02 | 20.000.000 | Đủ | Trưởng bộ phận, đã xác minh | 09:10 | Bắt đầu 09:14 |
| K03 | 30.000.000 | Đủ | Giám đốc, đã xác minh | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| K04 | 5.000.000 | Đủ | Trưởng bộ phận, đã xác minh | 09:30 | Chưa xác minh bắt đầu |
| K05 | 25.000.000 | Thiếu | Giám đốc, đã xác minh | 09:15 | Bắt đầu 09:18 |
| K06 | 0 | Đủ | Trưởng bộ phận, đã xác minh | 09:05 | Bắt đầu 09:09 |
| K07 | 18.000.000 | Đủ | Chưa xác minh | Chưa xác minh mốc giao | Chưa xác minh |
| K08 | 20.000.000 | Chưa xác minh | Giám đốc, đã xác minh | 09:40 | Chưa xác minh |
| K09 | 2.500.000 | Đủ | Trưởng bộ phận, đã xác minh | 09:50 | Bản ghi bắt đầu 09:45, chưa giải quyết mâu thuẫn mốc |

K09 ghi một vấn đề cụ thể: trong cùng quy ước của bài, mốc bắt đầu trước mốc giao. Không phải vì “trông lạ” mà tự xóa K09; cần giữ hồ sơ và điều tra nguồn mốc. Cấp giao đầu của K09 đã có bằng chứng riêng theo giả định, không mất giá trị chỉ vì mốc thời gian còn vấn đề.

### 7.3. Lập bảng chất lượng trước công thức

| Kiểm tra | Kết quả trong tập giả lập | Hệ quả |
|---|---|---|
| Đơn vị/định danh phiếu | 9 phiếu duy nhất, không có bản sao trong bảng | Có thể dùng mỗi dòng như một phiếu trong tập đã cho |
| Tiền phản ánh đúng đầu vào | 9/9 theo giả định | K06 là đầu vào không hợp lệ nghiệp vụ, không tự là lỗi ghi dữ liệu |
| Tiền nguyên dương | 8/9 | K06 không tới chọn cấp theo nguồn |
| Chứng từ đã xác minh trong 8 phiếu tiền hợp lệ | 7/8; K08 chưa xác minh | Chưa xếp K08 vào đủ hay thiếu |
| Đã xác nhận đủ tiền/chứng từ | K01–K04, K07, K09: 6 phiếu | Là nhóm nghiệp vụ cho các phép đo mẫu |
| Cấp giao đầu đã xác minh trong nhóm 6 | K01–K04, K09: 5/6 | K07 không tự tính đúng/sai cấp |
| Mốc chờ phù hợp đã hoàn tất trong nhóm 6 | K01/K02: 2 phiếu | Trung bình chỉ dựa trên hai khoảng này |
| Vấn đề mốc đã quan sát | K09: 1 phiếu | Tạm không dùng khoảng âm trong tính chờ; điều tra nguồn |

Các tỷ lệ trong bảng có mẫu số khác nhau vì trả lời các câu hỏi khác nhau. Không cộng chúng thành “chất lượng chung” hoặc lấy trung bình các phần trăm.

Tập đã cho không đủ chứng minh toàn nguồn sản xuất đầy đủ. Muốn kiểm tra thiếu đối tượng còn cần tập kỳ vọng hoặc phạm vi nguồn đã xác nhận, không chỉ đếm những gì đang có.

### 7.4. Tính sai cấp đầu cùng mức bao phủ

Nhóm đủ điều kiện nghiệp vụ có **6** phiếu: K01–K04, K07, K09.

Trong đó:

- Cấp giao đầu đã xác minh: **5** phiếu.
- K02 đúng 20 triệu nhưng giao trưởng bộ phận: **1 sai**.
- Tỷ lệ sai cấp trên phần đủ bằng chứng: **1/5 = 20%**.
- Mức xác minh cấp đầu: **5/6**, khoảng **83,3%**.
- K07 chưa xác minh: **1/6**, khoảng **16,7%**.

Không tính 1/6 bằng cách tự coi K07 đúng. Không đưa K08 vào vì tiền bằng ngưỡng nhưng chứng từ chưa biết. Không đưa K05/K06 vào phép tính hai cấp vì chúng không đủ điều kiện tới chọn cấp.

K09 vẫn nằm trong mẫu số sai cấp: theo giả định, cấp đầu đã xác minh và phiếu đủ điều kiện nghiệp vụ. Vấn đề thời gian không tự làm mọi dữ kiện khác của phiếu vô giá trị; cần đánh giá theo phép đo.

### 7.5. Tính chờ cùng phần mở, chưa biết và mâu thuẫn

Trong nhóm 6 phiếu đủ điều kiện:

| Nhóm kết quả | Phiếu | Cách báo |
|---|---|---|
| Chờ hoàn tất hợp lệ | K01, K02 | 6 phút và 4 phút |
| Đang mở có căn cứ | K03 | 40 phút tại 10:00 |
| Chưa xác minh bắt đầu | K04 | Chưa xác định |
| Thiếu mốc giao/bắt đầu | K07 | Chưa đủ dữ kiện |
| Mốc không phù hợp phép đo | K09 | Khoảng âm cần điều tra, chưa tính chờ |

Trung bình chờ hoàn tất là **(6 + 4)/2 = 5 phút trên 2 phiếu**.

Cần báo cùng:

- **2/6** có khoảng chờ hoàn tất hợp lệ.
- **1/6** đang mở đã xác minh.
- **2/6** chưa đủ dữ kiện.
- **1/6** có mâu thuẫn mốc chưa giải quyết.

Không dùng −5 phút của K09 trong trung bình, không đổi nó thành +5 hoặc 0. Không dùng mốc sao chép để sửa cho vừa thứ tự. Không gán K04 là đang mở khi chưa có bằng chứng chưa bắt đầu.

Đây là mô tả trong tập, không phải mức chờ trung bình đã biết của mọi phiếu thuộc nguồn.

### 7.6. Báo vi phạm và thiếu bằng chứng riêng

- **K05:** tiền hợp lệ, đã xác minh thiếu chứng từ nhưng vẫn giao cấp. Đây là vi phạm điều kiện chứng từ.
- **K06:** tiền 0 vẫn giao cấp. Đây là vi phạm kiểm tra tiền đầu tiên.
- **K08:** chưa xác minh chứng từ. Cần bổ sung nguồn; chưa gọi là thiếu, đủ hoặc hành vi chắc chắn đúng.
- **K09:** vấn đề mốc thời gian. Không tự coi đó là vi phạm phê duyệt chỉ vì thời gian sai.

Đây có thể là nhiều đầu việc với các trách nhiệm khác nhau: xử lý hành vi, bổ sung bằng chứng và sửa ghi nhận mốc. Không dồn vào một nhãn “data bẩn” rồi loại khỏi báo cáo.

### 7.7. Nếu K02 đã chuyển đúng

Giả sử riêng K02 được chuyển lại lúc **09:20**, người đúng cấp bắt đầu **09:27**, có bằng chứng theo giả định.

- Chờ tới người nhận đầu bắt đầu: **4 phút**.
- Từ giao đầu tới đúng cấp bắt đầu: **17 phút**.
- Từ giao lại tới đúng cấp bắt đầu: **7 phút**.

Sai cấp đầu vẫn giữ K02 trong tử số. Sự kiện chuyển đúng bổ sung lịch sử; không thay thế lịch sử đầu. Nếu muốn dùng hai khoảng sau, phải có chỉ số riêng với tên và mốc rõ.

### 7.8. Một đoạn báo cáo có thể kiểm chứng

> Trong tập giả lập 9 phiếu, 6 phiếu đã xác nhận đủ điều kiện tiền/chứng từ. Sai cấp đầu là 1/5 phiếu đủ bằng chứng, bằng 20%; 1/6 phiếu đủ điều kiện còn chưa biết cấp đầu. Chờ hoàn tất trung bình là 5 phút trên 2 phiếu; có 1 phiếu đang mở 40 phút, 2 phiếu chưa đủ dữ kiện và 1 phiếu mâu thuẫn mốc. Có một vi phạm chứng từ, một vi phạm tiền và một phiếu chưa xác minh chứng từ cần theo dõi riêng. Chưa có mục tiêu/SLA hoặc bằng chứng toàn phạm vi để kết luận chất lượng chung đã đạt.

Đoạn này mô tả kết quả và mức bao phủ, chưa xác định nguyên nhân, xu hướng hoặc tác động của một thay đổi.

## 8. Thiết kế kiểm tra chất lượng tại các điểm quan trọng

### 8.1. Kiểm tra trước và sau biến đổi

Có thể đặt kiểm tra theo đường đi dữ liệu:

| Điểm | Kiểm tra mẫu |
|---|---|
| Tại nguồn | Ý nghĩa trường, sự kiện nào tạo mốc, lịch sử và khóa |
| Khi trích xuất | Phạm vi, phần đã/không nhận được, số đối tượng và mốc bao phủ |
| Sau ánh xạ | Mã không ánh xạ được, đơn vị, trạng thái chưa biết |
| Trước/sau nối | Số đối tượng, quan hệ khóa, một-nhiều ngoài dự kiến, không nối được |
| Sau chọn sự kiện đầu | Có đủ lịch sử/thứ tự không, có xung đột hay trùng không |
| Trước tính | Điều kiện tham gia, mốc hợp lệ, phần đang mở/chưa biết |
| Sau tổng hợp | Tử số không vượt mẫu số theo định nghĩa; đối chiếu mẫu về nguồn |
| Khi phát hành | Phiên bản, mốc chốt, giới hạn, việc còn mở và người nhận |

Một kiểm tra tự động có thể giúp lặp lại nhất quán. Nhưng đúng kiểu dữ liệu không chứng minh đúng nghĩa; vẫn cần xác minh mẫu với nguồn khi câu hỏi đòi hỏi.

### 8.2. Kiểm tra thiếu đối tượng cần tập kỳ vọng

**Ví dụ độc lập:** nguồn kỳ vọng có 100 phiếu A01–A100. Tập đích có A01–A98 và hai mã X01/X02 ngoài phạm vi, tất cả duy nhất. Hai bên đều có 100 dòng.

Đối soát theo khóa cho thấy:

- Thiếu **A99, A100**.
- Thừa ngoài phạm vi **X01, X02**.
- Chưa có căn cứ đầy đủ chỉ từ tổng bằng nhau.

Nếu nguồn kỳ vọng cũng chưa xác minh đủ, cần báo giới hạn đó. Một phép so đích với nguồn không đầy đủ không tự chứng minh cả hai bao phủ thực tế.

### 8.3. Đối chiếu tính chính xác cần bằng chứng phù hợp

Có thể lấy mẫu đối chiếu tiền, chứng từ, cấp và mốc về hồ sơ gốc/sự kiện. Cách lấy mẫu cần ghi để biết phạm vi kết luận; chọn vài dòng dễ truy không tự đại diện toàn tập.

Cần phân biệt:

- “100% ô có giá trị” với “100% giá trị được xác minh đúng”.
- “Hai tập khớp” với “khớp thực tế”.
- “Số mốc hợp lệ” với “số mốc đúng sự kiện”.
- “Không có cảnh báo” với “đã kiểm tra đủ”.

Nếu chưa có bằng chứng độc lập, có thể kiểm tra hợp lệ/nhất quán nhưng phải nói chưa xác minh chính xác.

### 8.4. Ngưỡng chất lượng phải gắn với quyết định

Một tập có thể đủ để thăm dò cách đo nhưng chưa đủ để so sánh các nhóm hoặc quyết định tác động lớn. Cần nêu mục đích và ảnh hưởng của thiếu/sai.

Bài chưa cho mức thiếu được phép, nên không tự đặt “trên 95% là đạt”. Có thể báo số và trạng thái, đề xuất cải thiện theo rủi ro, rồi trình tiêu chí sử dụng theo cơ chế thực tế.

Nếu dữ kiện trọng yếu chưa đủ, lựa chọn có thể là thu thêm, phát hành có giới hạn rõ, hoãn kết luận hoặc sử dụng phần đã xác minh cho câu hỏi hẹp hơn. Không tự dùng dữ liệu yếu để đưa kết luận mạnh chỉ vì lịch báo cáo tới.

## 9. Xử lý vấn đề chất lượng và giữ dấu vết thay đổi

### 9.1. Hồ sơ vấn đề phải chỉ ra ảnh hưởng tới phép đo

Có thể ghi:

| Mục | Nội dung |
|---|---|
| Vấn đề | Dữ kiện nào thiếu, sai, trùng hoặc xung đột |
| Phạm vi | Đối tượng, kỳ, nguồn và phiên bản bị ảnh hưởng |
| Bằng chứng | Giá trị/quan sát và căn cứ đối chiếu |
| Tác động đo | Mẫu số, tử số, thời gian hoặc kết luận nào thay đổi |
| Trạng thái hiểu biết | Đã xác minh vấn đề, giả thuyết nguyên nhân, phần chưa biết |
| Trách nhiệm | Người điều phối, nguồn cần xác minh, bên thực hiện kỹ thuật |
| Hành động | Bổ sung, điều tra, hiệu chỉnh hoặc cải thiện ghi nhận theo quyền |
| Kiểm chứng lại | Cách biết vấn đề được giải quyết và báo cáo nào cần xem lại |
| Thông tin phát hành | Phiên bản cũ/mới, lý do và người cần biết theo cơ chế thực tế |

Với K09, ghi “mốc bắt đầu 09:45 trước giao 09:50 trong cùng quy ước; ảnh hưởng phép đo chờ; cấp đầu có bằng chứng riêng”. Không ghi “toàn phiếu không dùng được” nếu chưa có căn cứ cho mọi dữ kiện.

### 9.2. Không mặc định làm sạch ở báo cáo là đã sửa nguồn

Có ít nhất ba công việc khác nhau:

1. **Bảo vệ phép đo hiện tại:** giữ phần chưa biết, không tính khoảng không phù hợp, báo mức bao phủ.
2. **Hiệu chỉnh dữ kiện đã có:** chỉ làm khi có căn cứ và quyền thực tế; giữ dấu vết giá trị/lý do.
3. **Cải thiện ghi nhận/biến đổi:** xử lý nguyên nhân để không lặp lại ở các kỳ sau.

Loại K09 khỏi trung bình có lý do chỉ bảo vệ phép tính tạm thời; chưa làm mốc nguồn đúng hơn. Ngược lại, sửa cách ghi mốc cho tương lai chưa tự sửa lịch sử K09.

Không tự xóa dữ liệu gốc, ghi đè lịch sử hoặc bổ sung sự kiện giả. Nếu cần chuyển trạng thái công việc thật hoặc sửa tác động nghiệp vụ, đó còn là việc khác với sửa một bản ghi phục vụ đo.

### 9.3. Điều tra tại nơi vấn đề phát sinh

Một sai lệch có thể bắt nguồn từ:

- Định nghĩa nghiệp vụ chưa rõ.
- Người ghi hiểu khác nhau.
- Hệ không lưu lịch sử cần thiết.
- Cơ chế sao chép bị thiếu/trễ.
- Ánh xạ mã hoặc đơn vị không đúng.
- Phép nối nhân bản hoặc loại nhầm.
- Chọn sai mốc đầu/cuối.
- Công thức hoặc bộ lọc không đúng.
- Báo cáo dùng dữ liệu cũ mà không ghi rõ.

Ghi giả thuyết và thu bằng chứng theo đường đi. Không đổ mọi vấn đề cho “nhập liệu” khi lỗi có thể nằm ở biến đổi.

Hướng dẫn của GOV.UK về chất lượng dữ liệu đề xuất tập trung dữ kiện quan trọng theo nhu cầu sử dụng, ghi vấn đề và làm rõ nguyên nhân để cải thiện tại nguồn. Bài áp dụng cách nghĩ đó cho phép đo, không sao chép ngưỡng hay lịch kiểm tra riêng của hướng dẫn. [GOV.UK — The Government Data Quality Framework: guidance](https://www.gov.uk/government/publications/the-government-data-quality-framework/the-government-data-quality-framework-guidance).

### 9.4. Cập nhật báo cáo có phiên bản

Nếu nguồn được bổ sung sau mốc phát hành, cần biết:

- Dữ kiện nào mới hoặc được hiệu chỉnh.
- Báo cáo/kỳ nào chịu ảnh hưởng.
- Định nghĩa chỉ số có đổi hay chỉ dữ liệu đổi.
- Kết quả cũ và mới khác thế nào.
- Người dùng được thông tin theo cơ chế nào.

Không âm thầm thay con số khiến người đọc không thể giải thích báo cáo đã dùng trước đó. Cũng không tự cam kết thời hạn cập nhật khi chưa có nguồn.

Thay đổi định nghĩa cần phiên bản riêng: ví dụ đổi từ cấp hiện tại sang cấp đầu không phải chỉ “refresh dữ liệu”. Nếu có thể tính lại lịch sử theo căn cứ, ghi cách làm và giới hạn; nếu không, tách chuỗi cũ/mới.

### 9.5. Báo mức tin cậy cụ thể thay một nhãn chung

Thay “dữ liệu chưa tốt”, có thể viết:

> Tỷ lệ sai cấp đầu đã tính trên 5 trong 6 phiếu đủ điều kiện nghiệp vụ; một phiếu chưa xác minh cấp đầu. Phép đo chờ chỉ có hai khoảng hoàn tất phù hợp; một phiếu mở đã xác minh, hai phiếu thiếu dữ kiện và một phiếu có mâu thuẫn mốc. Các giá trị chưa đủ để suy toàn phạm vi hoặc so với SLA chưa được cung cấp.

Cách này cho người dùng biết có thể dùng phần nào và cần làm rõ gì. Không gọi một giới hạn đã được nêu là quyền bỏ qua vấn đề chất lượng mãi mãi; cần người tiếp nhận và việc tiếp theo phù hợp.

## 10. Áp dụng vào các tình huống độc lập

### 10.1. Hoàn tiền: nguồn tác động khác nguồn lần truyền

Dữ kiện riêng:

- Đơn **900.000 đồng**.
- Hai yêu cầu hoàn nghiệp vụ riêng **300.000** và **200.000 đồng**.
- Yêu cầu thứ hai truyền hai lần.

Tổng hoàn duy nhất là **500.000 đồng**, còn **400.000 đồng**. Truyền lặp không tạo khoản nghiệp vụ thứ ba.

Cần xác định nguồn riêng cho:

| Dữ kiện | Câu hỏi |
|---|---|
| Ý định hoàn | Hai yêu cầu nghiệp vụ riêng được nhận diện bằng gì? |
| Lần truyền | Có bao nhiêu lần gửi/nhận cho từng ý định? |
| Trạng thái xử lý | Yêu cầu đang chờ, đã xử lý hay chưa xác minh? |
| Tác động thật | Nguồn nào xác nhận khoản hoàn đã xảy ra? |
| Tổng nghiệp vụ | Tính trên yêu cầu/tác động duy nhất theo căn cứ nào? |

Không dùng số dòng log làm số khoản hoàn. Không dùng số tiền làm khóa duy nhất: hai yêu cầu mới có thể cùng số tiền. SUM(DISTINCT số tiền) tình cờ cho 500.000 trong tập này nhưng không chứng minh nhận diện đúng.

Dữ kiện chưa cho khóa kỹ thuật hoặc hợp đồng thử lại hoàn tiền. Cần làm rõ, không tự mượn mã vận đơn/mã sự kiện của giao hàng. Nếu không rõ đã có tác động thật hay chưa, ghi chưa xác minh; không tự coi thất bại rồi thử lại.

Trách nhiệm cần tách người xác nhận nghiệp vụ hoàn, bên giữ nguồn tác động, bên vận hành nhận/xử lý và bên tính báo cáo. Tên nhóm và quyền thực tế phải được chỉ định theo tổ chức.

### 10.2. Giao hàng: đối soát theo khóa ghép và phạm vi bao phủ

Dữ kiện riêng: sự kiện API giao hàng có thể **sai thứ tự, gửi trùng hoặc thất lạc**; đối soát theo **mã vận đơn + mã sự kiện**.

Bộ dữ liệu đo cần giữ:

- Hai thành phần khóa ghép.
- Nội dung sự kiện và nguồn.
- Mốc nghiệp vụ, tiếp nhận/áp dụng nếu có nguồn.
- Trạng thái đối soát theo phạm vi/mốc đã xác nhận.
- Cùng khóa khác nội dung như một vấn đề cần xác minh, không tự chọn bản.

**Ví dụ độc lập:** nguồn đối soát đã xác nhận có ba khóa (VA, E1), (VA, E2), (VB, E1). Đích nhận hai bản cùng nội dung của (VA, E1) và một bản (VB, E1); phạm vi chuyển trong bài tập đã được xác nhận phải bao phủ cả ba.

Kết quả:

- Đích có **2 khóa duy nhất**, dù có 3 lần nhận.
- Thiếu **(VA, E2)** so với phạm vi đã xác nhận.
- Không gộp (VA, E1) với (VB, E1) chỉ vì cùng E1.
- Truyền lặp cùng nội dung chưa tự chứng minh có tác động trùng; cần nguồn tác động nếu muốn đo câu hỏi đó.
- Chưa có quy tắc trạng thái/thứ tự nên chưa suy trạng thái cuối của vận đơn.

Các mã E1/E2 không tự là số thứ tự. Sự kiện tới sau không tự mới hơn về nghiệp vụ. Sự kiện chưa thấy ở đích không tự là chưa xảy ra. Bài chưa cho cơ chế phát lại, SLA hoặc dãy trạng thái; không tự thêm.

### 10.3. Hai CRM: ý nghĩa trường và cách hợp nhất cần căn cứ

Fit-Gap so sánh **hai phương án CRM**. Chưa có quyết định chọn hay bộ dữ liệu CRM trong tình huống này, nên không tự xếp hạng hoặc tạo nguồn chuẩn cho một phương án.

Nếu dùng dữ liệu CRM để đo trong giả định học tập, cần xác định:

- Đối tượng đang đếm là khách hàng, tài khoản, liên hệ hay cơ hội.
- Khóa và quy tắc nối/hợp nhất có căn cứ.
- Trường nào cùng tên nhưng khác nghĩa.
- Dữ liệu có lịch sử hay chỉ hiện tại.
- Ai xác nhận nghĩa, chất lượng và việc sử dụng.

Không nối khách hàng chỉ theo tên rồi gọi số khách hàng duy nhất. Không chọn bản cập nhật gần nhất khi chưa biết đó là mốc thay đổi nghiệp vụ hay mốc nhập lại.

Điểm Fit-Gap thuộc dữ liệu đánh giá phương án; KPI vận hành sau triển khai cần định nghĩa và nguồn riêng.

### 10.4. Ba hồ sơ nhà cung cấp: trạng thái bằng chứng phải giữ nguyên nghĩa

Bài lựa chọn nhà cung cấp có **ba hồ sơ độc lập với hai CRM**; bên **chưa chứng minh đủ điều kiện phải bị loại trước chấm điểm** trong phạm vi đang xét.

Nguồn đo cần giữ:

- Hồ sơ/phiên bản và bằng chứng điều kiện.
- Kết quả xác minh: đủ, không đủ hoặc chưa chứng minh theo căn cứ.
- Kết quả sàng lọc trước chấm.
- Bộ tiêu chí/phiên bản và điểm nếu hồ sơ được vào bước đó.
- Người xác nhận và thay đổi liên quan theo cơ chế thực tế.

Ô trống trong bản tổng hợp không tự là đã đạt; điểm cao không bù điều kiện chưa chứng minh. Không điền “đủ” chỉ để báo cáo có 100% trường dữ liệu.

Một hồ sơ bị loại đúng quy tắc không phải dữ liệu bị mất khỏi bộ lựa chọn. Cần giữ lý do và căn cứ, thay vì chỉ có bảng điểm của những bên đã được chấm. Không cộng ba hồ sơ với hai CRM để tạo mẫu số chung.

## 11. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Ghi tên hệ là đã xác định nguồn | Chưa biết trường/phiên bản/sự kiện nào | Ghi nguồn ở mức dữ kiện và mục đích |
| Lấy đầu ra tính quy tắc làm cấp giao thật | Tự so cùng giá trị, che sai cấp | Dùng nguồn hành vi độc lập phù hợp |
| Lấy cấp hiện tại làm cấp đầu | Mất sai đã được sửa | Giữ lịch sử và căn cứ thứ tự |
| Đổi giờ sao chép thành giờ sự kiện | Sai thời gian chờ | Tách thời điểm nghiệp vụ/tiếp nhận |
| Gán rỗng thành 0 hoặc chưa bắt đầu | Tạo kết luận giả | Giữ trạng thái chưa biết và mức bao phủ |
| Xóa phiếu tiền 0 vì “dữ liệu không hợp lệ” | Mất đầu vào/vi phạm cần theo dõi | Phân biệt đầu vào nghiệp vụ và lỗi ghi nhận |
| Chọn bản nhận sau cho mọi bất đồng | Có thể ghi đè sự kiện đúng bằng bản muộn | Xác minh nghĩa thời gian và nguồn |
| Dùng tổng bằng nhau làm đầy đủ | Thiếu/thừa bù nhau | Đối soát định danh và nội dung |
| Đếm dòng sau nối làm số phiếu | Mẫu số bị nhân | Kiểm tra đơn vị và quan hệ khóa |
| Giao mọi vấn đề cho người làm báo cáo | Không có trách nhiệm ở nguồn | Tách định nghĩa, dữ liệu và xử lý kỹ thuật |
| Sửa con số mà không giữ phiên bản | Không giải thích được quyết định cũ | Giữ lý do và kết quả phát hành |
| Gộp mọi lỗi thành “data bẩn” | Che hành vi nghiệp vụ thật | Phân loại theo bằng chứng và tác động đo |

## 12. Bài tập thực hành

Hãy làm trước khi đọc phần tự đối chiếu. Các tình huống là giả lập, không phải kiểm tra dữ liệu thật.

### Bài 1. Chọn nguồn và trách nhiệm cho sai cấp đầu

Một nhóm chỉ có bảng báo cáo gồm mã phiếu, tiền hiện tại, cấp hiện tại và giờ cập nhật báo cáo. Họ muốn tính tỷ lệ sai cấp lần đầu và thời gian từ giao đầu tới người nhận đầu bắt đầu.

Dữ kiện bổ sung:

- Có phiếu đã đổi tiền sau khi được giao.
- Có phiếu đã chuyển lại đúng cấp.
- Bảng không ghi trạng thái chứng từ tại lúc giao.
- Giờ cập nhật là lúc bản sao được nạp, không phải giờ phân công.
- Chưa rõ ai xác nhận ý nghĩa “cấp hiện tại”.

Hãy:

1. Nêu các dữ kiện còn thiếu cho mỗi phép đo.
2. Chỉ ra ít nhất ba phép thay thế không được tự thực hiện.
3. Lập bảng công việc trách nhiệm gồm người giữ định nghĩa đo, người giữ ý nghĩa đầu vào, nguồn lịch sử và bên thực hiện báo cáo.
4. Nêu kết luận phù hợp nếu không tìm được lịch sử cấp đầu.
5. Giải thích vì sao chủ hệ thống không tự là người có quyền đổi định nghĩa chỉ số.

### Bài 2. Tính từ bảng K01–K09

Dùng dữ kiện và định nghĩa ở mục 7, không có thêm phiếu/sự kiện.

Hãy:

1. Xác định nhóm đủ điều kiện nghiệp vụ, mẫu số sai cấp và tử số.
2. Tính tỷ lệ sai cấp trên phần đủ bằng chứng và mức xác minh cấp đầu.
3. Tính chờ hoàn tất trung bình và báo đầy đủ phần mở/chưa biết/mâu thuẫn.
4. Giải thích vì sao K09 có thể vào sai cấp nhưng chưa vào trung bình chờ.
5. Phân loại K05, K06, K08.
6. Viết một câu giới hạn kết luận.

### Bài 3. Phép nối và tổng bằng nhau

Hai tình huống độc lập:

**a.** Một phiếu có 3 dòng chứng từ và 2 dòng phân công. Nối trực tiếp theo mã phiếu tạo 6 dòng. Hãy giải thích đơn vị đếm và nêu hai kiểm tra cần làm trước tính tổng/thời gian.

**b.** Nguồn kỳ vọng A01–A100; đích có A01–A98 cùng X01/X02, mỗi mã duy nhất. Hãy nêu thiếu/thừa và vì sao tổng 100 không đủ.

### Bài 4. Ghi vấn đề chất lượng có thể xử lý

Dùng riêng K09. Nhóm đề xuất lấy trị tuyệt đối của 09:45 − 09:50 để có chờ 5 phút và đóng vấn đề, vì báo cáo không muốn có dòng thiếu.

Hãy viết hồ sơ ngắn gồm:

- Quan sát và căn cứ.
- Phép đo bị ảnh hưởng và phần dữ kiện còn dùng được.
- Trạng thái trước khi xác minh.
- Công việc/phối hợp cần có.
- Bằng chứng cần để hiệu chỉnh và phát hành lại nếu cần.

Nêu vì sao chưa có quyền sửa dữ kiện thật chỉ từ yêu cầu làm báo cáo.

### Bài 5. Các nguồn không được trộn giữa tình huống

**a. Hoàn tiền:** đơn 900.000 đồng, hai yêu cầu riêng 300.000 và 200.000; yêu cầu thứ hai truyền hai lần. Hãy nêu kết quả, ba loại dữ kiện cần nguồn riêng và vì sao SUM(DISTINCT số tiền) không phải nhận diện yêu cầu.

**b. Giao hàng:** khóa mã vận đơn + mã sự kiện; sai thứ tự/trùng/thất lạc có thể xảy ra. Hãy nêu cách phân biệt lần nhận, sự kiện duy nhất, khóa thiếu và trạng thái cuối chưa biết.

**c. CRM:** hai phương án Fit-Gap có trường “khách hàng” nhưng chưa rõ định nghĩa/khóa. Hãy nêu việc cần trước khi gộp dữ liệu hoặc so KPI số khách hàng.

**d. Nhà cung cấp:** ba hồ sơ riêng; hồ sơ C chưa chứng minh đủ điều kiện nhưng bản tổng hợp điền “đủ” để không có ô trống. Hãy phân loại vấn đề và nêu cách giữ căn cứ sàng lọc.

## 13. Gợi ý tự đối chiếu

### Bài 1

**Sai cấp đầu** còn cần: định danh và phạm vi, tiền/đơn vị ở phiên bản áp dụng tại lần giao đầu, trạng thái chứng từ có căn cứ tại thời điểm đó, quy tắc áp dụng, cấp giao đầu thực tế và mức xác minh.

**Chờ** còn cần: mốc giao đầu, mốc người nhận đầu bắt đầu, định nghĩa sự kiện tạo mốc, quy ước thời gian, mốc chốt và bằng chứng chưa bắt đầu/chưa biết. Cần nhóm đủ điều kiện nghiệp vụ theo định nghĩa đã thống nhất.

Không được tự thay:

- Tiền hiện tại cho tiền ở lúc giao đầu.
- Cấp hiện tại cho cấp giao đầu.
- Giờ cập nhật bản sao cho giờ phân công.
- Thiếu mốc bắt đầu thành 0 hoặc xác nhận chưa bắt đầu.
- Cấp tính đúng theo quy tắc cho hành vi giao thật.

Bảng công việc có thể là:

| Phần việc | Trách nhiệm cần xác định |
|---|---|
| Định nghĩa phép đo | Xác nhận mốc, mẫu số, phạm vi và phần chưa biết |
| Ý nghĩa tiền/chứng từ | Nguồn nghiệp vụ xác nhận định nghĩa, phiên bản và bằng chứng |
| Lịch sử phân công/bắt đầu | Bên giữ nguồn và bên biết cơ chế ghi nhận/thứ tự |
| Biến đổi/báo cáo | Thực hiện ánh xạ, nối, tính, ghi mốc bao phủ và kiểm tra |
| Xử lý xung đột | Người điều phối cùng bên có quyền xác minh/hiệu chỉnh theo cơ chế thực tế |

Nếu không tìm được lịch sử cấp đầu, chưa đo được đầy đủ tỷ lệ sai cấp đầu theo định nghĩa. Có thể mô tả cấp hiện tại bằng một chỉ số khác có tên/phạm vi rõ, không giả làm cấp đầu.

Chủ hệ biết cách vận hành kỹ thuật; thay định nghĩa đo còn liên quan mục tiêu, nghiệp vụ và trách nhiệm ra quyết định. Cần người có trách nhiệm thực tế, không suy từ quyền truy cập cơ sở dữ liệu.

### Bài 2

Nhóm đủ tiền/chứng từ: **K01, K02, K03, K04, K07, K09**, tổng **6**.

Cấp giao đầu đã xác minh trong nhóm: **K01–K04, K09**, tổng **5**. K02 là **1 sai**:

```text
Sai cấp đầu = 1/5 = 20%
Mức xác minh cấp đầu = 5/6 ≈ 83,3%
Chưa xác minh cấp đầu = 1/6 ≈ 16,7%
```

Chờ:

- K01: 6 phút.
- K02: 4 phút.
- Trung bình hoàn tất: **5 phút trên 2 phiếu**.
- K03: đang mở **40 phút** tại chốt.
- K04: chưa xác minh bắt đầu.
- K07: thiếu mốc giao và bắt đầu.
- K09: mâu thuẫn mốc, chưa dùng khoảng âm.

Phân bố nhóm 6 là **2 hoàn tất hợp lệ, 1 mở đã xác minh, 2 chưa đủ dữ kiện, 1 mâu thuẫn mốc**.

K09 có bằng chứng cấp đầu và đầu vào phù hợp nên dùng được cho sai cấp theo giả định. Mốc thời gian có vấn đề riêng nên chưa dùng cho chờ. Đánh giá chất lượng theo phép đo, không loại mọi dữ kiện một cách máy móc.

- K05: vi phạm chứng từ đã xác minh, không phải dữ liệu thiếu.
- K06: tiền không hợp lệ nghiệp vụ và vẫn được giao; giá trị 0 được giả định phản ánh đúng đầu vào.
- K08: chưa xác minh chứng từ, chưa tự gọi đủ hoặc thiếu.

Câu giới hạn:

> Các tỷ lệ mô tả phần đủ bằng chứng trong tập giả lập; phần cấp đầu chưa biết, mốc thiếu và mốc xung đột còn hạn chế kết luận, chưa đủ để suy chất lượng toàn hệ thống hoặc đạt SLA.

### Bài 3

**a.** Sáu dòng là kết quả kết hợp các cặp chứng từ–phân công, không phải sáu phiếu hoặc sáu lần giao. Cần xác định mức bản ghi của từng tập và cách lấy dữ kiện phù hợp trước nối; kiểm tra số khóa, quan hệ một-nhiều, đối tượng không nối được và tổng sau nối. Đối chiếu mẫu về nguồn.

Đếm DISTINCT mã phiếu có thể trả lại một phiếu nhưng chưa sửa mọi phép cộng/thời gian đã bị nhân. Cần sửa logic tại mức dữ kiện, không chỉ che số dòng cuối.

**b.** Thiếu **A99/A100**, thừa ngoài phạm vi **X01/X02**. Hai thiếu và hai thừa bù nhau ở tổng 100. Cần so tập khóa và nội dung trong cùng phạm vi; tổng bằng nhau chỉ là một kiểm tra hạn chế.

### Bài 4

Hồ sơ ngắn có thể là:

- **Quan sát:** K09 ghi giao đầu 09:50, bắt đầu 09:45 trong cùng quy ước thời gian của bài; chưa giải quyết nguồn mốc.
- **Tác động:** Không có khoảng chờ phù hợp để đưa vào trung bình; giữ riêng vấn đề mốc. Cấp giao đầu và điều kiện nghiệp vụ có bằng chứng riêng, vẫn dùng cho sai cấp theo giả định.
- **Trạng thái:** Có mâu thuẫn thời gian cần xác minh; chưa biết mốc nào sai hoặc nguyên nhân.
- **Công việc:** Nối về cùng phiếu/phiên bản, xác nhận nghĩa sự kiện, kiểm tra nguồn/lịch sử/quy ước và các bước trích xuất/biến đổi; giao người điều phối cùng bên dữ liệu/kỹ thuật/nghiệp vụ phù hợp.
- **Bằng chứng hiệu chỉnh:** Căn cứ xác minh giá trị đúng, quyền/cơ chế hiệu chỉnh, dấu vết thay đổi; đánh giá lại kỳ/báo cáo liên quan và phát hành phiên bản nếu cần.

Lấy trị tuyệt đối chỉ biến −5 thành +5 về số học, không chứng minh 5 phút là khoảng chờ thật. Yêu cầu “đủ báo cáo” không trao quyền sửa dữ liệu vận hành hoặc tạo sự kiện. Trước khi có căn cứ, giữ chưa tính được và báo ảnh hưởng.

### Bài 5

**a. Hoàn tiền**

Hai khoản riêng tạo tổng duy nhất **500.000 đồng**, còn **400.000 đồng**. Cần tách nguồn ý định/yêu cầu, nguồn lần truyền/tiếp nhận và nguồn tác động thật; trạng thái xử lý/tổng hợp cũng cần định nghĩa.

Hai yêu cầu mới có thể cùng số tiền; SUM(DISTINCT số tiền) có thể gộp sai. Ba lần truyền không tự là ba khoản nghiệp vụ, và bản sao không tạo tác động mới. Khóa kỹ thuật còn phải làm rõ.

**b. Giao hàng**

Lần nhận là đơn vị kỹ thuật; sự kiện duy nhất theo mã vận đơn + mã sự kiện. Khóa thiếu cần so với tập nguồn kỳ vọng và mốc bao phủ đã xác nhận. Trạng thái cuối cần quy tắc thứ tự/trạng thái, không tự lấy bản tới sau.

Cùng mã sự kiện khác vận đơn không được gộp. Cùng khóa khác nội dung cần xác minh theo nguồn, không âm thầm chọn một bản.

**c. CRM**

Trước gộp/so cần xác nhận “khách hàng” là đối tượng gì, phạm vi, khóa, cách hợp nhất, phiên bản, lịch sử và nguồn của các trường. Cùng tên trường chưa chứng minh cùng nghĩa; ghép theo tên chưa đủ nhận diện. Fit-Gap hai phương án chưa tự xác lập nguồn chuẩn hay KPI vận hành.

**d. Nhà cung cấp**

Bản tổng hợp đã đổi trạng thái bằng chứng thành “đủ” khi chưa có căn cứ, là vấn đề dữ liệu/ánh xạ và có thể làm sai sàng lọc nếu được sử dụng. C phải giữ trạng thái chưa chứng minh đủ và bị loại trước chấm trong phạm vi đang xét. Điểm cao không bù điều kiện.

Cần truy hồ sơ/phiên bản, bằng chứng điều kiện, kết quả xác minh và lịch sử ánh xạ/thay đổi; giao người nhận xử lý theo quyền. Không xóa hồ sơ C chỉ vì không được chấm, cũng không biến ô trống thành đạt cho đầy đủ hình thức.

## 14. Checklist trước khi dùng kết quả đo

- [ ] Câu hỏi, quyết định và phạm vi đo đã rõ?
- [ ] Mỗi dữ kiện có định nghĩa thay vì chỉ tên trường?
- [ ] Nguồn quy tắc, đầu vào, hành vi thật và suy ra được phân biệt?
- [ ] Phiên bản đầu vào tại thời điểm cần đo có căn cứ?
- [ ] Nguồn cấp đầu/mốc đầu có đủ lịch sử và thứ tự?
- [ ] Bản sao và lần truyền không bị coi là đối tượng nghiệp vụ mới?
- [ ] Thời điểm nghiệp vụ, tiếp nhận và mốc bao phủ được tách?
- [ ] Chủ định nghĩa, chủ dữ kiện và bên thực hiện kỹ thuật đã có trách nhiệm rõ?
- [ ] Bên nhận vấn đề đã xác nhận nhận, có người điều phối khi nhiều nguồn?
- [ ] Đường đi từ nguồn tới chỉ số truy ngược được?
- [ ] Ánh xạ, phép nối và đơn vị đếm đã được kiểm tra?
- [ ] Thiếu đối tượng được kiểm tra với tập kỳ vọng có căn cứ?
- [ ] Hợp lệ về dạng/quan hệ không bị gọi là chính xác thực tế?
- [ ] Vi phạm nghiệp vụ được tách khỏi lỗi ghi nhận dữ liệu?
- [ ] Chưa biết, không áp dụng và đã xác nhận chưa xảy ra được giữ riêng?
- [ ] Mẫu số 0 không bị báo thành tỷ lệ 0%?
- [ ] Chờ hoàn tất, tuổi mở, thiếu mốc và xung đột được báo riêng?
- [ ] Sai cấp đầu không bị ghi đè sau chuyển đúng?
- [ ] Mỗi chỉ số đi kèm số quan sát và mức bao phủ phù hợp?
- [ ] Không dùng một điểm chất lượng chung để che dữ kiện trọng yếu?
- [ ] Hiệu chỉnh có căn cứ, quyền và dấu vết theo cơ chế thực tế?
- [ ] Báo cáo thay đổi có phiên bản, lý do và giới hạn sử dụng?
- [ ] Chưa có ngưỡng/SLA được ghi đúng là chưa xác lập?
- [ ] Kết luận không vượt tập dữ liệu và phần đã xác minh?

Checklist giúp chuẩn bị hồ sơ; nó không tự tạo tiêu chuẩn chất lượng hoặc quyền sửa dữ liệu thật.

## Tài liệu tham khảo

- [GOV.UK — The Government Data Quality Framework](https://www.gov.uk/government/publications/the-government-data-quality-framework/the-government-data-quality-framework): tham khảo chất lượng phù hợp mục đích và sáu chiều kiểm tra.
- [GOV.UK — The Government Data Quality Framework: guidance](https://www.gov.uk/government/publications/the-government-data-quality-framework/the-government-data-quality-framework-guidance): tham khảo xác định dữ kiện quan trọng, ghi vấn đề và cải thiện tại nguồn.
- [GOV.UK — Data ownership model](https://www.gov.uk/government/publications/data-ownership-in-government/data-ownership-model): tham khảo phân biệt trách nhiệm dữ liệu, quản lý nghiệp vụ và thực hiện kỹ thuật. Không áp cơ cấu/thẩm quyền riêng của hướng dẫn thành quy định của tình huống.
- Quy tắc tiền/chứng từ, dữ kiện hoàn tiền, hai CRM, ba hồ sơ nhà cung cấp và khóa giao hàng là dữ kiện học tập được cung cấp cho module. Các mã, tập số liệu, trách nhiệm mẫu và nhận định bổ sung trong bài là giả lập, không phải hồ sơ dữ liệu hoặc chính sách vận hành thật.
