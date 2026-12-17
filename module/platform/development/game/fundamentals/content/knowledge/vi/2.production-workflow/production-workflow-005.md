# Ước lượng nguồn lực và quản lý rủi ro kỹ thuật

> **Trọng tâm bài học:** chuyển phạm vi nguyên mẫu game thành dự toán theo đầu ra, người thực hiện và thời điểm có thể làm. **Nguyên tắc cốt lõi:** chỉ coi kế hoạch khả thi khi cả năng lực, phụ thuộc và bằng chứng xử lý rủi ro phù hợp với cam kết; tổng giờ còn dư không tự giải quyết một kỹ năng bị quá tải.

## Mục tiêu học tập

- Tách khối lượng công sức, thời lượng lịch, năng lực nhân sự và chi phí khi đọc một kế hoạch làm game.
- Chia một tính năng thành những đầu ra có thể nghiệm thu, gồm cả tích hợp và kiểm tra.
- Lập dự toán theo người, theo tuần và theo phụ thuộc thay vì chỉ cộng tổng giờ của cả nhóm.
- Viết rủi ro có nguyên nhân, hậu quả, dấu hiệu kích hoạt, người phụ trách và phương án xử lý.
- Dùng một thử nghiệm kỹ thuật giới hạn thời gian để cập nhật ước lượng và quyết định phạm vi.

Ước lượng không phải đoán một ngày hoàn thành rồi chia việc cho vừa ngày đó. Đó là lập một mô hình có thể kiểm tra: nhóm định giao sản phẩm gì, cần những loại công việc nào, ai thực sự có thời gian thực hiện, điều gì còn chưa biết và bằng chứng nào có thể làm thay đổi kế hoạch.

Trong phát triển game, một cơ chế nhỏ vẫn có thể kéo theo nhiều đầu ra: luật và trạng thái, thao tác điều khiển, hình ảnh, âm thanh, màn chơi, bản dựng và việc thử trên thiết bị đích. Ngược lại, một hiệu ứng nhìn phức tạp chưa chắc là rủi ro lớn nếu nhóm đã có công cụ và dữ liệu thực tế cho nó. Bài học tập trung vào cách ước lượng một nguyên mẫu nhỏ và ra quyết định kỹ thuật có căn cứ; các con số minh họa bên dưới là dữ kiện giả định để luyện lập kế hoạch, không phải định mức của ngành.

## 1. Bốn đại lượng không được dùng thay cho nhau

### 1.1. Công sức là lượng lao động, thời lượng là thời gian trôi qua

**Công sức** thường được ghi bằng giờ-người hoặc ngày-người. Một việc cần 12 giờ công sức nghĩa là tổng lượng lao động dự kiến là 12 giờ, không tự động có nghĩa nó hoàn thành sau 12 giờ trên lịch.

**Thời lượng lịch** còn phụ thuộc vào lịch rảnh, thời gian chờ, thứ tự công việc và khả năng chia nhỏ. Một lập trình viên chỉ dành được 3 giờ mỗi ngày cần ít nhất bốn ngày làm việc để thực hiện 12 giờ công sức. Nếu còn phải chờ bản xuất của artist hai ngày, thời điểm hoàn tất có thể muộn hơn nữa.

Thêm một người không tự động chia đôi thời lượng. Hai người có thể làm song song bản đồ và giao diện, nhưng không thể cùng sửa một quyết định luật chưa được chốt mà không có chi phí phối hợp. Việc học cách dùng engine, tích hợp và thử lại vẫn cần được tính.

### 1.2. Năng lực là phần thời gian có thể dùng cho đúng loại việc

Một người hiện diện 20 giờ trong tuần không nhất thiết có 20 giờ để sản xuất đầu ra. Cần trừ những phần đã biết như lớp học, họp, hỗ trợ dự án khác hoặc thời gian quản lý bản dựng nếu các phần đó chưa được tính trong gói công việc.

Một cách ghi nhất quán:

```text
Năng lực ròng của người trong tuần
= Giờ thực sự dành cho dự án
- Giờ đã cam kết cho hoạt động chung chưa tính trong các gói việc
```

Chọn một nơi để hạch toán từng hoạt động. Nếu 4 giờ họp và phối hợp đã bị trừ khỏi năng lực, không cộng lại 4 giờ ấy vào từng tính năng. Ngược lại, đừng trừ “kiểm thử” như chi phí chung rồi bỏ nó khỏi ước lượng: thử tính năng, sửa lỗi và kiểm tra hồi quy thường phải hiện ra thành công việc cụ thể.

Năng lực phải gắn với **người và kỹ năng**, không chỉ với chức danh. Một thành viên kiêm thiết kế và QA vẫn chỉ có một quỹ giờ. Một artist 2D chưa làm rig nhân vật 3D không thể được coi là năng lực thay thế tương đương chỉ vì cùng thuộc nhóm mỹ thuật.

### 1.3. Chi phí không chỉ là số giờ lập trình

Chi phí dự án có thể gồm công sức, thiết bị thử, phần mềm, tài nguyên được cấp phép, dịch vụ, phân phối và vận hành. Với bài học hoặc dự án cá nhân, không trả lương tiền mặt vẫn không làm thời gian lao động trở thành vô hạn.

Khi cần dự toán tiền, ghi rõ đơn giá dùng để tính là giả định nội bộ hay báo giá đã xác minh. Tách chi phí một lần khỏi chi phí lặp theo tháng, người dùng hoặc lưu lượng. Không dùng giá của một gói dịch vụ làm bảo đảm cho chi phí toàn bộ chế độ nhiều người chơi.

### 1.4. Dự toán khác với mục tiêu và cam kết

| Phát biểu | Nó cho biết điều gì? | Thông tin còn thiếu |
| --- | --- | --- |
| “Bản chơi thử phải có vào cuối tuần thứ ba” | Mốc mong muốn hoặc ràng buộc lịch | Phạm vi nào khả thi với nhân sự hiện có? |
| “Lõi chơi dự kiến 12–18 giờ của An” | Dải công sức theo giả định | Lịch của An và đầu vào cần có |
| “An còn 20 giờ ròng tuần này” | Năng lực khả dụng | Bao nhiêu giờ đã bị gói việc khác sử dụng? |
| “Chỉ giao một màn, không có tài khoản” | Giới hạn phạm vi | Điều kiện để một màn được coi là đạt |

Một cam kết đáng tin cần nối được bốn phát biểu này với nhau. Khi thời hạn cố định nhưng dự toán không vừa, giải pháp là thay đổi phạm vi, nguồn lực hoặc mức chấp nhận rủi ro một cách rõ ràng; không phải đổi số dự toán để bảng đẹp hơn.

## 2. Ước lượng đầu ra có thể kiểm tra, không ước lượng tên tính năng

“Làm hệ thống nhặt vật phẩm” quá rộng để ước lượng ổn định. Trước khi gán giờ, cần biết một vật phẩm hoạt động như thế nào và sẽ được kiểm tra ra sao.

Ví dụ một lát cắt nhỏ:

- Người chơi chạm vào một viên sáng để nhận một điểm, đúng một lần.
- Viên đã nhặt biến mất khỏi trạng thái màn, không chỉ biến mất khỏi hình ảnh.
- HUD hiển thị tổng điểm đã được luật xác nhận.
- Hình ảnh và âm thanh thể hiện sự kiện nhặt; tắt tiếng không làm mất thông tin thiết yếu.
- Nhặt viên cuối chuyển sang màn kết quả, kể cả khi cũng là lượt cuối.
- Khởi động lại tạo một lượt chơi mới, không giữ điểm hoặc callback của lượt trước.

Từ đó có thể chia công việc:

| Đầu ra | Công việc nhìn thấy được | Điều kiện nghiệm thu ví dụ |
| --- | --- | --- |
| Luật và dữ liệu | Tạo danh sách vật phẩm, xử lý nhặt, bảo vệ bất biến | Mỗi mã vật phẩm chỉ đóng góp một điểm |
| Điều khiển và tương tác | Xác định lúc chạm hợp lệ, loại đầu vào không hợp lệ | Giữ nút không làm cấp điểm lặp |
| Trình bày | Sprite, trạng thái biến mất, HUD, tín hiệu âm thanh | Điểm và phản hồi khớp cùng sự kiện |
| Tích hợp | Gắn dữ liệu màn, nút chơi lại, vòng đời scene | Chơi lại không lặp kết nối sự kiện |
| Kiểm tra | Luồng thường, viên cuối, kết thúc, tắt âm thanh | Có ca thử và kết quả tương ứng |
| Bản giao | Xuất và mở trên cấu hình đích | Người thử vào chơi mà không cần mở editor |

Đây là cấu trúc phân rã công việc theo đầu ra. Nó giúp tìm phần bị quên, không phải buộc mọi đầu ra phải có người khác nhau. Một người có thể thực hiện nhiều dòng, nhưng giờ của các dòng vẫn cộng vào cùng người đó.

Không chia nhỏ tới mức quản lý từng thao tác bấm chuột. Một gói tốt đủ nhỏ để nhận ra nó đã hoàn thành hay chưa và đủ lớn để tạo một đầu ra có ý nghĩa. Nếu một gói chứa hai vấn đề chưa biết độc lập, chẳng hạn đồng bộ mạng và tạo toàn bộ phong cách hình ảnh, thường nên tách chúng để dễ kiểm chứng và dự toán lại.

## 3. Ghi cả giả định và độ bất định

### 3.1. Ưu tiên bằng chứng gần với công việc mới

Các nguồn ước lượng có thể dùng theo thứ tự phù hợp với dự án:

1. **Dữ liệu công việc tương tự của chính nhóm:** đã tích hợp một loại HUD tương tự mất bao nhiêu giờ, với chất lượng và nền tảng nào?
2. **Phân rã từ đầu ra:** liệt kê các phần cần làm và ước lượng riêng theo người phụ trách.
3. **So sánh tương đối:** gói mới có những gì giống và khác gói đã biết?
4. **Thử nghiệm kỹ thuật ngắn:** dùng khi thiếu kiến thức quan trọng khiến con số chủ yếu là phỏng đoán.

Không sao chép nguyên con số của dự án khác. Một màn có 20 vật thể tĩnh khác với 20 nhân vật có hoạt ảnh, AI và va chạm. Một bản mẫu chạy trong editor khác với bản xuất phải mở được trên điện thoại và trình duyệt của nhóm người thử.

### 3.2. Dải ước lượng phải đi với điều kiện

Ví dụ gói “đưa điều khiển cảm ứng vào bản xuất web”:

| Mức | Công sức dự kiến của lập trình viên | Điều kiện đi kèm |
| --- | ---: | --- |
| Thuận lợi | 4 giờ | Có mẫu input dùng lại, thử trên thiết bị đích ngay, không cần đổi bố cục |
| Kịch bản làm việc chính | 7 giờ | Cần chỉnh vùng chạm, xử lý mất focus và thêm ca thử |
| Bất lợi hợp lý | 12 giờ | Bố cục phải làm lại và có lỗi chỉ xuất hiện ở bản xuất |

Dải 4–12 giờ làm rõ sự bất định; nó không tự nói xác suất hoàn tất là bao nhiêu. Con số 7 giờ không phải “giá trị bảo đảm”. Không biến một phép lấy trung bình cơ học thành cam kết nếu nhóm chưa có dữ liệu phân phối hoặc giả định thống kê phù hợp.

Cũng không cộng mọi mức thuận lợi rồi gọi đó là kế hoạch cơ sở. Nhiều gói cùng phụ thuộc engine, pipeline tài nguyên hoặc một người chủ chốt có thể chậm cùng lúc. Dự phòng cho từng dòng không đủ nếu một vấn đề chung ảnh hưởng nhiều dòng.

### 3.3. Một dòng dự toán cần truy được về nguồn

```text
Gói: Input cảm ứng và mất focus
Đầu ra: Người chơi điều khiển được trong bản web, không kẹt nút sau khi đổi tab
Người ước lượng: An
Cơ sở: Đã làm input bàn phím; chưa thử trên cấu hình điện thoại mục tiêu
Dải: 4 / 7 / 12 giờ lập trình, cộng 2 giờ thử có hướng dẫn của Bình
Giả định: Giữ một hướng màn hình; không hỗ trợ tay cầm trong lượt giao này
Chưa biết: Hành vi khi trình duyệt làm mất focus và khi xoay máy
Bằng chứng cần có: Bản xuất tối thiểu và nhật ký ba ca thao tác trên thiết bị đích
Ngày rà lại: Sau thử nghiệm kỹ thuật đầu phiên
```

Dòng này có ích hơn “Input: 7h” vì khi yêu cầu xoay màn hình hoặc tay cầm được thêm vào, nhóm biết chính xác giả định nào đã thay đổi.

## 4. Chuyển công sức thành kế hoạch khả thi

### 4.1. Kiểm tra từng người trước khi xem tổng nhóm

Giả sử An có 20 giờ ròng, Bình có 16 và Chi có 14 trong một tuần. Tổng là 50 giờ. Nếu kế hoạch cần An 26 giờ, Bình 10 và Chi 8, tổng 44 vẫn nhỏ hơn 50 nhưng kế hoạch **không khả thi** theo phân công hiện tại: An thiếu 6 giờ, còn phần rảnh của hai người khác chưa chắc thay thế được công việc của An.

Các lựa chọn có thể xét:

- Chuyển một phần việc thực sự phù hợp với kỹ năng của Bình hoặc Chi, tính cả hướng dẫn và bàn giao.
- Làm ít chức năng hơn nhưng vẫn giữ một vòng chơi đầu-cuối.
- Dời một đầu ra sang mốc sau.
- Tăng thời gian hoặc nguồn lực nếu có khả năng thực tế và được chấp nhận.

“Cả nhóm cố gắng hơn” không phải một phương án nguồn lực có thể kiểm tra.

### 4.2. Phụ thuộc tạo ra thời gian chờ

Có thể tạo placeholder trước khi có art cuối, nhưng vẫn phải chốt những giao diện quan trọng: tên sự kiện, kích thước vùng tương tác, điểm neo, quy ước đặt tên và định dạng xuất. Nếu lập trình giả định sprite 64×64 còn artist giao ảnh có nhiều khoảng trong suốt mà không thống nhất collider, chi phí tích hợp có thể tăng dù cả hai bên đều đã “xong việc riêng”.

```mermaid
flowchart TD
    A["Chốt phạm vi và điều kiện đạt"] --> B["Liệt kê đầu ra và phụ thuộc"]
    B --> C["Ước lượng theo người và giả định"]
    C --> D["So với năng lực ròng từng tuần"]
    D --> E["Tìm nút thắt và điều chưa biết"]
    E --> F["Thử nghiệm kỹ thuật giới hạn"]
    F --> G["Cập nhật công sức và rủi ro"]
    G --> H["Giữ, cắt hoặc dời phạm vi"]
    H --> I["Tích hợp và kiểm tra trên bản giao"]
    I --> G
```

Một chuỗi phụ thuộc dài có thể quyết định mốc giao ngay cả khi tổng công sức nhỏ. Lịch còn bị ràng buộc bởi người làm chung nhiều gói. Vì vậy, không chỉ lấy tổng giờ chia cho số người để suy ra ngày kết thúc.

### 4.3. Dự phòng là nguồn lực có chủ đích

Phân biệt hai thứ:

- **Công việc đã biết:** tích hợp, thử, sửa những lỗi có thể dự đoán theo cách làm hiện tại. Chúng cần nằm trong dự toán cơ sở.
- **Phần dành cho bất định:** giờ chưa phân cho tính năng mới, dùng khi rủi ro cụ thể xuất hiện hoặc dự toán thay đổi.

Không có tỷ lệ dự phòng đúng cho mọi game. Một bài tập dùng công nghệ quen thuộc có bất định khác một nguyên mẫu trực tuyến đầu tiên. Nếu dành 20% năng lực làm dự phòng trong ví dụ, đó là quyết định của nhóm dựa trên tình huống, không phải chuẩn ngành.

Dự phòng cũng phải theo đúng nguồn lực. Còn 8 giờ mỹ thuật không tự bù được 8 giờ lập trình thiếu. Sau khi dự phòng được dùng, cập nhật số còn lại; không tiếp tục báo bảng cũ là còn nguyên khoảng an toàn.

## 5. Quản lý rủi ro bằng điều kiện và bằng chứng

### 5.1. Rủi ro khác với vấn đề đã xảy ra

- **Rủi ro:** một điều chưa chắc xảy ra có thể ảnh hưởng mục tiêu. Ví dụ: bản xuất có thể không nhận đúng thao tác chạm trên cấu hình điện thoại mục tiêu.
- **Vấn đề:** đã có bằng chứng sự cố xảy ra. Ví dụ: trên bản dựng B02, thả ngón tay ngoài canvas làm nhân vật tiếp tục đi.
- **Giả định:** điều đang tạm coi là đúng để lập kế hoạch. Ví dụ: người thử có sẵn thiết bị thuộc danh sách kiểm tra.
- **Quyết định:** lựa chọn đã chốt. Ví dụ: lượt giao này chỉ hỗ trợ một hướng màn hình.

Đừng giữ một vấn đề đã tái hiện ở cột “có thể xảy ra” để làm báo cáo nhẹ hơn. Đừng coi việc không thấy lỗi trong một lần chơi là bằng chứng mọi rủi ro đã đóng.

### 5.2. Mô tả rủi ro bằng chuỗi nguyên nhân → sự kiện → hậu quả

Viết “rủi ro hiệu năng cao” chưa giúp ai hành động. Một mô tả tốt hơn:

> Vì nhóm chưa đo trên thiết bị mục tiêu và dự định dùng nhiều lớp ảnh trong suốt, cảnh cuối có thể vượt ngưỡng thời gian khung hình đã đặt, khiến người chơi khó điều khiển và buộc nhóm giảm hiệu ứng hoặc làm lại tài nguyên gần mốc giao.

Đăng ký rủi ro cần có:

| Trường | Câu hỏi phải trả lời |
| --- | --- |
| Mã và mô tả | Điều gì có thể làm hỏng mục tiêu, vì sao? |
| Mục tiêu bị ảnh hưởng | Luật, thao tác, chất lượng hình ảnh, hiệu năng hay mốc giao nào? |
| Dấu hiệu kích hoạt | Quan sát cụ thể nào khiến nhóm phải xử lý? |
| Người phụ trách | Ai theo dõi và đưa bằng chứng? |
| Hành động giảm rủi ro | Làm gì trước khi sự cố xảy ra? |
| Phương án dự phòng | Nếu nó xảy ra, sẽ làm gì và ai quyết định? |
| Hạn xem lại | Cần biết kết quả trước khi khóa phần việc nào? |
| Trạng thái và chứng cứ | Đang mở, đang xử lý hay đã đóng trên cấu hình nào? |

Chủ rủi ro không nhất thiết là người phải tự sửa mọi thứ. Người đó chịu trách nhiệm không để một điều chưa biết quan trọng biến mất khỏi kế hoạch.

### 5.3. Chấm điểm để ưu tiên, không giả làm xác suất

Một nhóm nhỏ có thể dùng thang khả năng 1–3 và ảnh hưởng 1–3. Nhóm phải viết rõ định nghĩa của thang; ví dụ khả năng 3 dành cho điều đã có tín hiệu lặp lại trong thử nghiệm, ảnh hưởng 3 dành cho việc chặn bản giao hoặc buộc đổi một cam kết cốt lõi.

Tích hai điểm có thể hỗ trợ sắp hàng đợi xem xét. Nó không phải phần trăm xác suất, không phải số giờ thiệt hại và không đủ để tự động chọn quyết định. Hai rủi ro cùng điểm vẫn khác nhau về thời điểm cần biết, khả năng phát hiện và phương án thay thế. Một điều kiện bắt buộc như bản dựng không mở được phải được xử lý trước khi chốt giao dù bảng điểm trung bình của nhóm trông thấp.

Không cộng điểm thứ bậc của các rủi ro thành “tổng tổn thất dự kiến”. Nếu cần mô hình định lượng, phải có dữ liệu và giả định phù hợp hơn thang màu xanh–vàng–đỏ.

## 6. Dùng thử nghiệm kỹ thuật để mua thông tin

Một **spike** là thử nghiệm kỹ thuật giới hạn thời gian nhằm trả lời một câu hỏi cụ thể. Đầu ra chính là bằng chứng và quyết định, không nhất thiết là mã có thể đưa thẳng vào sản phẩm.

Ví dụ: “Trong tối đa 3 giờ lập trình và 2 giờ phối hợp tài nguyên, đưa scene tối thiểu có di chuyển, một hiệu ứng và một âm thanh lên nơi phục vụ bản web; thử trên cấu hình điện thoại mục tiêu để quyết định có giữ cam kết đó cho mốc ba tuần hay không.”

Một phiếu thử cần nêu:

- **Câu hỏi:** nhóm đang cần biết điều gì để quyết định?
- **Giới hạn:** bao nhiêu công sức, dừng khi nào, không làm thêm tính năng gì?
- **Mẫu đại diện:** thành phần nào cần giống điều kiện khó của bản giao?
- **Cách đo:** bản dựng, thiết bị, hệ điều hành, trình duyệt, tình huống và đơn vị.
- **Tiêu chí:** kết quả nào dẫn tới giữ, điều chỉnh hoặc bỏ một phương án?
- **Kết quả còn bỏ ngỏ:** điều gì mẫu nhỏ chưa chứng minh?

Nếu hết thời gian mà chưa có câu trả lời, kết quả là “chưa biết trong giới hạn phép thử”, không phải tự đổi thành đạt. Nhóm có thể cho thêm một thử nghiệm có giới hạn mới, đổi phương án hoặc cắt cam kết với sự đồng thuận. Không kéo spike thành một nhánh phát triển vô thời hạn.

Với hiệu năng, cần đo đúng điểm nghẽn trước khi tối ưu. Tài liệu Godot phân biệt xử lý chậm đều, những lần khựng và thời gian nạp; đo một con số FPS trung bình không thay thế việc kiểm tra từng loại vấn đề. Kết quả trên máy mạnh cũng không đủ đại diện cho thiết bị mục tiêu.

## 7. Tính cả tài nguyên nội dung và môi trường chạy

### 7.1. Một yêu cầu hình ảnh có thể nhân khối lượng sản xuất

Giả sử một nhân vật có 4 trạng thái, mỗi trạng thái 6 khung, vẽ riêng cho 4 hướng:

```text
Số khung ban đầu = 4 × 6 × 4 = 96 khung
```

Nếu thêm nhân vật thứ hai phải vẽ riêng toàn bộ, khối lượng hình không tự động chỉ tăng một file. Nhóm còn phải xét tỷ lệ dùng lại, biến thể, nhập tài nguyên, chỉnh điểm neo và kiểm tra hoạt ảnh trong game.

Nếu một hướng có thể phản chiếu hợp lệ, phải kiểm tra vật bất đối xứng, chữ hoặc tay cầm trước khi coi đó là phần tiết kiệm. Nếu không cần bốn hướng ở nguyên mẫu, cắt số hướng có thể giảm việc, nhưng phải ghi tác động tới cách người chơi đọc hành động.

### 7.2. Dung lượng tệp không đồng nghĩa với bộ nhớ khi chạy

Một ảnh 1024×1024 với 4 byte mỗi điểm ảnh có kích thước dữ liệu màu chưa nén:

```text
1024 × 1024 × 4 = 4.194.304 byte = 4 MiB
```

Đây chỉ là phép tính cho dữ liệu điểm ảnh theo giả định trên, chưa gồm mipmap, bản sao, cấu trúc engine hoặc cách nén và lưu trên GPU. Không lấy dung lượng PNG đã nén để khẳng định mức bộ nhớ lúc chạy. Tương tự, giảm kích thước tệp tải chưa chắc giải quyết điểm nghẽn CPU hay GPU.

### 7.3. Chế độ trực tuyến kéo thêm loại việc, không chỉ thêm một kết nối

Nếu phạm vi có nhiều người chơi qua mạng, cần dự toán thêm những đầu ra thực sự được cam kết: danh tính, phiên, nguồn trạng thái có thẩm quyền, đồng bộ, thông báo lỗi, ngắt và nối lại, tương thích giao thức và môi trường thử nhiều máy khách. Không phải game nào cũng cần cùng kiến trúc, nhưng việc bỏ trống những câu hỏi đó không làm công sức biến mất.

Một nguyên mẫu cùng thiết bị có thể phù hợp để thử cơ chế phối hợp. Nó không chứng minh chất lượng khi có độ trễ hoặc mất kết nối. Chỉ được báo đúng phạm vi đã kiểm tra.

### 7.4. Xuất bản là một phần đường đi kỹ thuật

Công cụ, phiên bản engine, renderer, ngôn ngữ lập trình, trình duyệt và cách phục vụ bản dựng có thể ảnh hưởng khả năng chạy. Khi làm với một engine cụ thể, khóa phiên bản dùng thử và tra tài liệu chính thức tương ứng, thay vì suy từ việc scene chạy trong editor.

Với bản web, kiểm tra ngay các điểm liên quan tới dự án như đầu vào, âm thanh sau tương tác, mất focus và quy trình mở bản dựng. Bài học không cố định một cấu hình engine cho mọi nhóm; tài liệu xuất web của Godot ở cuối bài là ví dụ về những giới hạn cần xác minh theo phiên bản và tính năng thật sự sử dụng.

## 8. Ví dụ hoàn chỉnh: kế hoạch nguồn lực cho nguyên mẫu “Đường Sáng”

### 8.1. Cam kết và giới hạn

Đây là hồ sơ giả định của một nhóm ba người trong ba tuần. Mục tiêu là kiểm chứng người chơi có đọc được đường an toàn và điều khiển nhân vật để thu ba viên sáng trong một màn 2D ngắn hay không.

**Bản giao dự kiến:** một bản chơi đơn trên trình duyệt, một màn, có bắt đầu, điều khiển, nhặt đủ ba viên, thắng hoặc thua, tạm dừng và chơi lại. Phản hồi chính phải đọc được khi tắt âm thanh. Bàn phím và thao tác chạm thuộc phạm vi dự kiến, nhưng hỗ trợ cấu hình điện thoại chỉ được chốt sau thử nghiệm xuất bản đầu tuần một.

**Không làm trong lượt giao:** tài khoản, đồng bộ đám mây, ghép trận, mua vật phẩm, nhiều màn, nhân vật thứ hai, chỉnh sửa màn trong game hoặc hỗ trợ mọi loại thiết bị. Danh sách cấu hình thử phải ghi cụ thể thiết bị, hệ điều hành, trình duyệt và phiên bản tại thời điểm chạy; ký hiệu M1 bên dưới là thiết bị thử giả định của nhóm, không phải một cam kết tương thích rộng.

**Điều kiện nghiệm thu:** các luồng thắng, thua, tạm dừng và chơi lại đúng; không nhặt lặp một viên; phản hồi điểm khớp trạng thái; bản xuất mở được trên cấu hình đã chốt; có kết quả thử người chơi và lỗi còn lại được phân loại. Không gọi nguyên mẫu này là sản phẩm phát hành hoàn chỉnh.

### 8.2. Năng lực ba người

| Người và trách nhiệm chính | Giờ dành cho dự án mỗi tuần | Phối hợp chung chưa nằm trong gói việc | Giờ ròng mỗi tuần | Giờ ròng ba tuần |
| --- | ---: | ---: | ---: | ---: |
| An: lập trình, bản dựng | 24 | 4 | 20 | 60 |
| Bình: thiết kế, thử chơi, QA | 20 | 4 | 16 | 48 |
| Chi: mỹ thuật, âm thanh | 18 | 4 | 14 | 42 |
| **Tổng** | **62** | **12** | **50** | **150** |

Các giờ ròng đã trừ phần phối hợp chung trong bảng. Thử tính năng, làm tài nguyên, xuất bản và sửa lỗi theo gói vẫn phải tính trong dự toán phía dưới. Một người có hai chuyên môn không có hai quỹ giờ.

### 8.3. Dự toán cơ sở theo đầu ra

Nhóm sử dụng kịch bản làm việc chính sau khi phân rã. Đây là giả định lập kế hoạch, không phải kết quả đo đã thực hiện.

| Mã | Gói đầu ra | An | Bình | Chi | Đầu vào hoặc điều kiện cần |
| --- | --- | ---: | ---: | ---: | --- |
| A | Luật một trang và quy ước bàn giao | 2 | 6 | 1 | Chốt trải nghiệm và giới hạn |
| B | Lõi chơi, dữ liệu, thắng/thua và chơi lại | 12 | 4 | 0 | Luật từ A; dùng placeholder |
| C | Điều khiển, va chạm và HUD | 9 | 3 | 2 | Giao diện trạng thái từ B; kết quả H |
| D | Nội dung một màn và bố trí thử | 4 | 7 | 8 | Vòng chơi tối thiểu và kích thước thống nhất |
| E | Bộ hình, âm thanh nhỏ và tích hợp phản hồi | 5 | 3 | 15 | Sự kiện đã thống nhất; không mở rộng phong cách |
| F | Thử, sửa và đo trên cấu hình đích | 9 | 10 | 4 | Bản tích hợp đại diện; gồm sửa theo phạm vi này |
| G | Bản giao và hướng dẫn mở/chơi lại | 4 | 5 | 2 | Luồng bắt buộc đạt và lỗi được ghi rõ |
| H | Thử nghiệm xuất web, input và âm thanh | 3 | 0 | 2 | Làm sớm trước khi chốt hỗ trợ điện thoại |
| **Tổng cơ sở** | | **48** | **38** | **34** | **120 giờ-người** |
| **Năng lực ròng** | | **60** | **48** | **42** | **150 giờ-người** |
| **Chưa phân cho tính năng mới** | | **12** | **10** | **8** | **30 giờ-người** |

Phần chưa phân là khoảng xử lý bất định theo từng người. Nó không phải quỹ để tự thêm chế độ chơi. Tỷ lệ tổng là 30/150 = 20% năng lực ròng, hoặc 30/120 = 25% công sức cơ sở; hai tỷ lệ khác mẫu số, không được dùng lẫn.

### 8.4. Làm phẳng tải theo tuần nhưng không phá phụ thuộc

Một bản phân bổ ban đầu cho Chi là 8, 18 và 8 giờ. Tổng 34 nhỏ hơn năng lực ba tuần 42, nhưng tuần hai vượt năng lực 14 giờ. Không được coi tổng ba tuần vừa là đã giải quyết vấn đề.

Sau khi xác nhận một phần tài nguyên dùng lại có thể làm cuối tuần một, nhóm chuyển 4 giờ đó lên trước. Bảng dự kiến mới:

| Người | Tuần 1 | Tuần 2 | Tuần 3 | Tổng cơ sở | Trần ròng mỗi tuần |
| --- | ---: | ---: | ---: | ---: | ---: |
| An | 16 | 18 | 14 | 48 | 20 |
| Bình | 12 | 14 | 12 | 38 | 16 |
| Chi | 12 | 14 | 8 | 34 | 14 |

Các con số này là kiểm tra tải ở mức tuần, chưa phải lịch chi tiết bảo đảm ngày giao. Nhóm còn phải sắp thứ tự trong tuần để H và quy ước của A có kết quả trước khi khóa phần liên quan của C/E. Tuần hai của Chi đã hết khoảng trống; nếu phần tài nguyên được chuyển sớm vẫn phụ thuộc thiết kế chưa chốt, nhóm phải giảm khối lượng hoặc đổi lịch, không được giả vờ nó có thể làm trước.

Mốc quan sát:

- **Cuối tuần một:** có lõi bằng placeholder, kết quả H và danh sách cấu hình hỗ trợ được chốt; không chờ toàn bộ hình hoàn thiện mới thử bản xuất.
- **Cuối tuần hai:** một màn tích hợp có thể chơi đầu-cuối, có tài nguyên đại diện và danh sách lỗi theo mức ảnh hưởng.
- **Tuần ba:** dùng công sức đã dự toán cho F/G để thử lại, sửa, đo và giao; không để tuần này trở thành nơi làm mọi tính năng chưa bắt đầu.

### 8.5. Sổ rủi ro gắn với quyết định

| Mã | Nguyên nhân → sự kiện → hậu quả | Người phụ trách | Bằng chứng hoặc dấu hiệu phải xử lý | Giảm rủi ro trước | Phương án khi kích hoạt |
| --- | --- | --- | --- | --- | --- |
| R1 | Chưa thử bản web trên M1 → thao tác hoặc âm thanh không hoạt động đúng → không giữ được phạm vi điện thoại | An | Bản tối thiểu không hoàn tất luồng bắt đầu–chơi–chơi lại trên M1 | Làm H đầu tuần một, ghi phiên bản và kết quả | Giới hạn thêm một lượt điều tra; nếu chưa đủ căn cứ thì thương lượng bỏ hỗ trợ đó hoặc dời mốc, không báo đạt |
| R2 | Chưa khóa kích thước và phong cách → sửa lại nhiều tài nguyên → Chi vượt tải tuần hai | Chi | Đầu vào tài nguyên còn đổi sau mốc chốt, hoặc dự toán Chi tuần hai vượt 14 giờ | Dùng một bộ mẫu đại diện, chốt điểm neo và quy cách | Giữ placeholder hoặc giảm biến thể trang trí đã được đồng ý; không giảm tín hiệu thiết yếu |
| R3 | Cảnh tích hợp chưa đo → khựng trên thiết bị đích → điều khiển khó dùng và phải làm lại gần cuối | An | Phép đo đại diện vượt ngưỡng nội bộ đã ghi, tái hiện được | Đo bản xuất có tải đại diện từ tuần hai | Tìm điểm nghẽn, sửa hoặc giảm hiệu ứng không cốt lõi, đo lại đúng cấu hình |
| R4 | Nút và scene nối sự kiện nhiều lần → nhặt hoặc restart lặp → trạng thái sai | An | Một mã vật phẩm tăng điểm hai lần, hoặc restart tạo callback cũ | Ca thử vòng đời và bất biến trong B/F | Sửa lỗi logic trước khi thêm nội dung; không che bằng việc tắt hiệu ứng |
| R5 | An chỉ là người biết quy trình xuất → vắng mặt đúng lúc giao → không có bản mới | Bình | Bản giao chưa mở được từ hướng dẫn mà không cần An trực tiếp | Thực hiện một lần bàn giao có ghi bước ở G, lưu cấu hình phù hợp | Bình dựng lại theo hướng dẫn; nếu thiếu quyền hoặc kỹ năng thì đổi cam kết, không chia sẻ bí mật qua tài liệu |

Không đóng R1 chỉ vì game chạy trong editor. Không đóng R3 vì FPS trung bình cao trong một cảnh trống. R2 và R3 có thể liên quan: thêm hiệu ứng vừa tăng công sức Chi vừa tăng tải chạy; không coi hai rủi ro đó độc lập khi xem dự phòng.

### 8.6. Kịch bản cập nhật sau thử nghiệm kỹ thuật

Giả sử trong bài tập, H dùng đúng 3 giờ của An và 2 giờ của Chi đã dự toán. Kết quả mô phỏng cho thấy bản tối thiểu mở được trên M1, nhưng khi đổi tab rồi quay lại, input có thể bị giữ. Nhóm đã có **vấn đề cụ thể**, không còn chỉ là rủi ro chung.

An ước lượng thêm 4 giờ xử lý input và kiểm tra lại; Bình cần thêm 2 giờ chạy ca đổi focus trên các cấu hình đã chốt. Đây là phần tăng ngoài khối lượng F/C của đường cơ sở, được ghi rõ để không lẫn với giờ vốn có.

```text
An:   cơ sở mới 48 + 4 = 52 giờ; khoảng chưa phân còn 60 - 52 = 8 giờ
Bình: cơ sở mới 38 + 2 = 40 giờ; khoảng chưa phân còn 48 - 40 = 8 giờ
Chi:  cơ sở giữ 34 giờ; khoảng chưa phân còn 42 - 34 = 8 giờ
Tổng dự báo mới = 52 + 40 + 34 = 126 giờ
Khoảng chưa phân còn = 150 - 126 = 24 giờ
```

Còn tổng giờ không đủ để kết luận lịch vẫn vừa. Tuần hai An mới có 2 giờ trống, nên 4 giờ bổ sung không thể dồn cả vào tuần đó. Nếu việc sửa không chặn phần tích hợp khác, có thể dự kiến 2 giờ ở tuần hai và 2 giờ đầu tuần ba, rồi kiểm tra lại phụ thuộc. Nếu lỗi chặn thử màn chơi hoặc làm mất hiệu lực kết quả kiểm tra trước, phải sửa sớm hơn và dời/cắt việc khác. Lịch là một ràng buộc riêng với tổng công sức.

Nhóm ghi quyết định: không thêm chế độ nhiều người chơi; giữ phạm vi nguyên mẫu, sửa lỗi input trước thử chính thức, mở lại R1 cho tới khi có bằng chứng các ca bắt buộc đạt. Tất cả kết quả ở mục này là tình huống tính toán giả định, không phải báo cáo chạy thật trên M1.

### 8.7. Phân tích lựa chọn và gói bàn giao

Hồ sơ hoàn chỉnh của ví dụ là **phạm vi và điều kiện nghiệm thu + bảng năng lực + dự toán A–H + tải theo tuần + sổ rủi ro + quyết định cập nhật**. Nó dùng để giao việc và rà soát nguồn lực, không phải mã trò chơi đã triển khai. Bốn lựa chọn quan trọng có thể giải thích như sau:

1. **Dùng placeholder trước tài nguyên cuối:** B có thể kiểm chứng luật trước khi E hoàn thành; nhờ vậy phát hiện lỗi trạng thái sớm mà không cần chờ mỹ thuật. Đổi lại, nhóm vẫn phải tính tích hợp và kiểm tra tài nguyên thật ở F, không coi kết quả placeholder là nghiệm thu hình ảnh cuối.
2. **Đưa H lên đầu tuần một:** hỗ trợ điện thoại là cam kết còn thiếu bằng chứng. Kiểm tra đường xuất và thao tác trước khi khóa C/E giúp tránh làm xong hệ điều khiển rồi mới phát hiện phương án không phù hợp.
3. **Giữ 12/10/8 giờ chưa phân theo đúng người:** đây là khoảng xử lý bất định, không phải 30 giờ có thể trao đổi tự do. Vì lỗi input làm tăng giờ An và Bình, dự toán cập nhật phải trừ đúng hai quỹ đó, không lấy giờ Chi để làm bảng vừa.
4. **Bảo vệ ca nghiệm thu khi phải cắt phạm vi:** có thể giảm biến thể trang trí, nhưng không bỏ kiểm tra nhặt lặp hoặc chơi lại. Nếu bản giao không giữ được luật và vòng đời, số giờ tiết kiệm không tạo ra nguyên mẫu đáng dùng để thử trải nghiệm.

Khi bàn giao hồ sơ, ghi phiên bản đường cơ sở, người nhận từng gói, đầu vào cần có, thời điểm rà R1–R5 và liên kết tới bằng chứng của đúng bản dựng. Với nhánh mất focus ở 8.6, kết quả tính toán chỉ là kế hoạch xử lý; R1 còn mở cho đến khi có ca thử lại đạt trên cấu hình đã chốt. Nếu phần sửa chặn phụ thuộc hoặc vượt tải tuần, ghi quyết định cắt/dời được chấp nhận trước khi đổi mốc, không ghi trạng thái “đã xử lý” chỉ vì vẫn còn tổng giờ.

## 9. Cập nhật dự báo bằng phần còn lại, không bằng phần trăm cảm giác

Một gói “đã xong 80%” có thể còn toàn bộ tích hợp và sửa lỗi khó nhất. Thay vì kéo phần trăm theo số ngày đã dùng, hỏi:

- Đầu ra nào đã được kiểm tra và chấp nhận?
- Việc gì còn lại để đạt đúng điều kiện nghiệm thu?
- Giả định nào thay đổi sau khi chạy bản thật?
- Ai làm phần còn lại, cần bao nhiêu công sức và phải chờ gì?

Một phép dự báo đơn giản:

```text
Dự báo công sức khi hoàn tất
= Công sức đã dùng
+ Ước lượng công sức còn lại tại thời điểm rà soát
```

Ví dụ đã dùng 10 giờ cho một gói từng dự kiến 12 giờ, nhưng sau thử còn 6 giờ cần làm. Dự báo mới là 16 giờ, không phải giữ 12 rồi gọi phần thiếu là “cố gắng”. Đồng thời không cộng thêm 6 giờ vào 12 nếu 12 đã chứa 2 giờ chưa làm: phải thay phần dự báo còn lại, tránh đếm trùng.

Ghi công sức thực tế để cải thiện việc ước lượng tiếp theo, không dùng nó để phạt người báo sớm vấn đề. Nếu thành viên sợ báo sai, nhóm thường nhận con số đẹp tới sát ngày giao rồi mới phát hiện sự thật.

Mỗi yêu cầu mới nên có một quyết định phạm vi: thay phần nào, dùng nguồn lực nào, ảnh hưởng mốc nào và ai chấp nhận? Nếu thêm tay cầm làm tăng 6 giờ của An, việc tổng nhóm còn 24 giờ trống chưa phải là lời chấp thuận; cần xem đúng người, đúng tuần và điều kiện kiểm tra.

## Lỗi thường gặp và cách sửa

| Cách làm | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Chỉ tính giờ viết mã | Bản dựng, tài nguyên và kiểm tra bị đẩy về cuối | Liệt kê đầu ra từ luật đến bản mở được trên thiết bị đích |
| Cộng giờ cả nhóm rồi bỏ qua từng người | Không thấy nút thắt ở một kỹ năng hoặc tuần cụ thể | Kiểm tra tải từng người, từng tuần và phụ thuộc |
| Dùng ước lượng thuận lợi làm lời hứa | Điều chưa biết bị giấu trong con số thấp | Ghi dải, giả định, nguồn bằng chứng và thời điểm cập nhật |
| Dự phòng xong lại lấp bằng tính năng mới | Không còn chỗ hấp thụ bất định | Theo dõi phần chưa phân và điều kiện được sử dụng |
| Để spike kéo dài tới khi “xong luôn” | Thử nghiệm biến thành nhánh sản xuất không kiểm soát | Giữ câu hỏi, giới hạn và quyết định đầu ra rõ |
| Giảm kiểm tra để kịp mốc | Tạo cảm giác hoàn thành nhưng chưa biết chất lượng bản giao | Cắt nội dung không cốt lõi trước, giữ ca nghiệm thu bắt buộc |
| Đóng rủi ro khi chỉ có một lần chạy tốt | Mẫu nhỏ hoặc cấu hình khác không chứng minh cam kết | Ghi đúng phạm vi bằng chứng, giữ các phần chưa kiểm tra là còn mở |

## Bài thực hành

### Bài 1. Tìm nút thắt bị tổng giờ che khuất

Một tuần, Lan có 18 giờ ròng lập trình, Minh có 12 giờ ròng thiết kế/QA, Hạ có 10 giờ ròng mỹ thuật. Danh sách việc cần lần lượt 24, 8 và 6 giờ của ba người. Không ai thay thế kỹ năng của ai trong tuần này.

Hãy tính tổng năng lực và tổng công sức. Kế hoạch có vừa không? Nêu hai phương án hợp lệ mà không tự giả định thêm giờ làm.

### Bài 2. Cập nhật dự báo không đếm trùng

Một gói tích hợp dự kiến ban đầu 14 giờ. Đã dùng 9 giờ, còn một nhánh lỗi và kiểm tra lại ước lượng 8 giờ. Người phụ trách còn tổng 10 giờ ròng trước mốc giao, trong đó 4 giờ đã dành cho một gói khác không được bỏ.

Hãy tính dự báo công sức cuối của gói tích hợp, mức lệch so với ban đầu và khả năng hoàn tất trong năng lực còn lại. Chỉ ra thông tin lịch còn cần kiểm tra.

### Bài 3. Viết rủi ro và thử nghiệm có thể ra quyết định

Nhóm muốn dùng một bộ hiệu ứng mới cho bản web trên điện thoại. Chưa có phép đo trên thiết bị mục tiêu. Nhóm còn 6 giờ lập trình và 3 giờ phối hợp tài nguyên có thể dùng cho một thử nghiệm trước khi chốt phong cách. Ngưỡng thời gian khung hình của phép thử do nhóm đặt và phải được ghi trước khi đo.

Viết một mục rủi ro gồm nguyên nhân, sự kiện, hậu quả, chủ rủi ro, dấu hiệu và phương án dự phòng. Viết phiếu spike không vượt quỹ giờ trên; phân biệt điều mẫu nhỏ có thể chứng minh và điều chưa thể kết luận.

### Bài 4. Chốt một kế hoạch hai tuần và xử lý yêu cầu phát sinh

Nhóm có Kiên lập trình và Uyên làm tài nguyên/QA. Năng lực ròng đã trừ phối hợp chung: Kiên có **12 giờ tuần một, 10 giờ tuần hai**; Uyên có **8 giờ tuần một, 10 giờ tuần hai**. Hai người không thay thế kỹ năng cho nhau và không có giờ làm thêm. Quy cách tài nguyên đã chốt trước tuần một; các gói có thể chia qua tuần nếu vẫn tôn trọng phụ thuộc.

| Gói | Giờ Kiên | Giờ Uyên | Phụ thuộc và điều kiện |
| --- | ---: | ---: | --- |
| P: thử đường xuất và input | 4 | 2 | Làm đầu tuần một; đầu ra là bằng chứng để chốt nền tảng |
| C: lõi một màn bằng placeholder | 10 | 2 | Chỉ bắt đầu sau P có quyết định; phần Uyên ở đây là ca thử lõi, khác ca tích hợp T |
| F: bộ tài nguyên đại diện | 0 | 8 | Có thể bắt đầu tuần một theo quy cách đã chốt, không phải chờ C |
| T: tích hợp, kiểm tra và bản giao | 4 | 4 | Chỉ bắt đầu khi C và F hoàn thành; phải có trong bản giao cuối tuần hai |

Sau khi lập cơ sở, có đề nghị thêm tay cầm với **5 giờ Kiên và 3 giờ Uyên**, chỉ thực hiện sau T. Chưa có phép đo tương thích tay cầm. Trong một nhánh riêng, P hết quỹ giờ mà kết quả input điện thoại chưa rõ; bản máy tính có bằng chứng đạt phép thử P.

Đầu ra cần nộp: (a) tổng công sức và khoảng chưa phân của từng người; (b) một bảng tải hai tuần cho P/C/F/T, kèm thứ tự để thấy T không chạy trước đầu vào; (c) quyết định về tay cầm trong cùng mốc, có phép tính; (d) cách xử lý nhánh P chưa rõ mà không tự ghi điện thoại đạt hoặc cắt T. Các nhánh không được cộng dồn thành một kết quả thử giả.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Năng lực tổng là 18 + 12 + 10 = 40 giờ; công sức tổng là 24 + 8 + 6 = 38 giờ. Kế hoạch vẫn không vừa vì Lan cần thêm 6 giờ mà tuần này không có người thay. Có thể cắt hoặc dời một phần chức năng tương đương ít nhất 6 giờ của Lan, kèm cập nhật nghiệm thu; hoặc dời mốc để Lan có thêm năng lực thật ở tuần tiếp. Minh rảnh 4 giờ, Hạ rảnh 4 giờ, nhưng tổng 8 giờ ấy không trở thành năng lực lập trình thay thế khi dữ kiện đã loại khả năng đó. Hai giờ dư của tổng nhóm cũng không giải quyết được thiếu hụt theo kỹ năng.

**Bài 2.** Dự báo mới là 9 + 8 = 17 giờ, lệch tăng 3 giờ so với 14 ban đầu. Năng lực còn dành cho gói này chỉ là 10 - 4 = 6 giờ, thiếu 2 giờ so với 8 giờ còn phải làm. Không cộng 8 vào toàn bộ 14 vì con số cũ chứa cả phần đã làm và phần chưa làm. Cần xem nhánh lỗi có chặn gói khác không, thời điểm được thử lại, khả năng giảm phạm vi đã được chấp nhận và mốc lịch cụ thể. Tổng giờ chưa đủ thông tin để khẳng định chỉ cần dời đúng một ngày.

**Bài 3.** Một mục hợp lệ: vì chưa đo tải đại diện của hiệu ứng trên thiết bị mục tiêu, bản web có thể vượt ngưỡng khung hình nội bộ, làm thao tác khó dùng và buộc đổi tài nguyên gần mốc giao. An chịu trách nhiệm phép đo; Chi chịu trách nhiệm cung cấp biến thể đơn giản. Dấu hiệu là bản xuất xác định, trong tình huống tải đã chốt, vượt ngưỡng theo cách đo ghi trước và tái hiện được. Spike có thể dành 4 giờ lập trình tạo và đo mẫu, 2 giờ kiểm tra lại một thay đổi; tài nguyên dùng 2 giờ chuẩn bị mẫu và 1 giờ làm biến thể. Nếu không đạt thì giữ bản đơn giản hoặc giảm hiệu ứng đã được thống nhất, đo lại và cập nhật giờ sản xuất. Mẫu đạt chỉ hỗ trợ kết luận cho bản dựng, tải và cấu hình đã đo; chưa chứng minh toàn game, mọi điện thoại hoặc thời lượng chơi dài đều đạt. Hết giờ chưa rõ nguyên nhân là kết quả chưa biết, không phải đạt.

**Bài 4.** Cơ sở cần Kiên 4 + 10 + 0 + 4 = **18 giờ**, Uyên 2 + 2 + 8 + 4 = **16 giờ**. Năng lực là 22 và 18 giờ; khoảng chưa phân lần lượt **4 và 2 giờ**, không phải một quỹ 6 giờ dùng cho ai cũng được. Một phương án phân bổ hợp lệ khi P có quyết định kịp là:

| Tuần | Kiên | Tổng Kiên / trần | Uyên | Tổng Uyên / trần |
| --- | --- | ---: | --- | ---: |
| 1 | P: 4; C: 8 | 12 / 12 | P: 2; F: 6 | 8 / 8 |
| 2 | C: 2; T: 4 | 6 / 10 | F: 2; C: 2; T: 4 | 8 / 10 |

Tuần một làm P trước phần C; Uyên có thể làm F song song với phần C của Kiên. Tuần hai Kiên hoàn tất mã lõi, Uyên thử lõi để chốt C và hoàn tất phần F còn lại, rồi hai người mới làm T. Bảng không giả định hai người luôn có mặt cùng giờ; trước khi cam kết ngày cụ thể vẫn phải kiểm tra lịch rảnh để sắp các lần bàn giao trong tuần.

Nếu thêm tay cầm, tổng Kiên thành **23 > 22**, Uyên thành **19 > 18** giờ; theo bảng trên riêng tuần hai thành **11 > 10** và **11 > 10** giờ. Vì tay cầm chỉ sau T, không thể chuyển nó lên tuần một. Cả hai nguồn lực đều thiếu; không có cơ sở chấp nhận toàn bộ yêu cầu trong cùng mốc. Ghi tay cầm ngoài bản giao này, hoặc thương lượng mốc/phạm vi mới rồi ước lượng và kiểm tra tương thích; không tự bỏ ca kiểm tra bắt buộc để dành giờ cho nó.

Ở nhánh P chưa rõ, lưu kết quả “điện thoại chưa được xác nhận”, giữ rủi ro mở và đề xuất chốt bản máy tính nếu người quyết định phạm vi chấp nhận. Cập nhật cam kết và ca T tương ứng, không âm thầm bỏ điện thoại. Nếu điện thoại vẫn bắt buộc, cần một phép thử có giới hạn và nguồn lực mới được chấp nhận, đồng thời rà lại C/F/T và mốc giao. Không được suy rằng 4/2 giờ chưa phân chắc đủ cho vấn đề chưa biết, cũng không biến hết giờ thử thành đạt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể lấy 20 giờ công sức chia cho hai người rồi hứa giao sau 10 giờ lịch?
2. Nếu 4 giờ họp đã được trừ khỏi năng lực ròng, có nên cộng cùng 4 giờ đó vào dự toán tính năng không? Vì sao?
3. Dải 4/7/12 giờ có cho phép nói xác suất hoàn thành trong 7 giờ là 50% không?
4. Khi một lỗi đã tái hiện trên bản xuất, cách ghi và xử lý nó khác rủi ro “có thể xảy ra” như thế nào?
5. Vì sao phép thử scene tối thiểu đạt trên một điện thoại không đủ đóng mọi rủi ro hiệu năng của bản giao?
6. Khi còn 30 giờ tổng dự phòng nhưng lập trình viên đã đầy lịch, cần kiểm tra gì trước khi chấp nhận thêm chế độ chơi?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Công việc có thể không chia đôi, phụ thuộc có thể buộc làm tuần tự và hai người có lịch hoặc kỹ năng khác nhau. Chỉ suy ra thời lượng sau khi xác định phân công, thời gian chờ và lịch rảnh; chia tổng cơ học bỏ qua các ràng buộc này.
2. Không tính lại cùng hoạt động. Nó đã làm giảm nguồn lực có thể dùng nên cộng thêm vào công sức tính năng sẽ đếm hai lần; phải chọn một cách hạch toán nhất quán. Kiểm thử tính năng riêng không được bỏ chỉ vì đã trừ giờ họp.
3. Không. Ba mốc mô tả các kịch bản và giả định, chưa cung cấp phân phối xác suất. Muốn nêu xác suất cần dữ liệu và mô hình phù hợp; con số giữa không tự là trung vị hoặc lời bảo đảm.
4. Ghi nó thành vấn đề với bản dựng, cấu hình và bước tái hiện, rồi dự toán xử lý và thử lại. Phần ảnh hưởng chưa chắc chắn vẫn có thể là rủi ro, nhưng không tiếp tục coi bằng chứng lỗi đã có là một khả năng chưa xảy ra.
5. Mẫu có thể chưa chứa số lượng đối tượng, tài nguyên, thời lượng chơi hoặc tình huống khó của bản tích hợp. Chỉ kết luận trong cấu hình và tải đã đo; cần đo lại phần đại diện của bản giao trước khi đóng rủi ro tương ứng.
6. Xem kỹ năng thực hiện, tải theo tuần, phụ thuộc, công sức kiểm tra và điều kiện phạm vi được chấp nhận. Giờ trống của mỹ thuật hoặc của tuần đã qua không thay thế giờ lập trình ở đúng thời điểm; phải cắt/dời hoặc bổ sung nguồn lực thực sự trước khi cam kết.

</details>

## Checklist nghiệm thu dự toán và rủi ro

- [ ] Phạm vi nêu rõ đầu ra, luồng bắt buộc và tính năng không thuộc bản giao.
- [ ] Mỗi gói có người thực hiện, đầu vào và điều kiện nghiệm thu, không chỉ có tên tính năng.
- [ ] Công sức gồm tích hợp, thử, sửa và tạo bản mở được trên cấu hình đã chốt.
- [ ] Năng lực ròng theo người đã loại giờ cam kết chung mà không đếm trùng.
- [ ] Tải từng người ở từng tuần không vượt trần; các bàn giao tôn trọng phụ thuộc.
- [ ] Dải ước lượng ghi cơ sở và giả định; không gán xác suất khi chưa có mô hình.
- [ ] Phần dành cho bất định có số còn lại theo đúng người sau mỗi thay đổi.
- [ ] Rủi ro có nguyên nhân, sự kiện, hậu quả, chủ rủi ro, dấu hiệu và phương án xử lý.
- [ ] Lỗi đã tái hiện có dấu vết vấn đề, công sức sửa và ca thử lại, không bị giấu ở cột rủi ro.
- [ ] Phiếu thử kỹ thuật có câu hỏi, giới hạn, cấu hình, cách đo và quyết định khi chưa rõ.
- [ ] Mọi kết luận đạt hoặc đóng rủi ro dẫn tới bằng chứng của đúng bản dựng; tình huống tính toán được ghi là giả định.

## Ghi nhớ

Dự toán tốt không cần đoán chính xác ngay lần đầu, nhưng phải cho phép giải thích vì sao con số thay đổi. Hãy bám vào đầu ra có thể kiểm tra, tính năng lực theo đúng người, tìm điều chưa biết sớm và chỉ đóng rủi ro khi có bằng chứng phù hợp. Khi kế hoạch không vừa, thay đổi cam kết một cách minh bạch; đừng dùng một bảng tổng giờ đẹp để che phần việc chưa có người hoặc chưa có cách làm.

## Tài liệu tham khảo

- [U.S. GAO — Cost Estimating and Assessment Guide](https://www.gao.gov/products/gao-20-195g): tra phương pháp lập cơ sở kỹ thuật, phân rã công việc, ghi giả định, phân tích bất định và cập nhật dự toán theo dữ liệu thực tế. Hướng dẫn có phạm vi rộng hơn game; hồ sơ và con số trong bài là ví dụ dạy học riêng.
- [Godot Engine — General optimization tips](https://docs.godotengine.org/en/stable/tutorials/performance/general_optimization.html): tra cách phân biệt các dạng chậm, đo hiệu năng, tìm điểm nghẽn và kiểm tra lại sau thay đổi trên phần cứng phù hợp.
- [Godot Engine — Exporting for the Web](https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_web.html): tra giới hạn và điều kiện của bản xuất web, đặc biệt các phần liên quan tới cấu hình chạy, âm thanh, đầu vào và môi trường phục vụ. Dùng tài liệu ứng với phiên bản engine của dự án khi lập cam kết cụ thể.
