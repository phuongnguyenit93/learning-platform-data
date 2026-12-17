# Thay đổi dữ liệu tuyến hoặc biểu phí mà vẫn xử lý được đơn đang chạy

> **Trọng tâm bài học:** Chọn phiên bản tuyến cho từng chặng của kiện và phiên bản biểu phí cho vận đơn theo đúng mốc nghiệp vụ, thay vì cập nhật đồng loạt mọi hồ sơ chưa kết thúc. **Nguyên tắc cốt lõi:** Chỉ thay đổi phần công việc còn được phép quyết định; giữ nguyên dấu vết bàn giao, bằng chứng giao hàng và tiền đã phát sinh để giải thích được từng lần điều chỉnh.

## Mục tiêu học tập

- Phân biệt mốc khóa biểu phí của vận đơn với mốc phân chặng của từng kiện, kể cả khi hai kiện cùng vận đơn dùng hai tuyến khác nhau.
- Thiết kế phạm vi, khoảng hiệu lực và dấu vết phê duyệt để phiên bản mới không viết lại cam kết cũ.
- Tính lại cước sau cân kiểm chứng bằng biểu phí đã khóa và tách chênh lệch cước khỏi tiền hàng COD.
- Xử lý quét trùng, dữ liệu ngoại tuyến và sự kiện sai thứ tự mà không lùi trạng thái hay ghi nhận tiền hai lần.
- Kiểm chứng một đợt chuyển đổi bằng quyết định phân chặng, nhật ký quét, bằng chứng giao hàng và bảng kê đối soát.

Một tuyến trung chuyển mới có thể giúp kiện chưa xuất kho đi nhanh hơn nhưng không làm kiện đã lên xe quay lại điểm đầu. Tương tự, biểu phí mới áp dụng cho đơn mới không đồng nghĩa mọi vận đơn chưa kết thúc đều được tính lại. Nếu hệ thống chỉ lưu một giá trị “tuyến hiện tại” hoặc “giá hiện tại”, việc cập nhật dữ liệu dùng chung có thể làm sai hướng chia chọn, sai tiền phải thu và mất dấu trách nhiệm giữa các điểm bàn giao.

Bài học này tập trung vào cách phân tích thay đổi tuyến và biểu phí trong vận hành logistics: xác định mốc áp dụng, bảo toàn quyết định đã thực hiện, xử lý dữ liệu đến muộn và nghiệm thu bằng nhật ký quét mã, bằng chứng giao hàng và bảng kê thu hộ. Các mặt hàng, mã điểm, thời gian và mức tiền dưới đây đều là giả định học tập cho hàng hóa thông thường, không phải chính sách của một doanh nghiệp cụ thể.

## 1. Không coi “đơn đang chạy” là một nhóm đồng nhất

Để xác định tác động của một thay đổi, cần biết đối tượng nào đang ở đâu, đã cam kết điều gì và ai đang chịu trách nhiệm.

| Đối tượng | Ý nghĩa trong bài | Điều cần giữ khi thay đổi dữ liệu nền |
|---|---|---|
| Đơn hàng | Giao dịch mua bán của người bán với người mua | Hàng hóa, giá trị hàng, cách phân bổ tiền hàng theo phần được giao |
| Kiện hàng | Đơn vị vật lý có mã để quét, chia chọn, xếp xe và bàn giao | Vị trí, người giữ, các chặng đã thực hiện và bằng chứng quét của chính kiện đó |
| Vận đơn | Hồ sơ dịch vụ vận chuyển liên kết người gửi, người nhận, dịch vụ và một hoặc nhiều kiện | Cam kết vận chuyển, bên trả cước, quy tắc tính cước và các phiên bản đã được lựa chọn |
| Lần giao | Một lần nhân viên thực hiện giao một phạm vi hàng cụ thể | Kiện được mang đi, kết quả từng kiện, bằng chứng giao và khoản thu của lần đó |

Một đơn hàng có thể được tách thành nhiều vận đơn. Trong ví dụ chính, một đơn hàng có một vận đơn chứa hai kiện. Hai kiện có thể đã đi hai chặng khác nhau dù màn hình tổng hợp vẫn hiển thị vận đơn “đang vận chuyển”. Không thể lấy trạng thái tổng hợp này làm điều kiện duy nhất để đổi tuyến.

Cần tách bốn loại thông tin:

- **Dữ liệu dùng chung có phiên bản:** tuyến, biểu phí, danh mục điểm đang hoạt động.
- **Quyết định gắn với giao dịch:** vận đơn dùng biểu phí nào, kiện được phân vào chặng nào, lý do chuyển tuyến.
- **Sự kiện và bằng chứng:** quét xuất kho, xác nhận nhận bàn giao, cân kiểm chứng, bằng chứng giao hàng.
- **Kết quả tổng hợp:** trạng thái vận đơn, cước dự kiến hoặc đã chốt, tổng COD đã thu và đã đối soát.

Thay đổi lớp thứ nhất không được âm thầm sửa ba lớp còn lại.

## 2. Xác định chính xác thứ gì đang được thay đổi

### 2.1. Tuyến không chỉ là một chuỗi tên kho

Một phiên bản tuyến cần thể hiện tối thiểu điểm xuất phát, điểm đích, các chặng được phép, dịch vụ, điều kiện áp dụng, mốc hiệu lực và đơn vị chịu trách nhiệm từng chặng. Nếu thay đổi ảnh hưởng đến thời gian cắt chuyến hoặc khả năng nhận hàng tại điểm trung gian, BA phải đưa các điều kiện đó vào đánh giá vận hành.

Ví dụ, đổi từ `A → B → C` sang `A → D → C` cần trả lời:

1. Những kiện nào vẫn còn ở A và chưa được chốt xuất chuyến?
2. Chuyến nào đã xếp hàng, đã bàn giao hoặc đã rời A nhưng chưa đồng bộ?
3. Điểm D đã sẵn sàng nhận đúng loại dịch vụ và khối lượng hàng chưa?
4. Kiện đang ở B tiếp tục đi C theo chặng hợp lệ nào?
5. Nếu một kiện không có đường đi hợp lệ, ai xử lý và kiện được giữ ở đâu?

Không được suy ra rằng xóa B khỏi tuyến mới cho phép xóa lịch sử nhận hàng ở B hoặc bỏ qua trách nhiệm của người đã ký nhận tại B.

### 2.2. Biểu phí không đồng nhất với tiền thu hộ

Cần tách ít nhất các khoản sau:

| Khoản | Cơ sở xác định | Có tự đổi theo biểu phí vận chuyển mới không? |
|---|---|---|
| Cước vận chuyển | Dịch vụ, phạm vi, trọng lượng tính cước, hợp đồng và phiên bản giá áp dụng | Chỉ khi đúng quy tắc áp dụng đã được phê duyệt |
| Phụ phí hợp lệ | Điều kiện phát sinh được thỏa thuận và bằng chứng liên quan | Không tự phát sinh chỉ vì đổi tuyến nội bộ |
| Tiền hàng thu hộ COD | Giá trị hàng được phép thu của phần giao thành công, theo thỏa thuận mua bán | Không |
| Phí dịch vụ COD | Quy tắc dịch vụ thu hộ, bên trả phí và điều kiện chốt | Không mặc nhiên dùng cùng phiên bản với cước chính |
| Tiền thực thu, tiền nộp và tiền chuyển trả | Phiếu thu, bằng chứng giao, bảng kê và giao dịch đối soát | Không phải giá tra cứu từ biểu phí |

“Đơn chưa đối soát” không có nghĩa doanh nghiệp được đổi giá đã cam kết. Ngược lại, khóa biểu phí không có nghĩa bỏ qua sai số trọng lượng được phát hiện bằng một lần cân hợp lệ. Phải phân biệt **đổi phiên bản giá** với **sửa đầu vào tính giá theo đúng phiên bản đã khóa**.

## 3. Thiết kế phiên bản và vòng đời thay đổi

Một bản thay đổi nên đi qua vòng đời rõ ràng:

```mermaid
flowchart LR
    N["Bản nháp"] --> K["Đã kiểm tra phạm vi và chuyển tiếp"]
    K --> P["Được phê duyệt"]
    P --> L["Đã lên lịch"]
    L --> S{"Kho và thiết bị sẵn sàng?"}
    S -->|Có, đến mốc hiệu lực| H["Có hiệu lực cho quyết định mới"]
    S -->|Chưa| D["Hoãn kích hoạt có người xử lý"]
    D --> K
    L -->|Hủy có phê duyệt trước hiệu lực| X["Lưu dấu vết hủy"]
    H --> G["Ngừng áp dụng cho lựa chọn mới"]
    G --> T["Giữ tham chiếu giao dịch và lịch sử"]
```

Bản bị hủy trước hiệu lực được giữ dấu vết hủy. Phiên bản đã được giao dịch tham chiếu phải còn tra cứu được sau khi ngừng áp dụng. Không chỉnh đè nội dung đã phê duyệt rồi giữ nguyên mã phiên bản.

### 3.1. Các trường dữ liệu cần phân tích

| Nhóm | Trường nghiệp vụ tiêu biểu | Mục đích |
|---|---|---|
| Nhận diện | Mã bộ tuyến hoặc biểu phí, mã phiên bản | Phân biệt đối tượng nghiệp vụ với lần thay đổi |
| Phạm vi | Hợp đồng, dịch vụ, vùng đi/đến, bên trả cước, loại tiền | Tránh lấy giá hoặc tuyến của nhóm khách khác |
| Hiệu lực | Bắt đầu, kết thúc, múi giờ | Xác định thời điểm nào được chọn phiên bản |
| Nội dung | Các chặng hợp lệ hoặc bảng giá, quy tắc làm tròn | Tái hiện được quyết định tại thời điểm phát sinh |
| Kiểm soát | Người đề nghị, người phê duyệt, lý do, thời điểm công bố | Bảo đảm thay đổi được cho phép và truy vết được |
| Tương thích | Năng lực điểm nhận, phiên bản máy quét tối thiểu nếu có, phụ thuộc khác | Tránh phát hành cấu hình mà kho hoặc giao nhận chưa dùng được |

Dùng khoảng hiệu lực có quy ước thống nhất, chẳng hạn `[bắt đầu, kết thúc)`: tính thời điểm bắt đầu nhưng không tính thời điểm kết thúc. Một sự kiện đúng 10:00 thuộc phiên bản bắt đầu lúc 10:00 nếu quy tắc lựa chọn của nghiệp vụ dùng mốc đó.

Không cho phép hai phiên bản cùng có hiệu lực trong cùng một khóa phạm vi mà không có quy tắc ưu tiên rõ ràng. Nếu hợp đồng riêng được ưu tiên hơn giá chung, thứ tự ưu tiên phải là quy tắc công khai trong đặc tả, không phụ thuộc thứ tự bản ghi được trả về.

### 3.2. Đừng gộp mọi loại phiên bản thành một số duy nhất

Một vận đơn có thể dùng biểu phí `F1` trong khi kiện mới xuất kho dùng tuyến `R2`. Đây không phải lỗi nếu hai quyết định có mốc áp dụng khác nhau. Cần lưu riêng:

- Phiên bản biểu phí được khóa cho vận đơn và căn cứ lựa chọn.
- Phiên bản tuyến cùng quyết định phân chặng cho từng kiện.
- Phiên bản quy tắc tổng hợp hoặc hợp đồng liên quan nếu cần để giải thích kết quả.

Nếu một thay đổi giá chỉ hợp lệ khi dịch vụ tại điểm D đã hoạt động, cần phát hành chúng theo một đợt thay đổi có điều kiện sẵn sàng. Không để giá mới được bán trong khi kho chưa thể nhận dịch vụ đó. Tuy nhiên, không ép tất cả phiên bản phải trùng số hoặc trùng ngày khi chúng độc lập về nghiệp vụ.

## 4. Chọn mốc áp dụng cho từng quyết định

Một yêu cầu như “áp dụng từ đầu tháng” chưa đủ để xây dựng hay nghiệm thu. BA phải ghi rõ áp dụng theo thời điểm tạo đơn, xác nhận đặt vận chuyển, nhận kiện, xuất chặng hay giao hàng.

Trong bài này, sử dụng bộ quy tắc giả định sau:

| Quyết định | Mốc quyết định | Cách áp dụng cho hồ sơ đang chạy |
|---|---|---|
| Chọn biểu phí cước chính | Xác nhận đặt vận chuyển thành công tại hệ thống trung tâm | Khóa mã biểu phí và đầu vào tính cước ban đầu trên vận đơn |
| Điều chỉnh trọng lượng | Lần cân kiểm chứng được chấp nhận | Tính lại bằng biểu phí đã khóa, giữ cả giá trước và sau điều chỉnh |
| Chọn tuyến cho chặng chưa xuất | Quyết định phân chặng được chấp nhận khi kiện còn ở điểm xuất | Dùng tuyến đang có hiệu lực và phù hợp với vị trí thực tế |
| Đổi quyết định phân chặng chưa thực hiện | Trước khi chốt bàn giao/xuất chuyến | Chỉ đổi có kiểm tra trạng thái, quyền xử lý và dấu vết quyết định cũ/mới |
| Chặng đã bàn giao hoặc đang đi | Bằng chứng bàn giao/xuất hợp lệ của chặng | Bảo toàn chặng đã thực hiện; lập quyết định mới cho phần tương lai nếu cần |
| Xác định COD phải thu trong lần giao | Phạm vi hàng được phép giao và kết quả được chấp nhận | Không lấy lại từ biểu phí cước mới |

Đây là chính sách của tình huống, không phải quy tắc phổ quát. Nếu doanh nghiệp khóa giá tại nhận kiện thay vì xác nhận đặt vận chuyển, phải đổi mốc trong cả đặc tả, dữ liệu lưu và bộ kiểm thử.

### 4.1. Ba thời điểm không được lẫn nhau

- **Thời điểm hiệu lực:** do người có thẩm quyền phê duyệt cho phiên bản.
- **Thời điểm nghiệp vụ xảy ra:** lúc giao dịch hoặc hành động vật lý thực sự diễn ra.
- **Thời điểm hệ thống nhận dữ liệu:** lúc sự kiện được gửi hoặc đồng bộ đến nơi xử lý.

Với biểu phí trong bài, mốc xác nhận đặt vận chuyển do trung tâm ghi nhận là mốc khóa. Máy quét không được tự gửi lại một giờ cũ để biến vận đơn mới thành vận đơn giá cũ.

Với một lần xuất kiện khi mất mạng, thời điểm quét được lưu cùng thiết bị, chuyến, người thao tác và bằng chứng bàn giao. Khi nhận muộn, hệ thống phải kiểm tra tính hợp lệ và quan hệ với các sự kiện khác trước khi công nhận. Không mặc định tin đồng hồ máy quét; cũng không mặc định coi thời điểm nhận muộn là thời điểm kiện rời kho.

### 4.2. Quyết định đã khóa phải giải thích được

Khi tra cứu cước, nên trả được “45.000 đồng theo F1, khóa lúc xác nhận, điều chỉnh trọng lượng có duyệt” thay vì chỉ “giá hiện tại: 45.000 đồng”. Khi tra tuyến, cần thấy cả lộ trình dự kiến hiện tại và lịch sử các chặng đã được giao trách nhiệm, không vẽ lại quá khứ theo tuyến mới.

## 5. Sản phẩm mẫu: đổi tuyến và giá cùng ngày

### 5.1. Dữ kiện

Ngày giả định **01/07/2028**, tất cả thời gian trong tình huống theo múi giờ Việt Nam `UTC+07:00`:

- Tuyến `R1`: `A → B → C`, dùng cho các quyết định mới trước 10:00.
- Tuyến `R2`: `A → D → C`, dùng cho các quyết định mới từ 10:00.
- Chặng `B → C` của các chuyến đã nhận theo R1 vẫn được cho phép hoàn tất; điểm B không ngừng vận hành.
- Biểu phí `F1`: 30.000 đồng cho 1 kg đầu, thêm 5.000 đồng cho mỗi kg tính cước tiếp theo.
- Biểu phí `F2`: 35.000 đồng cho 1 kg đầu, thêm 6.000 đồng cho mỗi kg tính cước tiếp theo; có hiệu lực cho xác nhận mới từ 10:00.
- Trọng lượng tính cước là tổng kg thực tế được chấp nhận của các kiện thuộc vận đơn, làm tròn lên kg nguyên một lần cho cả vận đơn; tối thiểu 1 kg. Tình huống bỏ qua thể tích và mọi phụ phí.
- Vận đơn `VD-701` được trung tâm xác nhận lúc 08:55, bên bán trả cước, có hai kiện `K1` và `K2`, mỗi kiện khai báo 1,2 kg.
- Tiền hàng COD của K1 là 300.000 đồng, của K2 là 200.000 đồng. Cho phép giao một phần và đã có quy tắc phân bổ tiền hàng theo kiện. Người nhận không phải trả cước vận chuyển trong ví dụ.

Cước tạm tính ban đầu:

```text
Tổng trọng lượng = 1,2 + 1,2 = 2,4 kg
Trọng lượng tính cước = làm tròn lên(2,4) = 3 kg
Cước theo F1 = 30.000 + (3 − 1) × 5.000 = 40.000 đồng
```

Không làm tròn riêng hai kiện thành 2 kg + 2 kg nếu quy tắc đã thống nhất là làm tròn một lần ở cấp vận đơn.

### 5.2. Diễn biến và cách xử lý

| Thời điểm | Diễn biến | Kết quả mong đợi |
|---|---|---|
| 08:55 | Xác nhận VD-701 | Khóa F1, cước tạm tính 40.000 đồng |
| 09:50 | K1 được bàn giao lên chuyến A–B theo R1; thiết bị mất mạng | Giữ bằng chứng xuất và trách nhiệm chuyến; chưa coi thiếu đồng bộ là kiện còn ở A |
| 10:00 | R2 và F2 bắt đầu hiệu lực | Chỉ ảnh hưởng các quyết định thuộc mốc áp dụng mới, không cập nhật hàng loạt mọi vận đơn mở |
| 10:05 | K2 còn ở A, chưa chốt chuyến; phân chặng mới | Có thể chọn A–D theo R2 sau kiểm tra điều kiện nhận hàng tại D |
| 10:15 | Nhận dữ liệu xuất K1 xảy ra lúc 09:50 | Kiểm tra bằng chứng rồi ghi nhận chặng A–B theo R1; không gán ngược sang A–D chỉ vì nhận sau 10:00 |
| 10:20 | Cân kiểm chứng K2 là 2,1 kg, thay cho khai báo 1,2 kg; điều chỉnh được duyệt | Cập nhật đầu vào được chấp nhận, tính lại theo F1, lưu lý do và bằng chứng |
| 10:30 | K1 được nhận tại B | Chấp nhận nhận chặng R1 hợp lệ, tiếp tục B–C theo phương án chuyển tiếp đã duyệt |

Sau điều chỉnh trọng lượng:

```text
Tổng trọng lượng = 1,2 + 2,1 = 3,3 kg
Trọng lượng tính cước = 4 kg
Cước điều chỉnh theo F1 = 30.000 + (4 − 1) × 5.000 = 45.000 đồng
Chênh lệch so với tạm tính = 5.000 đồng
```

Nếu lấy F2 chỉ vì lần cân xảy ra sau 10:00, hệ thống sẽ ra `35.000 + 3 × 6.000 = 53.000 đồng`. Đây là kết quả sai theo chính sách khóa giá của bài. Ngược lại, một vận đơn khác được xác nhận mới lúc 10:05, cùng trọng lượng tính cước 4 kg và cùng phạm vi áp dụng, sẽ dùng F2 và có cước 53.000 đồng.

VD-701 vẫn chỉ có một khoản cước ở cấp vận đơn theo quy tắc đã nêu. Việc hai kiện đi hai tuyến không tự tạo hai lần thu cước hoặc cho phép cộng thêm phí chuyển tuyến nội bộ.

### 5.3. Giao một phần và lệch tiền không được che bằng thay đổi giá

Trong một lần giao sau đó, giả sử K1 giao thành công, có bằng chứng hợp lệ và ghi nhận thu đủ 300.000 đồng; K2 chưa giao được. Khi đó:

- K1 có kết quả giao thành công; K2 giữ kết quả của chính nó.
- Vận đơn thể hiện giao một phần, không chuyển toàn bộ thành giao thành công.
- COD đã ghi nhận thu là 300.000 đồng, không phải tổng tiền hàng 500.000 đồng.
- Cước vận chuyển 45.000 đồng là nghĩa vụ của bên bán theo tình huống, không tự cộng vào tiền người nhận phải trả.

Nếu bảng kê tiền nộp của khoản thu K1 chỉ có 290.000 đồng, phát sinh thiếu 10.000 đồng giữa tiền đã ghi nhận thu và tiền nộp. Mở sai lệch đối soát, xác định người đang giữ trách nhiệm và giữ chứng từ liên quan. Không sửa COD phải thu thành 290.000 đồng, không hạ cước để làm bảng kê “khớp” và không đổi bằng chứng giao để xóa sai lệch. Tình trạng giao hàng và tình trạng đối soát tiền được theo dõi riêng.

### 5.4. Hồ sơ đầu ra từ xác nhận đến khép đối soát COD

Để hoàn chỉnh luồng của sản phẩm mẫu, bổ sung diễn biến giả định **sau thời điểm giao một phần ở mục 5.3**: lần giao thứ hai chỉ mang K2, giao thành công với bằng chứng hợp lệ, ghi nhận thu và nộp đủ 200.000 đồng. Người đang chịu trách nhiệm khoản thiếu K1 nộp bổ sung 10.000 đồng, có chứng từ và xác nhận của bộ phận đối soát. Không suy diễn khoản thiếu đã được giải quyết chỉ từ một bản quét giao thành công. Các bài thực hành bên dưới sẽ ghi rõ thời điểm chụp dữ liệu, không tự cộng thêm diễn biến này khi đề không yêu cầu.

Bộ hồ sơ quyết định bàn giao cho kho, giao nhận và đối soát gồm:

| Bản ghi đầu ra | Giá trị/kết quả hoàn chỉnh | Liên kết bằng chứng và kiểm soát |
|---|---|---|
| Khóa giá VD-701 | F1; xác nhận 08:55; ban đầu 2,4 kg, tính cước 3 kg, cước 40.000 đồng | Xác nhận trung tâm, phạm vi dịch vụ và bên bán trả cước |
| Quyết định chặng K1 | A–B theo R1, tiếp tục B–C theo phương án chuyển tiếp đã duyệt | Chuyến CHUYEN-AB-07, bàn giao BG-AB-07, quét xảy ra 09:50 và nhận 10:15; bên nhận tại B |
| Quyết định chặng K2 | A–D rồi D–C theo R2, chỉ xuất sau kiểm tra sẵn sàng và chốt bàn giao hợp lệ | Quyết định phân chặng từ 10:05; bằng chứng bàn giao/nhận từng chặng, không chỉ tuyến dự kiến |
| Điều chỉnh cước | Đầu vào mới 3,3 kg, tính cước 4 kg; F1 cho 45.000 đồng; tăng 5.000 đồng | Phiếu cân K2 2,1 kg được duyệt, lần tính cũ/mới và một khoản điều chỉnh duy nhất |
| Lần giao thứ nhất | K1 thành công, K2 chưa giao; COD phải thu/đã thu cho phần thành công 300.000 đồng | Bằng chứng giao K1 và phạm vi hàng của lần giao; bảng kê nộp ban đầu 290.000 đồng |
| Lần giao thứ hai | Chỉ K2 thành công; COD phải thu/đã thu 200.000 đồng, nộp 200.000 đồng | Bằng chứng giao K2, mã lần giao riêng và dòng bảng kê tương ứng; không thu lại K1 |
| Khép sai lệch COD | Tổng đã thu 500.000 đồng; tổng nộp 290.000 + 200.000 + 10.000 = 500.000 đồng; thiếu còn lại 0 đồng | Chứng từ nộp bổ sung liên kết khoản thiếu K1, người xác nhận và lịch sử xử lý còn nguyên |
| Trạng thái tổng hợp cuối luồng | Hai kiện giao thành công nên vận đơn giao thành công; COD đã đối soát đủ theo chứng từ | Không coi giao thành công là tự động đã nộp tiền; cước 45.000 đồng của bên bán theo dõi thanh toán riêng |

Đây là đầu ra nghiệp vụ cần đối chiếu, không phải yêu cầu người dùng tự sửa từng dòng dữ liệu. Khi nghiệm thu, mỗi dòng phải truy được quyết định được phép, sự kiện thực tế và chứng từ tương ứng; một ảnh chụp tổng hợp cuối cùng không thay được các liên kết đó.

### 5.5. Vì sao chọn thiết kế này và nhánh ngoại lệ

1. **Khóa giá ở vận đơn, quyết định tuyến ở kiện/chặng:** F1 giữ cam kết dịch vụ của VD-701 trong khi K2 vẫn được đi R2. Tách hai quyết định tránh phát sinh cước kép chỉ vì hai kiện đi hai đường.
2. **Giữ phiên bản đầu vào khi tính lại:** Có cả 40.000 đồng trước cân và 45.000 đồng sau cân giúp giải thích khoản tăng 5.000 đồng. Dùng khóa của cùng lần điều chỉnh khi nhận lại yêu cầu để không ghi thêm khoản tăng.
3. **Giữ thời điểm xảy ra khác thời điểm nhận:** Bản quét K1 đến muộn vẫn có thể xác nhận chặng cũ nếu bằng chứng hợp lệ, nhưng không khiến vị trí hiện tại quay về A. Nhật ký phải cho biết cả kết quả kiểm tra sự kiện.
4. **Tách kết quả giao, khoản thu và khoản nộp:** Giao lần hai làm tăng COD đã thu thêm 200.000 đồng, còn nộp bổ sung 10.000 đồng chỉ đóng sai lệch cũ. Không dùng khoản nộp bổ sung như một lần giao hay một khoản COD mới.

**Nhánh ngoại lệ độc lập:** Nếu lúc 10:05 D chưa sẵn sàng, K2 vẫn ở A và không được xuất theo R2 chỉ vì cấu hình đã có hiệu lực. Giữ trạng thái chờ điều phối có người chịu trách nhiệm, lưu lý do và quyết định chưa thực hiện; chỉ chuyển sang phương án dự phòng được phê duyệt hoặc chờ D sẵn sàng. K1 vẫn tiếp tục chặng hợp lệ của nó và F1 vẫn giữ nguyên. Hồ sơ đầu ra lúc này phải phản ánh K2 chưa xuất, không điền sẵn bằng chứng A–D như trong nhánh thành công.

## 6. Thay đổi tuyến của hàng đang vận chuyển

### 6.1. Phân loại theo điểm cam kết vật lý

| Tình trạng kiện | Có thể áp dụng tuyến mới thế nào? | Điều kiện bảo vệ vận hành |
|---|---|---|
| Chưa tiếp nhận thực tế | Lập kế hoạch theo tuyến mới khi đến mốc phân chặng | Không coi kế hoạch là bằng chứng đã nhận kiện |
| Đã nhận tại kho, chưa chốt chuyến | Có thể thay quyết định phân chặng | Kiểm tra đúng kho hiện tại, chuyến còn mở, đích nhận sẵn sàng |
| Đã xếp và chốt bàn giao nhưng chưa xác nhận rời kho | Không âm thầm thay phân tuyến | Nếu cần dỡ/chuyển chuyến phải có quy trình hủy bàn giao hoặc bàn giao lại được phép và bằng chứng thực tế |
| Đang trên chặng | Bảo toàn chặng hiện hữu | Chỉ lập phương án cho điểm nhận tiếp theo phù hợp, không giả định đổi đích vật lý tự động |
| Đã đến điểm trung gian của tuyến cũ | Chọn chặng tiếp theo từ vị trí thực | Giữ lần nhận và trách nhiệm tại điểm đó; có phương án chuyển tiếp hợp lệ |
| Đang đi giao cuối | Không đổi kết quả hoặc COD theo dữ liệu tuyến trung chuyển | Thay người/chuyến giao chỉ qua quyết định bàn giao tương ứng |
| Đang hoàn | Xác định theo luồng hoàn riêng | Không tự dùng ngược tuyến đi hoặc suy giá hoàn từ giá đi nếu chưa có quy tắc |

Một màn hình báo “kiện tại A” có thể đang thiếu bản quét xuất ngoại tuyến. Trước khi đổi chuyến hàng loạt, phải đối chiếu bảng kê đã chốt, bàn giao và tình trạng thiết bị. Trạng thái đồng bộ là một tín hiệu để kiểm tra, không phải bằng chứng chắc chắn về vị trí vật lý.

### 6.2. Đổi tuyến không đồng nghĩa hoàn tác lịch sử

Một quyết định chuyển tuyến cần lưu: kiện, vị trí được xác minh, chặng chưa thực hiện bị thay thế, chặng mới, phiên bản tuyến mới, lý do, người duyệt, thời điểm và bằng chứng liên quan. Quyết định trước được đánh dấu thay thế cho phần tương lai; vẫn giữ để giải thích việc đã in nhãn, chia chọn hoặc chốt kế hoạch trước đó.

Nếu điểm D tạm thời không nhận được hàng, quy trình hợp lệ có thể là giữ kiện tại A hoặc chuyển sang phương án dự phòng đã được phê duyệt. Không tự chọn bất kỳ kho nào vì có tên gần giống. Nếu chưa có tuyến hợp lệ, tạo ngoại lệ có người chịu trách nhiệm và thời hạn xử lý, thay vì cho xuất một chuyến không xác định nơi nhận.

## 7. Nhật ký sự kiện khi quét trùng, đến muộn hoặc sai thứ tự

Tích hợp kho, trung chuyển và giao nhận thường không nhận dữ liệu đúng một lần và đúng trình tự. BA cần đặc tả kết quả nghiệp vụ mong muốn chứ không chỉ yêu cầu “đồng bộ thành công”.

### 7.1. Dữ liệu tối thiểu của một sự kiện

Ví dụ bản ghi minh họa cho lần xuất K1, không phải mẫu API bắt buộc:

```json
{
  "event_id": "SCAN-A-0950-017",
  "event_type": "PACKAGE_DEPARTED",
  "shipment_id": "VD-701",
  "package_id": "K1",
  "trip_id": "CHUYEN-AB-07",
  "leg_decision_id": "PC-K1-01",
  "route_version_id": "R1",
  "occurred_at": "2028-07-01T09:50:00+07:00",
  "received_at": "2028-07-01T10:15:00+07:00",
  "from_location": "A",
  "to_location": "B",
  "handover_reference": "BG-AB-07",
  "device_id": "MAY-A-03"
}
```

Mã phiên bản do thiết bị gửi cần được đối chiếu với quyết định phân chặng và quyền thao tác đã cấp, không được tin vô điều kiện. Nhật ký phải cho biết sự kiện được chấp nhận, bị coi là lặp hay đang chờ kiểm tra; không chỉ lưu phản hồi kỹ thuật thành công/thất bại.

### 7.2. Quy tắc xử lý ngoại lệ

| Tình huống | Kết quả nghiệp vụ cần đặc tả |
|---|---|
| Gửi lại cùng `event_id`, cùng nội dung | Nhận diện cùng sự kiện; không tăng số lần xuất, số kiện bàn giao hoặc số tiền |
| Cùng mã sự kiện nhưng nội dung khác | Đánh dấu xung đột để kiểm tra; không âm thầm ghi đè bằng chứng cũ |
| Hai mã khác nhau nhưng nghi là cùng một thao tác vật lý | Đối chiếu kiện, loại sự kiện, chặng, chuyến và chứng từ; không chỉ dựa vào vài giây gần nhau để gộp |
| Nhận bản quét đến B trước bản quét xuất A | Giữ sự kiện và đánh dấu thiếu tiền đề; xử lý theo quy tắc bằng chứng, chờ/đối chiếu bàn giao, không tự bịa bản quét xuất |
| Nhận bản quét xuất A sau khi đã xác nhận đến B | Bổ sung lịch sử chặng nếu hợp lệ; trạng thái hiện tại không lùi về đang rời A |
| Nhận bản quét cũ sau khi kiện đã giao thành công | Giữ liên kết lịch sử hoặc mở ngoại lệ nếu mâu thuẫn; không tự mở lại giao hàng hay thu COD lần nữa |
| Thiết bị dùng tuyến cũ sau mốc hiệu lực | Kiểm tra quyết định chặng và việc bàn giao; chặng cũ còn hợp lệ được xử lý theo phương án chuyển tiếp, lựa chọn mới trái quy tắc phải bị chặn/đưa ngoại lệ |
| Thiếu biểu phí hoặc phạm vi khớp nhiều giá không phân giải được | Không mặc định giá bằng 0 hoặc chọn ngẫu nhiên; chặn xác nhận giá hay đưa kiểm tra theo chính sách đã duyệt |

“Chặn” cần đúng phạm vi. Lỗi tra giá không nên làm mất khả năng ghi nhận bằng chứng giao, nhận kiện hoặc tiền thực thu đã xảy ra. Có thể tiếp nhận an toàn sự kiện thực tế rồi đánh dấu phần định giá chưa hoàn tất, trong khi không cho phát hành hóa đơn hoặc chốt đối soát bị ảnh hưởng.

### 7.3. Mất mạng là một trạng thái cần quản lý

Trước đợt thay đổi, phải xác định thiết bị nào đã nhận cấu hình, bản nào đang được sử dụng và thao tác nào được phép làm ngoại tuyến. Sau khi kết nối lại, cần hiển thị sự kiện chờ đồng bộ, sự kiện đã được công nhận và sự kiện phải xử lý ngoại lệ.

Nếu nghiệp vụ cho phép quét ngoại tuyến theo quyết định chặng đã cấp, quyết định đó phải có phạm vi rõ: kiện/chuyến, thời hạn và điểm nhận. Việc cho phép hoàn tất một bàn giao đã được duyệt không có nghĩa thiết bị được tự tạo tuyến hoặc tự chọn giá cũ cho giao dịch mới.

## 8. Hợp đồng dữ liệu giữa các hệ thống

Phần phân tích công nghệ chỉ có ý nghĩa khi chỉ rõ tác động đến kho và giao nhận. Không bắt buộc chọn một kiến trúc cụ thể, nhưng cần thống nhất các cam kết sau:

| Điểm tích hợp | Nội dung phải trao đổi | Rủi ro nếu thiếu |
|---|---|---|
| Nguồn quản lý tuyến → kho/chia chọn | Phiên bản, hiệu lực, phạm vi, chặng hợp lệ, trạng thái phát hành | Chia kiện sang điểm không nhận được hàng |
| Xác nhận vận chuyển → định giá | Mốc khóa, hợp đồng, bên trả cước, đầu vào, phiên bản được chọn | Một vận đơn bị tính lại tùy lần tra cứu |
| Kho → vận tải | Kiện, chuyến, quyết định chặng, bảng kê, bên giao/nhận | Không xác định được trách nhiệm khi đổi tuyến |
| Máy quét → trung tâm | Mã sự kiện, giờ xảy ra/nhận, thiết bị, liên kết chặng và chứng từ | Quét lại làm lặp trạng thái hoặc mất lịch sử |
| Giao nhận → COD | Lần giao, kết quả từng kiện, tiền phải thu, tiền ghi nhận thu, bằng chứng | Giao một phần nhưng thu/tổng hợp như giao toàn bộ |
| Định giá → thanh toán/đối soát | Phiên bản, lần tính, khoản điều chỉnh, bên trả và trạng thái chốt | Tính cước mới nhưng vẫn trừ tiền theo số cũ hoặc trừ hai lần |

Khi một yêu cầu tính lại được gửi lại vì chưa nhận phản hồi, cùng một lần điều chỉnh không được tạo thêm khoản thu. Mỗi kết quả tính cần nhận diện được phiên bản biểu phí và phiên bản đầu vào. Kết quả cũ trả về muộn không được đè lên kết quả của lần cân mới đã chấp nhận.

Tương tự, hai người cùng đổi phân chặng phải được phát hiện xung đột. Người thứ hai cần thấy quyết định mới nhất và kiểm tra lại kiện còn được đổi hay không, thay vì vô tình khôi phục phương án cũ.

## 9. Phát hành, theo dõi và khôi phục có kiểm soát

### Trước khi có hiệu lực

- Chốt phạm vi, mốc áp dụng và danh sách ngoại lệ với vận hành kho, vận tải, giao nhận, định giá và đối soát.
- Phê duyệt phương án cho hàng đã bàn giao, hàng ngoại tuyến, hàng tại điểm trung gian, hàng giao dở và hàng hoàn.
- Kiểm tra không có khoảng trống hoặc chồng chéo hiệu lực ngoài quy tắc ưu tiên đã định nghĩa.
- Đối chiếu thử các nhóm vận đơn điển hình, nhất là nhóm nằm sát mốc chuyển đổi. Chạy đối chiếu thử không được ghi thêm tiền phải thu hay thay đổi điều phối thực tế.
- Xác nhận kho đích và thiết bị liên quan đã sẵn sàng; nếu chưa, hoãn kích hoạt hoặc dùng phương án dự phòng được duyệt.

### Khi có hiệu lực

Theo dõi các nhóm thay vì chỉ đếm “số API lỗi”: kiện chưa tìm được chặng, kiện dùng quyết định cũ còn hợp lệ, sự kiện chờ đồng bộ, vận đơn thiếu giá, tính lại ngoài dự kiến, chênh lệch COD và thời gian hàng bị giữ tại kho. Mỗi nhóm phải có người tiếp nhận và giới hạn thời gian xử lý do vận hành thỏa thuận, không để cảnh báo vô chủ.

### Khi phải dừng phiên bản mới

Dừng áp dụng cho lựa chọn mới và phát hành phiên bản thay thế được duyệt. Không xóa R2/F2 vì đã có giao dịch tham chiếu; không sửa lùi ngày hiệu lực để khiến quyết định đã thực hiện biến thành “đúng”. Các kiện đã đi theo R2 được đánh giá từ vị trí và bàn giao thực tế, không tự quay về R1.

Nếu phát hiện thu cước sai, lập danh sách giao dịch bị ảnh hưởng, tính số đúng theo căn cứ được duyệt và tạo khoản điều chỉnh liên kết bản gốc. Với chứng từ đã phát hành hoặc tiền đã chốt, dùng quy trình điều chỉnh chứng từ/đối soát được doanh nghiệp cho phép. Ghi rõ ai duyệt, lý do, trước/sau và việc thông báo cho bên chịu ảnh hưởng; không viết đè lịch sử để làm mất sai sót.

## 10. Tiêu chí nghiệm thu theo hành vi vận hành

Các tiêu chí dưới đây gắn vào chính sách và dữ kiện của bài, không chỉ kiểm tra màn hình có thêm trường phiên bản.

| Mã | Điều kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| AC01 | VD-701 đã xác nhận 08:55, tra lại sau 10:00 | Vẫn tham chiếu F1; cước tạm tính 40.000 đồng trước điều chỉnh |
| AC02 | Vận đơn mới được xác nhận đúng 10:00, phạm vi tương ứng | Chọn F2 theo quy ước khoảng hiệu lực; không tùy máy trạm |
| AC03 | K2 còn tại A, chưa chốt bàn giao, phân chặng lúc 10:05 | Chọn R2, kiểm tra D nhận được hàng; lưu quyết định và thời điểm |
| AC04 | K1 xuất 09:50 theo quyết định R1, nhận sự kiện 10:15 | Công nhận chặng R1 sau xác minh; không gán sang R2 theo giờ nhận |
| AC05 | Nhận K1 tại B lúc 10:30 | Lưu bên nhận tại B, cho phép tiếp tục chặng B–C đã được duyệt; không yêu cầu quay lại A |
| AC06 | Điều chỉnh cân K2 từ 1,2 kg thành 2,1 kg được duyệt | Tổng 3,3 kg, tính cước 4 kg, theo F1 ra 45.000 đồng; có bằng chứng và lịch sử 40.000 → 45.000 |
| AC07 | Gửi lại cùng sự kiện xuất K1 nhiều lần | Chỉ một tác động bàn giao/xuất; tra được các lần nhận lại và kết quả xử lý |
| AC08 | Bản quét đến B đến trước bản quét xuất A | Có trạng thái thiếu tiền đề/đối chiếu; không tự tạo bằng chứng; sau bổ sung hợp lệ không làm lùi vị trí |
| AC09 | Hai lần tính giá trả kết quả sai thứ tự | Kết quả 40.000 đồng cũ không ghi đè kết quả 45.000 đồng đã chấp nhận |
| AC10 | K1 giao thành công, K2 chưa giao được | Vận đơn giao một phần, COD ghi nhận thu 300.000 đồng; không ghi 500.000 đồng hoặc giao toàn bộ |
| AC11 | Bảng kê nộp 290.000 đồng cho khoản ghi nhận thu 300.000 đồng | Sai lệch thiếu 10.000 đồng có người xử lý; không sửa biểu phí/COD để làm khớp |
| AC12 | Không tìm được giá áp dụng duy nhất cho xác nhận mới | Báo ngoại lệ định giá, không chốt giá 0; thao tác ghi nhận thực tế độc lập không bị mất dữ liệu |
| AC13 | Hai điều phối viên cùng thay phân chặng | Phát hiện quyết định đã đổi; không ghi đè im lặng hoặc tạo hai bàn giao hiệu lực cho cùng chặng |
| AC14 | Dừng R2/F2 sau khi có giao dịch sử dụng | Các tham chiếu và lịch sử còn tra cứu được; lựa chọn mới theo phiên bản thay thế đã duyệt |
| AC15 | Gửi lại yêu cầu điều chỉnh cước đã được chấp nhận | Chỉ có một khoản điều chỉnh 5.000 đồng cho cùng căn cứ; không tính trùng |

Bằng chứng nghiệm thu cần lấy từ ít nhất ba nguồn thích hợp: nhật ký quyết định/phiên bản, nhật ký quét và bàn giao, cùng bảng tính cước hoặc bảng kê COD. Chỉ chụp trạng thái cuối trên màn hình chưa đủ chứng minh không có chặng bị viết lại hoặc tiền bị ghi nhận hai lần.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thay R1 bằng R2 trên tất cả hồ sơ chưa kết thúc | Chỉ nhìn trạng thái vận đơn, không xét kiện/chặng; K1 đã bàn giao A–B bị hiển thị như đang đi A–D | Sai: thay toàn bộ mã tuyến. Đúng: giữ quyết định chặng K1, kiểm tra riêng K2 còn ở A và chưa chốt chuyến trước khi chọn R2 |
| Lần cân lúc 10:20 tự lấy giá F2 đang hiệu lực | Trộn mốc cân với mốc khóa giá; VD-701 bị tính 53.000 thay vì 45.000 đồng | Giữ F1 đã khóa lúc 08:55, chỉ thay đầu vào có bằng chứng; lưu 40.000 → 45.000 đồng và khoản tăng 5.000 đồng |
| Làm tròn từng kiện rồi cộng khi biểu phí quy định làm tròn cấp vận đơn | Quy tắc làm tròn không ghi rõ cấp dữ liệu; trọng lượng 1,2 + 1,2 kg bị tính 4 thay vì 3 kg | Đặc tả thứ tự cộng rồi làm tròn lên một lần; có ca kiểm thử 2,4 kg → 3 kg và 3,3 kg → 4 kg |
| Dùng giờ nhận dữ liệu làm giờ xuất vật lý hoặc lùi vị trí khi nhận bản quét cũ | Không tách thời điểm và tiền đề; kiện đang tại B bị gán quay lại A | Lưu cả giờ xảy ra/nhận, đối chiếu chuyến và bàn giao; bổ sung lịch sử hợp lệ nhưng không ghi đè vị trí mới hơn |
| Coi mọi lần gửi lại là sự kiện mới, hoặc ghi đè nếu cùng mã nhưng khác nội dung | Không phân biệt gửi lại với xung đột; có thể tăng số kiện bàn giao hoặc tiền hai lần, mất bằng chứng cũ | Cùng mã/cùng nội dung chỉ một tác động; cùng mã/khác nội dung đưa kiểm tra và giữ cả dấu vết, không tự chọn bản đến sau |
| Hạ COD xuống 290.000 đồng để khớp tiền nộp của K1 | Trộn nghĩa vụ thu với khoản đã nộp; che mất thiếu 10.000 đồng và trách nhiệm giữ tiền | Giữ phải thu/đã thu 300.000 đồng của K1, mở sai lệch thiếu 10.000 đồng; khoản nộp bổ sung liên kết sai lệch, không tạo lần giao mới |
| Xóa R2/F2 hoặc sửa lùi hiệu lực sau khi đã có giao dịch dùng | Coi khôi phục là xóa quá khứ; không tái hiện được vì sao hàng đi D hay cước đã tính | Dừng lựa chọn mới, phát hành phiên bản thay thế có duyệt; giữ tham chiếu R2/F2 và lập điều chỉnh liên kết bản gốc nếu cần |

## Bài thực hành

Các bài độc lập, sử dụng hàng hóa thông thường và số tiền giả định. Không cộng dồn sự kiện hay khoản tiền giữa các bài; thời gian đều theo `UTC+07:00`.

### Bài 1. Tính lại cước nhưng không đổi cam kết giá

**Đầu vào:** VD-701 xác nhận tại trung tâm lúc 08:55; F1 có hiệu lực trước 10:00 với 30.000 đồng/kg đầu và 5.000 đồng/kg tiếp theo. F2 từ 10:00 có giá tương ứng 35.000 và 6.000 đồng. Giá khóa lúc xác nhận; cộng kg hai kiện rồi làm tròn lên một lần, tối thiểu 1 kg; bỏ qua thể tích/phụ phí. K1 là 1,2 kg; K2 ban đầu 1,2 kg, cân lại được duyệt thành 2,1 kg lúc 10:20.

**Đầu ra:** Tính cước ban đầu, cước điều chỉnh đúng, cước nếu nhầm sang F2 và cả hai loại chênh lệch: tăng hợp lệ so với ban đầu, tính cao do dùng sai giá. Nêu căn cứ phải lưu để giải thích thay đổi.

### Bài 2. Đánh giá đề xuất thay tuyến hàng loạt

**Đầu vào:** R1 đi A–B–C trước 10:00, R2 đi A–D–C từ 10:00. K1 đã bàn giao lên chuyến A–B lúc 09:50, máy quét đang ngoại tuyến; chặng B–C được duyệt hoàn tất. K2 còn ở A, chưa chốt chuyến. Một người đề xuất đổi tất cả mã tuyến của vận đơn mở sang R2 đúng 10:00. Chưa có xác nhận D sẵn sàng nhận K2.

**Đầu ra:** Lập bảng hai dòng cho K1/K2 gồm phần được giữ, phần có thể đổi và bằng chứng/điều kiện còn phải kiểm tra; chỉ ra hai hậu quả nếu cập nhật hàng loạt.

### Bài 3. Xử lý chuỗi quét không theo thứ tự

**Đầu vào:** K1 được xác nhận nhận tại B lúc 10:30. Lúc 10:40 trung tâm mới nhận sự kiện `SCAN-A-0950-017` ghi xuất A lúc 09:50, chuyến CHUYEN-AB-07, bàn giao BG-AB-07, R1; chứng từ được xác minh hợp lệ. Lúc 10:41 nhận lại cùng mã/cùng nội dung. Lúc 10:42 nhận cùng mã nhưng đổi đích thành D, không có căn cứ điều chỉnh.

**Đầu ra:** Ghi kết quả xử lý từng lượt nhận, vị trí hiện tại của K1 và các dấu vết bắt buộc giữ. Giải thích vì sao không lùi trạng thái và không dùng bản đến sau cùng để sửa đích.

### Bài 4. Chụp trạng thái giao một phần và đối soát

**Đầu vào:** Trong một lần giao của VD-701, K1 thành công, có bằng chứng giao và ghi nhận thu 300.000 đồng; K2 chưa giao, COD của K2 là 200.000 đồng. Bảng kê nộp chỉ có 290.000 đồng cho K1. Cước đã được duyệt là 45.000 đồng, bên bán trả, chưa có bằng chứng thanh toán cước. Đây là ảnh chụp **trước** lần giao thứ hai và trước mọi khoản nộp bổ sung.

**Đầu ra:** Lập bảng trạng thái giao, COD chưa thu, tiền thiếu khi nộp, cước phải trả và bằng chứng cần có để khép sai lệch. Nêu hai khoản không được sửa để làm bảng kê tự khớp.

### Bài 5. Thiết kế ngoại lệ không có chặng tiếp theo

**Đầu vào:** Tình huống độc lập thay điều kiện chuyển tiếp của ví dụ: K1 đã nhận thực tế tại B, B vẫn có thể giữ hàng an toàn nhưng không có chặng hợp lệ B–C; phương án chuyển tiếp chưa được duyệt. R2 chỉ có A–D–C và đang có hiệu lực. Một người muốn đổi lịch sử vị trí K1 về A để phần mềm chọn được R2.

**Đầu ra:** Thiết kế một bản ghi ngoại lệ gồm vị trí, trạng thái xử lý, bằng chứng, người tiếp nhận và điều kiện đóng; viết hai tiêu chí nghiệm thu Given–When–Then cho yêu cầu xuất tiếp và cho phương án được duyệt sau đó. Nêu vì sao không được sửa vị trí quá khứ.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

1. **Bài 1:** Ban đầu 2,4 kg → 3 kg, F1 cho 30.000 + 2 × 5.000 = **40.000 đồng**. Sau cân 3,3 kg → 4 kg, F1 cho **45.000 đồng**; tăng hợp lệ **5.000 đồng**. Chọn nhầm F2 cho 35.000 + 3 × 6.000 = **53.000 đồng**, cao hơn số đúng **8.000 đồng**. Cân kiểm chứng chỉ sửa đầu vào đã được chấp nhận, không thay mốc khóa giá 08:55. Giữ phiên bản F1, đầu vào hai lần, phiếu cân, người duyệt và liên kết khoản điều chỉnh duy nhất.
2. **Bài 2:** K1 giữ chặng A–B theo R1 và tiếp tục B–C đã duyệt; cần đối chiếu chuyến/bảng kê và bản quét ngoại tuyến, không lấy thiếu đồng bộ làm bằng chứng còn ở A. K2 giữ lịch sử tiếp nhận tại A; chỉ phần chặng chưa thực hiện mới được chuyển sang R2 sau khi xác minh chưa chốt chuyến, quyền quyết định và D sẵn sàng. Cập nhật hàng loạt vừa làm mất dấu chặng/trách nhiệm A–B của K1, vừa có thể chia K2 sang điểm chưa nhận được hàng. Vì vậy quyết định phải ở cấp kiện/chặng, không ở trạng thái tổng hợp của vận đơn.
3. **Bài 3:** Lượt 10:40 bổ sung lịch sử xuất hợp lệ theo R1, vị trí hiện tại vẫn ở B; sự kiện cũ không phủ định lần nhận mới hơn. Lượt 10:41 nhận diện gửi lại, không thêm một lần xuất. Lượt 10:42 ghi nhận xung đột và chuyển kiểm tra, không ghi đè A–B thành A–D. Giữ mã sự kiện, từng lần nhận và kết quả xử lý, nội dung xung đột, giờ xảy ra/nhận, thiết bị/người thao tác nếu có, chuyến, bàn giao, quyết định chặng và R1; không tạo thêm bằng chứng để hợp thức hóa đích D.
4. **Bài 4:** Vận đơn **giao một phần**; COD đã thu 300.000 đồng, COD K2 chưa thu **200.000 đồng**, tiền nộp thiếu **10.000 đồng**. Đây là hai nghĩa vụ khác nhau nên không gộp 200.000 và 10.000 đồng thành một lỗi. Cước **45.000 đồng** bên bán trả vẫn theo dõi chưa có bằng chứng thanh toán, không cộng vào COD người nhận. Để khép sai lệch cần chứng từ điều chỉnh/nộp bổ sung được phép và xác nhận đối soát liên kết khoản thiếu cùng người chịu trách nhiệm; không sửa COD phải thu hoặc hạ cước để làm khớp.
5. **Bài 5:** Bản ghi giữ vị trí thực tế B, trạng thái chờ điều phối vì thiếu chặng hợp lệ, tham chiếu nhận bàn giao tại B, thời điểm mở và hạn xử lý theo thỏa thuận vận hành. Điều phối vận tải tiếp nhận, phối hợp kho B và cấp có quyền duyệt tuyến. Đóng khi có quyết định phương án hợp lệ, điểm nhận sẵn sàng và kết quả xử lý được lưu; việc đóng ngoại lệ không đồng nghĩa kiện đã xuất. **AC thứ nhất:** Given K1 ở B, chưa có phương án được duyệt; When yêu cầu xuất theo R2 bắt đầu tại A; Then không chốt xuất, giữ vị trí B và ngoại lệ có người xử lý. **AC thứ hai:** Given phương án B–C hợp lệ đã được phê duyệt, bên nhận sẵn sàng; When lập quyết định mới từ B; Then liên kết quyết định với ngoại lệ, giữ lịch sử nhận tại B và chỉ ghi xuất khi có bàn giao thực tế. Sửa về A sẽ làm sai vị trí và trách nhiệm, không giải quyết việc hàng vẫn nằm tại B.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một vận đơn dùng F1 nhưng hai kiện của nó có thể dùng R1 và R2 mà không mâu thuẫn?
2. Phân biệt thời điểm hiệu lực, thời điểm nghiệp vụ xảy ra và thời điểm nhận dữ liệu. Thời điểm nào khóa biểu phí trong chính sách của bài?
3. Theo khoảng hiệu lực `[bắt đầu, kết thúc)`, vận đơn xác nhận đúng 10:00 dùng F1 hay F2? Điều kiện phạm vi nào vẫn phải kiểm tra?
4. Vì sao quét giao thành công không đủ để kết luận tiền COD đã đối soát xong?
5. Cùng mã sự kiện có nội dung khác với bản đã nhận có được xử lý như gửi lại bình thường không? Vì sao?
6. Khi ngừng F2 vì sai cấu hình, vì sao phải giữ phiên bản này và không tự tính lại mọi vận đơn bằng F1?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. F1 được khóa cho cam kết giá của vận đơn lúc xác nhận; tuyến được chọn cho phần chặng còn được phép thay của từng kiện. Hai phạm vi và mốc quyết định khác nhau nên cùng số phiên bản không phải điều kiện đúng.
2. Hiệu lực là cửa sổ được phê duyệt của phiên bản; xảy ra là lúc thao tác nghiệp vụ thực tế; nhận là lúc hệ thống tiếp nhận thông tin. Bài dùng xác nhận đặt vận chuyển thành công do trung tâm ghi nhận để khóa giá, không dùng giờ thiết bị tự khai hay giờ nhận lại bản quét.
3. F2, vì tính điểm bắt đầu 10:00 của F2 và không tính điểm kết thúc đó của F1. Vẫn phải khớp hợp đồng, dịch vụ, vùng, bên trả cước và quy tắc ưu tiên; đúng giờ chưa đủ để chọn đúng bảng giá.
4. Bằng chứng giao xác nhận kết quả giao và khoản thu theo phạm vi được chấp nhận; tiền còn cần chứng từ nộp, đối chiếu và xử lý sai lệch. Giao thành công nhưng chưa nộp đủ là hai trạng thái có thể cùng tồn tại.
5. Không. Đây là xung đột cần giữ dấu vết và kiểm tra có thẩm quyền; coi là gửi lại sẽ bỏ qua khác biệt, còn lấy bản mới đè bản cũ sẽ làm mất bằng chứng và có thể đổi sai trách nhiệm chặng.
6. Giao dịch đã tham chiếu F2 cần tái hiện được quyết định cũ. Dừng lựa chọn mới và phát hành thay thế không tự hủy cam kết đã có; chỉ điều chỉnh giao dịch bị ảnh hưởng theo căn cứ được duyệt, liên kết bản gốc thay vì viết đè lịch sử.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phạm vi tuyến/giá có mã phiên bản, múi giờ và khoảng hiệu lực; không còn chồng chéo hoặc khoảng trống chưa có cách xử lý được duyệt.
- [ ] Vận đơn lưu mốc khóa và phiên bản biểu phí; từng kiện/chặng lưu quyết định tuyến riêng, không ép mọi phiên bản dùng chung một số.
- [ ] Ca đúng mốc 10:00 chọn F2 cho xác nhận mới nhưng VD-701 lúc 08:55 vẫn dùng F1.
- [ ] Ca cân lại từ tổng 2,4 lên 3,3 kg cho cước 40.000 → 45.000 đồng theo F1, có lịch sử đầu vào và chỉ một khoản điều chỉnh 5.000 đồng.
- [ ] Chỉ đổi phần chặng chưa thực hiện sau kiểm tra vị trí, bàn giao, quyền xử lý và khả năng tiếp nhận của kho đích.
- [ ] Ca mất mạng có lưu giờ xảy ra/nhận và chứng từ; nhận bản quét xuất muộn không làm lùi vị trí đã nhận tại B.
- [ ] Gửi lại cùng mã/cùng nội dung không thêm tác động; cùng mã/khác nội dung có ngoại lệ, không ghi đè im lặng.
- [ ] Giao một phần được tổng hợp theo từng kiện và lần giao; chỉ K1 thành công thì COD đã thu là 300.000 đồng, không phải 500.000 đồng.
- [ ] Bảng kê 290.000 đồng so với đã thu 300.000 đồng mở sai lệch 10.000 đồng có người phụ trách; cước và COD gốc không bị sửa để che lệch.
- [ ] Không có chặng hợp lệ thì giữ hàng ở vị trí thực, có người điều phối và điều kiện đóng ngoại lệ; không tạo giả vị trí hoặc bằng chứng xuất.
- [ ] Dừng phiên bản mới vẫn tra được tham chiếu cũ; mọi điều chỉnh được phép có người duyệt, trước/sau và chứng từ liên kết.
- [ ] Bằng chứng nghiệm thu đối chiếu được nhật ký phiên bản/quyết định, nhật ký quét/bàn giao và bảng tính cước hoặc bảng kê COD, không chỉ trạng thái cuối màn hình.

## Kết luận

Thay đổi tuyến hoặc biểu phí an toàn không phải là thay một bảng dữ liệu rồi tính lại mọi hồ sơ mở. BA cần xác định đúng đối tượng, mốc quyết định và phần công việc còn được phép thay đổi. Phiên bản mới phục vụ quyết định mới; các cam kết, bàn giao, bằng chứng giao và dòng tiền đã phát sinh phải được bảo toàn và giải thích được. Khi dữ liệu đến muộn hoặc có sai lệch, dùng quy trình ngoại lệ và điều chỉnh có thẩm quyền, không viết lại lịch sử để tạo một kết quả có vẻ khớp.

## Tài liệu tham khảo

Các tài liệu chuẩn giúp đối chiếu cách mô tả đối tượng, sự kiện và trách nhiệm trong chuỗi logistics; chúng không quy định chính sách giá F1/F2 hay quy trình COD giả định của bài. Khi áp dụng, phải đặc tả mốc khóa và thẩm quyền điều chỉnh theo hợp đồng/quy trình thực của doanh nghiệp.

1. [GS1 — EPCIS, Electronic Product Code Information Services](https://www.gs1.org/standards/epcis)
   Tra cứu cấu trúc sự kiện truy vết, thời gian sự kiện, thời gian ghi nhận và thông tin chuyển giao để thiết kế nhật ký quét có thể đối chiếu giữa kho và vận tải.
2. [GS1 — Core Business Vocabulary (CBV), danh mục tiêu chuẩn chính thức](https://www.gs1.org/standards)
   Tìm CBV trong nhóm EPCIS/CBV để tra từ vựng chuẩn cho bước nghiệp vụ, trạng thái và nguồn/đích của sự kiện; hỗ trợ phân biệt bước nhận, xuất và bằng chứng chuyển trách nhiệm, không tự suy trạng thái từ tên tuyến.
3. [UN/CEFACT — Buy-Ship-Pay Reference Data Model, cổng tiêu chuẩn chính thức](https://unece.org/trade/uncefact)
   Tra cứu mô hình dữ liệu tham chiếu mua hàng, vận chuyển và thanh toán trong danh mục Reference Data Models, để phân biệt đơn hàng, hồ sơ vận chuyển, kiện và thông tin tiền giữa các bên.
