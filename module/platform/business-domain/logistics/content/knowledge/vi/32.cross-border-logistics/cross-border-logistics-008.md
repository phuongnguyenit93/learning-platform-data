# Theo dõi múi giờ và lịch làm việc khi tính thời gian hành trình

> **Trọng tâm bài học:** Tính thời gian hành trình từ các lần quét và bàn giao của đúng kiện, sau khi chuẩn hóa thời điểm và chọn lịch của công đoạn liên quan. **Nguyên tắc cốt lõi:** Tách thời gian trôi qua khỏi giờ phục vụ, đồng thời giữ bằng chứng và phiên bản lịch để giải thích hạn giao; bản tin đến muộn không tự làm hàng giao muộn.

## Mục tiêu học tập

- Phân biệt đồng hồ hành trình của đơn hàng, kiện hàng, vận đơn và lần giao để chọn đúng mốc bắt đầu, kết thúc.
- Quy đổi giờ địa phương có độ lệch sang UTC, kể cả khi phải đổi ngày, và phát hiện mốc giờ không xác định duy nhất.
- Tính hạn giao theo ca làm việc, ngày nghỉ và giờ chốt của đúng công đoạn, không đồng nhất SLA với ETA.
- Thiết kế quy tắc xử lý quét trùng, cập nhật sai thứ tự và bằng chứng giao đến muộn mà không tạo bàn giao hoặc thu COD giả.
- Viết kết quả và tiêu chí nghiệm thu truy được về sự kiện, lịch hiệu lực và bằng chứng khi giao một phần hoặc đổi lịch.

Một kiện hàng có thể rời kho lúc 23:30 theo giờ nơi gửi và được quét nhận lúc 21:00 theo giờ nơi đến trong cùng ngày hiển thị. Điều này chưa chứng minh dữ liệu sai: hai nhãn giờ có thể thuộc hai múi giờ khác nhau. Ngược lại, hai lần quét cùng hiển thị 09:00 cũng chưa chắc xảy ra đồng thời. Khi đi qua nhiều điểm bàn giao, hệ thống phải trả lời được hai câu hỏi riêng: **sự kiện thực sự xảy ra khi nào** và **tại thời điểm đó, công đoạn liên quan có được tính giờ phục vụ hay không**.

Bài học tập trung vào cách phân tích yêu cầu nghiệp vụ cho hai câu hỏi này trong vận hành kho, trung chuyển và giao nhận xuyên biên giới. Tất cả địa điểm, lịch, tuyến, ngày quy ước và cam kết dưới đây đều là giả lập; hàng hóa là hàng thông thường, không nguy hiểm. Các mốc kiểm tra chứng từ chỉ dùng dữ liệu được phép khai thác, không mô tả thủ tục pháp lý của một quốc gia cụ thể.

## 1. Xác định đúng chiếc đồng hồ cần đo

Không nên bắt đầu yêu cầu bằng câu “hệ thống cộng thêm hai ngày”. Trước hết cần xác định đối tượng, hai mốc đo và loại thời gian.

### 1.1. Đối tượng nào đang có thời gian hành trình?

| Đối tượng | Ý nghĩa trong phân tích thời gian | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Nhu cầu của khách, có thể được thực hiện qua nhiều kiện và nhiều lần giao | Lấy thời điểm giao kiện đầu tiên làm thời điểm hoàn tất cả đơn |
| Kiện hàng | Đơn vị vật lý được nhận, quét, chia tuyến, bàn giao và giao nhận | Dùng một lần quét của kiện này để đóng hành trình của kiện khác |
| Vận đơn | Tham chiếu dịch vụ vận chuyển, liên kết với một hoặc nhiều kiện theo mô hình đã thống nhất | Giả định một mã vận đơn luôn chỉ có một kiện ở mọi đối tác |
| Chặng vận chuyển | Đoạn giữa hai điểm bàn giao, có đơn vị và lịch khai thác riêng | Cộng thời gian từng chặng nhưng bỏ mất thời gian chờ tại điểm nối |
| Lần giao | Một lần thực hiện giao tại địa chỉ, có kết quả và bằng chứng riêng | Ghi đè lần giao thất bại bằng lần thành công rồi mất lịch sử |
| Đợt đối soát COD | Kỳ kiểm tra tiền phải thu, đã thu, đã nộp và chênh lệch | Lấy giao thành công làm bằng chứng tiền đã được đối soát xong |

Ví dụ một đơn có hai kiện dùng chung vận đơn: kiện K1 đã có bằng chứng giao hợp lệ, K2 đang chờ giao lại. Có thể báo “đã giao một phần”, nhưng không được báo toàn đơn đã hoàn tất chỉ vì đã có một mốc giao thành công. Quy tắc thời gian của đơn phải nói rõ dùng thời điểm hoàn tất kiện cuối, một tỷ lệ kiện hay một tiêu chí khác đã được phê duyệt.

### 1.2. Ba phép đo không thay thế nhau

- **Thời gian trôi qua**: khoảng cách thực giữa hai thời điểm, không tự loại ban đêm, cuối tuần hoặc ngày nghỉ.
- **Thời gian phục vụ theo lịch**: phần giao nhau của khoảng đo với các cửa sổ làm việc được áp dụng, sau khi xử lý các khoảng dừng hợp lệ theo hợp đồng dịch vụ.
- **Thời gian dự kiến còn lại**: dự báo phục vụ điều phối; có thể thay đổi khi lỡ chuyến, đóng cửa kho hoặc đổi cuộc hẹn. Đây không mặc nhiên là phần thời gian còn lại của cam kết SLA.

SLA là cam kết mức dịch vụ với điểm bắt đầu, điểm kết thúc và cách đo cụ thể. ETA là thời điểm đến hoặc hoàn tất dự kiến. Một lần cập nhật ETA không tự sửa hạn SLA đã cam kết với khách.

Ví dụ: “đến điểm bàn giao đích trong 36 giờ liên tục” khác hoàn toàn “giao trong 8 giờ làm việc kể từ khi đủ điều kiện giao”. Chỉ số thứ hai cần lịch điểm đích; chỉ số thứ nhất vẫn tính những giờ điểm đích đóng cửa, trừ khi định nghĩa dịch vụ quy định khác.

## 2. Chuẩn hóa thời điểm trước khi tính hành trình

### 2.1. Một thời điểm, nhiều cách hiển thị

Độ lệch UTC cho biết giờ địa phương đang đi trước hoặc sau UTC bao nhiêu tại một thời điểm. Với độ lệch đã xác định:

```text
Thời điểm UTC = Giờ địa phương - Độ lệch UTC
Thời gian trôi qua = UTC kết thúc - UTC bắt đầu
```

Tại địa điểm A giả lập có độ lệch UTC+07:00, D1 16:00 tương ứng D1 09:00 UTC. Tại B giả lập có độ lệch UTC+02:00, D2 14:30 tương ứng D2 12:30 UTC. Từ mốc A đến mốc B là 27 giờ 30 phút, không phải 22 giờ 30 phút như phép trừ trực tiếp hai nhãn giờ địa phương.

**D1, D2… trong bài là các ngày liên tiếp trên cùng một trục lịch quy ước.** Khi chuyển múi giờ phải đổi cả ngày nếu vượt nửa đêm. Chẳng hạn D2 01:30 tại A là D1 18:30 UTC, không phải D2 18:30 UTC.

### 2.2. Bộ dữ liệu thời gian tối thiểu

BA cần thống nhất dữ liệu đủ để truy vết, không chỉ một cột “ngày cập nhật”. Có thể tổ chức thành các trường hoặc bản ghi liên kết:

| Dữ liệu | Mục đích vận hành |
|---|---|
| Mã sự kiện và mã nguồn phát | Nhận diện lần quét, chống xử lý lại cùng sự kiện |
| Mã kiện, vận đơn, chặng, lần giao nếu liên quan | Gắn đồng hồ với đúng thực thể |
| Loại sự kiện, địa điểm, bên thực hiện | Phân biệt nhận tại kho, bàn giao, đến điểm đích, giao thành công |
| Thời điểm xảy ra đã chuẩn hóa UTC | So sánh thứ tự và tính thời gian thực |
| Nhãn giờ gốc, độ lệch, định danh múi giờ của địa điểm | Hiển thị, kiểm tra cách quy đổi và điều tra tranh chấp |
| Thời điểm nguồn ghi nhận và thời điểm hệ thống nhận | Phân biệt chậm cập nhật với chậm vận chuyển |
| Chất lượng thời gian, nguồn xác thực, lý do hiệu chỉnh | Biết mốc nào chắc chắn, mốc nào đang chờ xác minh |
| Tham chiếu bằng chứng | Liên kết nhật ký quét, biên bản bàn giao, bằng chứng giao hàng hoặc bảng kê COD |

Nhãn như “09:00 giờ kho” không đủ nếu chưa biết kho nào và quy tắc múi giờ của kho đó. Với dữ liệu có độ lệch trong chính dấu thời gian, hệ thống có thể xác định thời điểm, nhưng vẫn cần ngữ cảnh địa điểm để chọn lịch phục vụ.

Định danh múi giờ và độ lệch không có vai trò giống nhau. Định danh gắn với tập quy tắc theo thời gian; độ lệch là kết quả tại một mốc cụ thể. Không nên dùng một độ lệch cố định cho toàn bộ tương lai nếu địa điểm áp dụng quy tắc thay đổi giờ theo mùa. Trong triển khai thật, cấu hình cần dùng danh mục múi giờ được hệ thống hỗ trợ, không dùng tên A, B của ví dụ làm mã sản xuất.

### 2.3. Những giờ địa phương không xác định duy nhất

Ở nơi có chuyển đổi giờ theo mùa, một nhãn giờ có thể lặp lại hoặc không tồn tại. Xét một lịch giả lập có chuyển đổi như sau:

- Nhãn D1 02:30 xuất hiện một lần với UTC+03:00 và một lần với UTC+02:00. Hai thời điểm tương ứng là D0 23:30 UTC và D1 00:30 UTC, cách nhau một giờ.
- Trong một lần chuyển đổi khác, đồng hồ nhảy qua một khoảng có nhãn 02:30; nhập riêng nhãn đó không tạo ra một thời điểm hợp lệ.

Yêu cầu nghiệp vụ phải quy định cách xử lý đầu vào thiếu độ lệch: yêu cầu nguồn bổ sung thông tin hoặc đưa vào hàng chờ xác minh. Không âm thầm chọn lần xuất hiện đầu, tự chuyển sang giờ tiếp theo hoặc lấy múi giờ của người đang xem màn hình. Nếu có quy tắc mặc định được phê duyệt cho một nguồn cũ, phải lưu quy tắc đó và đánh dấu dữ liệu suy diễn.

## 3. Lịch làm việc thuộc về công đoạn, không thuộc về cả tuyến một cách mặc định

Một tuyến có thể đi qua các lịch độc lập:

| Thành phần | Ví dụ điều kiện cần mô tả | Tác động khi lịch đóng |
|---|---|---|
| Kho xuất | Giờ nhận kiện, giờ chốt bảng kê, giờ bàn giao cho chuyến | Kiện có thể ở kho nhưng chưa được tính vào chuyến kế tiếp |
| Điểm trung chuyển | Cửa sổ nhận bàn giao và xử lý theo ca | Đến cổng chưa đồng nghĩa đã được nhập xử lý |
| Bộ phận kiểm tra chứng từ | Giờ tiếp nhận và xác nhận bộ chứng từ được phép xử lý | Chờ xác nhận có thể trì hoãn điều kiện bắt đầu công đoạn sau |
| Tuyến vận chuyển | Ngày khai thác, giờ xuất phát, điều kiện nhận vào chuyến | Bỏ lỡ một cửa sổ có thể đẩy sang chuyến khác |
| Kho đích và tuyến giao | Ca giao, ngày nghỉ, khung giờ hẹn với người nhận | Hàng đã đến đích nhưng chưa có cửa sổ giao |
| Bộ phận đối soát | Ngày chốt, giờ chốt, kỳ đối soát COD | Tiền thu ngoài giờ chốt có thể thuộc kỳ kế tiếp |

Không lấy “nghỉ ở nơi gửi” để loại giờ giao ở nơi nhận. Cũng không dùng lịch làm việc của nhân viên văn phòng để giả định xe trung chuyển ngừng chạy. Mỗi phép tính phải chỉ ra lịch của hoạt động đang được đo.

### Nội dung cần có của một lịch nghiệp vụ

1. Phạm vi: địa điểm, công đoạn, đơn vị vận hành và loại dịch vụ.
2. Múi giờ dùng để diễn giải cửa sổ lịch.
3. Các khung giờ theo ngày trong tuần; nếu nghỉ trưa thì lưu các khung tách rời.
4. Ngày nghỉ, ca bổ sung, đóng cửa đột xuất và thứ tự ưu tiên giữa các ngoại lệ.
5. Giờ chốt và quy tắc tại đúng mốc chốt.
6. Ngày hiệu lực, phiên bản, người phê duyệt và nguồn thông báo được phép sử dụng.
7. Cách chọn lịch khi đổi đối tác, đổi kho hoặc đổi chặng.

“Ngày làm việc” phải được giải thích: một ngày hợp lệ trên lịch hay một lượng giờ phục vụ cố định? Ví dụ lịch 09:00–12:00 và 13:00–17:00 chỉ có 7 giờ phục vụ, không phải 8 giờ. Không tự quy đổi một ngày làm việc thành 24 giờ hoặc 8 giờ nếu cam kết chưa định nghĩa.

Với các cửa sổ giờ, nên thống nhất biểu diễn từ đầu khoảng đến trước cuối khoảng, chẳng hạn [09:00, 17:00). Một sự kiện đúng 17:00 không tạo thêm thời lượng trước lúc đóng cửa; việc nó có được nhận vào ca hay không còn tùy quy tắc nhận việc riêng. Quy tắc này cần tách khỏi điều kiện giờ chốt chuyến.

## 4. Giờ chốt, chuyến nối và thời gian chờ

Giờ chốt quyết định sự kiện đủ điều kiện được xếp vào đợt nào. BA cần hỏi rõ **sự kiện nào** phải có trước giờ chốt: tạo đơn, kiện sẵn sàng, quét nhận, bộ chứng từ hợp lệ hay xác nhận bàn giao?

Ví dụ kho A có giờ chốt 15:00 địa phương và một chuyến bàn giao lúc 16:00 trong các ngày khai thác. Quy tắc giả lập:

- Kiện phải sẵn sàng và có dữ liệu chứng từ hợp lệ không muộn hơn 15:00 để đủ điều kiện đề nghị xếp chuyến cùng ngày.
- “Không muộn hơn” bao gồm đúng 15:00:00. Sau mốc đó, kể cả 15:00:01, xét cửa sổ khai thác kế tiếp.
- Đủ điều kiện trước chốt không đồng nghĩa chắc chắn đã lên chuyến. Xác nhận xếp chuyến và bàn giao vật lý là các mốc riêng.
- Giờ nhận bản tin không thay thế giờ xảy ra sự kiện, nhưng dữ liệu đến muộn có thể không còn cho phép điều phối thực hiện chuyến đã rời đi.

Cần tách hai kết quả trong trường hợp mất kết nối: kiện có thể được xác minh là sẵn sàng đúng giờ, nhưng thực tế không có trong bảng kê bàn giao. Kết quả đánh giá điều kiện thời gian không được tự tạo một lần bàn giao không xảy ra. Ngoại lệ vận hành, trách nhiệm và dự kiến mới phải được ghi nhận riêng.

Với chuyến nối, hãy làm rõ cả điều kiện nhận vào chuyến và thời gian xử lý tối thiểu giữa hai bàn giao. Nếu hàng đến sau cửa sổ nhận, ETA phải chờ cửa sổ kế tiếp chứ không chỉ cộng thời gian xe chạy. Tuy nhiên, chỉ tiêu “thời gian trên phương tiện” vẫn không bao gồm thời gian chờ đó. Hai chỉ số phục vụ hai câu hỏi khác nhau.

## 5. Sản phẩm mẫu: từ kho A đến giao tại B

### 5.1. Dữ kiện và quy tắc đã thống nhất

Tuyến giả lập vận chuyển một kiện K-A1 của đơn O-A bằng vận đơn W-A. D1 là thứ Hai, D2 thứ Ba, D3 thứ Tư và D4 thứ Năm theo lịch quy ước của ví dụ.

- A có độ lệch UTC+07:00; B có độ lệch UTC+02:00 trong suốt khoảng xét.
- Kho A làm việc thứ Hai đến thứ Sáu, 08:00–17:00, chốt 15:00, gồm đúng mốc chốt.
- Bộ phận giao tại B làm việc thứ Hai đến thứ Sáu, 09:00–17:00, không nghỉ giữa ca trong ví dụ.
- D3 là ngày nghỉ riêng của bộ phận giao B. Không áp ngày nghỉ này cho phép đo thời gian trôi qua của chặng A–B.
- Cam kết chặng: từ bàn giao xuất A đến quét nhận tại B không quá 36 giờ liên tục.
- Cam kết giao: hoàn tất giao kiện trong 8 giờ làm việc của bộ phận giao B, tính từ khi cả hai điều kiện “đã nhận tại B” và “đã xác nhận đủ chứng từ cho công đoạn giao” cùng đúng.
- Không có khoảng dừng SLA nào khác. Mốc kết thúc giao là thời điểm bằng chứng giao hàng hợp lệ xác nhận bàn giao cho người nhận, không phải giờ tải ảnh lên.

### 5.2. Nhật ký đã xác minh

| Sự kiện | Nhãn giờ tại địa điểm | Thời điểm UTC | Vai trò |
|---|---|---|---|
| K-A1 sẵn sàng, dữ liệu chứng từ xuất đủ | D1 14:30 tại A | D1 07:30 | Trước giờ chốt kho A |
| Bàn giao xuất A | D1 16:00 tại A | D1 09:00 | Bắt đầu cam kết chặng |
| Quét nhận tại B | D2 14:30 tại B | D2 12:30 | Kết thúc cam kết chặng |
| Xác nhận đủ chứng từ cho công đoạn giao | D2 15:00 tại B | D2 13:00 | Điều kiện cuối để bắt đầu đồng hồ giao |
| Giao thành công, bằng chứng hợp lệ | D4 14:10 tại B | D4 12:10 | Kết thúc đồng hồ giao |

“Đủ chứng từ xuất” tại A và “đủ chứng từ cho công đoạn giao” tại B là hai điều kiện có chủ sở hữu và bằng chứng riêng. Không gộp chúng thành một cờ mơ hồ làm kiện được giao trước khi công đoạn đích xác nhận đủ điều kiện.

### 5.3. Tính từng kết quả

**Chặng A–B:** từ D1 09:00 UTC đến D2 12:30 UTC là 27 giờ 30 phút. Kiện đạt cam kết 36 giờ. Thời gian từ lúc kiện sẵn sàng đến lúc B nhận là 29 giờ; phần chênh 1 giờ 30 phút là thời gian chờ ở A trước bàn giao, không được lén thay đổi điểm bắt đầu chỉ tiêu chặng.

**Mốc đủ điều kiện giao:** chọn mốc muộn hơn giữa quét nhận B và xác nhận đủ chứng từ, tức D2 15:00 tại B. Không tính từ D2 14:30 vì khi đó điều kiện chứng từ chưa hoàn tất.

**Hạn giao theo 8 giờ làm việc:**

| Khoảng xét theo giờ B | Giờ được tính | Giờ tích lũy |
|---|---:|---:|
| D2 15:00–17:00 | 2 giờ | 2 giờ |
| D3, ngày nghỉ của bộ phận giao | 0 giờ | 2 giờ |
| D4 09:00–15:00 | 6 giờ | 8 giờ |

Hạn giao là **D4 15:00 tại B**, tương ứng D4 13:00 UTC. Không phải D2 23:00 do cộng thẳng 8 giờ và cũng không phải D3 15:00 do bỏ quên lịch nghỉ.

**Thực tế giao:** D2 tính 2 giờ; D4 09:00–14:10 tính 5 giờ 10 phút. Tổng là **7 giờ 10 phút làm việc**, đạt cam kết và sớm hơn hạn 50 phút làm việc.

**Toàn hành trình từ bàn giao xuất đến giao thành công:** D1 09:00 UTC đến D4 12:10 UTC là **75 giờ 10 phút trôi qua**. Con số này không mâu thuẫn với việc đạt cam kết giao 8 giờ làm việc. Chúng đo hai khoảng và hai loại đồng hồ khác nhau.

### 5.4. Bộ quy tắc và bản kết quả bàn giao

Đặt mã phiên bản lịch giao đã thống nhất ở trên là **B-GIAO-v1**. Bộ quy tắc sau là sản phẩm nghiệp vụ để kho, giao nhận và nhóm triển khai cùng nghiệm thu; các dòng áp dụng theo điều kiện tương ứng, không phải cơ chế dòng đầu tiên thắng.

| Mã | Điều kiện đầu vào | Quyết định nghiệp vụ và bằng chứng phải lưu |
|---|---|---|
| TG-01 | Có bàn giao xuất A và quét nhận B hợp lệ của K-A1 | Tính chặng bằng UTC từ hai sự kiện này; ngân sách 36 giờ liên tục; không loại D3 nghỉ giao |
| TG-02 | Đã nhận B nhưng chưa xác nhận đủ chứng từ giao | Ghi nhận hàng ở B, chưa bắt đầu đồng hồ giao; không suy ra đã đủ điều kiện từ chứng từ xuất A |
| TG-03 | Cả nhận B và đủ chứng từ giao đều hợp lệ | Bắt đầu đồng hồ giao tại mốc muộn hơn; dùng B-GIAO-v1 và ngân sách 8 giờ làm việc |
| TG-04 | Có bằng chứng giao đúng K-A1, đúng lần giao và thời điểm đã xác minh | Kết thúc đồng hồ giao tại giờ bàn giao cho người nhận; so với hạn, gồm cả trường hợp giao đúng hạn cuối |
| TG-05 | Bằng chứng giao đến muộn hoặc chính sự kiện đó được gửi lại | Giữ giờ xảy ra đã xác minh; lưu riêng giờ nhận; một sự kiện chỉ tạo một kết quả giao và không tự tạo khoản thu |
| TG-06 | Không thể xác định duy nhất một mốc hoặc bằng chứng mâu thuẫn | Giữ dữ liệu gốc và đánh dấu chờ xác minh kết quả phụ thuộc; không kết luận đạt/trễ bằng cách tự chọn giờ thuận lợi |

| Trường của bản kết quả K-A1 | Giá trị hoàn chỉnh sau xác minh |
|---|---|
| Liên kết đối tượng | Đơn O-A; vận đơn W-A; kiện K-A1; chặng A–B; lần giao có bằng chứng thành công |
| Chặng xuất–nhận | D1 09:00 → D2 12:30 UTC; 27 giờ 30 phút; đạt 36 giờ |
| Điều kiện bắt đầu giao | Nhận B D2 12:30 UTC; đủ chứng từ D2 13:00 UTC; chọn D2 13:00 UTC |
| Căn cứ lịch | B-GIAO-v1; giờ B UTC+02:00; 09:00–17:00 thứ Hai–thứ Sáu; D3 nghỉ; không có khoảng dừng khác |
| Hạn giao | D4 15:00 giờ B = D4 13:00 UTC |
| Kết thúc và kết quả | D4 14:10 giờ B = D4 12:10 UTC; 7 giờ 10 phút phục vụ; đạt, còn 50 phút phục vụ |
| Trạng thái nghiệp vụ | Kiện đã giao theo bằng chứng hợp lệ; đơn một kiện đã hoàn tất giao; chưa có căn cứ kết luận COD đã thu/nộp/khớp |
| Dấu vết tính toán | Lưu liên kết nhật ký xuất A, quét nhận B, xác nhận chứng từ giao, bằng chứng giao và phiên bản lịch ở trên |

### 5.5. Lý do thiết kế và nhánh ngoại lệ

1. **Chọn kiện làm mức tính gốc:** đồng hồ kết thúc từ bằng chứng của chính K-A1, tránh lấy trạng thái vận đơn để đóng nhầm kiện nếu mô hình sau này có nhiều kiện. Chỉ tổng hợp hoàn tất đơn theo quy tắc đã phê duyệt.
2. **Lấy mốc cuối cùng hoàn tất điều kiện:** chọn D2 15:00 giờ B thay vì giờ nhận hàng; trách nhiệm chờ chứng từ được nhìn thấy, không lẫn vào giờ phục vụ giao.
3. **Khóa căn cứ B-GIAO-v1:** lưu được từng cửa sổ đóng góp 2 giờ và 6 giờ, nên vận hành giải thích được hạn D4 15:00 ngay cả khi lịch được sửa sau đó.
4. **Tách kết quả giao với việc cập nhật và thu tiền:** sự kiện giao quyết định đồng hồ giao; độ trễ đồng bộ và chênh lệch COD là các kết quả riêng, không được sửa mốc giao để giải quyết chúng.

**Nhánh ngoại lệ đầu-cuối:** bằng chứng của lần giao trên được tạo lúc D4 14:10 giờ B nhưng hệ thống chỉ nhận D4 17:20 do mất kết nối. Khi bằng chứng và đồng hồ được xác minh hợp lệ, TG-05 giữ kết quả 7 giờ 10 phút và ghi độ trễ cập nhật **3 giờ 10 phút trôi qua**; trước xác minh, màn hình phải nêu kết quả đang chờ, không khẳng định đạt hạn. Nếu nguồn gửi lại cùng mã sự kiện thì không thêm lần giao hoặc khoản thu. Nếu thời điểm chưa thể xác minh thì dùng TG-06, lưu vấn đề cho người phụ trách giao nhận kiểm tra nhật ký và bằng chứng, rồi mới tái đánh giá có dấu vết.

## 6. Mô tả quy tắc tính để vận hành có thể kiểm tra

Không cần biến bài toán thành yêu cầu kỹ thuật thuần túy. Một đặc tả nghiệp vụ đủ kiểm chứng nên trả lời được theo thứ tự:

```text
1. Chọn đúng kiện/chặng/lần giao và phiên bản cam kết.
2. Xác minh các sự kiện mốc, thời điểm và bằng chứng.
3. Quy đổi từng mốc thành thời điểm UTC xác định duy nhất.
4. Xác định thời điểm đủ điều kiện của công đoạn.
5. Chọn lịch, múi giờ và phiên bản lịch áp dụng cho công đoạn đó.
6. Xác định các cửa sổ phục vụ theo lịch kể từ mốc đủ điều kiện.
7. Loại hợp các khoảng dừng được cho phép khỏi cửa sổ phục vụ, rồi tích lũy đến đủ ngân sách SLA; không trừ chồng lặp hai lần.
8. So sánh mốc kết thúc hợp lệ với hạn; lưu kết quả và căn cứ.
```

```mermaid
flowchart TD
    A["Nhận nhật ký quét và bằng chứng của kiện"] --> B{"Cùng nguồn và mã sự kiện đã xử lý?"}
    B -->|Có| C["Ghi nhận gửi lại, không tạo lần giao mới"]
    B -->|Không| D{"Mốc giờ xác định duy nhất và bằng chứng hợp lệ?"}
    D -->|Không| E["Chờ xác minh, giữ dữ liệu gốc"]
    E -->|Đã bổ sung căn cứ| D
    D -->|Có| F["Chuẩn hóa UTC và kiểm tra chuỗi bàn giao"]
    F --> G{"Đủ mốc và điều kiện bắt đầu công đoạn?"}
    G -->|Chưa| H["Lưu sự kiện, chờ mốc còn thiếu"]
    H -->|Có sự kiện bổ sung| F
    G -->|Đủ| I["Chọn lịch công đoạn và phiên bản cam kết"]
    I --> J["Tính hạn từ cửa sổ phục vụ, ngày nghỉ và khoảng dừng"]
    J --> K["Đối chiếu bằng chứng kết thúc, lưu kết quả và căn cứ"]
```

Sơ đồ áp dụng cho đồng hồ của công đoạn đã chọn. Khi tính chặng theo giờ liên tục, không dùng lịch giao để loại giờ; khi mới có mốc bắt đầu thì tính được hạn nhưng chưa thể kết luận kết quả cuối. Cổng kiểm tra chuỗi cũng phải giữ lại ngoại lệ thứ tự thời gian để xác minh, không tự bịa sự kiện bàn giao còn thiếu.

Nếu bắt đầu lúc lịch đóng, việc tích lũy giờ phục vụ bắt đầu tại cửa sổ mở tiếp theo. Nếu thời điểm bắt đầu nằm trong ca thì tính phần còn lại của ca. Với nhiều khung giờ trong ngày, không tính khoảng nghỉ giữa các khung. Các cửa sổ địa phương phải được quy về thời điểm thực để tính độ dài; đặc biệt không mặc định ca đi qua lần đổi giờ theo mùa luôn dài bằng phép trừ hai nhãn giờ trên đồng hồ.

### Khoảng dừng cần có điều kiện, không chỉ có mã trạng thái

Một trạng thái “chờ xử lý” không tự đủ để dừng SLA. Cần xác định loại chờ được loại trừ, người được xác nhận, bằng chứng bắt đầu và kết thúc, đối tượng áp dụng và cách xử lý khi chưa có mốc kết thúc.

Ví dụ nếu hai lý do chờ cùng tồn tại từ 10:00–12:00 và 11:00–13:00, hợp của chúng là 10:00–13:00. Không trừ thành bốn giờ. Chỉ phần giao nhau với cửa sổ phục vụ đang được đo mới ảnh hưởng đến đồng hồ làm việc. Thời gian trôi qua toàn hành trình vẫn giữ nguyên để người quản lý nhìn thấy thời gian hàng thực sự nằm chờ.

## 7. Dữ liệu đến muộn không đồng nghĩa hàng đến muộn

### 7.1. Mất kết nối tại điểm giao

Giả sử tài xế có bằng chứng giao K-A1 hợp lệ lúc D4 14:10 tại B nhưng đến D4 17:20 hệ thống mới nhận bản tin do mất kết nối. Cần lưu cả hai mốc:

- Giờ xảy ra đã xác minh: D4 14:10, phục vụ tính kết quả giao theo định nghĩa trong ví dụ.
- Giờ hệ thống nhận: D4 17:20, phục vụ đo độ trễ cập nhật và giải thích vì sao bảng điều phối trước đó còn hiện “đang giao”.

Không sửa giờ giao thành 17:20 chỉ để khớp thứ tự bản tin. Cũng không tự chấp nhận mọi thời gian do thiết bị gửi nếu đồng hồ thiết bị có dấu hiệu lệch. Khi bằng chứng chưa đủ xác thực, kết quả nên là “chờ xác minh mốc giao”, kèm ảnh hưởng đến báo cáo SLA, thay vì kết luận đạt hay trễ một cách giả tạo.

### 7.2. Cập nhật sai thứ tự và quét trùng

| Tình huống | Quy tắc cần có | Kết quả mong muốn |
|---|---|---|
| Bản tin giao thành công đến trước bản tin đã nhận B | Đối chiếu thời điểm thực, quan hệ kiện và bằng chứng; nêu rõ xử lý khi thiếu mốc trước | Không suy ra hàng quay ngược hành trình chỉ từ thứ tự tiếp nhận |
| Cùng một sự kiện được gửi lại | Dùng định danh sự kiện và nguồn để nhận diện việc gửi lại | Không cộng thêm chặng, lần giao hoặc thời lượng |
| Hai lần quét thật ở cùng điểm, gần nhau | Kiểm tra mã sự kiện và ngữ nghĩa vận hành | Không xóa nhầm lần xử lý thật chỉ vì cùng phút |
| Mốc giao xảy ra trước mốc xuất của chính kiện sau chuẩn hóa | Giữ dữ liệu gốc, gắn cờ kiểm tra đồng hồ, sai mã hoặc sai quan hệ | Không lấy trị tuyệt đối hoặc ép thời lượng âm thành 0 |
| Nguồn chỉ gửi giờ địa phương, thiếu vùng giờ | Đối chiếu cấu hình địa điểm đã được phê duyệt; nếu vẫn không xác định được thì chờ bổ sung | Không mặc định lấy giờ máy chủ hoặc giờ người xem |

Nếu có hiệu chỉnh một thời điểm, phải giữ dấu vết giá trị gốc, giá trị thay thế, người xác nhận, lý do và báo cáo bị ảnh hưởng. Thay thời gian để “làm đẹp SLA” sẽ phá khả năng xác định trách nhiệm qua bàn giao.

### 7.3. Giao một phần và thu hộ

Đối với vận đơn nhiều kiện, báo cáo cần hiển thị hạn và kết quả của từng kiện trước khi tổng hợp. Một bằng chứng giao hàng phải chỉ rõ kiện hoặc số lượng nào được nhận. Không dùng bằng chứng của K1 để kết thúc đồng hồ K2 nếu K2 chưa được giao.

COD cần một chuỗi mốc khác: số tiền phải thu theo phương án giao được duyệt, số đã thu có bằng chứng, số đã nộp và kết quả đối soát theo kỳ. Khi giao một phần, số tiền phải thu không nhất thiết bằng tỷ lệ số kiện đã giao; phải dùng quy tắc phân bổ đã thống nhất cho đơn. Một lần quét giao trùng không được nhân đôi khoản tiền đã thu.

Ví dụ bảng kê COD nhận sau giờ chốt phải được gán kỳ theo quy tắc chốt đã định nghĩa. Nếu đã giao đúng hạn nhưng tiền thu lệch, trạng thái giao và cảnh báo chênh lệch tiền cùng tồn tại. Không đổi mốc giao, đổi ngày giao hoặc coi tiền đã khớp chỉ để đóng hồ sơ. Phân biệt trễ nộp bảng kê do mất kết nối với thiếu tiền thực tế bằng các bằng chứng tương ứng.

## 8. Quản lý thay đổi lịch và giải thích kết quả

Một lần đổi lịch có thể ảnh hưởng đến kế hoạch, cam kết và báo cáo quá khứ theo những cách khác nhau. BA cần chốt quy tắc trước khi cho phép hệ thống tự tính lại.

- **Kế hoạch đang điều phối:** có thể cập nhật ETA theo cửa sổ mới và thông báo nguyên nhân lỡ nối chuyến hoặc thay đổi giờ mở cửa.
- **Hạn đã cam kết:** giữ bản gốc để đối chiếu. Nếu được phép điều chỉnh, lưu hạn mới, căn cứ, thời điểm áp dụng và bên phê duyệt; không thay âm thầm.
- **Kết quả lịch sử:** dùng phiên bản quy tắc và lịch đã được xác định cho lần đánh giá đó. Nếu sửa sai hoặc tái đánh giá, lưu dấu vết và chỉ rõ báo cáo nào thay đổi.

Không có một quy tắc phổ quát rằng lịch mới luôn được áp ngược hay không bao giờ được áp ngược. Đó là quyết định nghiệp vụ theo dịch vụ và thỏa thuận. Yêu cầu phải nói rõ trường hợp thay đổi được áp dụng, không để nhóm phát triển tự quyết định bằng cách lấy bản lịch mới nhất.

Một dòng kết quả hữu ích cho điều phối và chăm sóc khách hàng nên có:

| Nội dung | Ví dụ từ tuyến A–B |
|---|---|
| Đối tượng và chỉ tiêu | K-A1, SLA giao tại B |
| Mốc bắt đầu và căn cứ | D2 15:00 giờ B, đã nhận hàng và đủ chứng từ |
| Lịch áp dụng | Lịch giao B phiên bản đã chốt, D3 nghỉ |
| Hạn và cách hiển thị | D4 15:00 giờ B, UTC+02:00; kèm D4 13:00 UTC khi cần đối chiếu |
| Mốc kết thúc | D4 14:10 giờ B, bằng chứng giao hợp lệ |
| Kết quả | 7 giờ 10 phút làm việc, đạt hạn |
| Chất lượng dữ liệu | Đã xác minh; nếu cập nhật muộn thì hiện riêng độ trễ |

Màn hình nhiều quốc gia nên ghi rõ “giờ địa điểm xảy ra”, “giờ điểm đích” hoặc “giờ người xem”. Đổi cách hiển thị không được làm đổi thời điểm UTC, hạn đã tính hoặc ngày kỳ đối soát vốn được chốt theo một địa điểm cụ thể. Khi xuất bảng đối chiếu, cần xuất kèm vùng giờ hoặc độ lệch để tránh mất nghĩa của cột giờ.

## 9. Các tình huống nghiệm thu quan trọng

Các tiêu chí dưới đây dùng để kiểm tra quy tắc kho và giao nhận, không thay thế bằng một ca kiểm tra duy nhất “hệ thống hiển thị đúng giờ”.

| Dữ kiện kiểm tra | Kết quả phải quan sát được |
|---|---|
| Xuất A D1 16:00 UTC+07:00, nhận B D2 14:30 UTC+02:00 | Chặng hiển thị 27 giờ 30 phút; không trừ trực tiếp hai nhãn địa phương |
| Kiện sẵn sàng D2 01:30 tại A | Mốc chuẩn hóa là D1 18:30 UTC, có lùi ngày |
| Hai bản tin cùng thời điểm UTC nhưng nhãn giờ tại A và B khác nhau | Được xem là cùng thời điểm; không tạo thời gian chờ giả |
| Đủ điều kiện đúng 15:00:00 ở A, và một ca riêng lúc 15:00:01 | Ca đầu qua điều kiện giờ chốt; ca sau xét đợt kế tiếp, không tự khẳng định đã bàn giao |
| B đủ điều kiện D2 15:00, D3 nghỉ, ngân sách 8 giờ | Hạn D4 15:00 tại B |
| B đủ điều kiện ngoài ca làm việc | Đồng hồ làm việc chờ cửa sổ kế tiếp; đồng hồ trôi qua vẫn tiếp tục |
| Một ngày có hai ca, ngăn bởi giờ nghỉ | Khoảng nghỉ không làm tiêu hao ngân sách giờ làm việc |
| Bằng chứng giao hợp lệ ghi D4 14:10, hệ thống nhận D4 17:20 | Dùng mốc giao theo quy tắc đã chốt; độ trễ cập nhật được báo riêng |
| Bản tin giao hợp lệ gửi lặp cùng định danh | Một kết quả giao, không thêm lần giao, không thu COD lần hai |
| Bản tin đến sai thứ tự | Khôi phục chuỗi theo thời điểm và điều kiện chuyển trạng thái; mốc thiếu được đánh dấu, không bịa thêm |
| Nhãn giờ lặp do chuyển đổi giờ theo mùa, thiếu độ lệch | Chưa tự tính kết quả cuối; yêu cầu làm rõ hoặc dùng quy tắc nguồn đã được duyệt và có dấu vết |
| Hai kiện của một đơn chỉ có một kiện giao thành công | Hiện giao một phần; đồng hồ kiện còn lại chưa kết thúc |
| Giao đúng hạn nhưng bảng kê COD lệch tiền | Giữ kết quả giao, tạo ngoại lệ đối soát riêng và liên kết bằng chứng |
| Lịch B có phiên bản mới sau khi hạn đã cam kết | Không âm thầm ghi đè hạn cũ; xử lý đúng cơ chế hiệu lực và phê duyệt |

Ngoài giá trị thời gian, cần kiểm tra cả nguồn chứng minh kết quả: sự kiện nào được chọn làm mốc, lịch phiên bản nào được dùng, thời gian nào bị loại và vì sao. Nếu người vận hành không giải thích lại được con số, báo cáo chưa đủ để giải quyết tranh chấp bàn giao.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|
| Trừ trực tiếp giờ A khỏi giờ B | Nhầm nhãn hiển thị với thời điểm; làm sai thời lượng chặng và quy trách nhiệm bàn giao | Sai: 22 giờ 30 phút trong ví dụ A–B → Đúng: quy hai mốc sang UTC rồi tính 27 giờ 30 phút |
| Dùng giờ hệ thống nhận làm giờ giao | Không phân biệt mất kết nối với giao muộn; kiện đúng hạn bị ghi trễ | Sai: giao lúc 17:20 → Đúng: dùng 14:10 khi bằng chứng được xác minh, báo riêng độ trễ 3 giờ 10 phút |
| Dùng một lịch nghỉ cho mọi công đoạn | Cho rằng tuyến chỉ có một lịch; tự loại cả thời gian phương tiện thực sự đang chạy | Sai: trừ ngày nghỉ của bộ phận giao khỏi chặng 36 giờ → Đúng: chặng đo liên tục, đồng hồ giao dùng lịch B-GIAO-v1 |
| Tự chọn một lần xuất hiện của giờ lặp | Nguồn thiếu độ lệch, hệ thống âm thầm suy diễn; kết quả có thể lệch một giờ | Sai: chốt luôn D1 02:30 → Đúng: giữ nhãn gốc, yêu cầu độ lệch hoặc bằng chứng xác định lần xuất hiện trước khi chốt kết quả |
| Coi đủ điều kiện giờ chốt là đã bàn giao chuyến | Bỏ qua bảng kê và bằng chứng vật lý; tạo lịch sử vận chuyển không có thật | Sai: quét sẵn sàng trước 15:00 tự chuyển “đã xuất” → Đúng: chỉ đủ điều kiện xếp chuyến, trạng thái xuất cần xác nhận bàn giao riêng |
| Đóng đơn hoặc ghi thêm COD từ một bản tin giao | Không tách kiện/lần giao và khoản thu; giao một phần bị đóng hoàn tất hoặc tiền bị nhân đôi khi gửi lại | Sai: K1 đã giao nên cả đơn đã giao, mỗi bản tin thêm tiền → Đúng: kiểm tra từng kiện, khử lặp theo nguồn và mã sự kiện, lấy khoản thu từ bằng chứng thu tiền |
| Tính lại mọi hạn bằng lịch mới nhất | Mất phiên bản đã cam kết; báo cáo cũ thay đổi không giải thích được | Sai: ghi đè hạn cũ khi đổi lịch → Đúng: giữ hạn và lịch gốc, cập nhật ETA riêng; chỉ sửa hạn khi đúng thẩm quyền và lưu căn cứ |

## 11. Bài thực hành

Các ca sau độc lập với nhau. Chỉ dùng các dữ kiện được nêu trong từng ca.

### Đề bài: cơ bản đến thiết kế ngoại lệ

**Ca A: Hai múi giờ, qua nửa đêm.** Điểm X có UTC+07:00, điểm Y có UTC+02:00, không đổi độ lệch trong khoảng xét. Một kiện xuất X lúc D1 23:30 và được nhận tại Y lúc D2 03:00. Hãy quy đổi hai mốc sang UTC và tính thời gian trôi qua.

**Ca B: Ca làm việc và ngày nghỉ.** Bộ phận giao Y làm việc 09:00–12:00, 13:00–17:00 vào thứ Hai đến thứ Sáu. D1 là thứ Sáu, D2 và D3 là cuối tuần, D4 là thứ Hai và cũng là ngày nghỉ riêng của Y, D5 là thứ Ba làm việc bình thường. Kiện đủ điều kiện giao D1 16:00 tại Y; SLA là 4 giờ làm việc. Không có khoảng dừng khác. Hạn giao là lúc nào?

**Ca C: Giao một phần, bản tin đến muộn.** Một đơn có K1 và K2. Cả hai có hạn riêng là D5 15:00 giờ Y. Bằng chứng K1 xác nhận giao lúc D5 14:40; hệ thống nhận lúc 16:10 và nhận lại chính bản tin đó lúc 16:12. Bằng chứng được xác minh hợp lệ, không có lệch đồng hồ. K2 có một lần giao thất bại lúc 14:50 và chưa có lần giao thành công. Quy tắc đơn chỉ hoàn tất khi tất cả kiện được giao. Hãy xác định kết quả giao và các điều chưa thể kết luận về COD nếu chưa có bảng kê hoặc bằng chứng thu tiền.

**Ca D: Đổi lịch khi đã có cam kết.** Ca này dùng lịch giả lập Z, UTC+02:00 cố định, không có đổi giờ theo mùa. Lịch Z-v1 mở D1, D2 và D3 từ 09:00–17:00; lịch Z-v2 được duyệt lúc D1 16:30, giữ ca D1, đóng toàn bộ D2 và mở D3 từ 09:00–17:00. Kiện K-Z đủ điều kiện lúc D1 16:00; SLA là 3 giờ làm việc, đã cam kết theo Z-v1. Chính sách phê duyệt trong ca: Z-v2 chỉ sửa ETA điều phối, không điều chỉnh hạn đã cam kết; không có khoảng dừng SLA khác. Có bằng chứng giao hợp lệ lúc D3 10:00. Hãy lập bảng gồm hạn theo cam kết, ETA sớm nhất mới nếu kế hoạch còn cần 2 giờ phục vụ sau D1, thời lượng SLA đến lúc giao và kết quả. Viết thêm hai tiêu chí Given–When–Then để ngăn ghi đè lịch sử và cho phép giải thích thay đổi ETA. Không cộng gộp dữ liệu của ca khác.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Ca A–D và lý do</summary>

**Ca A:** xuất X D1 23:30 tương ứng D1 16:30 UTC; nhận Y D2 03:00 tương ứng D2 01:00 UTC. Thời gian trôi qua là **8 giờ 30 phút**. Con số 3 giờ 30 phút là kết quả sai khi trừ hai nhãn địa phương.

**Ca B:** D1 16:00–17:00 tính 1 giờ; D2, D3 và D4 không tính. D5 09:00–12:00 tính thêm 3 giờ. Hạn là **D5 12:00 giờ Y**. Không cộng tiếp qua giờ nghỉ trưa vì ngân sách đã đủ ngay tại cuối ca sáng.

**Ca C:** K1 giao đúng hạn theo mốc 14:40; bản tin gửi lại không tạo lần giao hoặc khoản thu mới. K2 chưa hoàn tất giao; lần thất bại không phải mốc kết thúc giao thành công. Đơn đang giao một phần và chưa được đóng hoàn tất. Sau hạn, nếu K2 vẫn chưa giao thì đánh giá quá hạn theo đồng hồ của K2. Không đủ căn cứ kết luận đã thu tiền, đã nộp tiền hay đã khớp COD. Những kết luận đó cần dữ liệu và quy tắc đối soát riêng.

**Ca D:** Chính sách khóa hạn theo Z-v1 nên không dùng lịch mới để làm kết quả SLA đẹp hơn.

| Đầu ra | Kết quả và căn cứ |
|---|---|
| Hạn cam kết | D2 11:00 giờ Z = D2 09:00 UTC: D1 16:00–17:00 có 1 giờ, D2 09:00–11:00 thêm 2 giờ |
| ETA sớm nhất theo kế hoạch mới | D3 11:00 giờ Z = D3 09:00 UTC: sau D1 còn 2 giờ phục vụ, D2 đóng nên phải dùng D3 09:00–11:00 |
| Thời lượng SLA đến lúc giao | 10 giờ theo Z-v1: D1 có 1 giờ, D2 có 8 giờ, D3 09:00–10:00 có 1 giờ |
| Kết quả | Giao trễ cam kết 7 giờ phục vụ; việc giao sớm hơn ETA mới 1 giờ không biến thành đạt SLA |

- **Given** K-Z đã có hạn D2 11:00 và lịch Z-v1 lưu cùng kết quả, **When** Z-v2 được duyệt, **Then** hạn cam kết và căn cứ Z-v1 không bị ghi đè, vì chính sách không cho điều chỉnh hạn.
- **Given** còn 2 giờ phục vụ sau D1 và Z-v2 đóng D2, **When** cập nhật kế hoạch, **Then** ETA là D3 11:00 giờ Z, lưu Z-v2, thời điểm cập nhật và lý do đóng cửa; kết quả SLA vẫn theo Z-v1, vì kế hoạch và cam kết có vai trò khác nhau.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao định danh múi giờ không thể được thay hoàn toàn bằng một độ lệch cố định trong cấu hình lịch tương lai?
2. Một kiện đủ điều kiện đúng lúc ca kết thúc có tự được tính thêm một phút phục vụ hoặc tự được nhận vào chuyến không?
3. Khi nhãn giờ rơi vào khoảng không tồn tại lúc đổi giờ theo mùa, vì sao không nên tự đẩy sang giờ kế tiếp?
4. Hai lần quét ở cùng điểm và cùng phút có luôn là bản tin trùng không? Cần đối chiếu gì?
5. Vì sao không thể dùng bằng chứng giao thành công để kết luận kỳ COD đã khớp, dù hai mốc cùng ngày địa phương?
6. Được phép trừ bao nhiêu giờ nếu hai khoảng dừng hợp lệ trong cùng ca là 10:00–12:00 và 11:00–13:00? Cần kiểm tra thêm gì?

<details>
<summary>Mở đáp án câu hỏi 1–6</summary>

1. **Không thể thay hoàn toàn**, vì định danh trỏ đến quy tắc theo địa điểm và thời gian, còn độ lệch chỉ đúng cho một mốc. Nếu quy tắc thay đổi, dùng hằng số có thể làm sai cửa sổ nhận và giờ nối chuyến; cần lưu căn cứ quy đổi được áp dụng.
2. **Không tự được thêm thời lượng hay nhận vào chuyến.** Cửa sổ phục vụ dạng [đầu, cuối) không còn phần thời lượng tại cuối ca; điều kiện nhận việc hoặc giờ chốt phải xét bằng quy tắc riêng đã duyệt.
3. **Vì nhãn đó không xác định được một thời điểm hợp lệ theo quy tắc địa điểm.** Tự dời giờ là tạo dữ liệu mới có thể đổi kết quả SLA; phải yêu cầu nguồn làm rõ hoặc áp quy tắc suy diễn đã được duyệt và lưu dấu vết.
4. **Không luôn trùng.** Đối chiếu nguồn, mã sự kiện, kiện, loại thao tác và bằng chứng: một lần gửi lại không được tính hai lần, nhưng hai thao tác vật lý khác nhau không nên bị xóa chỉ do cùng phút.
5. **Vì giao và đối soát là hai chuỗi trách nhiệm.** Cần tiền phải thu, bằng chứng đã thu/nộp, kỳ và giờ chốt của bộ phận đối soát; cùng ngày hiển thị không chứng minh số tiền khớp hay cùng kỳ.
6. **Tối đa 3 giờ trong tình huống hai khoảng đều nằm trọn trong ca và được loại trừ.** Phải lấy hợp 10:00–13:00, không cộng thành 4 giờ, rồi kiểm tra phần giao với cửa sổ phục vụ và đúng đối tượng SLA trước khi trừ.

</details>

## 13. Checklist nghiệm thu

- [ ] Mỗi chỉ tiêu nêu đúng thực thể, mốc bắt đầu/kết thúc và loại đồng hồ; đơn nhiều kiện không đóng từ kiện đầu tiên.
- [ ] Hai mốc khác múi giờ được so bằng UTC và kiểm tra đổi ngày bằng ít nhất một ca qua nửa đêm.
- [ ] Nhật ký giữ nhãn gốc, độ lệch hoặc căn cứ múi giờ, giờ xảy ra, giờ nhận và liên kết bằng chứng để truy vết.
- [ ] Giờ lặp, giờ không tồn tại hoặc đồng hồ nghi lệch có kết quả chờ xác minh, không bị ép thành thời lượng hợp lệ.
- [ ] Lịch gắn đúng kho/công đoạn, có múi giờ, ngày hiệu lực và phiên bản; ngày nghỉ của giao không tự loại thời gian chạy chặng.
- [ ] Ca tách nghỉ trưa, ngày nghỉ và ca bổ sung cho ra số giờ tích lũy kiểm lại được; ranh giới cuối ca không cộng thừa thời lượng.
- [ ] Ca kiểm thử đúng giờ chốt và sau giờ chốt phân biệt đủ điều kiện xếp chuyến với đã bàn giao có bảng kê.
- [ ] Bằng chứng giao gửi muộn, gửi lại hoặc đến sai thứ tự không tạo thêm lần giao; thiếu mốc được đánh dấu, không tự tạo sự kiện.
- [ ] Khi giao một phần hoặc COD lệch, kết quả từng kiện, trạng thái đơn và ngoại lệ thu/nộp/đối soát tồn tại đúng quy tắc riêng.
- [ ] Báo cáo giữ hạn đã cam kết, lịch áp dụng và lịch sử hiệu chỉnh; đổi lịch/đổi cách hiển thị không âm thầm sửa SLA quá khứ.

## 14. Kết luận

Để tính thời gian hành trình xuyên biên giới đáng tin cậy, hãy chuẩn hóa thời điểm thực trước, chọn đúng đối tượng và mốc đo, rồi mới áp lịch của công đoạn liên quan. Giữ tách biệt thời gian trôi qua, giờ phục vụ và dự báo; giữ cả thời điểm xảy ra lẫn thời điểm nhận bản tin. Khi có quét trùng, cập nhật sai thứ tự, giao một phần hoặc lệch COD, bằng chứng và quy tắc nghiệp vụ quyết định kết quả, không phải nhãn giờ đang hiển thị trên màn hình.

## 15. Tài liệu tham khảo

1. [RFC Editor — RFC 3339: Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/info/rfc3339/)
   Tra cứu mục 4 về UTC và độ lệch, mục 5 về dấu thời gian có độ lệch; dùng khi thống nhất dữ liệu trao đổi các mốc quét, không dùng thay quy tắc SLA của dịch vụ.
2. [IANA — Time Zone Database](https://www.iana.org/time-zones)
   Tra cứu dữ liệu quy tắc múi giờ, thay đổi độ lệch và giờ theo mùa theo địa điểm; làm căn cứ phân biệt định danh múi giờ với độ lệch tại một thời điểm.
3. [RFC Editor — RFC 5545: Internet Calendaring and Scheduling Core Object Specification (iCalendar)](https://www.rfc-editor.org/info/rfc5545/)
   Tra cứu TZID, VTIMEZONE, RRULE và EXDATE khi trao đổi lịch lặp cùng ngoại lệ. Chuẩn lịch không tự quy định ngày nghỉ kho, giờ chốt, quyền điều chỉnh cam kết hay chính sách COD; các quy tắc đó phải được nghiệp vụ phê duyệt.
