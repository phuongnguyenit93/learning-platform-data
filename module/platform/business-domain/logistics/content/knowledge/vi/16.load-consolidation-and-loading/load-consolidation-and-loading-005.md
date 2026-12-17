# Xếp hàng theo thứ tự dỡ và khả năng bảo vệ kiện

> **Trọng tâm bài học:** Biến thứ tự điểm dỡ và đặc tính từng kiện thành phương án vị trí có thể kiểm chứng bằng bảng kê và nhật ký thao tác. **Nguyên tắc cốt lõi:** Chỉ tối ưu số lần dịch chuyển sau khi đã đáp ứng điều kiện bảo vệ và an toàn; quét xếp, dỡ khỏi xe và bên nhận chấp nhận phải là ba xác nhận riêng biệt.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, chặng vận chuyển và lần giao khi đối chiếu xếp tải.
- Lập phương án vùng xếp theo thứ tự dỡ, cửa tiếp cận và yêu cầu bảo vệ của từng kiện.
- Kiểm chứng tập kiện thực xếp và tải còn lại sau từng điểm bằng mã kiện duy nhất.
- Đặc tả cách xử lý quét trùng, sự kiện đến muộn, mất mạng và thay đổi tuyến sau khi xếp.
- Viết tiêu chí nghiệm thu liên kết vị trí, bằng chứng bàn giao, giao một phần và đối soát COD.

## 1. Xác định đúng đối tượng được xếp và được xác nhận

Trong gom chuyến, một phương án đủ tải trọng và thể tích vẫn có thể không dùng được: kiện giao ở điểm đầu bị chặn bởi hàng giao ở điểm cuối, kiện dễ vỡ bị đè, hoặc nhân viên phải dỡ tạm nhiều kiện nhưng không ghi nhận ai đang giữ chúng. Bài toán xếp tải cần trả lời đồng thời: **dỡ được đúng hàng tại từng điểm, bảo vệ được hàng còn lại và giải trình được mọi lần dịch chuyển, bàn giao**.

Bài học tập trung vào phân tích nghiệp vụ xếp hàng thông thường trên một chuyến có nhiều điểm dỡ. Các sơ đồ và con số là dữ liệu minh họa, không thay thế phương án tải, giới hạn phương tiện, quy định an toàn hoặc hướng dẫn bao gói đã được đơn vị vận hành phê duyệt.

Không nên dùng một trạng thái chung cho tất cả các đối tượng dưới đây.

| Đối tượng | Ý nghĩa trong xếp tải | Điều cần tránh |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán hoặc giao nhận; có thể được tách thành nhiều kiện và nhiều đợt giao | Xem việc xếp một kiện là đã xử lý xong cả đơn |
| Kiện hàng | Đơn vị vật lý có mã nhận diện, khối lượng, kích thước, tình trạng và yêu cầu bảo quản | Dùng tổng khối lượng đơn để suy ra vị trí của từng kiện |
| Vận đơn | Hồ sơ vận chuyển liên kết kiện, bên gửi, bên nhận và điều kiện dịch vụ | Mặc định mỗi vận đơn chỉ có một kiện hoặc chỉ đi một chặng |
| Chuyến/chặng vận chuyển | Phạm vi phương tiện và hành trình cụ thể mà kiện được xếp lên | Cho rằng kiện đã xếp ở chặng trước cũng đã xếp ở chặng sau |
| Điểm dỡ | Nơi đưa kiện ra khỏi phương tiện; có thể là kho trung chuyển hoặc điểm giao cuối | Ghi “đã giao khách” ngay khi dỡ tại kho trung chuyển |
| Lần giao | Một lần thực hiện giao cho người nhận, gắn kết quả thực tế và bằng chứng | Cộng số lần quét tại cửa xe thành số lần giao |
| Đơn vị gom hàng | Pallet, lồng, túi hoặc đơn vị chứa được dùng để thao tác nhiều kiện | Quét mã pallet nhưng không biết chính xác các kiện thành viên |

Một vận đơn gồm hai kiện có thể được xếp đủ nhưng chỉ giao thành công một kiện. Ngược lại, việc một kiện chưa được xếp không có nghĩa kiện đã thất lạc: nó có thể đang được giữ tại khu chờ do không đủ điều kiện bảo vệ.

Khi cho phép quét đơn vị gom hàng, danh sách kiện thành viên phải có phiên bản. Quét một pallet chỉ được thay cho quét từng kiện khi pallet còn nguyên, thành phần đã được xác nhận và quy trình cho phép. Khi tách pallet, hệ thống phải chuyển về theo dõi các kiện đã tách, không duy trì đồng thời hai cách đếm làm tăng giả số hàng trên xe.

## 2. Hai nhóm ràng buộc phải được giải cùng nhau

### 2.1. Khả năng tiếp cận theo thứ tự dỡ

Với xe chỉ dỡ qua cửa sau và không có điểm trung chuyển, nguyên tắc ban đầu thường là đưa hàng dỡ cuối vào sâu hơn, đưa hàng dỡ trước ra gần cửa hơn. Tuy nhiên, đây là cách tạo phương án, không phải quy tắc cho phép bỏ qua an toàn hoặc đặc tính kiện.

BA cần làm rõ:

- Điểm dỡ đã được chốt hay vẫn có thể đổi? Có điểm nào buộc đi trước theo cam kết nhận hàng không?
- Xe dùng cửa sau, cửa bên hay nhiều cửa? Mỗi điểm có thể sử dụng cửa nào?
- Thao tác dỡ bằng tay hay bằng thiết bị phù hợp tại điểm đến? Lối tiếp cận và kích thước cửa có đáp ứng không?
- Có được dịch chuyển kiện của điểm khác để lấy hàng không? Nếu có, ai được làm, đặt tạm ở đâu và ai chịu trách nhiệm?
- Hàng giao cùng một địa chỉ có phải bàn giao cho nhiều bộ phận hoặc theo nhiều khung nhận riêng không?

Một điểm đến trên bản đồ chưa chắc là một lượt dỡ thống nhất. Ví dụ, cổng kho chỉ nhận pallet và quầy cửa hàng chỉ nhận từng thùng có thể cần hai nhóm thao tác dù dùng chung địa chỉ.

### 2.2. Khả năng bảo vệ kiện và giữ ổn định tải

| Dữ liệu cần biết | Tác động tới phương án | Khi thiếu hoặc không tin cậy |
|---|---|---|
| Khối lượng, kích thước và bao bì thực tế | Kiểm tra khả năng chứa, thao tác và vị trí được phép | Đo/xác minh trước khi chốt nếu ảnh hưởng tính khả thi |
| Hướng đặt bắt buộc | Giới hạn tư thế đặt và cách tiếp cận khi dỡ | Không tự xoay để làm vừa chỗ |
| Cho phép chồng hay không; tải chồng đã được xác nhận | Xác định kiện nào có thể nằm dưới kiện khác | Không suy từ vẻ ngoài “thùng cứng” rằng được chịu tải |
| Nhạy với va đập, ẩm hoặc áp lực | Cần vùng, vật liệu bảo vệ hoặc phương thức xử lý phù hợp | Giữ chờ đánh giá nếu chưa có biện pháp hợp lệ |
| Tình trạng bao bì lúc xuất | Phân biệt hư hỏng sẵn có với bất thường phát sinh | Ghi nhận tình trạng và quyết định xử lý trước khi xếp |
| Phương án phân bố, chèn giữ đã được phê duyệt | Giữ tải ổn định khi xe di chuyển và sau từng lần dỡ | Không dùng sơ đồ thứ tự điểm thay cho kiểm tra an toàn |

Khối lượng lớn không đồng nghĩa có thể chịu chồng lớn. Hàng nhẹ cũng có thể cồng kềnh, dễ biến dạng hoặc dễ xê dịch. Không để việc cần giao sớm trở thành lý do chồng kiện nặng lên kiện yếu hoặc che mất lối thao tác cần thiết.

Các giới hạn của phương tiện, sàn, trục và thiết bị thao tác phải được kiểm tra theo phương án vận hành có thẩm quyền. Tổng khối lượng nhỏ hơn sức chở chưa đủ chứng minh phân bố tải hợp lệ. Sau khi dỡ một phần, phần tải còn lại cũng phải đáp ứng yêu cầu ổn định và bảo vệ.

### 2.3. Phân biệt điều kiện bắt buộc với mục tiêu tối ưu

**Điều kiện bắt buộc** quyết định phương án được phép thực hiện: hàng phù hợp phương tiện, không quá giới hạn, đúng hướng đặt, không vượt khả năng chịu chồng, có cách tiếp cận và chèn giữ hợp lệ, không xếp kiện đang bị giữ chờ xử lý.

**Mục tiêu tối ưu** chỉ dùng để chọn giữa các phương án đã hợp lệ: giảm số lần dịch chuyển, giảm thời gian dỡ, tăng sử dụng dung tích hoặc giữ các kiện cùng lượt bàn giao gần nhau.

Nếu không có phương án đáp ứng điều kiện bắt buộc, kết quả nghiệp vụ phải là một ngoại lệ rõ ràng, chẳng hạn giữ lại kiện, đổi phương tiện hoặc tách chuyến có phê duyệt. Không cho phép người dùng bấm “bỏ qua” mà không có quy trình, vai trò và lý do được quy định. Người phê duyệt cũng không được bỏ qua giới hạn an toàn bắt buộc.

## 3. Sản phẩm mẫu: chuyển tuyến dỡ thành phương án vị trí

### 3.1. Bộ đầu vào tối thiểu

Một phương án xếp tải cần liên kết tối thiểu:

1. Mã chuyến, chặng, phương tiện, điểm xuất và phiên bản tuyến.
2. Danh sách điểm dỡ theo thứ tự đã xác nhận.
3. Danh sách kiện dự kiến lên chặng, liên kết vận đơn và đơn hàng.
4. Dữ liệu vật lý, hướng đặt, khả năng chồng và yêu cầu bảo vệ của từng kiện.
5. Vị trí/vùng được phép sử dụng, cửa dỡ, thiết bị và giới hạn thao tác.
6. Kiện bị giữ, thiếu, hư hỏng hoặc đang chờ xác minh.
7. Quy tắc cho phép tách vận đơn, tách đơn vị gom và xuất thiếu so với kế hoạch.

Kế hoạch cần thể hiện không chỉ “kiện nào ở vùng nào” mà cả điều kiện tiếp cận. Hai kiện cùng vùng có thể cản nhau nếu một kiện nằm chắn cửa hoặc nằm trên kiện cần dỡ trước.

### 3.2. Ví dụ tuyến ba điểm

Giả sử chuyến `CX-05` đi từ kho `K0` tới ba điểm theo thứ tự `A → B → C`. Xe dỡ qua cửa sau. Sáu kiện sau là toàn bộ hàng dự kiến của ví dụ; dữ liệu tải chồng đã được xác nhận trong hồ sơ bao gói.

| Kiện | Vận đơn / đơn hàng | Điểm dỡ | Khối lượng | Thể tích | Yêu cầu bảo vệ chính |
|---|---|---|---:|---:|---|
| K-C01 | VD-C / DH-C | C | 80 kg | 0,60 m³ | Không đặt hàng lên trên; thao tác bằng thiết bị phù hợp |
| K-C02 | VD-C / DH-C | C | 12 kg | 0,15 m³ | Dễ vỡ, đặt đứng, không chịu chồng |
| K-B01 | VD-B / DH-B | B | 45 kg | 0,40 m³ | Giữ khô; chỉ đặt theo tư thế đã xác nhận |
| K-B02 | VD-B / DH-B | B | 20 kg | 0,30 m³ | Hàng dệt; tải chồng tối đa 30 kg |
| K-A01 | VD-A / DH-A | A | 55 kg | 0,35 m³ | Hàng khô; tải chồng tối đa 40 kg |
| K-A02 | VD-A / DH-A | A | 10 kg | 0,12 m³ | Đồ gốm đã đóng gói; đặt đứng, không chịu chồng |

Tổng hàng là **222 kg và 1,92 m³**. Giả sử giới hạn hàng còn được phép nhận của chuyến là 300 kg và 2,50 m³ thì danh sách vượt qua kiểm tra tổng sơ bộ, còn dư 78 kg và 0,58 m³. Số dư này không tự động trở thành năng lực nhận thêm: vẫn phải kiểm tra kích thước, cửa, vị trí, tải chồng, vật liệu bảo vệ, phân bố tải và điều kiện sau từng lần dỡ. Chỉ có thể chốt phương án khi các kiểm tra đó đạt.

Sơ đồ nguyên tắc theo chiều dài xe, không theo tỷ lệ:

```text
ĐẦU XE                                                    CỬA SAU
┌─────────────────┬─────────────────┬─────────────────────────┐
│ Vùng dỡ tại C   │ Vùng dỡ tại B   │ Vùng dỡ tại A           │
│ K-C01, K-C02    │ K-B01, K-B02    │ K-A01, K-A02            │
└─────────────────┴─────────────────┴─────────────────────────┘
              Hướng tiếp cận từ cửa sau: A rồi B rồi C
```

Sơ đồ chỉ thể hiện quan hệ tiếp cận. Nó không có nghĩa xếp hai kiện trong cùng ô chồng lên nhau. `K-C02` không được đặt dưới `K-C01`; `K-B01` nặng 45 kg cũng không được đặt lên `K-B02` có giới hạn tải chồng 30 kg. Các kiện không chịu chồng cần vị trí và biện pháp bảo vệ phù hợp trong vùng của mình.

Trình tự thao tác dự kiến là hoàn tất vùng C trước, tiếp đến B, cuối cùng A, nếu phương án chi tiết đã được kiểm tra cho phép. Tại A, phải lấy được cả hai kiện của A mà không đưa kiện C xuống nền điểm A. Sau khi dỡ A, nhân viên kiểm tra lại phần hàng B và C theo quy trình trước khi tiếp tục chặng.

**Bộ đầu ra hoàn chỉnh cho nhánh bình thường.** Giả sử vai trò vận hành có thẩm quyền đã xác nhận các kiểm tra vật lý, thiết bị, bảo vệ và ổn định tại từng mốc trong hồ sơ `BB-CX05-03`; tuyến và phương án dùng phiên bản 3. Trong nhánh này, A, B, C là điểm giao cuối và người nhận đều chấp nhận đủ hai kiện của mình. Bảng dưới là đặc tả đầu ra để kho, vận chuyển và hệ thống cùng đối chiếu, không phải bản vẽ kỹ thuật xếp tải:

| Mốc / hồ sơ | Kết quả phải ghi nhận |
|---|---|
| Phương án vị trí v3 | Vùng C: `K-C01 → ZONE-C-01`, `K-C02 → ZONE-C-02`; vùng B: `K-B01 → ZONE-B-01`, `K-B02 → ZONE-B-02`; vùng A: `K-A01 → ZONE-A-01`, `K-A02 → ZONE-A-02`. Mỗi vị trí chứa một kiện, không chồng các kiện trong ví dụ này |
| Bảng kê xuất K0 | Đúng sáu mã kiện trên, 222 kg, 1,92 m³; từng kiện có xác nhận xếp và kiểm tra điều kiện đạt. Kho giao, bên vận chuyển nhận theo bảng kê gắn v3; không dùng số lượt quét làm số kiện |
| Dỡ và bàn giao tại A | Nhật ký dỡ hai kiện A; bằng chứng giao hàng xác nhận nhận đủ `K-A01`, `K-A02` trong lần giao tại A. Trên xe còn bốn kiện B/C, 157 kg, 1,45 m³; kiểm tra lại tải còn lại trước khi đi tiếp |
| Dỡ và bàn giao tại B | Nhật ký dỡ hai kiện B và bằng chứng nhận đủ. Trên xe còn `K-C01`, `K-C02`, 92 kg, 0,75 m³; kiểm tra lại tải còn lại trước chặng tiếp theo |
| Dỡ và bàn giao tại C | Nhật ký dỡ hai kiện C và bằng chứng nhận đủ. Đối chiếu cuối chặng: không còn kiện của danh sách này trên xe; sáu kiện có nơi nhận và trách nhiệm rõ ràng, không còn ngoại lệ dòng hàng |

Nhánh này chưa cung cấp dữ liệu thu/nộp COD, vì vậy kết quả giao đủ không tự làm trạng thái tiền thành “đã đối soát”. Nhánh giao một phần có COD được tách riêng tại mục 6.6.

Ba lựa chọn thiết kế cần giải thích được khi duyệt sản phẩm:

1. **Tách vùng theo điểm dỡ nhưng xác nhận theo kiện:** giảm cản lối, đồng thời vẫn ghi nhận chính xác nếu một trong hai kiện cùng vận đơn bị giữ hoặc từ chối.
2. **Giữ phiên bản phương án và vị trí riêng:** mã vùng không chứng minh khả năng bảo vệ; hồ sơ kiểm tra gắn v3 cho biết phương án nào đã được xác nhận, tránh đổi tuyến nhưng dùng bằng chứng cũ.
3. **Đối chiếu tập còn lại tại mỗi điểm:** các tổng 157 kg và 92 kg hỗ trợ kiểm đếm, còn danh sách mã kiện và kiểm tra vận hành mới xác nhận đúng hàng, đúng trách nhiệm và điều kiện tiếp tục di chuyển.

### 3.3. Khi thứ tự dỡ và bảo vệ xung đột

Ví dụ vùng gần cửa không còn vị trí hợp lệ cho `K-A02`. Không được giải quyết bằng cách đặt nó dưới `K-A01` chỉ vì cả hai cùng dỡ tại A. Các phương án cần xem xét gồm:

- Điều chỉnh các vị trí trong phương án, nhưng vẫn bảo đảm tiếp cận, tải chồng và ổn định.
- Sử dụng vùng hoặc cửa khác nếu phương tiện và điểm dỡ thực sự hỗ trợ.
- Dùng phương án bảo vệ bổ sung đã được chấp thuận và kiểm tra lại dung tích hữu dụng.
- Tách chuyến hoặc giữ lại kiện theo điều kiện dịch vụ và thẩm quyền được quy định.
- Đổi thứ tự tuyến khi các cam kết nhận hàng cho phép, rồi lập lại phương án thay vì chỉ sửa số thứ tự trên màn hình.

BA cần ghi rõ ai chọn phương án, các kiểm tra phải chạy lại và ảnh hưởng đến cam kết khách hàng. Không mặc định lái xe được tự đổi tuyến hay nhân viên kho được tự quyết định giao thiếu.

## 4. Quy trình từ kế hoạch đến bàn giao

| Bước | Hành động nghiệp vụ | Bằng chứng/kết quả phải giữ |
|---|---|---|
| Chốt danh sách dự kiến | Đối chiếu kiện sẵn sàng với tuyến, vận đơn và điều kiện xếp | Phiên bản kế hoạch, danh sách kiện và ngoại lệ |
| Kiểm tra trước xếp | Kiểm tra mã, tình trạng, hướng đặt và yêu cầu bảo vệ | Người kiểm tra, kết quả, ảnh hoặc biên bản khi quy trình yêu cầu |
| Đưa vào vị trí | Xếp thực tế và quét xác nhận theo trình tự được phép | Mã kiện, chuyến/chặng, vị trí, người thao tác, thời điểm |
| Đối chiếu trước xuất | So sánh tập kiện thực tế với tập kiện dự kiến hợp lệ | Kiện thiếu, thừa, sai vị trí, bị giữ và quyết định xử lý |
| Bàn giao xuất kho | Xác nhận trách nhiệm giữa kho và bên vận chuyển | Bảng kê thực xếp, người giao/nhận, tình trạng và chốt phiên bản |
| Dỡ tại điểm | Quét kiện đúng điểm và kiểm tra tình trạng khi ra khỏi xe | Kiện dỡ, người thao tác, nơi giữ, bất thường |
| Bàn giao tại điểm | Kho nhận xác nhận hoặc thực hiện lần giao cho khách | Biên bản nhận kho hoặc bằng chứng giao hàng tương ứng |
| Đối chiếu cuối chặng | Xác định đã dỡ ở đâu, còn trên xe gì, hàng nhận lại/hàng hoàn gì | Chênh lệch, trách nhiệm đang giữ và việc cần xử lý |

Quét trước cửa xe để kiểm đếm không đủ chứng minh kiện đã ở đúng vị trí. Quy trình phải quy định thời điểm quét nào xác nhận “đã xếp”, ai chịu trách nhiệm và có cần bước đối chiếu vị trí hay không. Nếu tách quét kiểm đếm và quét xếp, phải dùng hai loại sự kiện có ý nghĩa khác nhau.

Cũng cần phân biệt ba lần xác nhận:

- **Xếp lên xe:** kiện thuộc tập hàng thực tế trên một chặng.
- **Dỡ khỏi xe:** kiện đã ra khỏi phương tiện ở địa điểm xác định; có thể vẫn đang chờ bàn giao.
- **Bên nhận chấp nhận:** trách nhiệm được chuyển theo điều kiện bàn giao và có bằng chứng thích hợp.

Chỉ xác nhận bước cuối khi đủ điều kiện. Đưa kiện xuống cửa hàng nhưng khách chưa nhận không phải bằng chứng giao thành công.

## 5. Trạng thái và nhật ký cần phản ánh chuyển động thực tế

### 5.1. Không gộp mọi trạng thái vào một cột

Nên tách ít nhất các chiều thông tin sau:

| Chiều theo dõi | Ví dụ giá trị | Lý do tách |
|---|---|---|
| Thực hiện xếp trên chặng | Dự kiến, đã xếp, đã rút khỏi xe | Kế hoạch có thể thay đổi trước khi xuất |
| Nơi giữ và trách nhiệm | Kho xuất, trên xe CX-05, chờ nhận tại A, kho nhận | Dỡ ra không đồng nghĩa bên nhận đã chấp nhận |
| Tình trạng kiện | Bình thường, bao bì bất thường, cần kiểm tra | Kiện vẫn có thể ở trên xe nhưng đang bị giữ xử lý |
| Kết quả lần giao | Chưa thực hiện, giao đủ, giao một phần, không giao được | Không suy kết quả từ số lần quét mã |
| Đối soát tiền thu hộ | Chưa phát sinh, chờ nộp, khớp, lệch | Dỡ/giao hàng và nộp tiền là các sự kiện khác nhau |

Chuyển trạng thái minh họa cho một kiện trên một chặng:

```mermaid
flowchart TD
    A["Dự kiến xếp"] -->|Kiểm tra đạt và xác nhận xếp| B["Đã xếp"]
    B -->|Rút trước xuất và ghi nơi trả| C["Đã rút khỏi xe"]
    B -->|Đối chiếu và bàn giao xuất đạt| D["Chuyến đã xuất, kiện còn trên xe"]
    D -->|Xác nhận dỡ đúng điểm| E["Đã dỡ, chờ bàn giao"]
    E -->|Bên nhận xác nhận| F["Đã bàn giao"]
    E -->|Bên nhận từ chối| G["Chờ phương án xử lý và xác định người giữ"]
    G -->|Cho phép nhận lại và kiểm tra tải đạt| H["Nhận lại lên xe, ghi vị trí mới"]
    H --> D
```

Không dùng nhánh “đã rút khỏi xe” để xóa dấu vết đã từng xếp. Sau khi chuyến xuất, việc đổi vị trí, dỡ tạm hoặc nhận lại hàng phải có loại sự kiện và quy trình tương ứng. Khi một kiện bị từ chối được đưa trở lại xe, phải ghi nhận việc nhận lại và kiểm tra lại phương án tải còn lại.

### 5.2. Dữ liệu sự kiện tối thiểu

Nhật ký quét nên đủ để trả lời “kiện nào, ai làm, ở đâu, trên chặng nào, theo kế hoạch nào và bằng chứng gì”. Một bản ghi minh họa:

```json
{
  "eventId": "EV-CX05-018",
  "packageId": "K-A02",
  "tripId": "CX-05",
  "legId": "K0-A",
  "planVersion": 3,
  "action": "LOAD_CONFIRMED",
  "positionId": "ZONE-A-02",
  "locationId": "K0",
  "actorId": "NV-07",
  "deviceId": "D-03",
  "deviceSequence": 118,
  "occurredAt": "2026-05-12T08:10:00+07:00",
  "receivedAt": "2026-05-12T08:10:02+07:00",
  "evidenceRefs": ["BB-CX05-03"]
}
```

Các mã và thời điểm trên là giả định học tập. Hệ thống cần giữ cả thời điểm thao tác và thời điểm máy chủ nhận, vì thiết bị có thể mất mạng. Không dùng thứ tự gói tin tới máy chủ để kết luận chắc chắn thứ tự hàng di chuyển.

`eventId` nhận diện lần gửi nghiệp vụ, còn bộ kiện/chặng/loại hành động và lịch sử hợp lệ giúp phát hiện lặp nghiệp vụ. Hai lần gửi khác mã sự kiện vẫn có thể là hai lần quét cùng một hành động thực tế. Ngược lại, cùng một kiện được xếp ở hai chặng khác nhau là hai nghiệp vụ hợp lệ, không phải trùng.

Nếu phải sửa sai, giữ sự kiện gốc và bổ sung sự kiện điều chỉnh có tham chiếu, lý do và người có quyền. Không sửa âm thầm lịch sử làm mất bằng chứng bàn giao.

## 6. Các ngoại lệ BA phải làm rõ

### 6.1. Quét trùng

- Gửi lại cùng `eventId` sau khi mất kết nối phải trả về kết quả đã xử lý, không cộng thêm khối lượng hay số kiện.
- Quét lại `K-A02` bằng một sự kiện mới khi kiện đã được xác nhận xếp trên cùng chặng phải hiển thị trạng thái hiện có và hướng dẫn phù hợp. Không tạo bản sao kiện trên xe.
- Nếu nhân viên thực sự đổi vị trí, phải thực hiện thao tác đổi vị trí với vị trí cũ/mới, không lợi dụng quét trùng để ghi đè vị trí.
- Tổng kiện thực xếp được tính theo tập kiện có hiệu lực trên chặng, không tính bằng số dòng quét.

### 6.2. Cập nhật sai thứ tự

Máy chủ nhận xác nhận dỡ trước xác nhận xếp không nhất thiết chứng minh kiện chưa được xếp: bản ghi xếp có thể còn nằm trên thiết bị mất mạng. Tuy vậy, hệ thống cũng không được tự tạo một lần xếp để hợp thức hóa lần dỡ.

Cần giữ sự kiện đang chờ đối chiếu, kiểm tra quan hệ phụ thuộc, chặng, địa điểm, phiên bản và bằng chứng. Khi dữ liệu xếp đến muộn và chuỗi nghiệp vụ hợp lệ, hệ thống có thể đối chiếu lại theo quy tắc đã thống nhất. Nếu vẫn mâu thuẫn, chuyển ngoại lệ cho người có trách nhiệm; không hạ trạng thái từ “đã bàn giao” về “đã xếp” chỉ vì sự kiện xếp tới sau.

### 6.3. Mất kết nối khi đang xếp

Thiết bị phải phân biệt **đã lưu trên máy** với **đã được hệ thống chấp nhận**. Cần quy định:

- Những thao tác nào được tiếp tục khi mất mạng và dữ liệu nào phải có sẵn.
- Có được xuất xe khi chưa đồng bộ đủ hay không. Nếu có, dùng quy trình dự phòng và bằng chứng được duyệt, không mặc định bỏ qua đối chiếu.
- Cách xử lý khi thiết bị đang dùng phiên bản 2 nhưng kế hoạch đã đổi sang phiên bản 3.
- Ai giải quyết khi hai thiết bị cùng nhận một kiện cho hai chuyến khác nhau.
- Cách hiển thị số sự kiện chờ gửi, bị từ chối và cần xử lý sau đồng bộ.

Mất mạng không làm mất quyền sở hữu thực tế của kiện. Bảng kê dự phòng cần đủ để biết kiện đang ở xe nào và ai đã nhận trách nhiệm; sau đó đối chiếu với nhật ký, không nhập lại như một lô hàng mới.

### 6.4. Đổi thứ tự điểm dỡ sau khi đã xếp

Giả sử tuyến đổi thành `B → A → C` trong khi hàng A đang chắn hàng B. Hệ thống cần cảnh báo tác động tới tiếp cận và yêu cầu đánh giá lại phương án. Nếu phải xếp lại:

1. Giữ phiên bản kế hoạch cũ và lý do thay đổi.
2. Tạo phương án mới với các kiện, vị trí và thứ tự đã cập nhật.
3. Ghi nhận những kiện thực sự được dịch chuyển; kiểm tra tình trạng khi cần.
4. Đối chiếu thực tế, chèn giữ và bàn giao lại theo quy trình trước khi tiếp tục.

Không chỉ sửa tuyến trên ứng dụng rồi tiếp tục dùng bảng kê vị trí cũ.

### 6.5. Dỡ tạm để tiếp cận kiện khác

Dỡ tạm khác với dỡ giao. Nếu nghiệp vụ cho phép dỡ tạm, cần có vị trí tạm hợp lệ, người quản giữ, kiện liên quan và xác nhận đưa lại lên xe. Không phát sinh bằng chứng giao khách hoặc hoàn tất điểm dỡ từ một thao tác dỡ tạm. Nếu địa điểm không bảo đảm bảo vệ hàng hoặc không có quy trình, phải dùng phương án khác.

### 6.6. Giao một phần và tiền thu hộ

Xét riêng một biến thể của ví dụ: tại A, người nhận chỉ chấp nhận `K-A01`, từ chối `K-A02` vì bao bì bất thường. Không kết luận ngay đơn vị nào gây hỏng; cần đối chiếu tình trạng trước xếp, khi dỡ và bằng chứng bàn giao.

Giả sử chính sách của vận đơn `VD-A` **cho phép giao một phần và đã phân bổ tiền thu hộ theo kiện**: `K-A01` là 400.000 đồng, `K-A02` là 250.000 đồng. Khi đó:

- Bằng chứng giao hàng phải thể hiện rõ kiện được nhận và kiện bị từ chối, kèm lý do, người xác nhận và bằng chứng theo quy trình.
- Lần giao có kết quả “giao một phần”; không đánh dấu cả `VD-A` hoặc `DH-A` là giao đủ.
- Số phải thu của phần được nhận là 400.000 đồng. Phần 250.000 đồng của kiện chưa giao không được coi là đã thu hay thiếu quỹ của nhân viên.
- Nếu ghi nhận thực thu 350.000 đồng thì đang có chênh lệch thiếu 50.000 đồng so với phần được nhận. Cần mở ngoại lệ và xử lý theo thẩm quyền, không tự giảm nghĩa vụ thu để làm khớp.
- Tiền đã thu từ khách và tiền đã nộp/được xác nhận trong bảng kê thu hộ là hai mốc khác nhau. Chỉ kết luận đối soát xong khi khớp các mốc cần thiết.
- Với `K-A02`, phải xác nhận ai đang giữ và phương án nhận lại/hoàn hàng. Nếu đưa lại lên xe, tạo sự kiện nhận lại, kiểm tra vị trí bảo vệ và cập nhật tập kiện còn trên xe.

Các khoản thu khác, nếu có, phải theo thỏa thuận đã xác nhận. Nếu chưa có chính sách giao một phần hoặc chưa có phân bổ COD, không tự chia theo số kiện, khối lượng hay thể tích. Đây là điều kiện phải làm rõ trước khi thiết kế tự động kết luận số phải thu.

## 7. Đặc tả quy tắc để vận hành và hệ thống cùng kiểm tra được

| Mã | Quy tắc cần thống nhất | Dấu hiệu đạt |
|---|---|---|
| XT-01 | Mỗi kiện chỉ có một vị trí xếp có hiệu lực trên cùng chặng tại một thời điểm | Quét lại không tạo thêm kiện; đổi vị trí có lịch sử |
| XT-02 | Chỉ xác nhận xếp kiện thuộc kế hoạch hiện hành hoặc quy trình bổ sung được phê duyệt | Kiện sai chuyến không làm tăng số kiện thực xếp hợp lệ |
| XT-03 | Vị trí phải thỏa yêu cầu bảo vệ và tiếp cận | Không cho xác nhận phương án chồng 45 kg lên kiện chỉ chịu 30 kg |
| XT-04 | Mọi thay đổi tuyến ảnh hưởng tiếp cận phải được đánh giá lại | Phiên bản tuyến và phương án vị trí không lệch âm thầm |
| XT-05 | Tập thực xếp phải được đối chiếu trước bàn giao xuất | Thiếu/thừa có danh sách, lý do và quyết định xử lý |
| XT-06 | Dỡ tạm, dỡ giao và bên nhận chấp nhận là các hành động khác nhau | Dỡ tạm không tạo kết quả giao thành công |
| XT-07 | Sự kiện gửi lại và sự kiện đến muộn không làm sai tập kiện hoặc lùi trạng thái trái nghiệp vụ | Đồng bộ nhiều lần cho cùng kết quả cuối hợp lệ |
| XT-08 | Giao một phần được xác nhận theo kiện và chính sách vận đơn | Bằng chứng giao và COD khớp phần thực nhận |
| XT-09 | Kiện nhận lại phải có nơi giữ và trách nhiệm rõ ràng | Không có kiện bị từ chối nhưng biến mất khỏi cả xe lẫn kho |

Không phải mọi kiểm tra đều tự động hóa được. Thuộc tính “kiện được chèn giữ đúng” có thể cần xác nhận của vai trò vận hành và bằng chứng theo quy trình. BA phải chỉ rõ phần nào hệ thống tính, phần nào người có năng lực xác nhận, và trường hợp nào bắt buộc giữ hàng để kiểm tra.

### Tiêu chí nghiệm thu theo tình huống

**Tình huống 1: Xếp đủ, không phát sinh ngoại lệ**

- Với kế hoạch hiện hành có sáu kiện trong ví dụ, khi cả sáu được xác nhận hợp lệ và đối chiếu đạt, bảng kê xuất có sáu mã kiện duy nhất, tổng 222 kg và 1,92 m³ theo dữ liệu đầu vào.
- Bảng kê liên kết đúng phương án vị trí và phiên bản tuyến; bước xác nhận bàn giao lưu người giao, người nhận và tình trạng theo quy trình.
- Tại A, người thao tác truy ra đúng `K-A01`, `K-A02`; việc dỡ chúng không tự xác nhận giao đủ nếu chưa có bên nhận chấp nhận.

**Tình huống 2: Quét lại sau gửi thất bại trên màn hình**

- Với `EV-CX05-018` đã được tiếp nhận nhưng thiết bị chưa nhận phản hồi, khi thiết bị gửi lại, hệ thống không thêm kiện hoặc thêm khối lượng.
- Khi dùng mã sự kiện khác quét lại cùng hành động xếp của `K-A02`, hệ thống vẫn giữ một vị trí có hiệu lực và thông báo kiện đã xếp.

**Tình huống 3: Kiện bị rút trước khi xuất**

- Khi `K-A02` được rút theo quy trình vì cần kiểm tra bao bì, nhật ký giữ cả lần xếp và lần rút; nơi giữ chuyển về vị trí kho xác định.
- Tập thực xếp còn năm kiện, 212 kg và 1,80 m³. Hệ thống nêu chênh lệch với kế hoạch sáu kiện.
- Chỉ được xuất thiếu sau quyết định đúng thẩm quyền và cập nhật hồ sơ liên quan; không tự ghi cả vận đơn A là đã lên xe đủ.

**Tình huống 4: Nhận sự kiện sai thứ tự**

- Khi xác nhận dỡ đến trước xác nhận xếp do mất mạng, hệ thống lưu dấu vết và đánh dấu chờ đối chiếu thay vì tự suy ra giao thành công.
- Khi dữ liệu phụ thuộc đến đủ, kết quả được xác định lại theo chuỗi hợp lệ. Sự kiện đến muộn không đưa kiện từ đã bàn giao trở lại trạng thái đã xếp.

**Tình huống 5: Giao một phần có lệch COD**

- Với chính sách và phân bổ ở mục 6.6, bằng chứng chỉ nhận `K-A01` làm phát sinh số phải thu 400.000 đồng, không phải 650.000 đồng.
- Thực thu 350.000 đồng làm mở ngoại lệ thiếu 50.000 đồng; trạng thái tiền không được “khớp”.
- `K-A02` có kết quả từ chối và người đang giữ; nếu nhận lại lên xe phải có xác nhận riêng. Lần giao và vận đơn không bị đánh dấu giao đủ.

Các tình huống trên là những nhánh kiểm thử độc lập. Không cộng dồn việc rút kiện trước xuất ở tình huống 3 với việc đem chính kiện đó giao trong tình huống 5.

## 8. Thông tin cần có trên màn hình và bảng kê

Màn hình xếp tải nên làm nổi bật vấn đề người thao tác cần xử lý ngay:

- Thứ tự điểm dỡ, cửa/vùng tiếp cận và phiên bản phương án đang dùng.
- Danh sách kiện của vùng được chọn; biểu tượng hướng đặt, không chồng và yêu cầu bảo vệ kèm diễn giải dễ hiểu.
- Trạng thái dự kiến/đã xếp/đã rút, vị trí hiện hành và tình trạng bất thường.
- Chênh lệch giữa kế hoạch và thực xếp theo mã kiện, không chỉ tổng số.
- Sự kiện đã lưu cục bộ, đã được chấp nhận, chờ đối chiếu hoặc bị từ chối.
- Thông tin người giao, người nhận và bước xác nhận còn thiếu để xuất chuyến.

Bảng kê dỡ cần nhóm theo điểm và kiện thực tế trên xe, cho phép phân biệt hàng giao, hàng chỉ dịch chuyển tạm và hàng nhận lại. Mã vận đơn giúp tra cứu hồ sơ nhưng không thay thế danh sách kiện, nhất là khi một vận đơn có nhiều kiện hoặc giao nhiều lần.

Việc thêm sơ đồ 3D, cảm biến hoặc thuật toán đề xuất vị trí chỉ có ích khi giảm được lỗi vận hành có thể kiểm chứng. Cần đo thời gian đối chiếu, số lần phải dời hàng, hư hỏng và truy vết, thay vì xem hình ảnh đẹp là bằng chứng phương án đúng.

## 9. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Xếp mọi kiện giao sớm gần cửa, kể cả đặt kiện nặng lên kiện yếu | Đồng nhất “thuận thứ tự dỡ” với “phương án hợp lệ”; có thể làm hỏng kiện dù lấy hàng nhanh | Kiểm tra bảo vệ trước tối ưu tiếp cận. Sai: đặt `K-B01` 45 kg lên `K-B02` chịu 30 kg → Đúng: chọn vị trí khác đã kiểm tra hoặc giữ chờ phương án hợp lệ |
| Duyệt xuất chỉ vì tổng 222 kg nhỏ hơn 300 kg | Bỏ qua kích thước, phân bố tải, khả năng chèn giữ và tình trạng sau dỡ một phần | Yêu cầu kết quả kiểm tra từng điều kiện bắt buộc, gắn hồ sơ xác nhận với phiên bản phương án; tổng tải chỉ là một kiểm tra sơ bộ |
| Đếm sáu lần quét là sáu kiện trên xe | Không phân biệt gửi lại, quét lặp nghiệp vụ và kiện duy nhất; bảng kê có thể thừa giả trong khi thiếu kiện thật | Đối chiếu tập mã kiện có hiệu lực theo chặng; cùng `eventId` trả kết quả cũ, khác mã nhưng lặp hành động thì không tăng tập kiện |
| Đánh dấu giao thành công ngay khi đưa kiện xuống nền điểm dỡ | Gộp dỡ, dỡ tạm và bên nhận chấp nhận; mất dấu trách nhiệm khi khách từ chối | Dùng sự kiện riêng, ghi nơi giữ/người giữ và chỉ kết luận giao khi đủ bằng chứng nhận. Sai: dỡ tạm → giao xong; Đúng: dỡ tạm → chờ đưa lại xe hoặc quyết định xử lý |
| Sự kiện xếp tới muộn ghi đè trạng thái đã bàn giao | Dùng thời điểm máy chủ nhận làm thứ tự nghiệp vụ; trạng thái bị lùi và nhật ký mâu thuẫn | Giữ thời điểm thao tác, nhận, quan hệ phụ thuộc và phiên bản; đưa mâu thuẫn vào hàng chờ đối chiếu, không tự tạo sự kiện thiếu hoặc xóa lịch sử |
| Đổi tuyến từ `A → B → C` sang `B → A → C` nhưng giữ nguyên bảng kê vị trí | Chỉ sửa dữ liệu điều phối, không đánh giá kiện A chắn kiện B; tăng dỡ tạm không kiểm soát | Tạo phiên bản mới, kiểm tra tiếp cận/bảo vệ, ghi kiện thực sự dịch chuyển và đối chiếu bàn giao lại trước tiếp tục |
| Dùng COD cả VD-A là 650.000 đồng để báo thiếu 300.000 đồng dù khách chỉ nhận K-A01 và trả 350.000 đồng | Bỏ qua phân bổ đã duyệt và phần thực nhận; nhầm khoản chưa phát sinh với thiếu thu | Với mục 6.6, phải thu 400.000 đồng nên thiếu thu 50.000 đồng; 250.000 đồng của kiện bị từ chối không phải tiền đã thu. Đối chiếu bước nộp tiền riêng |

## 10. Bài thực hành

Các bài dưới đây là bốn tình huống độc lập; không mang sự kiện hoặc kết quả tiền của bài này sang bài khác.

1. **Lập phương án vùng xếp cơ bản.** Chuyến `T-11` dỡ qua cửa sau theo tuyến `P → Q → R`. Bốn kiện là `P1` 15 kg và `P2` 5 kg tại P, `Q1` 20 kg tại Q, `R1` 30 kg tại R. `P2` dễ vỡ, đặt đứng và không chịu chồng; các kiện còn lại cũng được bố trí riêng, không chồng. Xe có ba vùng sâu/giữa/gần cửa, mỗi vùng đủ vị trí riêng cho số kiện tương ứng. Giả sử các kiểm tra phương tiện, kích thước, thiết bị và bảo vệ đã đạt cho cách bố trí này. **Đầu ra:** ánh xạ đủ bốn kiện vào vùng, trình tự xếp theo vùng, tập kiện và tổng khối lượng còn trên xe sau khi P nhận đủ; viết hai điều kiện nghiệm thu về tiếp cận và bảo vệ.

2. **Đối chiếu quét lặp và rút kiện.** Kế hoạch hiện hành của `T-12` có `H1` 10 kg, `H2` 8 kg, `H3` 6 kg. Các sự kiện đến đúng thứ tự: `E1` xác nhận xếp H1; gửi lại chính `E1`; `E2` quét lại hành động xếp H1 nhưng không đổi vị trí; `E3` xác nhận xếp H2; `E4` rút H2 trước xuất và trả về ô kho `HOLD-02`. Các kiểm tra khác đều đạt. **Đầu ra:** quyết định xử lý từng bản gửi, tập thực xếp cuối cùng và khối lượng, chênh lệch so với kế hoạch, nơi giữ H2 và điều kiện để quyết định xuất thiếu.

3. **Mất mạng, đến muộn và lệch phiên bản.** Với `T-13`, thiết bị ghi xếp `X1` lúc 08:02 theo phương án v4 đang có hiệu lực nhưng mất mạng. Lúc 08:05, v5 bỏ X1 khỏi danh sách chuyến; chưa có xác nhận rút kiện. Chuyến được ghi đã xuất lúc 08:10. Quy trình không cho xuất theo phương án cũ và chưa có phê duyệt bổ sung X1. Sự kiện dỡ X1 lúc 08:15 đến máy chủ lúc 08:16; bản ghi xếp mới đến lúc 08:25. Chưa có bằng chứng bên nhận chấp nhận. **Đầu ra:** mô tả kết quả xử lý tại 08:16 và 08:25, dữ liệu cần đối chiếu với kho/lái xe, cùng ba tiêu chí nghiệm thu ngăn hợp thức hóa xuất sai hoặc kết luận giao sai.

4. **Thiết kế tổng hợp khi đổi tuyến và giao một phần.** `T-14` đã xếp vùng sâu C, giữa B, gần cửa A cho tuyến `A → B → C`, rồi đổi thành `B → A → C` trước xuất. B có `B1` 40 kg và `B2` chịu tải chồng tối đa 25 kg; không được lấy việc đổi tuyến làm lý do đặt B1 lên B2. Sau khi phương án mới được kiểm tra, đối chiếu và phê duyệt hợp lệ, chuyến mới được xuất. Tại A, chính sách cho giao một phần với phân bổ COD đã duyệt: `A1` 300.000 đồng, `A2` 200.000 đồng. Khách nhận A1, từ chối A2 vì bao bì bất thường; A2 được nhân viên nhận lại lên xe theo quy trình. Thực thu khách 280.000 đồng, bảng kê nộp đã xác nhận 270.000 đồng. **Đầu ra:** liệt kê hồ sơ phải cập nhật khi đổi tuyến, kết quả từng kiện/lần giao, hai chênh lệch tiền ở hai công đoạn và viết bốn tiêu chí Given–When–Then bao phủ tiếp cận, bảo vệ, bằng chứng nhận lại và COD.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** R1 ở vùng sâu, Q1 ở vùng giữa, P1/P2 ở hai vị trí riêng gần cửa; xếp vùng R rồi Q rồi P theo phương án đã kiểm tra. Sau khi P nhận đủ, xe còn `{Q1, R1}`, tổng 50 kg, không còn hai kiện P trong tập trên xe. Hai điều kiện đạt: lấy được P1/P2 mà không dỡ tạm Q1/R1; P2 luôn đứng, không có kiện chồng lên và giữ biện pháp bảo vệ đã xác nhận. Chọn như vậy vì tiếp cận dỡ sớm không được làm mất yêu cầu bảo vệ.

2. **Bài 2:** E1 lần đầu thêm H1; gửi lại E1 trả kết quả cũ, không thêm; E2 được ghi nhận là quét lặp, cảnh báo đã xếp và không đổi vị trí; E3 thêm H2; E4 rút H2 và ghi người trả/người giữ tại HOLD-02. Cuối cùng tập thực xếp là `{H1}`, 10 kg, so với kế hoạch thiếu thực xếp H2 và H3; H2 đã xác định ở kho, còn H3 phải xác minh nơi giữ chứ không suy ra thất lạc. Không xóa E3 để làm đẹp bảng kê. Chỉ xuất thiếu khi có quyết định đúng thẩm quyền, hồ sơ và thông tin liên quan được cập nhật, kiểm tra tải còn lại đạt; vì chưa xếp đủ không tự cho phép bỏ hai kiện khỏi cam kết.

3. **Bài 3:** Lúc 08:16 lưu sự kiện dỡ vào diện chờ đối chiếu vì thiếu chuỗi xếp và có mâu thuẫn với v5; không tự tạo lần xếp hay kết luận đã giao. Lúc 08:25 bổ sung dấu vết xếp theo thời điểm thao tác: v4 hợp lệ tại 08:02, nhưng điều đó không tự hợp thức hóa xuất lúc 08:10 sau khi v5 đã bỏ X1. Cần đối chiếu bảng kê xuất, lịch sử v4/v5, người thay đổi kế hoạch, người đang giữ X1, vị trí xếp/dỡ, số thứ tự thiết bị và bằng chứng bàn giao. Ba tiêu chí: sự kiện xếp đến muộn không bị mất và không kéo lùi trạng thái hợp lệ; mâu thuẫn danh sách xuất v5 phải còn ngoại lệ cho tới khi người có trách nhiệm xử lý có dấu vết; không có bằng chứng nhận thì không có kết quả giao thành công. Giữ cả hai sự kiện vì lỗi phiên bản và việc hàng đã di chuyển là hai vấn đề khác nhau.

4. **Bài 4:** Giữ tuyến/phương án cũ, tạo phiên bản mới B–A–C, đánh giá cản lối A/B, cập nhật vị trí thực tế, nhật ký dịch chuyển, kiểm tra bảo vệ và bảng kê bàn giao mới. A1 được giao; A2 bị từ chối rồi nhận lại lên xe với vị trí/người giữ, tình trạng và bằng chứng riêng; lần giao là giao một phần. Phải thu phần nhận là 300.000 đồng, thiếu thu từ khách 20.000 đồng so với thực thu 280.000 đồng. Chênh thu–nộp là 10.000 đồng so với 270.000 đồng đã xác nhận nộp; khoản 200.000 đồng của A2 chưa giao không phải tiền đã thu. Không gộp hai chênh lệch thành một nguyên nhân hoặc tự sửa số phải thu. Bốn tiêu chí mẫu:
   - **Given** tuyến đã đổi nhưng vị trí A còn chắn B, **When** yêu cầu chốt xuất, **Then** chưa được chốt cho tới khi phương án mới và thực tế đã được đối chiếu hợp lệ; vì chỉ đổi thứ tự trên màn hình không làm hàng tự đổi chỗ.
   - **Given** B2 chỉ chịu 25 kg, **When** đề xuất chồng B1 40 kg lên B2, **Then** phương án bị chặn và phải chọn cách bố trí hợp lệ; vì mục tiêu tiếp cận không được vượt điều kiện bảo vệ.
   - **Given** khách từ chối A2, **When** nhận lại A2 lên xe, **Then** ghi sự kiện nhận lại, người giữ, vị trí mới và kiểm tra bảo vệ; bằng chứng nhận A1 không được coi là nhận cả A2.
   - **Given** chỉ A1 được nhận và các số tiền trên, **When** đối soát, **Then** hiển thị riêng phải thu 300.000, thực thu 280.000, đã nộp 270.000 đồng cùng hai ngoại lệ 20.000 và 10.000 đồng; chưa được đánh dấu khớp vì chưa giải quyết chênh lệch.

</details>

## 11. Câu hỏi tự kiểm tra

Dùng riêng dữ liệu chuyến `CX-05` ở mục 3.2. Hãy trả lời trước khi xem gợi ý:

1. Vì sao “tổng 222 kg nhỏ hơn 300 kg” chưa đủ để phê duyệt xuất xe?
2. Điều phối đổi tuyến thành `B → A → C` khi đã xếp xong. Những dữ liệu và bước xác nhận nào cần xem lại?
3. `K-B02` được quét xếp hai lần bằng hai sự kiện khác nhau. Có được dùng tổng số lượt quét để đếm hàng trên xe không?
4. Tại A, nhân viên đặt tạm `K-A02` xuống để lấy `K-A01`; khách chưa nhận kiện nào. Có được ghi hai kiện đã giao không?
5. Trong biến thể mục 6.6, khách chỉ nhận `K-A01`, thực trả 350.000 đồng. Cần giữ riêng những kết quả hàng và tiền nào?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. So sánh tổng khối lượng không thay thế kiểm tra kích thước và cửa, khả năng tiếp cận, tải chồng, tình trạng, phân bố/chèn giữ và phương án tải còn lại sau từng điểm dỡ. Cần kiểm tra cả tập hàng thực tế và trách nhiệm bàn giao; các xác nhận bổ sung trong sản phẩm mẫu mới làm nhánh đó đủ điều kiện, không phải riêng phép so 222 với 300.
2. Xem lại phiên bản tuyến, quan hệ chắn lối A/B, phương án vị trí, khả năng bảo vệ và các kiện cần dịch chuyển. Nếu phải xếp lại thì ghi nhận thao tác thực tế, đối chiếu và xác nhận lại theo quy trình; không chỉ đổi thứ tự điểm trên giao diện.
3. Không. Phải nhận diện lặp nghiệp vụ và đếm tập kiện có hiệu lực trên chặng. Cần phân biệt quét lại với một lần đổi vị trí có chủ đích.
4. Không. Dỡ tạm phải có kiểm soát và không phát sinh xác nhận giao. Kể cả dỡ đúng điểm, vẫn cần bằng chứng bên nhận chấp nhận theo quy trình.
5. Hàng: `K-A01` được nhận, `K-A02` bị từ chối, lần giao một phần và nơi giữ kiện bị từ chối. Tiền: phải thu phần được nhận 400.000 đồng, thực thu 350.000 đồng, lệch thiếu 50.000 đồng và trạng thái nộp/đối soát chưa được suy diễn là hoàn tất. Vì bằng chứng chỉ xác nhận phần thực nhận, còn thu từ khách và nộp tiền là hai công đoạn khác nhau.

</details>

## 12. Checklist nghiệm thu

- [ ] Danh sách xuất nhận diện từng kiện, liên kết đúng vận đơn/đơn hàng và chặng, không lấy số lượt quét làm số kiện.
- [ ] Tuyến, danh sách điểm dỡ, cửa sử dụng và phương án vị trí cùng phiên bản được chốt.
- [ ] Mỗi kiện có một vị trí hiệu lực; đơn vị gom nếu dùng có danh sách thành viên và quy tắc tách rõ ràng.
- [ ] Đã xác minh hướng đặt, tải chồng, tình trạng bao bì và yêu cầu bảo vệ; thiếu dữ liệu quan trọng thì giữ chờ xử lý.
- [ ] Vai trò có thẩm quyền đã kiểm tra khả năng tiếp cận, phân bố/chèn giữ và tải còn lại sau từng điểm dỡ, không chỉ tổng kg/m³.
- [ ] Bảng kê thực xếp nêu đích danh kiện thiếu/thừa/bị rút; xuất thiếu chỉ đi tiếp với quyết định và hồ sơ hợp lệ.
- [ ] Thử gửi lại cùng mã sự kiện và quét lặp khác mã cho kết quả một kiện, không tăng tải hoặc ghi đè vị trí âm thầm.
- [ ] Thử mất mạng, đến muộn và lệch phiên bản vẫn giữ dấu vết, không tự sinh sự kiện thiếu hoặc kéo lùi kết quả bàn giao hợp lệ.
- [ ] Đổi tuyến sau xếp kích hoạt đánh giá lại tiếp cận/bảo vệ, ghi thao tác dịch chuyển thực tế và đối chiếu lại trước tiếp tục.
- [ ] Dỡ tạm, dỡ giao, nhận lại và bên nhận chấp nhận có ý nghĩa riêng; mỗi kiện ngoài xe đều xác định được nơi giữ/người giữ.
- [ ] Giao một phần có bằng chứng theo kiện, chính sách vận đơn và phân bổ COD đã duyệt; từ chối một kiện không biến cả vận đơn thành giao đủ.
- [ ] Số phải thu, thực thu và xác nhận nộp tiền được đối chiếu riêng, có ngoại lệ và người xử lý khi lệch, không tự giảm số phải thu để làm khớp.

## 13. Tổng kết

Điểm cốt lõi của phân tích xếp tải là nối được **thứ tự tuyến, vị trí vật lý, đặc tính bảo vệ và chuỗi bằng chứng bàn giao**. Phương án tốt phải dùng được tại từng điểm dỡ, chịu được các tình huống cập nhật bất thường và không đánh đổi tính đúng của hàng, trách nhiệm hay tiền thu hộ để làm đẹp trạng thái chuyến.

## 14. Tài liệu tham khảo

1. [IMO/ILO/UNECE — CTU Code, Phụ lục 7: Packing and securing cargo into CTUs](https://unece.org/sites/default/files/2023-09/CTU_Code_English.pdf)
   - Tra cứu lập kế hoạch xếp, đặc tính kiện, khả năng dỡ và bảo vệ/giữ ổn định hàng trong đơn vị vận tải; dùng để xác định các điều kiện mà phương án nghiệp vụ phải được vận hành xác nhận.
2. [European Commission — Cargo securing for road transport: 2014 European best practices guidelines](https://op.europa.eu/en/publication-detail/-/publication/30c7c1dc-f26e-44af-bd4c-2434b43edd7e)
   - Tra cứu nguyên tắc phân bố và giữ hàng trên phương tiện đường bộ, làm cơ sở đặt yêu cầu kiểm tra tải thay vì chỉ so tổng khối lượng.
3. [ISO 780:2015 — Packaging: Graphical symbols for handling and storage of packages](https://www.iso.org/standard/59933.html)
   - Tra cứu phạm vi tiêu chuẩn ký hiệu chỉ dẫn thao tác và lưu giữ kiện; đối chiếu thuộc tính bao gói cần đưa vào phương án xếp. Trang ISO cung cấp thông tin tiêu chuẩn, bản toàn văn có thể cần quyền truy cập.

Các nguồn trên là tài liệu tham chiếu về xếp và bảo vệ hàng, không mặc nhiên là quy định pháp lý áp dụng cho mọi chuyến tại Việt Nam. Mã trạng thái, chính sách giao một phần và quy tắc COD trong bài là đặc tả minh họa cần được doanh nghiệp xác nhận; hướng dẫn này không thay thế người có năng lực phê duyệt phương án tải thực tế.
