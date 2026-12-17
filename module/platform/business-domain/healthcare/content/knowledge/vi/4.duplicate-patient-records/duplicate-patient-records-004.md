# Chọn hồ sơ giữ lại và giải quyết thông tin định danh mâu thuẫn

> **Trọng tâm bài học:** Tách quyết định xác nhận hai hồ sơ cùng một người khỏi quyết định chọn mã đầu mối và chọn giá trị cho từng trường định danh. **Nguyên tắc cốt lõi:** Chỉ gộp theo căn cứ đã duyệt, giữ truy nguyên mã cũ và không làm thay đổi ngầm lịch hẹn, lượt khám, kết quả, viện phí hoặc quyền truy cập.

## Mục tiêu học tập

- Phân biệt quyết định “cùng một người” với quyết định “giữ mã hồ sơ nào”.
- Đặt tiêu chí chọn hồ sơ đầu mối, không chọn theo cảm tính hoặc chỉ theo số lượng dữ liệu.
- Xử lý xung đột theo từng thuộc tính, có bằng chứng và người chịu trách nhiệm.
- Mô tả tác động đến lịch hẹn, lượt khám, chỉ định, kết quả, thuốc và viện phí.
- Đặc tả luồng phê duyệt, lưu vết, dừng xử lý và phục hồi khi gộp nhầm.

## 1. Vấn đề nghiệp vụ cần giải quyết

Trong vận hành cơ sở y tế, một người có thể được tạo nhiều hồ sơ vì đăng ký ở nhiều điểm tiếp nhận, nhập khác dấu, đổi giấy tờ hoặc dùng số điện thoại của người thân. Ngược lại, hai người khác nhau có thể trùng họ tên, ngày sinh hoặc số liên hệ. Vì vậy, **phát hiện cặp nghi trùng không đồng nghĩa với đủ căn cứ để gộp**.

Bài học thuộc phạm vi phân tích nghiệp vụ y tế của `BUSINESS_DOMAIN_HEALTHCARE`: xác định hồ sơ đầu mối, xử lý thông tin định danh xung đột và bảo vệ các liên kết vận hành khi gộp. Nội dung không hướng dẫn chẩn đoán, điều trị hay thay thế quy trình xác minh được cơ sở phê duyệt.

Toàn bộ tên, mã, thời điểm và số tiền trong ví dụ là **dữ liệu giả lập**. Các quy tắc minh họa là phương án thiết kế để thảo luận, không phải quy định chung áp dụng cho mọi cơ sở y tế. Mọi quyết định gộp trong tình huống học tập đều cần người có thẩm quyền rà soát và duyệt trước khi thực hiện.

## 2. Xác định đúng đối tượng được gộp

| Đối tượng | Ý nghĩa nghiệp vụ | Điều không được suy ra từ việc gộp hồ sơ |
|---|---|---|
| Hồ sơ người bệnh | Đầu mối định danh một người trong phạm vi quản lý của cơ sở | Không có nghĩa mọi dữ kiện trong hai hồ sơ đều đúng |
| Lịch hẹn | Cam kết hoặc yêu cầu về thời gian, nguồn lực và dịch vụ dự kiến | Hai lịch cùng người không mặc nhiên là một lịch |
| Lượt khám | Một lần tiếp nhận, phục vụ, theo dõi trạng thái và kết thúc lượt | Không nhập hai lượt thành một chỉ vì chung người bệnh |
| Chỉ định dịch vụ | Yêu cầu nghiệp vụ gắn với một lượt và người ra chỉ định | Không tự hủy, sao chép hay đánh dấu đã thực hiện |
| Kết quả | Thông tin được trả cho một chỉ định, có trạng thái và phiên bản | Không thay tác giả, sửa nội dung hay lấy bản “mới nhất” để xóa bản trước |
| Giao dịch cấp phát thuốc | Bản ghi vận hành cấp phát, hoàn trả hoặc điều chỉnh theo quy trình được duyệt | Không tạo thêm lần cấp phát hoặc làm mất lịch sử đã phát |
| Khoản phải thu, thanh toán, quyền lợi bảo hiểm | Nghĩa vụ và giao dịch tài chính theo từng dịch vụ/lượt | Không chuyển toàn bộ dư nợ, quyền lợi hay tiền đã thu sang một bên chịu mới |

“Giữ lại” trong bài này nghĩa là chọn **mã đầu mối tiếp tục dùng cho các thao tác mới**. Hồ sơ còn lại chuyển sang trạng thái đã liên kết vào đầu mối; mã cũ vẫn tra cứu được và dẫn tới đầu mối với cảnh báo phù hợp. Đây không phải xóa trắng hồ sơ cũ.

Có hai cách lưu liên kết cần BA phân biệt:

1. Giữ nguyên khóa nguồn của lịch, lượt, chỉ định, kết quả và bổ sung liên kết định danh về đầu mối.
2. Chuyển khóa liên kết hoạt động sang đầu mối nhưng vẫn lưu mã nguồn, sự kiện chuyển và lịch sử trước đó.

Cơ sở phải chọn cách phù hợp với kiến trúc của mình. Dù chọn cách nào, các bản ghi nguồn vẫn phải truy nguyên được; không dùng thao tác gộp để sửa nội dung chuyên môn hoặc tự giải quyết tranh chấp viện phí.

## 3. Hai quyết định độc lập: xác nhận cùng người và chọn đầu mối

### 3.1. Cổng xác nhận cùng một người

Đầu vào của bước này là một cặp hoặc nhóm hồ sơ nghi trùng. Đầu ra chỉ nên là một trong các kết luận có lý do:

- **Đủ căn cứ cùng người:** chuyển sang đề xuất hồ sơ đầu mối.
- **Chưa đủ căn cứ:** giữ riêng hồ sơ, tạo yêu cầu bổ sung xác minh.
- **Xác định khác người:** bác đề xuất gộp, ghi lý do để tránh bị đề xuất lại thiếu căn cứ.

Không dùng điểm tương đồng của hệ thống làm quyết định cuối cùng. Một điểm cao chỉ giúp xếp ưu tiên rà soát. Số điện thoại dùng chung, tên giống nhau và ngày sinh mặc định đều có thể tạo điểm cao sai lệch.

Khi có giấy tờ định danh mâu thuẫn, người kiểm tra cần phân biệt:

- Giấy tờ cũ và giấy tờ mới của cùng một người, có căn cứ liên kết.
- Sai sót nhập liệu đã được đối chiếu với nguồn được cơ sở chấp nhận.
- Thông tin do người thân cung cấp nhưng chưa được kiểm chứng.
- Hai định danh đang thuộc hai người khác nhau hoặc chưa làm rõ được.

Hai trường hợp đầu có thể đi tiếp khi được xác minh và phê duyệt. Hai trường hợp sau không được tự suy đoán để gộp. Việc xác minh phải tuân theo quy trình của cơ sở, chỉ thu thập và hiển thị dữ liệu cần thiết cho mục đích này.

### 3.2. Chọn hồ sơ đầu mối sau khi qua cổng xác nhận

Chọn đầu mối là quyết định về tính ổn định và tính liên tục vận hành, không phải chọn “hồ sơ đúng hoàn toàn”. Hồ sơ được giữ mã vẫn có thể chứa địa chỉ cũ; hồ sơ chuyển vào vẫn có thể chứa ngày sinh đã xác minh tốt hơn.

Thứ tự cân nhắc trong một chính sách mẫu:

| Tiêu chí | Câu hỏi cần trả lời | Vai trò trong quyết định |
|---|---|---|
| Mã chủ đã được công nhận | Có mã đầu mối cấp cơ sở hoặc cấp hệ thống được quản trị chính thức không? | Ưu tiên theo chính sách quản trị mã đã được duyệt |
| Ràng buộc liên thông | Mã nào đang được hệ thống xét nghiệm, dược, bảo hiểm hoặc cổng người bệnh sử dụng? | Đánh giá khả năng duy trì ánh xạ, không coi mã ngoài là bằng chứng duy nhất về con người |
| Hoạt động đang mở | Hồ sơ nào đang có lượt tiếp nhận, chỉ định chờ, giao dịch chưa hoàn tất? | Chọn phương án ít gây gián đoạn; có thể hoãn thực hiện đến cửa sổ an toàn |
| Chất lượng định danh | Thuộc tính nào đã được xác minh, xác minh lúc nào, từ nguồn nào? | Hỗ trợ chọn dữ liệu đích theo từng trường |
| Độ ổn định mã | Mã nào đã được dùng trên nhiều chứng từ, nhãn hoặc giao dịch? | Tránh phát sinh thay mã không cần thiết |
| Chi phí và khả năng phục hồi | Chọn mỗi phương án ảnh hưởng những hệ thống nào? | Chỉ thực hiện khi có đường xử lý lỗi được duyệt |

Không đặt quy tắc “mã nhỏ hơn luôn thắng”, “hồ sơ mới hơn luôn đúng” hoặc “nhiều lượt khám hơn thì giữ”. Nếu hai tiêu chí quan trọng xung đột, hồ sơ phải chuyển người quản trị định danh quyết định, kèm đánh giá tác động; không để hệ thống âm thầm chọn bằng một tiêu chí phụ.

## 4. Giải quyết mâu thuẫn theo từng thuộc tính

### 4.1. Lưu giá trị, nguồn và trạng thái xác minh

Một trường chỉ có chuỗi giá trị là chưa đủ để quyết định. Với thuộc tính quan trọng, cần mô tả được:

- Giá trị gốc và giá trị hiển thị hiện tại.
- Nguồn cung cấp: người bệnh, người đại diện, giấy tờ được chấp nhận hoặc hệ thống liên thông.
- Thời điểm hiệu lực của thông tin, khác với thời điểm nhập hệ thống.
- Trạng thái xác minh, người xác minh và căn cứ tham chiếu.
- Lý do đổi, giá trị trước/sau và quyết định phê duyệt liên quan.

Địa chỉ được nhập hôm nay có thể là địa chỉ cũ chép lại từ chứng từ. Vì vậy, thời điểm cập nhật mới nhất không tự chứng minh rằng dữ liệu đang còn hiệu lực.

### 4.2. Ma trận xử lý mâu thuẫn mẫu

| Nhóm thuộc tính | Cách xử lý đề xuất | Không được làm |
|---|---|---|
| Họ tên | Chọn tên hiện hành theo căn cứ đã kiểm tra; lưu tên cũ/tên khác với loại và thời gian phù hợp | Ghép các phần tên từ hai người để tạo một tên mới |
| Ngày sinh | Đối chiếu nguồn; phân biệt ngày đầy đủ, chỉ biết năm và giá trị nhập mặc định | Biến ngày mặc định thành ngày đã xác minh |
| Giấy tờ định danh | Lưu theo loại, nơi/cơ quan cấp hoặc không gian định danh, giá trị và hiệu lực; ghi quan hệ cũ–mới khi đã xác minh | Ghi đè mất số cũ hoặc coi mọi số khác nhau là cùng người |
| Số điện thoại | Phân biệt số của người bệnh và số người liên hệ; xác nhận số dùng chính và quyền nhận thông báo | Chuyển toàn bộ tin nhắn, kết quả hoặc quyền truy cập cho số mới chỉ vì nó mới cập nhật |
| Địa chỉ | Xác định loại địa chỉ, hiệu lực và nguồn; có thể giữ địa chỉ lịch sử | Xóa địa chỉ tại thời điểm lập chứng từ làm mất khả năng đối chiếu |
| Người đại diện/liên hệ | Giữ loại quan hệ và phạm vi được phép; rà soát khi có xung đột | Suy ra người cùng số điện thoại được quyền xem hồ sơ |
| Thẻ/quyền lợi bảo hiểm | Giữ từng thời kỳ và hồ sơ xác nhận quyền lợi gắn với lượt/dịch vụ | Áp quyền lợi hiện tại ngược cho tất cả lượt cũ |
| Thông tin chuyên môn hoặc kết quả | Giữ nguyên nguồn và phiên bản; chuyển người phụ trách có thẩm quyền nếu có nghi vấn | Chọn dữ liệu theo tiêu chí “mới hơn” hoặc “nằm trong hồ sơ đầu mối” |

Một giá trị chưa rõ có thể được giữ ở trạng thái chờ xác minh thay vì buộc chọn một trong hai. Tuy nhiên, cơ sở phải chỉ rõ trường nào bắt buộc được giải quyết trước khi gộp, trường nào được tồn tại nhiều giá trị và trường nào có thể tiếp tục xử lý sau gộp. Không để một nhãn “đã gộp” che giấu xung đột còn mở.

### 4.3. Phân biệt sửa định danh với sửa chứng từ

Đổi tên hiển thị ở hồ sơ đầu mối không đồng nghĩa đổi tên trên mọi hóa đơn, kết quả đã ký hoặc hồ sơ gửi bên bảo hiểm. Các chứng từ đã phát hành có vòng đời và thủ tục điều chỉnh riêng. Hệ thống nên hiển thị cả định danh hiện hành và dữ kiện tại thời điểm phát hành khi người có quyền cần đối chiếu, không sửa ngầm chứng từ lịch sử.

## 5. Sản phẩm mẫu: quyết định gộp đầu-cuối tại An Bình

### 5.1. Dữ kiện ban đầu

Tại cơ sở giả lập An Bình, ngày 15/09/2030, bộ phận tiếp nhận phát hiện hai hồ sơ sau. Mọi mã `SIM-*` chỉ là nhãn dữ liệu học tập, không phải số giấy tờ có thật.

| Thuộc tính | Hồ sơ `SIM-P0184` | Hồ sơ `SIM-P0927` |
|---|---|---|
| Ngày tạo | 10/03/2026 | 12/09/2030 |
| Họ tên | Nguyễn Minh Anh | Nguyen Minh Anh |
| Ngày sinh | 08/04/1992, đã xác minh | 04/08/1992, tự khai khi đăng ký trực tuyến |
| Giấy tờ | `SIM-ID-OLD-31`, đã hết hiệu lực theo dữ liệu xác minh | `SIM-ID-NEW-82`, chờ kiểm tra |
| Điện thoại | `SIM-PHONE-A`, được ghi là số người bệnh | `SIM-PHONE-B`, chưa rõ chủ số |
| Hoạt động | Có lịch sử lượt khám và mã liên thông ổn định `SIM-EXT-184` | Có lịch hẹn `SIM-A02` chưa tiếp nhận |
| Tình trạng mã chủ | Đã được cơ sở công nhận là đầu mối | Mã được tạo mới qua đăng ký trực tuyến |

Ngoài ra, `SIM-P0184` có lịch hẹn `SIM-A01`. Hai lịch cùng khung giờ 09:00–09:30 ngày 20/09/2030, cùng cơ sở và cùng loại dịch vụ trong dữ liệu mô phỏng. Chưa có xác nhận rằng người bệnh muốn giữ một hay cả hai lịch.

Nhóm xác minh thu được căn cứ giả lập đã được người có thẩm quyền kiểm tra:

1. Giấy tờ mới và cũ có căn cứ liên kết cùng một người theo quy trình của cơ sở.
2. Ngày sinh được đối chiếu là 08/04/1992; giá trị ở `SIM-P0927` do nhập đảo ngày/tháng.
3. Tên hiện hành được xác nhận là Nguyễn Minh Anh.
4. `SIM-PHONE-A` là số cũ không còn dùng; `SIM-PHONE-B` là số hiện tại của người bệnh. Việc đổi kênh nhận thông báo và quyền truy cập tài khoản phải xử lý riêng.
5. Không có lượt đang tiếp nhận trên `SIM-P0927`. Hai hồ sơ chưa bị xử lý bởi yêu cầu gộp khác.

### 5.2. Đề xuất quyết định

Giữ `SIM-P0184` làm đầu mối vì đã là mã chủ được công nhận, có liên thông ổn định và không có căn cứ nghiệp vụ buộc đổi mã. Không chọn mã này chỉ vì được tạo sớm hơn.

| Dữ liệu sau gộp | Quyết định đề xuất | Căn cứ/lưu vết cần có |
|---|---|---|
| Mã đầu mối | `SIM-P0184` | Chính sách chọn mã chủ và phê duyệt |
| Mã tra cứu cũ | `SIM-P0927` dẫn tới `SIM-P0184` | Sự kiện gộp, thời điểm hiệu lực, người thực hiện |
| Họ tên hiển thị | Nguyễn Minh Anh | Căn cứ xác minh; giữ chuỗi tên đã nhập ở nguồn |
| Ngày sinh hiện hành | 08/04/1992 | Ghi giá trị trước/sau ở `SIM-P0927` và lý do đảo ngày/tháng |
| Giấy tờ | Lưu `SIM-ID-NEW-82` là hiện hành; `SIM-ID-OLD-31` là lịch sử | Quan hệ cũ–mới đã kiểm tra, không xóa dấu vết |
| Điện thoại | Đề xuất `SIM-PHONE-B` là số chính | Bản ghi xác minh; yêu cầu riêng về thông báo và tài khoản |
| Hai lịch hẹn | Cùng tra về đầu mối nhưng vẫn giữ hai mã lịch | Tạo việc xử lý trùng lịch, không tự hủy lịch |

Người lập đề xuất không tự bấm gộp ngay sau khi nhập bảng. Người duyệt phải xem bản tóm tắt căn cứ cùng người, lựa chọn mã, các thay đổi từng trường và danh sách tác động. Nếu căn cứ giấy tờ cũ–mới chưa được xác nhận, kết quả đúng là **chưa gộp**, dù các trường khác rất giống nhau.

### 5.3. Bộ quyết định và kết quả nghiệm thu hoàn chỉnh

Đầu ra của BA không chỉ là câu “giữ hồ sơ cũ”. Bộ quyết định giả lập `SIM-MRG-014` dưới đây nối từ dữ kiện, phê duyệt đến đối soát. Các mã phiên bản và vai trò là dữ liệu bổ sung của chính ca An Bình, không phải hồ sơ thật.

| Thành phần của yêu cầu | Nội dung đã chốt |
|---|---|
| Phạm vi | Gộp định danh `SIM-P0927` vào `SIM-P0184`; không gộp lịch hoặc lượt |
| Căn cứ | Tham chiếu `SIM-EVD-14` tới kết luận xác minh 5 điểm tại mục 5.1; người xem phải có quyền |
| Ảnh chụp để duyệt | `SIM-P0184` phiên bản `r12`, `SIM-P0927` phiên bản `r3`; danh sách liên kết kèm trạng thái tại lúc xem trước |
| Giá trị đích | Toàn bộ quyết định theo trường ở mục 5.2, gồm cả nguồn, trước/sau và lý do |
| Trách nhiệm | `SIM-IDM-01` lập đề xuất; `SIM-APP-02` duyệt; `SIM-OPS-03` thực hiện theo quyền đã cấp; không dùng chung tài khoản |
| Điều kiện thực hiện | Cùng người đã xác minh; không có yêu cầu gộp cạnh tranh; phiên bản và liên kết không đổi so với bản duyệt |
| Hậu kiểm bắt buộc | Mã cũ dẫn đúng đầu mối; từng liên kết đúng nguồn; hai lịch còn nguyên mã; quyền và kênh thông báo được rà soát riêng |
| Điều kiện đóng yêu cầu | Các bên liên quan đã xác nhận ánh xạ, không còn ngoại lệ liên kết chưa có người xử lý; nhật ký đủ quyết định và kết quả |

Diễn tiến thành công trong bản mô phỏng:

1. Nhân sự định danh lập đề xuất từ hai phiên bản nêu trên, ghi riêng căn cứ cùng người và lý do chọn mã; yêu cầu ở trạng thái `CHỜ_DUYỆT`.
2. Người duyệt kiểm tra bằng chứng, bảng trường và tác động; chuyển `ĐÃ_DUYỆT`. Kiểm tra ngay trước thực hiện cho thấy phiên bản và liên kết vẫn khớp bản duyệt.
3. Vận hành thực hiện đúng `SIM-MRG-014`, ghi sự kiện và chuyển `ĐÃ_GỘP_LÕI`. Tra bằng `SIM-P0927` dẫn tới `SIM-P0184`; mã nguồn và dữ kiện lịch sử vẫn truy nguyên được.
4. Đối soát xác nhận hai lịch `SIM-A01`, `SIM-A02` cùng xuất hiện dưới đầu mối và vẫn có hai mã. Một việc xử lý trùng lịch được giao bộ phận đặt lịch, không xóa lịch hay tự gửi thông báo mới. Các hệ thống liên quan xác nhận ánh xạ; quyền tài khoản không được cộng dồn. Yêu cầu chuyển `ĐÃ_ĐỐI_SOÁT`; việc trùng lịch vẫn theo dõi ở quy trình riêng.

Bộ tiêu chí chấp nhận để người kiểm thử tái hiện:

| Mã | Given — Điều kiện | When — Thao tác | Then — Kết quả kiểm được |
|---|---|---|---|
| AC-01 | Hai hồ sơ cùng người đã được duyệt, đúng `r12` và `r3` | Thực hiện `SIM-MRG-014` | Đầu mối `SIM-P0184`; `SIM-P0927` được đánh dấu đã gộp và tra ngược được sự kiện |
| AC-02 | Ngày sinh và giấy tờ được chọn theo căn cứ tại 5.1 | Mở định danh đầu mối bằng tài khoản có quyền | Ngày sinh 08/04/1992, giấy tờ mới hiện hành; ngày sinh nhập sai và giấy tờ cũ còn lịch sử có lý do |
| AC-03 | Hai lịch cùng khung giờ chưa có quyết định hủy | Đối soát sau gộp | Còn hai mã lịch và một ngoại lệ có người phụ trách; không đổi trạng thái lịch hoặc khoản đặt cọc nếu chưa có duyệt riêng |
| AC-04 | Giấy tờ cũ–mới chưa được xác minh liên hệ cùng người | Yêu cầu duyệt gộp | Chuyển chờ xác minh, không thực hiện chuyển liên kết, ghi rõ căn cứ còn thiếu |
| AC-05 | Phiên bản `SIM-P0927` đã thay đổi sau duyệt | Gửi lệnh thực hiện theo bản duyệt cũ | Không ghi đè bằng phương án cũ; trả về rà soát tác động và lưu lý do dừng |

### 5.4. Vì sao chọn thiết kế này?

- **Giữ mã ổn định nhưng chọn trường theo bằng chứng:** mã chủ `SIM-P0184` tránh đổi liên thông không cần thiết; giấy tờ mới vẫn lấy từ hồ sơ `SIM-P0927` sau xác minh. Cách này tránh đánh đồng “mã giữ lại” với “mọi trường đều thắng”.
- **Duyệt theo ảnh chụp có phiên bản:** người duyệt biết mình duyệt dữ liệu nào. Khi phát sinh lượt hoặc thay đổi định danh, hệ thống phát hiện bản xem trước cũ thay vì áp dụng một quyết định mất căn cứ.
- **Tách hoàn tất định danh và ngoại lệ vận hành:** sự kiện gộp có thể đối soát xong khi việc trùng lịch được giao sang quy trình riêng có liên kết theo dõi. Ngược lại, một hệ thống chưa xác nhận ánh xạ thì chưa được gắn nhãn đã đối soát.
- **Không lấy gộp làm công cụ sửa mọi dữ liệu:** lịch, quyền nhận thông báo và tài chính cần chủ xử lý riêng. Nhánh AC-04 cho phép “chưa gộp” là kết quả hợp lệ, không ép chọn khi thiếu bằng chứng.

## 6. Luồng nghiệp vụ có điểm dừng rõ ràng

Một luồng mẫu có thể được đặc tả như sau:

```mermaid
flowchart TD
    A["Phát hiện nghi trùng"] --> B["Ghi nhận hồ sơ rà soát và phiên bản"]
    B --> C{"Kết luận xác minh cùng người?"}
    C -->|Khác người| D["Bác đề xuất và lưu lý do"]
    C -->|Chưa đủ căn cứ| E["Chờ bổ sung và giữ riêng"]
    C -->|Đủ căn cứ| F["Đề xuất đầu mối và giá trị từng trường"]
    F --> G["Xem trước tác động và phê duyệt"]
    G --> H{"Dữ liệu còn khớp bản duyệt?"}
    H -->|Không| I["Rà soát thay đổi và duyệt lại phần ảnh hưởng"]
    I --> G
    H -->|Có| J["Thực hiện gộp có kiểm soát"]
    J --> K["Đối soát liên kết, tích hợp và giao dịch"]
    K --> L{"Mọi ánh xạ đã xác nhận?"}
    L -->|Có| M["Đóng yêu cầu gộp và theo dõi việc liên quan"]
    L -->|Chưa| N["Chờ đồng bộ hoặc xử lý sự cố có người phụ trách"]
```

### 6.1. Trước khi duyệt

Bản xem trước phải cho thấy ít nhất:

- Hồ sơ nguồn, hồ sơ đầu mối và bằng chứng cho kết luận cùng người.
- Danh sách trường đổi, trường giữ, giá trị lịch sử và xung đột chưa đóng.
- Số lượng lịch hẹn, lượt khám, chỉ định, kết quả và giao dịch liên quan theo trạng thái.
- Các liên kết cổng người bệnh, tài khoản, người đại diện và hệ thống ngoài cần rà soát.
- Các khoản phải thu, đã thu, hoàn tiền đang xử lý và quyền lợi theo từng bên chịu.
- Điểm chặn: hồ sơ đang được gộp, thay đổi định danh sau xác minh hoặc giao dịch không thể đồng bộ an toàn.

Không cần hiển thị toàn bộ nội dung kết quả hoặc thông tin chuyên môn chỉ để đếm liên kết. Chỉ mở chi tiết cần thiết khi người kiểm tra có quyền và có lý do nghiệp vụ.

### 6.2. Tại thời điểm thực hiện

Bản duyệt phải gắn với phiên bản dữ liệu cụ thể. Nếu có người sửa ngày sinh, thêm lượt mới hoặc đổi nghĩa vụ thanh toán sau khi duyệt, hệ thống không được áp dụng âm thầm một bản xem trước đã cũ. Phải xác định thay đổi có làm mất hiệu lực phê duyệt không; trường hợp ảnh hưởng cần quay lại rà soát.

Chống thực hiện lặp bằng mã yêu cầu gộp duy nhất. Khi người dùng bấm lại hoặc kết nối bị gián đoạn, hệ thống trả trạng thái của yêu cầu cũ thay vì tạo lần chuyển dữ liệu thứ hai. Đồng thời, không cho một hồ sơ tham gia hai yêu cầu gộp đang thực hiện mà không có cơ chế điều phối.

### 6.3. Sau thực hiện

Trạng thái “gộp trong hệ thống lõi thành công” phải tách với “đã đối soát toàn bộ hệ thống liên quan”. Nếu hệ thống xét nghiệm hoặc cổng người bệnh chưa xác nhận ánh xạ, cần trạng thái chờ đồng bộ, người phụ trách và hạn xử lý. Không hiển thị hoàn tất toàn bộ khi mới xong một phần.

Khi có lượt đang hoạt động, cơ sở cần cơ chế tra cứu an toàn trong lúc chờ: mã cũ vẫn dẫn tới đúng đầu mối đã được duyệt; nguồn chưa đồng bộ được cảnh báo cho người có quyền. Không yêu cầu nhân viên tạo thêm hồ sơ chỉ để vượt qua lỗi liên thông.

## 7. Giữ nguyên nghĩa nghiệp vụ của dữ liệu liên quan

### 7.1. Lịch hẹn và lượt khám

Ở tình huống An Bình, hệ thống phát hiện `SIM-A01` và `SIM-A02` trùng khung giờ sau khi thống nhất định danh. Đây là **ngoại lệ đặt lịch**, không phải căn cứ tự xóa một lịch. Người phụ trách phải xác nhận nhu cầu, nguồn lực và chính sách hủy/đổi lịch trước khi xử lý. Nếu một lịch đã đặt cọc, phải kiểm tra nghĩa vụ tài chính tương ứng.

Hai lượt khám khác thời điểm vẫn giữ hai mã lượt. Kể cả hai lượt cùng ngày, cần xác minh ý nghĩa tiếp nhận trước khi cân nhắc quy trình xử lý lượt trùng riêng. Gộp hồ sơ không tự hợp nhất diễn biến hay trạng thái của hai lượt.

### 7.2. Chỉ định, kết quả và cấp phát

Mỗi chỉ định vẫn nối tới đúng lượt nguồn; mỗi kết quả vẫn nối tới đúng chỉ định và phiên bản. Có thể hiển thị tập trung dưới đầu mối, nhưng phải nhận biết được nơi tạo, người lập, thời điểm và lịch sử điều chỉnh.

Ví dụ giả lập: kết quả `SIM-R07-v1` đã được điều chỉnh thành `SIM-R07-v2` trước khi gộp. Sau gộp, người có quyền xem bản hiện hành `v2` và truy nguyên được `v1`, lý do điều chỉnh, người duyệt. Không tạo bản `v3` chỉ vì đổi đầu mối; cũng không sửa tên người ký hay nội dung kết quả bằng công cụ gộp định danh.

Nếu có dấu hiệu kết quả thuộc người khác, phải dừng nhánh liên kết đó và chuyển quy trình xác minh sự cố. Không tự quyết định bằng kết quả “có vẻ phù hợp” với lịch sử của người bệnh. Tương tự, giao dịch thuốc đã cấp phát, hoàn trả hoặc điều chỉnh phải giữ nguyên trạng thái và nguồn; không được phát sinh lại do hệ thống nhận hồ sơ như một người mới.

### 7.3. Viện phí và phần từng bên chịu

Giả sử lượt `SIM-E11` có một khoản dịch vụ đã ghi nhận 1.200.000 đồng:

| Bên chịu theo dữ kiện đã xác nhận của lượt | Số tiền |
|---|---:|
| Bên bảo hiểm | 650.000 đồng |
| Người bệnh | 350.000 đồng |
| Đơn vị bảo lãnh | 200.000 đồng |
| **Tổng** | **1.200.000 đồng** |

Đây là số liệu giả lập để đối soát, không mô tả mức hưởng thực tế của bất kỳ chương trình bảo hiểm nào. Sau gộp, tổng và phân bổ trên không đổi chỉ vì mã người bệnh thay đổi. Các giao dịch đã thu và trạng thái đối chiếu vẫn nối với đúng khoản, bên chịu và lượt.

Nếu hồ sơ còn lại có hóa đơn tương tự 1.200.000 đồng, chưa thể kết luận là thu trùng: cần đối chiếu mã dịch vụ, lần thực hiện, lượt và giao dịch thanh toán. Không cộng nghĩa vụ hai lần hoặc xóa một hóa đơn theo hình thức giống nhau.

Nếu người bệnh yêu cầu hủy một dịch vụ đã thu tiền, công việc sau đó là yêu cầu hủy/hoàn/điều chỉnh theo quyền của từng bộ phận. Gộp định danh không tự hủy chỉ định, không tự hoàn tiền và không làm biến mất chứng từ đã phát hành. Đối soát phải theo dõi rõ khoản nào người bệnh chịu, khoản nào bên bảo hiểm hoặc bảo lãnh chịu và trạng thái xử lý của từng bên.

## 8. Phân quyền, phê duyệt và lưu vết

Ma trận dưới đây là thiết kế minh họa; cơ sở phải xác nhận theo tổ chức của mình.

| Vai trò | Được thực hiện trong phạm vi phân công | Giới hạn |
|---|---|---|
| Tiếp nhận | Báo nghi trùng, bổ sung thông tin được phép, theo dõi trạng thái | Không tự gộp chỉ vì muốn tiếp nhận nhanh |
| Nhân sự quản trị định danh | Đối chiếu bằng chứng, lập quyết định theo trường, đề xuất đầu mối | Không dùng quyền này để sửa nội dung chuyên môn |
| Người phê duyệt | Kiểm tra kết luận cùng người, phương án giữ mã và tác động | Phải có quyết định và lý do; trong mô hình này tách khỏi người lập đề xuất |
| Người phụ trách lượt/chỉ định/kết quả | Kiểm tra liên kết thuộc phạm vi của mình, xử lý ngoại lệ theo quyền | Không tự thay đổi nghĩa vụ tài chính |
| Tài chính/bảo hiểm | Đối soát khoản phải thu, đã thu, phân bổ từng bên, hồ sơ gửi đối tác | Không sửa định danh gốc chỉ để hồ sơ thanh toán được chấp nhận |
| Vận hành hệ thống | Thực hiện yêu cầu đã duyệt, giám sát đồng bộ và phục hồi | Không thay người nghiệp vụ kết luận hai hồ sơ là cùng người |
| Kiểm tra nội bộ | Tra cứu nhật ký và căn cứ trong phạm vi được cấp | Không mặc nhiên được sửa hồ sơ |

Gộp hồ sơ không gộp quyền truy cập. Tài khoản của người bệnh, quyền đại diện, phạm vi nhân viên và quyền nhận thông báo phải được rà soát riêng. Người từng được phép xem một hồ sơ không mặc nhiên được xem toàn bộ dữ liệu mới tập trung từ hồ sơ khác.

Nhật ký tối thiểu của một yêu cầu gồm:

- Mã yêu cầu; danh sách mã trước gộp; mã đầu mối; lý do đề xuất.
- Kết luận xác minh và tham chiếu bằng chứng được bảo vệ theo quyền.
- Phiên bản dữ liệu được duyệt; quyết định từng trường, trước/sau và phần còn chờ.
- Người đề xuất, người xác minh, người duyệt, người/hệ thống thực hiện và thời điểm tương ứng.
- Các bản ghi chịu tác động, kết quả từng bước, xác nhận của hệ thống liên quan và lỗi nếu có.
- Liên kết tới yêu cầu sửa sai, tách lại hoặc điều chỉnh tiếp theo.

Không nhét bản sao đầy đủ giấy tờ, kết quả hay thông tin nhạy cảm vào nhật ký kỹ thuật để tiện dò lỗi. Dùng tham chiếu được kiểm soát và chỉ lưu chi tiết cần thiết. Nhật ký cần chống sửa trái phép theo thiết kế kiểm soát của cơ sở.

## 9. Dừng và phục hồi khi phát hiện gộp nhầm

Tách lại sau gộp không đơn giản là đổi mã đầu mối về mã cũ. Sau thời điểm gộp có thể đã phát sinh lịch hẹn mới, kết quả mới, khoản thu mới hoặc thông báo đến sai tài khoản. Những dữ liệu này cần được phân định lại theo bằng chứng và người có thẩm quyền.

Quy trình xử lý sự cố nên bao gồm:

1. Đánh dấu nghi gộp nhầm và ngăn các thay đổi định danh tiếp tục làm lan sai lệch; vẫn duy trì luồng phục vụ an toàn theo phương án được cơ sở phê duyệt.
2. Giới hạn truy cập hoặc thông báo có nguy cơ lộ thông tin; ghi nhận các đối tượng đã nhận dữ liệu để đánh giá phạm vi ảnh hưởng.
3. Dùng ảnh chụp trạng thái và nhật ký để xác định dữ liệu có trước, có sau và chưa xác định được thuộc ai.
4. Nhân sự có thẩm quyền phê duyệt phương án phân tách, xử lý từng liên kết và phối hợp các hệ thống liên quan.
5. Đối soát lại nghiệp vụ, tài chính và quyền truy cập; lưu sự kiện sửa sai thay vì xóa lịch sử gộp.

Nếu không xác định được một bản ghi thuộc ai, giữ ngoại lệ để xác minh, không chuyển tùy ý cho hồ sơ đầu mối. BA cần đặc tả quyền dừng, người nhận việc và trạng thái chờ để sự cố không bị che bởi nhãn “hoàn tác thành công”.

## 10. Quy tắc và tiêu chí chấp nhận để kiểm chứng

### 10.1. Bộ quy tắc nghiệp vụ mẫu

| Mã | Quy tắc |
|---|---|
| ID-01 | Chỉ được thực hiện gộp khi kết luận cùng người đã được duyệt; điểm tương đồng không đủ thay thế |
| ID-02 | Quyết định giữ mã và quyết định chọn giá trị từng trường được lưu riêng |
| ID-03 | Giấy tờ mâu thuẫn chưa giải quyết được là điểm chặn theo chính sách mẫu này |
| ID-04 | Mã cũ vẫn truy nguyên được; thao tác mới dùng đầu mối theo trạng thái được duyệt |
| ID-05 | Không tự hợp nhất, hủy hoặc hoàn tất lịch, lượt, chỉ định, kết quả và giao dịch |
| ID-06 | Nội dung đã ký/phát hành, phiên bản kết quả và nguồn dữ liệu không bị sửa ngầm |
| ID-07 | Tổng khoản và phân bổ các bên không đổi vì thao tác gộp định danh |
| ID-08 | Quyền truy cập, tài khoản và kênh thông báo không được tự cộng dồn |
| ID-09 | Dữ liệu thay đổi ảnh hưởng quyết định sau phê duyệt phải được rà soát lại trước thực hiện |
| ID-10 | Yêu cầu gửi lại không tạo thêm một lần gộp; lỗi từng phần có trạng thái và người xử lý |

### 10.2. Ca kiểm chứng bằng dữ liệu giả lập

| Ca | Dữ kiện và thao tác | Kết quả kỳ vọng |
|---|---|---|
| Cùng người, đủ căn cứ | Dùng tình huống `SIM-P0184` và `SIM-P0927`, có người duyệt | Đầu mối là `SIM-P0184`; dữ liệu từng trường đúng quyết định, mã cũ còn tra được |
| Thiếu căn cứ giấy tờ | Bỏ bước xác minh quan hệ `SIM-ID-OLD-31` và `SIM-ID-NEW-82` | Chưa gộp; có việc cần bổ sung, không chuyển các liên kết |
| Hai người dùng chung liên hệ | Tạo hai hồ sơ khác người cùng `SIM-PHONE-C`, tên gần giống | Không gộp dựa riêng vào liên hệ và tên; lưu kết luận rà soát |
| Trùng lịch sau gộp | Hai lịch `SIM-A01`, `SIM-A02` cùng khung giờ | Giữ hai lịch, tạo ngoại lệ cần người phụ trách xử lý; không tự gửi hai thông báo xác nhận mới |
| Hủy dịch vụ đã thu | Sau gộp phát sinh yêu cầu hủy dịch vụ đã có thanh toán | Chuyển quy trình hủy/hoàn riêng; lịch sử khoản thu không bị xóa |
| Kết quả đã điều chỉnh | Có `SIM-R07-v1` và `SIM-R07-v2` | Hiển thị đúng bản hiện hành, truy nguyên được cả hai; không mất lý do điều chỉnh |
| Đối soát viện phí | Khoản 1.200.000 đồng với ba bên chịu như ví dụ | Tổng trước/sau đều 1.200.000 đồng; từng phần 650.000, 350.000, 200.000 đồng không đổi |
| Thay đổi sau duyệt | Sửa giấy tờ trên một hồ sơ trước lúc thực hiện | Chặn dùng bản duyệt cũ và đưa về rà soát phù hợp |
| Gửi lặp yêu cầu | Gửi lại cùng mã yêu cầu sau mất kết nối | Trả đúng trạng thái đã có; không nhân đôi liên kết hoặc giao dịch |
| Chưa đồng bộ hệ thống ngoài | Lõi thành công, một hệ thống chưa xác nhận | Hiển thị trạng thái chưa hoàn tất đối soát, có người nhận xử lý và không tạo hồ sơ thay thế |
| Quyền đại diện khác nhau | Người liên hệ chỉ được xem một phần hồ sơ nguồn | Không tự mở toàn bộ hồ sơ đầu mối cho tài khoản đó |

Đối soát không chỉ so tổng số bản ghi. Cần kiểm tra đúng quan hệ: lịch đúng đầu mối; lượt giữ mã nguồn; chỉ định đúng lượt; kết quả đúng chỉ định và phiên bản; khoản thu đúng nghĩa vụ; quyền đúng phạm vi. Tổng đếm có thể bằng nhau dù liên kết đã bị chuyển nhầm.

## 11. Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| 1. Gộp ngay khi điểm tương đồng cao hoặc tên, ngày sinh giống nhau | Nhầm công cụ sàng lọc với bằng chứng cùng người; có thể gộp hai thành viên gia đình | Điểm cao → tạo việc rà soát; chỉ chuyển sang duyệt khi căn cứ cùng người đạt chính sách. Thiếu căn cứ giấy tờ → chờ, không ép gộp |
| 2. Giữ hồ sơ mới nhất rồi ghi đè toàn bộ trường cũ | Nhầm thời điểm nhập với hiệu lực và chất lượng dữ liệu; mất ngày sinh đã xác minh hoặc mã liên thông ổn định | Chọn mã đầu mối theo quản trị mã; lập bảng quyết định riêng cho từng trường với nguồn, hiệu lực và lý do, giữ giá trị lịch sử |
| 3. Đổi số điện thoại rồi cấp toàn bộ quyền cho chủ số đó | Không tách liên hệ, tài khoản và quyền đại diện; có thể gửi thông tin đến người không còn được phép | Xác minh chủ số, phạm vi đại diện và mục đích thông báo riêng; thử bằng tài khoản chỉ có quyền một phần và xác nhận không mở rộng quyền |
| 4. Xóa một lịch trùng hoặc gộp luôn hai lượt | Coi các đối tượng vận hành là dữ liệu định danh thừa; mất nguồn lực đã giữ, đặt cọc hoặc lịch sử lượt | Giữ mã và trạng thái hai lịch/hai lượt; giao ngoại lệ cho chủ quy trình. Hủy/đổi lịch và xử lý đặt cọc phải có quyết định riêng |
| 5. Chép kết quả hiện hành sang đầu mối và bỏ bản trước | Nhầm tập trung hiển thị với sửa tài liệu đã phát hành; mất lý do điều chỉnh, người ký và chỉ định nguồn | Giữ quan hệ kết quả–chỉ định–lượt, nguồn và phiên bản. Kiểm thử xem `v2` đồng thời truy nguyên được `v1`; nghi sai người thì dừng nhánh và xác minh |
| 6. Chỉ so tổng 1.200.000 đồng hoặc hoàn toàn bộ số đó khi hủy | Không phân biệt nghĩa vụ từng bên với tiền thực thu; tổng đúng nhưng phân bổ sai hoặc hoàn quá số đã thu | Đối soát từng khoản, bên chịu, giao dịch và trạng thái. Gộp không đổi phân bổ; hủy/hoàn là quy trình riêng, không xóa chứng từ cũ |
| 7. Dùng lại bản duyệt cũ và bấm gộp thêm lần nữa sau mất kết nối | Bỏ qua thay đổi đồng thời và trạng thái yêu cầu; có thể chuyển nhầm hoặc nhân đôi liên kết | Gắn duyệt với phiên bản, kiểm tra thay đổi trước thực hiện; dùng cùng mã yêu cầu để tra trạng thái, chặn gộp cạnh tranh và công khai phần chưa đồng bộ |

## 12. Bài thực hành

Năm bài dưới đây là các ca giả lập **độc lập**, sắp từ chọn dữ liệu đến xử lý ngoại lệ và đối soát tổng hợp. Không cộng số tiền, mã hoặc trạng thái giữa các bài; bài 3 dùng riêng nhánh An Bình được nêu rõ.

### Bài 1. Lập bảng quyết định giữ mã và chọn trường

Hai hồ sơ `SIM-P2011`, `SIM-P2012` đã được xác minh cùng người. `SIM-P2011` là mã chủ, có ngày sinh 11/06/1986 tự khai và giấy tờ cũ `SIM-ID-A11`; `SIM-P2012` có ngày sinh 16/06/1986 đã đối chiếu với nguồn được cơ sở chấp nhận, giấy tờ mới `SIM-ID-A12`. Quan hệ giấy tờ cũ–mới đã được duyệt. Số điện thoại mới trong `SIM-P2012` chưa xác minh chủ số. Chính sách mẫu cho phép để liên hệ chờ xác minh nhưng yêu cầu giấy tờ được giải quyết trước gộp.

**Đầu ra:** Lập bảng 5 dòng cho mã đầu mối, ngày sinh, giấy tờ hiện hành, giấy tờ lịch sử và điện thoại; mỗi dòng ghi giá trị/trạng thái, căn cứ và dấu vết phải giữ. Nêu điều kiện để đề xuất được chuyển sang thực hiện.

### Bài 2. Không để điểm cao vượt cổng định danh

`SIM-P2201`, `SIM-P2202` cùng tên Trần Hà, cùng năm sinh 1990, dùng số gia đình `SIM-PHONE-FAM`. Hai giấy tờ `SIM-ID-C21`, `SIM-ID-D88` đều được khai là hiện hành; chưa có bằng chứng về quan hệ cũ–mới. Bộ máy phát hiện báo tương đồng 98% và nhân viên đề nghị chọn mã có nhiều lượt hơn.

**Đầu ra:** Viết quyết định hiện tại, dữ liệu cần xác minh thêm và bảng 3 nhánh cho kết luận: đủ căn cứ cùng người, khác người, vẫn thiếu căn cứ. Mỗi nhánh chỉ rõ có được gộp không và có phải lưu lý do không.

### Bài 3. Lượt mới xuất hiện sau phê duyệt

Dùng riêng ca An Bình: bản duyệt `SIM-MRG-014` gắn với `SIM-P0184:r12` và `SIM-P0927:r3`. Trước lúc thực hiện, `SIM-P0927` lên `r4` vì thêm lượt đang tiếp nhận `SIM-E88`, có chỉ định chờ `SIM-O88`, chưa phát sinh thanh toán cho lượt mới. Các căn cứ định danh cũ chưa bị sửa.

**Đầu ra:** Nêu có được chạy thẳng theo bản duyệt cũ không; lập ít nhất 3 điểm kiểm tra tác động và người xử lý; viết một tiêu chí Given–When–Then về chặn bản duyệt cũ. Nếu vẫn giữ `SIM-P0184`, xác định ngày sinh và giấy tờ hiện hành từ căn cứ nào, không chọn lại chỉ vì có lượt mới.

### Bài 4. Ngoại lệ lịch hẹn có đặt cọc

Sau một yêu cầu gộp đã đối soát định danh, `SIM-P3001` có hai lịch `SIM-A41`, `SIM-A42` cùng 09:30–10:00 ngày 22/09/2030, cùng dịch vụ và nguồn lực. `SIM-A41` có đặt cọc 100.000 đồng, `SIM-A42` chưa thu tiền. Chưa lịch nào được tiếp nhận thành lượt; chưa có xác nhận lịch nào người bệnh muốn giữ.

**Đầu ra:** Mô tả trạng thái lịch ngay sau gộp; lập kế hoạch phân công xử lý nhu cầu đặt lịch và đặt cọc; nêu hai thao tác không được tự làm. Chỉ rõ dữ kiện cần có trước quyết định hủy/đổi và trước bất kỳ khoản hoàn nào.

### Bài 5. Đối soát viện phí và phiên bản kết quả

Ca độc lập: gộp `SIM-P5007` vào `SIM-P5001`. Lượt `SIM-E51` giữ hai chỉ định: `SIM-O51` còn chờ thực hiện và `SIM-O52` đã có kết quả `SIM-R51-v1` điều chỉnh hợp lệ thành `SIM-R51-v2` trước gộp. Với riêng `SIM-O51`, nghĩa vụ đã xác nhận là bảo hiểm 650.000 đồng, người bệnh 350.000 đồng, đơn vị bảo lãnh 200.000 đồng, tổng 1.200.000 đồng. Người bệnh đã trả đủ 350.000 đồng; hai bên còn lại chưa thanh toán. Sau gộp người bệnh yêu cầu hủy `SIM-O51`, nhưng chưa có phê duyệt hủy hoặc hoàn. Không có dữ liệu chi phí của `SIM-O52` trong bài này.

**Đầu ra:** Lập bảng đối soát trước/sau gộp cho ba bên chịu và số đã thu; thiết kế luồng tiếp nhận hủy có người duyệt và nhánh không chấp thuận; nêu kiểm tra liên kết/phiên bản `SIM-R51`. Viết 3 tiêu chí nghiệm thu bảo vệ tài chính, kết quả và quyền truy cập. Không tự tính mức hưởng hay suy ra mức hoàn khi chưa đủ dữ kiện.

<details>
<summary>Đáp án gợi ý 5 bài thực hành</summary>

**Bài 1.** Bảng quyết định có thể là:

| Trường | Quyết định | Căn cứ và lưu vết |
|---|---|---|
| Mã đầu mối | `SIM-P2011` | Mã chủ theo chính sách; mã `SIM-P2012` dẫn về đầu mối, có sự kiện gộp |
| Ngày sinh | 16/06/1986 | Nguồn đã đối chiếu ở `SIM-P2012`; giữ 11/06/1986 như giá trị trước sửa và lý do |
| Giấy tờ hiện hành | `SIM-ID-A12` | Quan hệ cũ–mới đã xác minh, người duyệt và hiệu lực được tham chiếu |
| Giấy tờ lịch sử | `SIM-ID-A11` | Giữ loại/hiệu lực phù hợp, không xóa vì có giấy tờ mới |
| Điện thoại | Chờ xác minh chủ số | Không tự đặt làm kênh nhận kết quả hoặc cấp quyền tài khoản; ghi người nhận việc |

Đề xuất phải được người có thẩm quyền duyệt, có bản xem trước và kiểm tra phiên bản trước thực hiện. Điện thoại chưa rõ không buộc gộp sai vì chính sách đầu bài cho phép chờ; giấy tờ đã giải quyết mới qua cổng. Tên mã giữ lại không quyết định mọi giá trị đích.

**Bài 2.** Hiện tại **chưa gộp**: điểm 98% và số lượt không giải quyết được hai giấy tờ hiện hành mâu thuẫn. Chỉ xác minh theo nguồn cơ sở chấp nhận, quan hệ giữa giấy tờ, thông tin chủ thể và chủ số; không truy xuất nội dung chuyên môn để đoán cùng người.

| Kết luận sau xác minh | Hành động | Vì sao/lưu vết |
|---|---|---|
| Đủ căn cứ cùng người | Lập đề xuất mã đầu mối và quyết định từng trường, chờ duyệt trước thực hiện | Kết luận cùng người chỉ mở cổng, không tự chọn hồ sơ có nhiều lượt; lưu tham chiếu bằng chứng |
| Khác người | Bác gộp, giữ riêng | Số dùng chung không chứng minh một người; lưu lý do để tránh tái đề xuất vô căn cứ |
| Vẫn thiếu căn cứ | Chờ xác minh, giao người bổ sung | Không chuyển liên kết khi chưa đủ căn cứ; lưu phần còn thiếu và người chịu trách nhiệm |

**Bài 3.** Không chạy mù theo `r3`; phát hiện thay đổi và rà soát trước khi thực hiện. Bảng tác động tối thiểu:

| Điểm kiểm tra | Người xử lý theo vai trò | Điều cần chốt |
|---|---|---|
| Lượt đang tiếp nhận `SIM-E88` | Phụ trách tiếp nhận/lượt | Mã dùng trên luồng đang mở, thời điểm gộp an toàn và cách tra bằng mã cũ |
| Chỉ định `SIM-O88` | Phụ trách dịch vụ/liên thông | Giữ đúng lượt, nguồn và trạng thái; hệ thống liên quan nhận ánh xạ thế nào |
| Phiên bản và điều kiện duyệt | Quản trị định danh và người duyệt | Cập nhật bản xem trước theo `r4`, xác định phần cần duyệt lại; không tự đổi sang giữ mã mới |
| Tài chính và phát sinh tiếp theo | Tài chính/bảo hiểm | Xác nhận chưa thu cho lượt mới; kiểm tra lại ngay trước thực hiện để không bỏ sót phát sinh |

Given bản duyệt gắn `r3`, When kiểm tra thấy `r4` có lượt mới, Then dừng thực hiện theo bản cũ, ghi lý do và giao rà soát bản xem trước/phê duyệt phần ảnh hưởng. Nếu vẫn giữ `SIM-P0184`, ngày sinh vẫn là 08/04/1992 và giấy tờ hiện hành `SIM-ID-NEW-82` theo kết luận xác minh tại 5.1; lượt mới không phủ định các căn cứ đó.

**Bài 4.** Hai lịch vẫn tồn tại với mã và trạng thái chưa tiếp nhận, gắn đầu mối `SIM-P3001`; tạo ngoại lệ trùng khung giờ. Bộ phận đặt lịch xác nhận nhu cầu, khả năng bố trí nguồn lực và chính sách hủy/đổi. Tài chính đối chiếu khoản cọc 100.000 đồng, người đã trả, chứng từ, điều kiện sử dụng/hoàn và thẩm quyền quyết định. Cần quyết định lịch nào giữ trước khi cập nhật trạng thái; chỉ xử lý tiền sau khi điều kiện tài chính được duyệt. Không tự hủy lịch và không tự hoàn 100.000 đồng chỉ vì gộp, vì cùng người không chứng minh một lịch không cần thiết hay khoản cọc được hoàn.

**Bài 5.** Ngay sau gộp, chưa có điều chỉnh tài chính nào được duyệt:

| Bên chịu của `SIM-O51` | Nghĩa vụ trước gộp | Nghĩa vụ sau gộp | Đã thu trước/sau |
|---|---:|---:|---:|
| Bảo hiểm | 650.000 đồng | 650.000 đồng | 0 đồng |
| Người bệnh | 350.000 đồng | 350.000 đồng | 350.000 đồng |
| Bảo lãnh | 200.000 đồng | 200.000 đồng | 0 đồng |
| Tổng | 1.200.000 đồng | 1.200.000 đồng | 350.000 đồng |

Luồng hủy: tiếp nhận yêu cầu → người phụ trách dịch vụ kiểm tra trạng thái `SIM-O51` → người có quyền quyết định theo chính sách → tài chính/bảo hiểm rà soát nghĩa vụ, chứng từ và điều kiện hoàn → thực hiện phần đã được duyệt → đối soát từng bên và lưu trước/sau. Nếu không được chấp thuận, giữ chỉ định và nghĩa vụ hiện có, lưu lý do, không ghi hoàn tiền. Nếu được chấp thuận, số điều chỉnh/hoàn phải được tính bằng quy trình riêng; 1.200.000 đồng là tổng nghĩa vụ, không phải tiền đã thu để hoàn. Chưa thể dùng quyền lợi hiện tại phân bổ lại lượt cũ.

Kết quả `SIM-R51-v2` vẫn là bản hiện hành của `SIM-O52` thuộc `SIM-E51`; `v1`, lý do điều chỉnh và người duyệt còn truy nguyên được. Không sinh `v3` vì đổi đầu mối, không chuyển kết quả sang `SIM-O51`. Ba tiêu chí nghiệm thu:

1. Given chưa có duyệt hủy/hoàn, When gộp hoặc gửi yêu cầu hủy, Then nghĩa vụ từng bên và giao dịch thu 350.000 đồng vẫn giữ nguyên, chỉ tạo yêu cầu xử lý có người phụ trách. Điều này ngăn nhầm yêu cầu với quyết định đã được thực hiện.
2. Given `v2` điều chỉnh hợp lệ từ `v1`, When xem dưới đầu mối, Then thấy `v2` đúng chỉ định và truy nguyên được `v1` cùng dấu vết; không tạo thêm phiên bản do gộp. Điều này kiểm tra cả quan hệ, không chỉ số lượng bản ghi.
3. Given tài khoản người liên hệ chỉ có quyền một phần ở hồ sơ nguồn, When gộp xong, Then tài khoản không được tự xem toàn bộ đầu mối hay nhận thêm kết quả; quyền mở rộng phải qua rà soát riêng. Gộp định danh không tạo sự đồng ý hoặc thẩm quyền mới.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao quyết định “cùng người” phải đi trước quyết định “giữ mã nào”?
2. Giữ `SIM-P0184` có buộc lấy mọi trường từ hồ sơ này không? Nguồn nào quyết định ngày sinh trong ca An Bình?
3. Cùng người, cùng ngày phục vụ có làm hai lịch hẹn hoặc hai lượt khám trở thành một đối tượng không?
4. Vì sao “được sửa định danh hiện hành” không đồng nghĩa “được sửa tên trên kết quả đã ký”?
5. Tổng số bản ghi và tổng tiền trước/sau bằng nhau đã đủ kết luận gộp đúng chưa? Nêu ba bằng chứng đối soát có giá trị hơn tổng đếm đơn thuần.
6. Vì sao quyền xem của người đại diện và quyền nhận thông báo không được cộng dồn sau gộp?
7. Lõi đã gộp nhưng hệ thống ngoài chưa xác nhận thì có thể báo hoàn tất toàn bộ không? Nếu phát hiện gộp nhầm, chỉ trả mã về giá trị cũ có đủ không?

<details>
<summary>Đáp án gợi ý 7 câu hỏi tự kiểm tra</summary>

1. Chọn mã giải quyết tính ổn định vận hành, không chứng minh chủ thể. Nếu chưa xác nhận cùng người, dù chọn mã có liên thông tốt vẫn có thể gom dữ liệu của hai người; phải giữ riêng hoặc bác gộp theo kết luận xác minh.
2. Không. Ngày sinh 08/04/1992 theo căn cứ xác minh tại 5.1; giấy tờ mới cũng có thể đến từ `SIM-P0927` sau kiểm tra quan hệ cũ–mới. Mã đầu mối và lựa chọn giá trị theo trường là hai quyết định độc lập.
3. Không. Lịch giữ nguồn lực và thời gian dự kiến; lượt phản ánh một lần tiếp nhận. Cần xác minh nhu cầu và ý nghĩa nghiệp vụ của từng bản ghi, giữ mã riêng cho đến khi quy trình tương ứng có quyết định xử lý.
4. Quyền sửa hồ sơ định danh không bao hàm quyền sửa nội dung/chứng từ đã phát hành. Kết quả đã ký có tác giả, phiên bản và thủ tục điều chỉnh riêng; đổi tên hiển thị không được ghi đè dữ kiện tại thời điểm phát hành.
5. Chưa đủ vì tổng có thể đúng khi quan hệ bị chuyển nhầm. Ba bằng chứng: danh sách liên kết trước/sau có mã nguồn và quan hệ đúng; nhật ký quyết định từng thuộc tính, người duyệt và phiên bản; xác nhận ánh xạ từ hệ thống liên quan. Cần đối soát thêm từng khoản/bên chịu và quyền tài khoản, không chỉ số dòng.
6. Phạm vi đại diện, sự đồng ý và mục đích nhận thông báo có thể khác nhau giữa hai hồ sơ. Tự cộng dồn sẽ lộ thông tin ngoài phạm vi; cần kiểm tra chủ tài khoản, hiệu lực và phạm vi được phép theo quy trình riêng.
7. Không báo hoàn tất toàn bộ: ghi lõi thành công nhưng chờ đồng bộ/đối soát, có người nhận xử lý và hạn theo chính sách. Trả mã cũ cũng chưa đủ để sửa gộp nhầm vì đã có thể phát sinh lượt, kết quả, thu tiền hoặc thông báo mới; phải phân định lại từng liên kết và quyền theo bằng chứng, giữ lịch sử sự cố.

</details>

## 14. Checklist nghiệm thu

- [ ] Có cổng xác nhận cùng người; kiểm thử thiếu căn cứ và xác nhận khác người đều không thực hiện gộp.
- [ ] Lý do chọn mã đầu mối dựa trên chính sách quản trị mã và tác động liên thông, không chỉ ngày tạo hoặc số lượt.
- [ ] Mỗi trường mâu thuẫn có quyết định, nguồn, trạng thái xác minh, giá trị trước/sau và người duyệt; trường còn chờ có chủ xử lý.
- [ ] Mã cũ tra được đầu mối, sự kiện gộp và dữ liệu nguồn; không xóa lịch sử giấy tờ đã được thay thế.
- [ ] Kiểm thử tài khoản quyền hạn chế cho thấy gộp không tự mở rộng quyền đại diện hoặc kênh nhận thông báo.
- [ ] Hai lịch trùng và các lượt khác nhau giữ đúng mã/trạng thái; ngoại lệ lịch có người phụ trách, không hủy tự động.
- [ ] Chỉ định đúng lượt, kết quả đúng chỉ định; bản điều chỉnh hiện hành và bản trước còn dấu vết, không phát sinh lại giao dịch cấp phát.
- [ ] Hủy dịch vụ đã thu tiền tạo quy trình hủy/hoàn/điều chỉnh riêng, không xóa khoản thu hoặc chứng từ đã phát hành.
- [ ] Đối soát từng nghĩa vụ và số thực thu theo từng bên; kiểm thử tổng 1.200.000 đồng với các phần 650.000, 350.000, 200.000 đồng không đổi chỉ vì gộp.
- [ ] Kiểm thử dữ liệu đổi sau duyệt, yêu cầu gửi lặp và gộp cạnh tranh: không dùng bản duyệt lỗi thời, không chuyển dữ liệu hai lần.
- [ ] Trạng thái lõi thành công tách khỏi đã đối soát; mỗi hệ thống chưa xác nhận có lỗi/trạng thái, người phụ trách và hạn xử lý.
- [ ] Có ca nghi gộp nhầm sau phát sinh mới: xác định được quyền dừng, cách hạn chế lộ dữ liệu, người duyệt phân tách và bằng chứng đối soát lại.

## 15. Kết luận

Chọn hồ sơ giữ lại không phải chọn một bản rồi bỏ bản còn lại. Cần xác nhận đúng người trước, chọn đầu mối ổn định sau, giải quyết từng thuộc tính theo căn cứ và giữ nguyên ý nghĩa của các giao dịch liên quan. Một phương án gộp tốt phải giải thích được **vì sao cùng người, vì sao giữ mã này, trường nào đổi theo nguồn nào, ai duyệt và cách phát hiện/sửa sai**. Nếu chưa trả lời được các câu đó, trạng thái chờ xác minh là kết quả nghiệp vụ hợp lệ, không phải lỗi cần vượt qua bằng cách gộp vội.

## 16. Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu mô hình định danh và lưu vết, không tự quy định ai được duyệt gộp, mức hưởng bảo hiểm hoặc thủ tục pháp lý của cơ sở. Chính sách chọn mã, giải quyết xung đột và phân quyền trong bài là thiết kế minh họa cần được cơ sở xác nhận.

1. [HL7 FHIR R4 — Patient, mục Linking Patients và Merging records](https://www.hl7.org/fhir/R4/patient.html). Tra cứu quan hệ giữa các hồ sơ của cùng người, mã đầu mối và các kiểu liên kết; không đánh đồng liên kết hồ sơ với tự động hòa giải mọi dữ liệu liên quan.
2. [IHE PMIR 1.6.0 — Volume 1: Patient Master Identity Registry](https://profiles.ihe.net/ITI/PMIR/volume-1.html). Tra cứu mô hình định danh chủ, luồng gộp tới các bên quản lý dữ liệu và chính sách riêng từng miền. Đây là bản Trial Implementation; việc xử lý mọi tham chiếu dữ liệu liên quan không được PMIR tự giải quyết thay cơ sở.
3. [HL7 FHIR R4 — Provenance](https://www.hl7.org/fhir/R4/provenance.html). Tra cứu nguồn gốc dữ liệu, tác nhân và hoạt động tạo/sửa một phiên bản; hỗ trợ thiết kế dấu vết giá trị trước/sau và căn cứ của quyết định theo trường.
4. [HL7 FHIR R4 — AuditEvent](https://www.hl7.org/fhir/R4/auditevent.html). Tra cứu nhật ký sự kiện, tác nhân, đối tượng chịu tác động và kết quả; hỗ trợ kiểm tra quyền truy cập và điều tra gộp sai, khác với chỉ lưu giá trị hiện hành.
