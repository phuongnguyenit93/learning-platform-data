# Thiết lập chuyến theo tuyến, giờ xuất phát và loại phương tiện

> **Trọng tâm bài học:** Thiết lập chuyến bằng cách kiểm chứng đồng thời tuyến, cửa nhận theo từng lượt ghé, năng lực từng chặng và danh sách kiện có thể thực hiện. **Nguyên tắc cốt lõi:** Kế hoạch được phát hành không phải bằng chứng hàng đã lên xe; mọi thay đổi tải, thời gian và trách nhiệm bàn giao phải truy vết được theo phiên bản cùng sự kiện vận hành.

## Mục tiêu học tập

- Phân biệt tuyến, lịch chạy, chuyến, chặng và lượt ghé để xác định đúng nơi nhận–dỡ của từng kiện.
- Tính tải khối lượng, thể tích từng chặng và lịch đến–rời từng điểm từ dữ kiện vận hành.
- Kiểm chứng phương tiện được điều có đáp ứng năng lực, điều kiện tiếp cận và khoảng thời gian sử dụng của chuyến.
- Đặc tả điều kiện phát hành, sẵn sàng xuất và xuất phát dựa trên phiên bản bảng kê cùng bằng chứng thực xếp.
- Xử lý nhận muộn, thiếu kiện, quét trùng và sự kiện ngoại tuyến mà không làm sai trạng thái đơn, lần giao hay số tiền COD.

Trong nghiệp vụ gom chuyến và xếp tải, câu hỏi không chỉ là “đưa những kiện nào lên xe”, mà là: **đưa kiện nào, đi chặng nào, bằng năng lực vận chuyển nào và phải hoàn thành bàn giao lúc nào**. Một chuyến có đủ tải trọng vẫn có thể không chạy được nếu quá thể tích, đến điểm trung chuyển sau giờ nhận, thiếu phương tiện phù hợp hoặc còn kiện chưa xác nhận lên xe.

Bài này tập trung vào cách phân tích và thiết lập một chuyến vận chuyển hàng thông thường giữa các điểm logistics. Phạm vi đi từ nhu cầu vận chuyển đã hình thành đến phát hành chuyến, kiểm soát thay đổi và xác nhận xuất phát. Các định mức, mã và số liệu minh họa trong bài là giả định học tập, không phải quy định áp dụng chung cho doanh nghiệp hay thông số pháp lý của phương tiện.

## 1. Hiểu đúng đối tượng được thiết lập

### 1.1. Tuyến, lịch chạy và chuyến là ba đối tượng khác nhau

| Đối tượng | Ý nghĩa nghiệp vụ | Ví dụ |
|---|---|---|
| Tuyến vận chuyển | Chuỗi điểm theo một chiều, kèm các chặng được phép chạy và quy tắc khai thác | Kho A → trung chuyển B → kho C |
| Lịch chạy mẫu | Mẫu lặp lại theo ngày khai thác, giờ dự kiến, loại phương tiện và mốc nhận hàng | Tuyến A–B–C, xuất phát 20:30 vào các ngày được cấu hình |
| Chuyến cụ thể | Một lần thực hiện có mã riêng, ngày giờ cụ thể, kế hoạch tải và người chịu trách nhiệm | Chuyến CH-1508-01, rời A lúc 20:30 ngày 15/08/2025 |
| Chặng | Đoạn giữa hai điểm liên tiếp của chuyến | A–B hoặc B–C |
| Lượt ghé điểm | Lần xe đến một điểm để nhận, trả hoặc trung chuyển hàng | Đến B để dỡ hàng đi B và nhận hàng đi C |

Một tuyến có thể có nhiều chuyến trong ngày. Một chuyến có thể phục vụ nhiều đơn hàng và nhiều vận đơn. Đổi lịch chạy mẫu không được âm thầm đổi những chuyến đã phát hành; mỗi chuyến cần giữ được phiên bản tuyến, lịch và thông số phương tiện dùng khi lập kế hoạch.

Chiều về không mặc nhiên là chiều đảo ngược của cùng một chuyến. Thời gian chạy, điểm ghé, giờ nhận và tải chiều về có thể khác. Nếu xe ghé cùng một kho hai lần, phải dùng mã lượt ghé, không chỉ dùng mã kho để xác định nơi xếp hoặc dỡ.

### 1.2. Không dùng đơn hàng thay cho đơn vị xếp tải

- **Đơn hàng** thể hiện yêu cầu thương mại hoặc yêu cầu cung ứng. Một đơn có thể được chia thành nhiều kiện và đi nhiều chuyến.
- **Kiện hàng** là đơn vị vật lý được nhận diện để cân, đo, quét mã và bàn giao. Với hàng không đóng kiện, phải thống nhất đơn vị xử lý tương đương trước khi lập tải.
- **Vận đơn** là hồ sơ vận chuyển theo mô hình của doanh nghiệp. Một vận đơn có thể liên kết nhiều kiện; không được giả định mọi doanh nghiệp đều có quan hệ một vận đơn–một kiện.
- **Lần giao** là một lần thực hiện giao tới người nhận. Chặng trung chuyển trên chuyến chưa phải một lần giao thành công tới khách hàng.
- **Phân bổ kiện lên chặng** cho biết kiện được nhận ở lượt ghé nào và dỡ ở lượt ghé nào. Đây là cơ sở tính tải và trách nhiệm vận chuyển.

Ví dụ, đơn DH-81 có ba kiện K81-1, K81-2, K81-3. Hai kiện đầu đủ điều kiện đi chuyến tối, kiện cuối chưa về kho. Hệ thống có thể cho phép chuyển hai kiện trước nếu quy tắc dịch vụ cho phép tách chuyến. Khi đó phải thể hiện đơn đã được vận chuyển một phần, không tự ghi toàn bộ đơn “đã xuất kho” hoặc “đã giao”.

Nếu nhiều kiện được gom thành bao, lồng hoặc pallet để quét một lần, cần có danh sách kiện thành viên theo phiên bản đã chốt. Khối lượng và thể tích phải tính theo cách đo phù hợp với đơn vị xếp thực tế, bao gồm phần bao bì hoặc vật chứa có chiếm tải; không cộng đồng thời thể tích bao ngoài và toàn bộ thể tích các kiện bên trong.

## 2. Bắt đầu từ nhu cầu vận chuyển và các mốc thời gian

Nguồn nhu cầu thường gồm kiện đã sẵn sàng tại kho, kiện dự kiến đến từ chuyến trước và hàng phát sinh tại các điểm ghé. Không nên gộp tất cả thành một danh sách “có thể xếp” vì mức chắc chắn khác nhau.

| Nhóm nhu cầu | Có thể dùng để làm gì? | Điều kiện trước khi xác nhận xếp thực tế |
|---|---|---|
| Kiện có mặt, đã cân đo và phân tuyến | Phân bổ xác nhận theo năng lực còn lại | Kiểm tra trạng thái, điểm nhận/dỡ, không trùng phân bổ |
| Kiện có mặt nhưng thiếu số đo bắt buộc | Lập danh sách chờ xử lý dữ liệu | Bổ sung dữ liệu; không coi thiếu khối lượng là 0 |
| Kiện dự kiến đến từ chuyến nối | Giữ chỗ dự kiến theo chính sách | Xác nhận đã đến, đủ thời gian trung chuyển và đủ chứng từ |
| Nhu cầu dự báo chưa có kiện cụ thể | Dự kiến số chuyến và loại xe | Không được biến thành bằng chứng hàng đã lên xe |

Cần tách “giữ chỗ năng lực” với “phân bổ kiện xác nhận”. Doanh nghiệp có thể giữ lại một phần tải cho hàng nối chuyến hoặc khách cam kết, nhưng phần giữ đó vẫn phải tham gia kiểm tra năng lực theo chính sách; không được vừa giữ chỗ vừa bán cùng năng lực cho nhóm kiện khác mà không có quy tắc giải phóng.

### Các mốc không nên gộp chung

1. **Giờ hàng sẵn sàng:** khi kiện đủ điều kiện tham gia xếp chuyến tại điểm nhận.
2. **Giờ chốt nhận vào kế hoạch:** hạn tiếp nhận nhu cầu thông thường cho chuyến đó.
3. **Giờ chốt bảng kê hoặc danh sách xếp:** mốc phát hành phiên bản cho kho và bộ phận vận tải thực hiện.
4. **Giờ hoàn tất xếp và đối soát:** đủ thời gian xử lý chênh lệch trước khi xe rời điểm.
5. **Giờ xuất phát kế hoạch:** thời điểm xe dự kiến rời điểm xuất phát.
6. **Giờ xuất phát thực tế:** thời điểm đã xảy ra, có nguồn chứng cứ vận hành.
7. **Giờ đến dự kiến và khung giờ tiếp nhận:** dùng để kiểm tra điểm sau có thể nhận hàng và kịp chuyến nối hay không.

Mốc chốt là một quyết định vận hành, không chỉ là ô nhập giờ. Cần nêu rõ chốt theo thời điểm nào, đơn vị nào có quyền cho nhận muộn, việc nhận muộn có mở phiên bản kế hoạch mới hay không và khi nào buộc chuyển sang chuyến kế tiếp.

Nếu hàng nối đến lúc 20:10, cần 25 phút để dỡ, phân loại và đưa sang cửa xuất, thì không thể coi kiện sẵn sàng lúc 20:10. Giờ sẵn sàng sớm nhất theo giả định này là 20:35, chưa kể thời gian xếp lên xe tiếp theo. Chuyến rời kho lúc 20:30 không phải phương án nối hợp lệ.

## 3. Mô hình hóa tuyến đủ chi tiết để lập chuyến

Một mã tuyến và hai địa danh đầu–cuối chưa đủ. Hồ sơ tuyến cần thể hiện ít nhất:

- Thứ tự lượt ghé; điểm nào được nhận hàng, trả hàng hoặc chỉ dừng kỹ thuật.
- Các cặp điểm nhận–dỡ được phép. Xe có đi qua B không có nghĩa mọi kiện đều được trung chuyển tại B.
- Thời gian chạy dự kiến từng chặng, điều kiện áp dụng định mức và khoảng đệm được cấu hình.
- Thời gian xử lý dự kiến tại từng điểm, giờ mở cửa và khả năng tiếp nhận theo lịch.
- Loại phương tiện phù hợp với từng chặng và cơ sở tiếp nhận tại điểm ghé.
- Chuyến nối hoặc hạn bàn giao mà hàng trên tuyến cần đáp ứng.
- Ngày hiệu lực và phiên bản tuyến; cách xử lý chuyến qua nửa đêm hoặc ngày nghỉ khai thác.

Giới hạn về phương tiện và khả năng tiếp cận điểm nhận cần được lấy từ dữ liệu vận hành đã được đơn vị có trách nhiệm xác nhận. Không suy ra chỉ từ tên đường, khoảng cách hay nhãn “xe nhỏ”.

### Tính giờ đến theo từng lượt ghé

Một mô hình đơn giản cho lượt ghé tiếp theo:

```text
Giờ đến dự kiến = giờ rời điểm trước + thời gian chạy chặng
Giờ bắt đầu phục vụ = lớn hơn giữa giờ đến dự kiến và giờ mở cửa tiếp nhận
Giờ rời dự kiến = giờ bắt đầu phục vụ + thời gian xử lý tại điểm
```

Sau đó kiểm tra giờ bắt đầu và giờ kết thúc có nằm trong khung được chấp nhận hay không. Khung giờ có thể giới hạn lúc xe vào cổng, lúc bắt đầu dỡ hoặc lúc phải hoàn tất. BA cần làm rõ ý nghĩa của khung giờ thay vì áp dụng một phép so sánh chung.

Không tính giờ đến cuối tuyến bằng tổng thời gian chạy đường nếu chuyến còn phải chờ cửa kho, dỡ hàng hoặc nhận thêm hàng dọc đường. Nếu chậm tại B làm lỡ cửa nhận ở C, hệ thống cần báo tác động tới C và hàng nối phía sau, thay vì chỉ đổi một con số ETA.

Mỗi mốc phải gắn ngày và múi giờ khai thác. Một chuyến rời lúc 23:30 và đến lúc 01:00 là hành trình sang ngày sau, không phải giờ đến sớm hơn giờ đi. Với chuyến trong một múi giờ, vẫn nên hiển thị rõ ngày khi vượt ngày khai thác.

## 4. Chọn loại phương tiện theo năng lực thực dụng

### 4.1. Loại phương tiện khác xe thực tế

Loại phương tiện giúp lập kế hoạch khi chưa có biển số hoặc tài sản cụ thể. Xe thực tế được điều vào sau phải đáp ứng yêu cầu đã chốt. Có thể cùng một nhãn loại xe nhưng thể tích thùng, tải cho phép sử dụng, kích thước cửa hoặc trang thiết bị khác nhau.

Thông tin để quyết định gồm:

| Nhóm thông tin | Ý nghĩa đối với thiết lập chuyến |
|---|---|
| Năng lực khối lượng | Khối lượng hàng tối đa được phép dùng cho chuyến theo cấu hình đã xác nhận |
| Năng lực thể tích | Không gian có thể sử dụng sau khi xét phần bị chiếm bởi vật chứa, thiết bị và cách xếp |
| Kích thước và cửa thùng | Kiện dài hoặc cồng kềnh có thể không đưa vào được dù tổng m³ còn đủ |
| Khả năng tiếp cận | Phương tiện có được tiếp nhận tại các điểm và chạy theo tuyến đã chọn không |
| Yêu cầu bảo quản thông thường | Thùng kín, chống ướt hoặc điều kiện hàng hóa đã thỏa thuận có được đáp ứng không |
| Tính sẵn sàng | Xe và nguồn lực thực hiện có rảnh trong toàn khoảng thời gian chuyến, kể cả thời gian quay vòng không |

Không dùng tên thương mại hoặc con số trong tên loại xe làm sức chứa để kiểm tra tự động. Cần một bộ năng lực được xác nhận, có đơn vị đo và hiệu lực rõ ràng. Khi chưa xác định xe thực tế, kế hoạch phải ghi rõ đang dựa trên loại xe nào và điều kiện phải kiểm tra lại khi điều xe.

### 4.2. Kiểm tra tải theo từng chặng

Với một chuyến nhiều điểm, tải thay đổi sau mỗi lần dỡ hoặc nhận. Phải tính tại mọi chặng có hàng trên xe:

```text
Tải khối lượng chặng = tổng khối lượng của các kiện hiện diện trên chặng
Tải thể tích chặng = tổng thể tích xếp tải của các đơn vị hiện diện trên chặng

Tải chặng sau = tải chặng trước - hàng dỡ tại điểm + hàng nhận tại điểm
```

Các tổng này phải sử dụng cùng quy tắc đo và cùng phiên bản danh sách. Nếu có vật chứa quay vòng hoặc hàng tồn trên xe ngoài danh sách đang lập, năng lực bị chiếm phải được tính riêng, không bỏ qua.

Đạt khối lượng và thể tích là điều kiện cần, chưa đủ để xác nhận phương án xếp. Còn phải xét kích thước đơn chiếc, khả năng chồng xếp, thứ tự dỡ và kiểm tra xếp tải của bộ phận vận hành. Với điểm đến gần cần dỡ trước, phương án không được khiến hàng đó bị chặn bởi nhóm hàng chỉ dỡ ở điểm xa mà không có kế hoạch xử lý được chấp nhận.

Không nên tự động “nhồi đủ 100%”. Nếu doanh nghiệp đặt mức đệm, phải ghi mức đệm phục vụ mục tiêu gì, áp dụng cho khối lượng hay thể tích, và là cảnh báo hay giới hạn bắt buộc. Không đặt một tỷ lệ chung thiếu căn cứ cho mọi loại xe.

### 4.3. Chọn phương án khi không đủ năng lực

Các lựa chọn nghiệp vụ thường là chuyển một phần sang chuyến sau, tăng chuyến, thay loại xe phù hợp hoặc đổi điểm trung chuyển theo tuyến đã được duyệt. Mỗi phương án phải đánh giá lại hạn cam kết và chi phí vận hành nếu thuộc phạm vi quyết định.

Không xử lý vượt tải bằng cách sửa giảm số đo, bỏ kiện khỏi bảng kê trong khi hàng vẫn trên xe, hay coi kiện “ngoài hệ thống” là không chiếm năng lực. Nếu cần tách đơn hoặc vận đơn qua nhiều chuyến, phải lưu dấu vết quan hệ từng kiện để tra cứu và đối soát về sau.

## 5. Sản phẩm mẫu: chuyến A–B–C có nhận thêm hàng tại B

### 5.1. Dữ liệu giả định

Chuyến CH-1508-01 chạy ngày 15/08/2025, mọi giờ dưới đây cùng múi giờ khai thác UTC+7:

- Rời kho A lúc 20:30; chốt nhận vào kế hoạch tại A lúc 20:00.
- A–B mất 80 phút; xử lý tại B mất 20 phút; B–C mất 70 phút.
- B cho phép thực hiện xử lý trong khoảng 21:30–22:20; C tiếp nhận từ 23:00–23:45. Trong ví dụ, C yêu cầu xe bắt đầu bàn giao trong khung này.
- Hàng nhận thêm tại B đã sẵn sàng và chốt vào danh sách của B trước 21:30.
- Phương tiện được xác nhận có năng lực hàng sử dụng cho chuyến: 1.000 kg và 6,0 m³. Các kiện đều phù hợp kích thước và điều kiện xếp đã kiểm tra; không có tải khác chiếm chỗ.
- Số liệu khối lượng và thể tích dưới đây đã gồm bao bì theo quy ước thống nhất. Không có kiện thành viên bị tính lặp trong đơn vị gom.

| Nhóm | Nhận tại | Dỡ tại | Số kiện | Khối lượng | Thể tích |
|---|---|---|---:|---:|---:|
| G1 | A | B | 12 | 360 kg | 2,4 m³ |
| G2 | A | C | 10 | 400 kg | 3,0 m³ |
| G3 | B | C | 6 | 300 kg | 1,5 m³ |

### 5.2. Kiểm tra tải

| Chặng | Nhóm hiện diện trên xe | Số kiện | Khối lượng | Thể tích | Kết quả năng lực |
|---|---|---:|---:|---:|---|
| A–B | G1 + G2 | 22 | 760 kg | 5,4 m³ | Trong giới hạn đã cấu hình |
| B–C | G2 + G3 | 16 | 700 kg | 4,5 m³ | Trong giới hạn đã cấu hình |

Toàn chuyến xử lý 28 kiện riêng biệt, nhưng không có thời điểm nào cả 28 kiện cùng ở trên xe. Nếu cộng ba nhóm thành 1.060 kg và 6,9 m³ rồi kết luận chuyến quá tải thì đã bỏ qua việc dỡ G1 tại B. Ngược lại, chỉ nhìn tải tại A sẽ không phát hiện được một nhóm nhận thêm quá lớn tại B.

Danh sách tại A phải có 22 kiện. Tại B, bảng đối soát phải thể hiện 12 kiện dỡ, 10 kiện đi tiếp và 6 kiện nhận thêm. Không thể dùng con số “tổng 28 kiện của chuyến” làm số phải quét ở từng cửa xuất.

### 5.3. Kiểm tra thời gian

```text
20:30  Rời A
21:50  Đến B: 20:30 + 80 phút
22:10  Rời B: 21:50 + 20 phút xử lý
23:20  Đến C: 22:10 + 70 phút
```

Xử lý tại B kết thúc trước 22:20, và bắt đầu bàn giao ở C lúc 23:20 nằm trong cửa nhận của C. Đây là phương án khả thi theo dữ liệu giả định, chưa phải cam kết rằng xe chắc chắn chạy đúng giờ.

Nếu A xuất phát muộn 20 phút, dự kiến đến B là 22:10 và xử lý xong lúc 22:30, vượt cửa xử lý B. Cần giải quyết xung đột tại B và cập nhật phương án, không chỉ kiểm tra rằng giờ đến C vẫn còn trong khoảng nhận.

### 5.4. Nhận thêm hàng muộn

Lúc 20:12, phát sinh nhóm G4 gồm bốn kiện từ A đi C, nặng 200 kg và chiếm 1,0 m³. Hàng đã sau mốc chốt 20:00. Ngay cả khi người có thẩm quyền xem xét nhận muộn:

- Chặng A–B sẽ đạt 960 kg, vẫn dưới 1.000 kg.
- Thể tích A–B sẽ là 6,4 m³, vượt 6,0 m³.
- Vì vậy không thể chỉ bỏ cảnh báo “sau giờ chốt” rồi thêm G4 vào xe hiện tại.

Phương án có thể là chuyển G4 sang chuyến sau hoặc thay phương tiện đáp ứng toàn bộ ràng buộc. Nếu thay xe, phải kiểm tra lại tuyến, cửa nhận, nguồn lực, kế hoạch xếp và xác nhận của kho. Quyền duyệt nhận muộn không đồng nghĩa quyền bỏ qua giới hạn năng lực của phương tiện.

### 5.5. Hồ sơ chuyến đầu-cuối và quy tắc nghiệm thu

Để hoàn thiện sản phẩm mẫu, xét riêng nhánh gốc **không nhận G4**. Bổ sung giả định: bảng kê BK-CH-1508-01-v1 được phát hành lúc 20:00; toàn bộ kiện trong G1, G2, G3 có mã riêng, đã kiểm tra điều kiện vận chuyển và có đủ bằng chứng xếp/dỡ, bàn giao khi thực hiện. Không có chênh lệch đang mở sau lần nhận cuối tại C. Đây là kết quả kỳ vọng của một ca nghiệm thu, không phải dữ liệu xe đã chạy thực tế.

| Thành phần đầu ra | Giá trị chốt của nhánh gốc |
|---|---|
| Định danh | CH-1508-01; ngày khai thác 15/08/2025; UTC+7; tuyến A → B → C theo phiên bản đã chọn |
| Phương tiện | Năng lực đã xác nhận 1.000 kg/6,0 m³; kiểm tra kích thước, tiếp cận và lịch sử dụng đạt trước khi phát hành |
| Bảng kê có hiệu lực | BK-CH-1508-01-v1; tại A xếp G1 + G2 = 22 kiện; tại B dỡ G1 = 12, đi tiếp G2 = 10, nhận G3 = 6; tại C dỡ G2 + G3 = 16 |
| Lịch thực hiện kỳ vọng | Rời A 20:30; đến B 21:50; hoàn tất xử lý và rời B 22:10; bắt đầu bàn giao tại C 23:20 |
| Kiểm tra tải | A–B: 760 kg/5,4 m³; B–C: 700 kg/4,5 m³; không lấy tổng hàng xử lý làm tải đồng thời |
| Bằng chứng và trách nhiệm | Từng lần xếp/dỡ có mã sự kiện, mã kiện, chuyến, lượt ghé, thời điểm, phiên bản và kết quả chấp nhận; bàn giao có bên giao–nhận và xác nhận số kiện thực tế |
| Kết quả cuối | Sau khi C nhận đủ 16 kiện, các bàn giao trước đã đối soát và không còn ngoại lệ mở: đóng chuyến theo thẩm quyền; không tự sinh giao khách thành công hoặc ghi đã thu COD |

Bộ quy tắc dưới đây là phần đặc tả đi kèm hồ sơ, có thể chuyển trực tiếp thành ca kiểm thử nghiệp vụ:

| Mã | Given — điều kiện ban đầu | When — sự kiện | Then — kết quả bắt buộc |
|---|---|---|---|
| Q1 | Kế hoạch G1–G3 đáp ứng tải, cửa nhận, xe và nguồn lực | Điều phối phát hành BK-CH-1508-01-v1 | Lưu phiên bản cùng danh sách từng lượt ghé; chuyến ở trạng thái đã phát hành, chưa coi kiện đã lên xe |
| Q2 | Bảng kê A có 22 kiện, không có ngoại lệ mở | Kho xác nhận 22 kiện riêng biệt thực xếp và hoàn tất kiểm tra xuất | Đủ điều kiện sẵn sàng xuất; chỉ chuyển đã xuất phát khi có bằng chứng rời A, không chỉ vì tới 20:30 |
| Q3 | Xe đến B với 22 kiện theo danh sách đã xác nhận | B xác nhận dỡ 12 kiện G1 và xếp 6 kiện G3 | Sau đối soát còn 16 kiện trên xe, tải B–C là 700 kg/4,5 m³; lưu riêng bàn giao dỡ và nhận thêm |
| Q4 | B–C có G2 và G3, tổng 16 kiện | C nhận đủ 16, xác nhận các chênh lệch đều đã giải quyết | Cho đóng chuyến theo quy trình; trạng thái giao khách và tiền COD không đổi nếu chưa có chứng cứ nghiệp vụ tương ứng |
| Q5 | Chốt A đã qua, xe chỉ có 6,0 m³ | Yêu cầu thêm G4 lúc 20:12 | Ghi lý do sau giờ chốt và vượt thể tích A–B 0,4 m³; không thêm G4 vào danh sách thực hiện của xe hiện tại |
| Q6 | A chỉ có bằng chứng 21 trong 22 kiện, thiếu một kiện G2 | Người dùng yêu cầu xác nhận đủ hàng | Từ chối xác nhận đủ 22; tìm kiện hoặc duyệt tách/rút, phát hành phiên bản mới và tính lại bằng số đo từng kiện trước khi xuất |

**Vì sao chọn thiết kế này?**

1. **Gắn tải với chặng và lượt ghé:** G1 rời xe trước khi nhận G3 nên không cộng cả hai vào tải đồng thời; mã lượt ghé còn tránh nhầm nếu sau này tuyến quay lại cùng một kho.
2. **Chốt theo phiên bản, xác nhận theo chứng cứ:** Bảng kê v1 trả lời “phải xếp gì”; nhật ký và bàn giao trả lời “đã xếp, dỡ và giao cho ai”. Tách hai lớp giúp phân xử thiếu kiện hoặc thiết bị dùng bản cũ.
3. **Kiểm tra khối lượng, thể tích và cửa nhận độc lập:** G4 không vượt khối lượng nhưng vượt thể tích; đi muộn có thể vi phạm B dù C còn nhận. Một cờ “hợp lệ” duy nhất không đủ giải thích nguyên nhân cần xử lý.
4. **Tách hoàn thành chuyến khỏi giao khách và thu tiền:** Đóng chuyến xác nhận phạm vi trung chuyển đã hoàn tất, không thay thế bằng chứng giao hàng hoặc bảng kê COD ở công đoạn sau.

## 6. Quy trình thiết lập và phát hành chuyến

### Bước 1: Tạo chuyến từ lịch hoặc tạo chuyến tăng cường

Chọn tuyến và phiên bản, ngày khai thác, giờ xuất phát, loại phương tiện yêu cầu. Chuyến tạo ngoài lịch cần có lý do như hàng tăng hoặc thay thế chuyến bị hủy. Mã chuyến phải riêng biệt; tạo hai chuyến cùng tuyến, cùng giờ có thể là tăng cường hợp lệ, nhưng phải cảnh báo nguy cơ tạo trùng để điều phối xác nhận.

### Bước 2: Tính toàn bộ lượt ghé và cửa nhận

Sinh lịch dự kiến theo từng chặng, thời gian xử lý và giờ mở cửa. Chỉ cho đi tiếp khi các điểm nhận/dỡ cần thiết khả thi hoặc có phương án ngoại lệ đã được chấp nhận theo thẩm quyền. Không biến việc nhập giờ đến thủ công thành cách che một hành trình không đủ thời gian.

### Bước 3: Phân bổ nhu cầu lên các chặng

Chọn kiện đủ điều kiện theo điểm nhận, điểm dỡ, ưu tiên và cam kết dịch vụ. Xác định rõ thứ tự ưu tiên khi không đủ chỗ, ví dụ theo hạn nối chuyến và mức dịch vụ đã thỏa thuận, thay vì mặc định kiện được nhập hệ thống trước luôn đi trước.

Ngăn một kiện bị phân bổ xác nhận đồng thời cho hai chuyến có hành trình xung đột. Một kiện có thể có các chặng kế tiếp trên các chuyến khác nhau, nhưng phải liên kết chúng thành kế hoạch nối chuyến, không hiểu là hai xe cùng đang giữ kiện đó.

### Bước 4: Điều phương tiện và xác nhận khả năng thực hiện

Gán xe và nguồn lực vận hành; kiểm tra khoảng thời gian sử dụng không chồng với chuyến khác. Thời gian khả dụng phải tính cả chuẩn bị, hành trình, bàn giao và quay vòng theo mô hình khai thác, không chỉ đúng giờ rời A. Nếu xe được điều có năng lực nhỏ hơn loại xe dùng khi lập kế hoạch, tính lại toàn bộ tải trước khi phát hành hoặc tiếp tục xếp.

### Bước 5: Phát hành danh sách xếp theo phiên bản

Danh sách cần nêu mã chuyến, phương tiện, điểm/cửa xếp, thứ tự điểm dỡ, từng kiện hoặc đơn vị gom, điểm nhận–dỡ, số lượng dự kiến và dữ liệu đối soát. Bản phát hành là căn cứ thực hiện, không phải bằng chứng mọi hàng trong đó đã lên xe.

Kho và đơn vị vận tải phải biết đang thao tác trên phiên bản nào. Khi thay đổi, bản cũ cần được đánh dấu hết hiệu lực; thiết bị mất kết nối có thể còn bản cũ nên không được xem việc phát hành là bằng chứng mọi thiết bị đã nhận bản mới.

### Bước 6: Đối chiếu thực xếp và xác nhận xuất phát

Quét xếp phải gắn với đúng chuyến và lượt ghé. Trước khi xuất, đối chiếu danh sách phải đi với kiện đã xác nhận lên xe, kiện đã rút và kiện đang có ngoại lệ. Chỉ xác nhận xuất phát khi các điều kiện bắt buộc được đáp ứng hoặc đã có một quyết định điều chỉnh danh sách hợp lệ, không còn hàng thực xếp nằm ngoài bảng kê có hiệu lực.

Xác nhận rời điểm A không thay thế bàn giao ở B hay C. Mỗi lần bàn giao vẫn cần ghi bên giao, bên nhận, số kiện, chênh lệch và bằng chứng theo quy trình của doanh nghiệp.

## 7. Trạng thái chuyến và quản lý thay đổi

Một mô hình tham khảo:

```mermaid
flowchart TD
    A["Nháp"] --> B["Đã phát hành phiên bản có hiệu lực"]
    B --> C["Đang xếp tại lượt ghé"]
    C --> D{"Đối soát và điều kiện xuất đạt?"}
    D -->|Chưa đạt| E["Xử lý thiếu kiện, tải hoặc phiên bản"]
    E --> C
    D -->|Đạt| F["Sẵn sàng xuất"]
    F -->|Có bằng chứng rời điểm| G["Đã xuất phát"]
    G --> H["Thực hiện và bàn giao tại các lượt ghé"]
    H --> I["Đến điểm cuối"]
    I --> J{"Bàn giao đủ và hết ngoại lệ mở?"}
    J -->|Chưa đạt| K["Chờ xử lý và đối soát"]
    K --> J
    J -->|Đạt| L["Đã đối soát và đóng chuyến"]
```

Các lượt ghé trung gian có trạng thái đến, đang xử lý và đã rời riêng. “Đến điểm cuối” chưa đồng nghĩa đã đóng chuyến: có thể còn thiếu xác nhận dỡ hoặc chênh lệch cần xử lý. Hủy chuyến chỉ được áp dụng trước khi thực hiện theo quy tắc doanh nghiệp; chuyến đã chạy nhưng dừng giữa đường phải giữ lịch sử thực tế và ghi nhận gián đoạn, chuyển tải hoặc điều hướng, không xóa bằng trạng thái hủy đơn giản.

| Thay đổi | Kiểm tra và dấu vết cần có |
|---|---|
| Đổi giờ trước khi phát hành | Tính lại các lượt ghé, cửa nhận và chuyến nối |
| Đổi giờ sau khi phát hành | Tính lại như trên; phát hành phiên bản mới; xác định các bên bị ảnh hưởng đã nhận thay đổi |
| Đổi loại xe hoặc xe thực tế | Kiểm tra lại năng lực, khả năng tiếp cận, lịch sử dụng và điều kiện xếp |
| Rút kiện đã phân bổ nhưng chưa xếp | Giải phóng phân bổ, cập nhật tải và danh sách tại các điểm liên quan |
| Rút kiện đã quét lên xe | Cần bằng chứng dỡ/rút khỏi xe, không chỉ xóa dòng phân bổ |
| Chuyển hàng khi xe đã xuất | Ghi sự kiện chuyển tải và bàn giao tại vị trí phù hợp; giữ nguyên đoạn đã thực hiện |

Phải phân biệt sửa kế hoạch với sửa sự kiện thực tế. Không đổi giờ xuất phát thực tế thành giờ kế hoạch để làm báo cáo đúng giờ. Nếu nhập sai sự kiện, cần quy trình hiệu chỉnh có lý do, người thực hiện, giá trị trước–sau và chứng cứ, thay vì ghi đè không lưu dấu.

Cũng cần phân biệt quyền điều phối, xác nhận xếp, duyệt nhận muộn và xác nhận xuất. Một người có thể kiêm nhiều vai trò trong vận hành nhỏ, nhưng hệ thống vẫn phải lưu vai trò và quyết định đã sử dụng.

## 8. Nhật ký quét và bằng chứng vận hành

### 8.1. Nhật ký đủ để phân xử, không chỉ để đếm

Một sự kiện quét nên có mã sự kiện ổn định, mã kiện hoặc đơn vị gom, mã chuyến, lượt ghé, loại thao tác, người/thiết bị thực hiện, thời điểm phát sinh, thời điểm hệ thống nhận, phiên bản danh sách và kết quả xử lý. Với thao tác ngoại tuyến, hai thời điểm phát sinh và nhận đặc biệt quan trọng.

Cần giữ riêng:

- Sự kiện đã nhận vào nhật ký.
- Kết quả sự kiện có được chấp nhận vào trạng thái vận hành hay không.
- Lý do bị từ chối hoặc chờ xác minh.

Lưu nhật ký không đồng nghĩa cho mọi sự kiện thay đổi trạng thái. Quét nhầm chuyến vẫn cần tra cứu được, nhưng không được làm kiện “lên hai xe”.

### 8.2. Quét trùng

Thiết bị gửi lại cùng mã sự kiện do chưa nhận phản hồi không được cộng thêm một kiện. Nếu người vận hành quét lần nữa với mã sự kiện khác, hệ thống vẫn phải xét kiện đó đã ở trên chuyến hay chưa. Kết quả có thể là “đã xác nhận trước đó”, kèm lần xác nhận đầu, chứ không tăng tải hoặc số lượng lần nữa.

Sau một thao tác dỡ hợp lệ, một lần xếp lại có thể là sự kiện mới hợp lệ. Vì vậy không khóa vĩnh viễn mọi lần quét tiếp theo của cùng một mã kiện; cần kiểm tra chuỗi trạng thái và địa điểm.

### 8.3. Mất kết nối và sự kiện đến sai thứ tự

Ví dụ, thiết bị tại A ghi nhận xếp kiện lúc 20:22 nhưng đến 20:40 mới đồng bộ. Sự kiện rời cổng lúc 20:31 đã có trên hệ thống. Không nên tự kết luận kiện được xếp khi xe đã chạy chỉ dựa vào thứ tự hệ thống nhận sự kiện. Ngược lại, cũng không thể tin tuyệt đối đồng hồ thiết bị để hợp thức hóa hàng ngoài bảng kê.

Quy tắc cần nêu rõ:

1. Sự kiện ngoại tuyến có đủ mã chuyến, lượt ghé, người thao tác và phiên bản danh sách không?
2. Kiện có thuộc danh sách được phép thực hiện tại thời điểm đó không?
3. Có bằng chứng bàn giao hoặc đối soát xác nhận kiện đã ở trên xe không?
4. Sai lệch thời gian hoặc thứ tự nào được tự đối chiếu, trường hợp nào phải chờ xác minh?
5. Khi kết quả thay đổi sau đối chiếu, ai được biết và báo cáo nào phải tính lại?

Nếu có chế độ xuất phát khi hệ thống trung tâm mất kết nối, phải định nghĩa riêng bằng chứng tạm, người cho phép, danh sách chốt và thời hạn đối soát. Không coi thiết bị không đồng bộ là mặc nhiên đủ điều kiện xuất; cũng không tự sửa giờ sự kiện để ép thứ tự.

### 8.4. Giao một phần, bằng chứng giao hàng và COD

Trong chặng trung chuyển, căn cứ chính là bằng chứng xếp/dỡ và bàn giao giữa các điểm. Bằng chứng giao hàng tới người nhận cuối chỉ phát sinh ở nghiệp vụ giao cuối phù hợp, không thay thế việc xác định kiện đã qua những chuyến nào.

Nếu chuyến chỉ chở hai trong ba kiện của một đơn, trạng thái đơn và vận đơn phải phản ánh mức độ thực hiện theo từng kiện. Không tự tạo một lần giao thành công cho đơn chỉ vì chuyến đã đến C.

Tiền COD cũng không được coi là đã thu khi kiện được gán chuyến hoặc rời kho. Số tiền dự kiến thu có thể theo hàng để phục vụ giao nhận, nhưng số đã thu cần căn cứ nghiệp vụ thu tiền và bảng kê COD. Nếu đơn tách chuyến hoặc giao một phần, việc chia số tiền cần thu phải theo quy tắc đã xác định ở cấp đơn/vận đơn/kiện, không sao chép toàn bộ số tiền vào mỗi phần. Quét trùng không được tăng số tiền phải thu hoặc đã thu; chênh lệch tiền cần đối soát riêng, không được giải quyết bằng cách đổi trạng thái chuyến thành hoàn tất.

## 9. Bộ dữ liệu tối thiểu để đặc tả chuyến

Không nhất thiết lưu tất cả trong một bảng, nhưng quan hệ phải truy vết được:

| Cụm dữ liệu | Nội dung cần làm rõ |
|---|---|
| Định danh và nguồn tạo | Mã chuyến, loại chuyến theo lịch/tăng cường/thay thế, chuyến gốc nếu có |
| Tuyến và phiên bản | Chuỗi lượt ghé, các chặng, cặp nhận–dỡ được phép, thời điểm hiệu lực |
| Thời gian | Ngày khai thác, múi giờ, giờ chốt, giờ đi/đến kế hoạch, dự kiến cập nhật và thực tế |
| Phương tiện | Loại yêu cầu, xe được điều, bộ năng lực đã xác nhận, khoảng sử dụng nguồn lực |
| Phân bổ hàng | Mã kiện/đơn vị gom, điểm nhận–dỡ, mức dự kiến hay xác nhận, liên kết đơn/vận đơn |
| Kế hoạch tải | Tải từng chặng, đơn vị đo, năng lực đã giữ chỗ, dữ liệu chưa xác định và cảnh báo |
| Bảng kê | Phiên bản, thời điểm phát hành, danh sách có hiệu lực tại từng lượt ghé |
| Thực hiện | Sự kiện xếp/dỡ/rời/đến, kết quả đối chiếu, bên giao–nhận và bằng chứng |
| Thay đổi và ngoại lệ | Lý do, người quyết định, thời điểm, giá trị trước–sau, đối tượng bị ảnh hưởng |

Khối lượng, thể tích và kích thước cần thống nhất đơn vị trước khi cộng hoặc so sánh. Quy tắc làm tròn khi hiển thị không được làm biến mất phần vượt giới hạn. Trạng thái “chưa biết” cần được biểu diễn khác số 0 và khác “không áp dụng”.

## 10. Các tình huống nghiệm thu trọng tâm

Các tình huống dưới đây kiểm tra quy tắc logistics, không chỉ khả năng lưu một biểu mẫu.

| Tình huống | Kết quả cần quan sát được |
|---|---|
| Tạo CH-1508-01 với G1, G2, G3 theo ví dụ | Tải A–B là 760 kg/5,4 m³; B–C là 700 kg/4,5 m³; số kiện mỗi điểm đúng danh sách |
| Thêm G4 sau giờ chốt | Cảnh báo nhận muộn và vượt thể tích A–B; không cho xác nhận theo phương tiện hiện tại |
| Đổi sang xe có thể tích sử dụng thấp hơn kế hoạch | Tính lại mọi chặng; nếu vi phạm thì mất điều kiện sẵn sàng xuất, không giữ kết quả kiểm tra cũ |
| Dời giờ rời A muộn 20 phút | Chỉ ra B không hoàn tất xử lý trong cửa nhận; đánh dấu cần điều chỉnh phương án và đánh giá tiếp các điểm sau |
| Một kiện bị phân bổ vào hai chuyến xung đột | Chỉ một phân bổ được xác nhận; phương án còn lại nhận lý do xung đột rõ ràng |
| Quét lại kiện đã lên xe | Không tăng số kiện, khối lượng, thể tích hoặc tiền COD; nhật ký vẫn thể hiện lần quét và kết quả |
| Danh sách A có 22 kiện nhưng chỉ xác nhận 21 kiện | Chặn xác nhận đủ hàng; phải tìm kiện thiếu hoặc duyệt rút kiện và phát hành lại danh sách trước khi xuất theo quy trình |
| Đơn ba kiện chỉ có hai kiện thực xếp | Ghi nhận vận chuyển một phần theo kiện; kiện còn lại vẫn có trạng thái và phân bổ đúng, không tự hoàn tất toàn đơn |
| Sự kiện xếp ngoại tuyến đến sau sự kiện rời cổng | Giữ cả thời điểm phát sinh/nhận, đối chiếu chứng cứ và phiên bản; không tự ghi đè thời gian hoặc tự đếm thiếu/thừa |
| Kho quét theo danh sách đã bị thay thế | Phát hiện phiên bản cũ; không âm thầm nhận kiện đã bị rút hoặc bỏ sót kiện mới |
| Đổi kế hoạch sau khi chuyến đã chạy | Giữ nguyên chặng và giờ thực tế đã xảy ra; phần điều chỉnh mới có dấu vết và trách nhiệm bàn giao |
| Kiện tới C nhưng chưa giao người nhận, chưa thu COD | Chỉ ghi hoàn tất chặng/bàn giao nếu có bằng chứng; không ghi đã giao khách hoặc đã thu tiền |

Khi nghiệm thu thao tác đồng thời, cần thử hai điều phối viên cùng lấy phần năng lực cuối hoặc cùng phân bổ một kiện. Kết quả cuối phải tuân thủ giới hạn và duy nhất phân bổ xác nhận; cảnh báo trên màn hình cũ không đủ nếu cả hai lần lưu vẫn thành công và tạo quá tải.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Cộng G1 + G2 + G3 rồi kết luận xe vượt 1.000 kg | Nhầm tổng hàng xử lý với tải cùng hiện diện; có thể tăng chuyến không cần thiết hoặc bỏ sót tải phát sinh ở điểm giữa | Lập ma trận nhận–dỡ theo lượt ghé, tính từng chặng: A–B 760 kg, B–C 700 kg trong nhánh gốc |
| 2 | Chấp nhận G4 vì tải A–B chỉ tăng lên 960 kg | Chỉ kiểm tra khối lượng, bỏ qua 6,4 m³ vượt năng lực 6,0 m³ | Kiểm tra đồng thời khối lượng, thể tích, kích thước và điều kiện xếp; chuyển G4 hoặc đổi phương tiện rồi tính lại toàn tuyến |
| 3 | Xem hàng nối đến 20:10 là sẵn sàng cho chuyến 20:30 | Bỏ thời gian dỡ, phân loại và chuyển cửa; giữ chỗ cho hàng không thể đưa ra xếp kịp | Cộng 25 phút xử lý để được mốc sớm nhất 20:35, sau đó còn xét thời gian xếp; chọn chuyến sau hoặc phương án khả thi khác |
| 4 | Xóa một dòng kiện đã quét lên xe để báo cáo hết vượt tải | Nhầm sửa kế hoạch với thay đổi hiện vật; hàng vẫn chiếm tải nhưng mất khỏi bảng kê và chuỗi trách nhiệm | Xác nhận dỡ/rút bằng chứng cứ, cập nhật phân bổ và phiên bản bảng kê; đối soát lại hàng thực xếp trước khi cho xuất |
| 5 | Đồng bộ lại một lượt quét rồi tăng số kiện và COD lần nữa | Chỉ đếm số bản tin hoặc chỉ chống trùng theo mã sự kiện; cùng kiện có thể được quét lại bằng mã sự kiện mới | Xử lý gửi lại cùng mã an toàn, đồng thời kiểm tra trạng thái kiện–chuyến–lượt ghé; lưu lần quét nhưng không tăng tải hay COD nếu không có chuyển trạng thái hợp lệ |
| 6 | Từ chối mọi quét đến sau bản tin rời cổng, hoặc chấp nhận tất cả theo giờ thiết bị | Nhầm thứ tự nhận với thứ tự xảy ra, hoặc tin đồng hồ ngoại tuyến tuyệt đối; có thể đếm thiếu hay hợp thức hóa hàng ngoài danh sách | Giữ hai thời điểm, đối chiếu phiên bản và bằng chứng bàn giao; sự kiện thiếu căn cứ chuyển chờ xác minh, không tự sửa giờ cho khớp |
| 7 | Đóng chuyến tại C rồi tự ghi toàn đơn đã giao và toàn bộ COD đã thu | Gộp trạng thái trung chuyển, giao khách và thu tiền; dễ hoàn tất sai đơn giao một phần hoặc che lệch tiền | Chỉ hoàn tất chặng có chứng cứ; cập nhật lần giao theo bằng chứng giao hàng, số thu theo bảng kê COD và tách ngoại lệ chênh lệch tiền |

## Bài thực hành

Các bài độc lập, không cộng thay đổi của bài trước vào bài sau. Mọi số liệu là giả định học tập và giờ cùng UTC+7.

1. **Tính tải từng chặng.** Xe có năng lực 1.000 kg/6,0 m³. G1 nhận A, dỡ B: 12 kiện, 360 kg/2,4 m³; G2 nhận A, dỡ C: 10 kiện, 400 kg/3,0 m³; G3 nhận B, dỡ C: 6 kiện, **500 kg/2,8 m³**. Các điều kiện kích thước đã đạt. Yêu cầu: lập bảng tải khối lượng, thể tích, số kiện A–B và B–C; kết luận có chặng vượt không và giải thích tại sao chỉ nhìn tải tại A là chưa đủ.
2. **Thiếu kiện trước khi xuất.** Bảng kê A của CH-1508-01-v1 gồm G1 có 12 kiện đi B và G2 có 10 kiện đi C. Khi chốt xuất chỉ xác nhận 21 kiện riêng biệt, thiếu một kiện G2; chưa biết số đo riêng của kiện thiếu. Dịch vụ cho tách chuyến khi điều phối duyệt, nhưng chưa có quyết định duyệt. Yêu cầu: nêu kết quả yêu cầu “xác nhận đủ hàng”, viết hai nhánh chờ/tách chuyến, liệt kê dữ liệu cần bổ sung và đầu ra bảng kê, phân bổ, tải, trạng thái đơn/COD của từng nhánh. Không tự suy khối lượng kiện bằng cách chia đều cả nhóm.
3. **Quét trùng và sai thứ tự khi mất kết nối.** Tại A, bảng kê v1 có hiệu lực đến khi xe rời cổng lúc 20:31 và có kiện K-21. K-21 được xếp lúc 20:22; bản tin E-1 đến trung tâm lúc 20:40 rồi gửi lại cùng mã lúc 20:41. Một lần quét xác nhận lại E-2 có mã mới, xảy ra lúc 20:23, đến lúc 20:42; không có sự kiện dỡ giữa hai lần xếp. Bằng chứng bàn giao chốt trước khi rời cổng xác nhận K-21 trên xe, thời gian thiết bị đã được đối chiếu hợp lệ. Ngoài ra E-3 đến lúc 20:43 cho kiện K-X không có trong v1, chưa có bằng chứng hàng thực xếp. Yêu cầu: lập bảng kết quả cho bốn bản tin nhận, chỉ ra bản tin nào tăng tải, bản tin nào chỉ lưu nhật ký/chờ xử lý, và giải thích hai mốc thời gian không thay thế chứng cứ như thế nào.
4. **Thiết kế thay đổi lịch có kiểm soát.** Lịch mẫu tuyến A–B–C đang rời A lúc 20:30; bản mới có hiệu lực từ ngày mai, rời 21:00. Chuyến hôm nay đã phát hành v1 với giờ rời A kế hoạch là 20:30; xe chưa xuất phát. A–B 80 phút, xử lý B 20 phút, B–C 70 phút; B phải hoàn tất xử lý trong 21:30–22:20, C yêu cầu bắt đầu bàn giao trong 23:00–23:45. Xe và tải không đổi, không có thời gian chờ khác. Điều phối hỏi liệu có thể cho chuyến hôm nay theo giờ mới hay không. Yêu cầu: quyết định ảnh hưởng tự động của lịch mẫu; tính lịch hai phương án; viết bộ quy tắc phiên bản/thẩm quyền/thông báo khi muốn đổi riêng chuyến hôm nay, cùng ít nhất ba tiêu chí Given–When–Then để ngăn phát hành phương án không khả thi.

<details>
<summary>Đáp án gợi ý bài thực hành (1–4)</summary>

1. **A–B:** G1 + G2, 22 kiện, 760 kg/5,4 m³. **B–C:** G2 + G3, 16 kiện, 900 kg/5,8 m³. Không chặng nào vượt 1.000 kg/6,0 m³ theo dữ kiện này; tăng nhóm nhận tại B không mặc nhiên làm quá tải. Tải tại A không phản ánh lượng nhận thêm ở B. Kết luận mới là đạt hai giới hạn tổng; vẫn cần xác nhận điều kiện xếp và thời gian xử lý nếu chúng thay đổi.
2. Không được ghi đủ 22 khi chỉ có bằng chứng 21. **Nhánh chờ:** giữ kế hoạch 22 nhưng chưa đủ điều kiện xuất, tìm và xác nhận đúng kiện còn thiếu; nếu làm chậm phải tính lại cửa nhận. **Nhánh tách:** chỉ sau khi được duyệt mới rút kiện thiếu khỏi chuyến, giải phóng phân bổ của nó, phát hành bảng kê mới với 21 kiện tại A và cập nhật danh sách liên quan ở C; xác định nơi giữ kiện và phương án tiếp theo. Cần mã kiện, số đo riêng, liên kết đơn/vận đơn, cam kết, quy tắc tách và phân bổ COD để tính lại chính xác, không chia đều khối lượng nhóm. Cả hai nhánh đều cần đối soát thực xếp; chỉ phản ánh phần được vận chuyển, không tự đánh dấu toàn bộ đơn đã giao hoặc tiền đã thu. Nếu chưa xác định quy tắc COD thì ghi ngoại lệ cần xử lý, không sao chép toàn bộ COD sang từng phần.
3. **E-1 nhận lần đầu:** chấp nhận một lần xếp, tăng tải của K-21 đúng một lần sau đối chiếu; nhận muộn không tự làm nó thành xếp sau khi xe chạy. **E-1 gửi lại:** trả lại kết quả đã xử lý, không cộng lần hai. **E-2:** lưu lần quét mới với kết quả đã xác nhận trước đó, không tăng tải vì chưa có dỡ hợp lệ giữa hai lần. **E-3:** không xác nhận xếp và không tự cộng K-X vào tải đã xác nhận; lưu sự kiện cùng lý do ngoài danh sách, chuyển xác minh. Nếu sau đó phát hiện K-X thực sự trên xe thì phải ghi nhận sai lệch hàng ngoài bảng kê, kiểm tra năng lực thực và xử lý trách nhiệm, không bỏ qua hiện vật. Lưu cả giờ phát sinh lẫn giờ nhận, phiên bản, người/thiết bị và chứng cứ; chỉ mã sự kiện chưa đủ vì E-2 khác mã vẫn trùng xác nhận nghiệp vụ.
4. Lịch mới chỉ áp dụng từ ngày mai, không tự đổi chuyến hôm nay đã phát hành. **Phương án v1:** 20:30 → B 21:50 → rời B 22:10 → C 23:20, đạt các cửa nhận. **Phương án rời 21:00:** đến B 22:20, xử lý xong 22:40, đến C 23:50; vi phạm cả hạn hoàn tất ở B và hạn bắt đầu ở C. Không phát hành phương án này với ràng buộc hiện tại. Nếu cần đổi riêng, người có thẩm quyền phải chọn phương án khắc phục khả thi, tính lại cửa nhận/chuyến nối, lưu lý do và phiên bản mới, xác nhận các bên và thiết bị đã nhận thay đổi; không nhập tay ETA để che xung đột. Ba tiêu chí tối thiểu: (a) **Given** chuyến hôm nay đã phát hành, **When** lịch mẫu có hiệu lực ngày mai, **Then** v1 hôm nay giữ nguyên; (b) **Given** các cửa nhận trên, **When** đề nghị rời 21:00, **Then** nêu hai vi phạm và chặn phát hành như phương án hợp lệ; (c) **Given** có phương án thay thế đã kiểm chứng và duyệt, **When** phát hành v2, **Then** v1 hết hiệu lực, tải/lịch được kiểm tra lại và các điểm xếp nhận thông tin phiên bản mới. Không sửa giờ thực tế đã xảy ra nếu việc đổi được đề nghị sau lúc xe chạy.

</details>

## Câu hỏi tự kiểm tra

1. Một tuyến có hai chuyến cùng giờ có luôn là tạo trùng sai nghiệp vụ không? Cần phân biệt điều gì?
2. Tại sao nhận đủ hàng vào bảng kê chưa đủ để coi chuyến đã xuất phát?
3. Nếu xe quay lại cùng một kho hai lần, tại sao mã kho chưa đủ để xác định phân bổ kiện?
4. Vì sao không được coi kiện thiếu khối lượng là 0 hoặc dùng số đã làm tròn để bỏ qua phần vượt tải?
5. Chuyến tới kho cuối với hai trong ba kiện của một đơn có chứng minh đã giao khách hay đã thu COD không? Cần bằng chứng nào?
6. Sau một lần dỡ hợp lệ, quét xếp lại cùng kiện có nhất thiết là quét trùng phải bỏ qua không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra (1–6)</summary>

1. Không luôn sai; hai chuyến có thể là tăng cường có chủ đích. Phải có mã chuyến riêng, nguồn lực và năng lực riêng được kiểm chứng, lý do tạo cùng xác nhận của điều phối; cảnh báo trùng nhằm ngăn tạo nhầm chứ không cấm tăng chuyến hợp lệ.
2. Bảng kê chỉ là kế hoạch phải thực hiện. Cần đối soát kiện thực xếp, đáp ứng điều kiện xuất và bằng chứng xe thực sự rời điểm; đến giờ kế hoạch không chứng minh sự kiện đã xảy ra.
3. Mỗi lần ghé có thứ tự, thời điểm và quyền nhận/dỡ khác nhau. Dùng mã lượt ghé giúp biết kiện ở trên chặng nào, tránh dỡ nhầm lần hoặc tính sai tải khi xe ghé lại cùng kho.
4. Chưa biết không có nghĩa không chiếm tải; phải bổ sung số đo hoặc xử lý theo chính sách chặn/giữ chỗ rõ ràng. So sánh trên giá trị theo độ chính xác nghiệp vụ đã chốt trước khi làm tròn hiển thị để không hợp thức hóa phần vượt giới hạn.
5. Không. Đó chỉ là phần vận chuyển trung chuyển có chứng cứ theo từng kiện. Hoàn tất lần giao cần bằng chứng giao hàng phù hợp; số tiền đã thu cần nghiệp vụ thu và bảng kê COD, còn chênh lệch tiền phải được đối soát riêng.
6. Không nhất thiết. Dỡ rồi xếp lại có thể là chuỗi nghiệp vụ mới hợp lệ, khác với xác nhận lại khi kiện vẫn ở trên xe. Phải kiểm tra trạng thái, lượt ghé và chứng cứ dỡ trước khi quyết định tăng tải lại đúng một lần.

</details>

## Checklist nghiệm thu

- [ ] Mỗi chuyến có mã riêng, ngày khai thác, múi giờ và phiên bản tuyến/lịch rõ ràng; thay lịch mẫu không âm thầm sửa chuyến đã phát hành.
- [ ] Mỗi kiện được gắn đúng lượt ghé nhận–dỡ; không có hai phân bổ xác nhận xung đột cùng lúc.
- [ ] Lịch từng lượt ghé đã tính thời gian chạy, chờ và xử lý; kiểm tra đúng ý nghĩa giờ vào, bắt đầu hoặc hoàn tất của từng cửa nhận.
- [ ] Khối lượng, thể tích và số kiện được tính lại ở mọi chặng sau khi dỡ/nhận thêm; không cộng trùng vật chứa và kiện thành viên.
- [ ] Xe thực tế đáp ứng năng lực, kích thước, điều kiện tiếp cận và khoảng sử dụng nguồn lực; thay xe làm chạy lại kiểm tra tải.
- [ ] Dữ liệu số đo thiếu được phát hiện khác 0; số hiển thị làm tròn không làm mất vi phạm giới hạn.
- [ ] Bảng kê có phiên bản hiệu lực cho từng lượt ghé; thiết bị dùng bản cũ hoặc ngoại tuyến có cách phát hiện, đối chiếu và xử lý rõ ràng.
- [ ] Yêu cầu nhận sau giờ chốt có thẩm quyền và đánh giá lại tải/cửa nhận; duyệt nhận muộn không bỏ qua giới hạn phương tiện.
- [ ] Chỉ cho sẵn sàng xuất khi đối soát thực xếp đạt hoặc có điều chỉnh danh sách hợp lệ; xác nhận xuất phát có bằng chứng rời điểm.
- [ ] Quét gửi lại và quét mới trùng nghiệp vụ không tăng tải; sự kiện sai thứ tự lưu cả hai thời điểm và chỉ đổi trạng thái khi đủ căn cứ.
- [ ] Thiếu kiện, rút kiện đã xếp và chuyển tải có dấu vết hiện vật, phiên bản, quyết định và bên chịu trách nhiệm; hai thao tác đồng thời không làm vượt năng lực.
- [ ] Đóng chuyến dựa trên bàn giao và xử lý ngoại lệ; không tự hoàn tất đơn giao một phần, lần giao hay số COD khi chưa có chứng cứ tương ứng.

## Kết luận

Thiết lập chuyến tốt là đồng bộ được **tuyến khả thi, thời gian khả thi, phương tiện đủ điều kiện và danh sách kiện có thể thực hiện**. Điểm cốt lõi của phân tích nghiệp vụ là giữ đúng ranh giới giữa kế hoạch với bằng chứng, giữa tải toàn hành trình với tải từng chặng, và giữa kiện được vận chuyển với đơn đã giao hay tiền đã thu. Nhờ đó, khi hàng đến muộn, đổi xe, quét trùng hoặc mất kết nối, vận hành vẫn biết hàng ở đâu, phiên bản nào có hiệu lực và ai chịu trách nhiệm ở lần bàn giao tiếp theo.

## Tài liệu tham khảo

1. [UNECE — IMO/ILO/UNECE Code of Practice for Packing of Cargo Transport Units (CTU Code)](https://unece.org/transport): tra bộ quy tắc CTU về trách nhiệm trong chuỗi vận chuyển, kiểm tra đơn vị vận tải và nguyên tắc đóng/xếp hàng; dùng bổ trợ việc xác nhận phương án xếp thực tế, không suy ra một giới hạn tải chung cho mọi xe.
2. [GS1 — GS1 Logistic Label Guideline](https://www.gs1.org/standards): tra hướng dẫn nhãn logistics và SSCC để định danh đơn vị logistics khi xếp, dỡ và bàn giao; giúp phân biệt kiện thành viên với đơn vị gom được quét.
3. [GS1 — EPCIS and Core Business Vocabulary](https://www.gs1.org/standards/epcis): tra mô hình sự kiện truy vết, thời điểm sự kiện/thời điểm ghi nhận, địa điểm đọc và bước nghiệp vụ; dùng làm cơ sở trao đổi dữ liệu quét giữa kho và vận tải.

Các nguồn trên bổ trợ nguyên tắc xếp tải và truy vết, không quy định thay doanh nghiệp các giờ chốt, ngưỡng ngoại tuyến, quyền phê duyệt hay điều kiện đóng chuyến trong ví dụ. Những giá trị đó phải được đơn vị vận hành xác nhận trong đặc tả.
