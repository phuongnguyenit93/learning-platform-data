# Đối chiếu phí đã tính với hóa đơn và bảng kê của đối tác

> **Trọng tâm bài học:** Đối chiếu từng khoản phí từ dịch vụ logistics đã được chứng minh đến bảng kê và hóa đơn, thay vì chỉ so hai tổng tiền. **Nguyên tắc cốt lõi:** một dịch vụ hợp lệ chỉ tạo nghĩa vụ phí theo đúng đơn vị và điều kiện hợp đồng; tiền thu hộ COD, phí dịch vụ và quyền duyệt thanh toán phải được kiểm soát riêng.

## Mục tiêu học tập

- Xác định khóa đối chiếu phù hợp với vận đơn, kiện, chặng hoặc lần giao cho từng loại phí.
- Tái tính trọng lượng và khoản phí từ biểu phí giả định, nhật ký bàn giao, POD và khoản thực thu COD.
- Phân loại sai lệch do kê thiếu, kê trùng, sai giá, thiếu bằng chứng hoặc khác kỳ; tính riêng kê cao, kê thấp và sai lệch ròng.
- Thiết kế quy tắc xử lý giao một phần, quét trùng, dữ liệu sai thứ tự và dữ liệu đến sau khi khóa.
- Lập hồ sơ đối chiếu có bằng chứng, người xử lý và phiên bản chốt để người có thẩm quyền quyết định, không tự đồng nhất số kỳ vọng với số được thanh toán.

Trong logistics, số tiền hệ thống tính được, số tiền đối tác kê và số tiền ghi trên hóa đơn có thể khác nhau dù cùng nhắc đến một vận đơn. Nguyên nhân có thể là khác kỳ chốt, khác trọng lượng tính cước, áp sai biểu phí, ghi nhận trùng lần giao hoặc thiếu một chứng từ. Một tổng tiền khớp cũng chưa chứng minh từng khoản phí đúng: khoản tính thừa có thể bù đúng khoản bị bỏ sót.

Bài học tập trung vào cách BA xác định đối tượng đối chiếu, nguồn chứng minh, quy tắc xử lý sai lệch và tiêu chí nghiệm thu trong vận hành kho, giao nhận. Các doanh nghiệp, mã hàng, thời điểm và mức phí dưới đây đều là giả định phục vụ học tập, áp dụng cho hàng thông thường, không nguy hại. Chỉ sử dụng hồ sơ được phép truy cập; không suy diễn quy định thuế, hóa đơn hoặc biểu phí thực tế từ ví dụ.

## 1. Đối chiếu những gì và để quyết định điều gì?

Ba nguồn thường phải đặt cạnh nhau:

| Nguồn | Nội dung cần kiểm tra | Không được mặc nhiên suy ra |
|---|---|---|
| Phí nội bộ đã tính | Dịch vụ thực hiện, căn cứ phát sinh, phiên bản biểu phí, sản lượng, cách làm tròn và số tiền kỳ vọng | Hệ thống nội bộ luôn đúng |
| Bảng kê đối tác | Chi tiết vận đơn, loại phí, lần giao hoặc chặng, kỳ dịch vụ, trọng lượng, số tiền, dòng điều chỉnh | Có trong bảng kê nghĩa là đã đủ bằng chứng thực hiện |
| Hóa đơn và hồ sơ điều chỉnh | Bên lập, bên nhận, số chứng từ, ngày, giá trị, tiền tệ, tham chiếu bảng kê và điều chỉnh | Tổng hóa đơn khớp nghĩa là mọi dòng phí hợp lệ |

Đối chiếu cần trả lời được bốn câu hỏi:

1. **Có phát sinh dịch vụ đủ điều kiện thu khoản phí này không?** Ví dụ đã nhận bàn giao hàng hay mới tạo nhãn?
2. **Giá trị tính đúng chưa?** Đúng hợp đồng, tuyến, loại dịch vụ, trọng lượng, bậc giá và quy tắc làm tròn không?
3. **Đã kê, lập chứng từ hoặc thanh toán trước đó chưa?** Một dịch vụ không được trả tiền hai lần chỉ vì xuất hiện trong hai tệp.
4. **Hồ sơ đã đủ để người có thẩm quyền quyết định chưa?** Khớp nghiệp vụ, hợp lệ chứng từ và được duyệt thanh toán là các kết quả khác nhau.

Đầu ra nên có danh sách khớp, danh sách sai lệch theo nguyên nhân, số tiền đề xuất chấp nhận hoặc giữ lại, bằng chứng liên quan, người phụ trách và phiên bản lần chốt. Không chỉ xuất một ô “khớp/không khớp” cho toàn hóa đơn.

## 2. Chọn đúng đơn vị đối chiếu

### Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao

- **Đơn hàng** là yêu cầu thương mại của khách hàng. Một đơn hàng có thể tách thành nhiều vận đơn.
- **Kiện hàng** là đơn vị vật lý được đóng gói, cân đo và quét bàn giao. Một vận đơn có thể chứa nhiều kiện.
- **Vận đơn** là đối tượng quản lý một yêu cầu vận chuyển theo phạm vi đã thống nhất. Nó không đồng nghĩa với một kiện hoặc một lần giao.
- **Lần giao** là một lượt thực hiện giao có mã riêng và kết quả riêng. Một vận đơn có thể có nhiều lần giao, nhưng không phải mọi lần giao đều được tính thêm phí.

Ví dụ đơn `DH-100` tách thành `VD-001` và `VD-002`. `VD-002` có hai kiện `K-21`, `K-22`. Giao xong `K-21` chưa có nghĩa toàn bộ `VD-002` đã giao đủ. Hai bản ghi đồng bộ của cùng lần giao cũng không tạo thành hai lần giao mới.

### Khóa đối chiếu phải phản ánh cách tính phí

Không dùng riêng mã đơn hàng hoặc số hóa đơn làm khóa. Khóa nghiệp vụ tối thiểu thường gồm:

```text
Đối tác + tài khoản/hợp đồng + vận đơn + loại phí
+ đơn vị phát sinh phí (chặng/kiện/lần giao nếu có)
+ mã sự kiện hoặc mã điều chỉnh có liên quan
```

Kỳ dịch vụ, phiên bản giá và tiền tệ là thuộc tính kiểm tra bắt buộc. Việc đưa kỳ vào mã lô không được làm mất khả năng phát hiện một dịch vụ đã kê lại ở kỳ sau.

| Loại phí theo thỏa thuận giả định | Đơn vị cần đối chiếu | Sai lầm thường gặp |
|---|---|---|
| Cước đi một lần trên vận đơn | Vận đơn và sự kiện nhận bàn giao hợp lệ | Tính cước đi theo từng kiện hoặc từng lần quét |
| Phí giao lại có phê duyệt | Mã lần giao lại đủ điều kiện | Coi mọi lần cập nhật trạng thái là một lần giao mới |
| Phí xử lý kiện | Kiện đã xử lý theo điều kiện hợp đồng | Dùng số vận đơn thay số kiện |
| Phí hoàn hàng | Chặng hoàn hoặc sự kiện hoàn theo thỏa thuận | Đồng nhất “yêu cầu hoàn” với “đã thực hiện hoàn” |
| Phí dịch vụ COD | Cơ sở tính phí COD đã thống nhất | Dùng toàn bộ COD dự kiến khi chưa thu đủ điều kiện |

Nếu hóa đơn chỉ tổng hợp theo loại phí, phải dùng bảng kê chi tiết làm cầu nối. Một dòng hóa đơn có thể đại diện cho nhiều dòng phí; một khoản phí cũng có thể được thể hiện qua chứng từ gốc và điều chỉnh. Phải cộng theo quan hệ này trước khi so sánh, thay vì ép ghép từng dòng một cách tùy ý.

## 3. Xác định nguồn chuẩn và dữ liệu tối thiểu

Không có một nguồn chuẩn cho mọi thuộc tính. Hợp đồng chứng minh mức giá; nhật ký cân đo chứng minh số đo; nhật ký quét và biên bản bàn giao chứng minh hàng đã chuyển trách nhiệm; POD chứng minh nội dung giao nhận trong phạm vi nó ghi nhận.

| Nhóm dữ liệu | Trường cần có | Mục đích vận hành |
|---|---|---|
| Hợp đồng, biểu phí | Đối tác, tài khoản, hiệu lực, dịch vụ, tuyến, bậc giá, phụ phí, điều kiện miễn/thu, làm tròn | Tái tính được khoản phí |
| Vận đơn và kiện | Mã nội bộ, mã đối tác, danh sách kiện, tuyến, dịch vụ, cân nặng, kích thước, đơn vị đo | Ghép đúng hàng và sản lượng |
| Sự kiện kho, giao nhận | Mã sự kiện nguồn, mã kiện/vận đơn, mã lần giao, loại sự kiện, nơi thực hiện, thời điểm xảy ra, thời điểm nhận dữ liệu | Phân biệt thực hiện thật, quét trùng và dữ liệu đến muộn |
| Bằng chứng | Biên bản bàn giao, phiếu cân, bằng chứng giao hàng, phê duyệt giao lại, mã hồ sơ ngoại lệ | Chứng minh điều kiện thu phí hoặc lý do tranh chấp |
| Chi tiết phí nội bộ | Loại phí, cơ sở tính, đơn giá, phiên bản giá, tiền tệ, giá trị, lần tính | Giải thích kết quả thay vì chỉ lưu tổng |
| Bảng kê và hóa đơn | Mã tệp, số dòng, số chứng từ, kỳ, dòng tham chiếu, tiền trước thuế, thuế nếu có, tổng, điều chỉnh | Phát hiện thiếu, thừa, trùng và truy ngược chứng từ |
| COD | Mã khoản thu, số phải thu, số thực thu, số đã chuyển, thời hạn chuyển, bảng kê, giao dịch ngân hàng | Đối chiếu tiền thu hộ riêng với phí dịch vụ |

### Khi các nguồn mâu thuẫn

BA cần thống nhất thứ tự xử lý theo từng trường, không chọn nguồn có số tiền thuận tiện nhất. Chẳng hạn:

- Cân tại kho xuất và cân tại điểm nhận khác nhau: xem quy tắc cân được chấp nhận, thời điểm đo, đơn vị và hồ sơ xác nhận cân lại.
- Bảng kê ghi giao đủ nhưng POD chỉ xác nhận một trong hai kiện: mở ngoại lệ giao một phần, không tự nâng trạng thái toàn vận đơn.
- Thời điểm quét trên thiết bị lệch bất thường: dùng quy tắc kiểm tra đồng hồ, trình tự bàn giao và bằng chứng liên quan. Không coi mọi thời điểm do thiết bị gửi là đáng tin tuyệt đối.
- Có chứng từ nhưng không ghép được mã vận đơn đối tác: đưa vào hàng chờ xác minh ánh xạ, không tự gán sang vận đơn có tổng tiền gần nhất.

Chỉ đưa mã hoặc liên kết đến bằng chứng đã được phân quyền vào màn hình đối chiếu. Người xem phí không nhất thiết cần thấy toàn bộ ảnh POD, địa chỉ, số điện thoại hoặc thông tin người nhận.

## 4. Chốt quy tắc tính và kỳ đối chiếu trước khi so tiền

Một đặc tả đối chiếu tối thiểu phải ghi rõ:

1. **Phạm vi:** đối tác, tài khoản, hợp đồng, loại dịch vụ, tiền tệ, đơn vị tính và kỳ nào.
2. **Mốc phát sinh phí:** nhận bàn giao, xuất kho, giao thành công, hoàn tất chặng hay sự kiện nào khác.
3. **Cơ sở giá:** trọng lượng thực, quy đổi hay giá trị lớn hơn; cộng theo kiện hay vận đơn; làm tròn ở bước nào.
4. **Điều kiện phụ phí:** cần lần giao hợp lệ, phê duyệt trước, POD hoặc biên bản gì.
5. **Quy tắc thời gian:** múi giờ, thời điểm phát sinh, ngày lập chứng từ, hạn dữ liệu đến và cách xử lý đến muộn.
6. **Khoản điều chỉnh:** liên kết khoản gốc nào, dấu cộng/trừ, lý do, người duyệt và kỳ ghi nhận.
7. **Ngưỡng sai lệch:** theo dòng và theo tổng, theo tiền tệ; có được tự chấp nhận sai số hay chỉ gợi ý.
8. **Thẩm quyền:** ai xác minh hoạt động, ai xác nhận biểu phí, ai xử lý chứng từ và ai duyệt thanh toán.

### Ba mốc thời gian không được nhập làm một

- `occurred_at`: hoạt động thực sự xảy ra lúc nào.
- `received_at`: hệ thống nhận bản ghi lúc nào.
- `document_date`: đối tác lập chứng từ ngày nào.

Ví dụ hàng bàn giao lúc 20:00 ngày 07/06 nhưng thiết bị mất kết nối, đến 08:00 ngày 08/06 mới đồng bộ. Nếu kỳ tính phí căn cứ thời điểm bàn giao và bản ghi đến trước hạn khóa dữ liệu, khoản phí thuộc kỳ kết thúc ngày 07/06. Không chuyển kỳ chỉ vì ngày đồng bộ là ngày 08/06.

Nếu bản ghi đến sau khi khóa, cần tạo ngoại lệ dữ liệu muộn và xử lý theo thỏa thuận kỳ sau hoặc mở lại có phê duyệt. Không âm thầm thay kết quả đã được duyệt. Mỗi lần chốt phải lưu thời điểm chụp dữ liệu, phiên bản giá và danh sách bằng chứng đã dùng.

### Cách biểu diễn sai lệch

Trong bài này:

```text
Sai lệch = Giá trị đối tác kê - Giá trị kỳ vọng nội bộ đã kiểm chứng
```

- Dương: đối tác kê cao hơn giá trị kỳ vọng.
- Âm: đối tác kê thấp hơn hoặc thiếu khoản kỳ vọng.
- Bằng không: khớp tiền, nhưng vẫn phải kiểm tra điều kiện phát sinh, trùng dịch vụ và chứng từ.

Bên cạnh sai lệch có dấu, báo cáo nên có tổng khoản kê cao, tổng khoản kê thấp và số dòng ngoại lệ. Không chỉ dùng sai lệch ròng. Đối với tiền thực tế, dùng cách biểu diễn bảo toàn đơn vị tiền nhỏ nhất hoặc số thập phân chính xác; không để sai số tính toán nhị phân trở thành “chênh lệch nghiệp vụ”.

## 5. Quy trình đối chiếu từ dữ liệu vận hành đến hồ sơ duyệt

### Bước 1: Tiếp nhận và kiểm soát đầu vào

Ghi nguồn, mã tệp, phiên bản, kỳ, người cung cấp được phép và tổng kiểm soát: số dòng, số vận đơn, tổng từng loại phí, tiền tệ. Lưu bản gốc ở chế độ không sửa trực tiếp.

Nhận lại cùng một tệp không được tạo thêm nghĩa vụ thanh toán. Tệp có cùng tên nhưng nội dung mới cần được nhận diện là phiên bản khác; BA phải làm rõ thay thế hay bổ sung, không nhập cả hai rồi cộng tất cả.

### Bước 2: Chuẩn hóa nhưng giữ dấu vết gốc

Chuẩn hóa mã đối tác, loại phí, đơn vị cân đo, dấu số tiền và ngày giờ. Giữ cả giá trị gốc lẫn giá trị đã chuẩn hóa. Không làm mất số 0 đầu mã vận đơn hoặc tự coi `2,5` và `2.500` là cùng một giá trị khi chưa xác định quy ước tệp.

Dòng không đọc được phải có lý do và được tính trong tổng kiểm soát. Không loại bỏ im lặng để số dòng còn lại trông như đã khớp.

### Bước 3: Ghép đối tượng và loại trùng

Ghép mã nội bộ với mã đối tác theo bảng ánh xạ được xác nhận. Kiểm tra:

- Cùng một dịch vụ có bị kê ở hai dòng, hai hóa đơn hoặc hai kỳ không?
- Một dòng có đang dùng mã vận đơn thay thế nhưng vẫn trỏ đến vận đơn gốc không?
- Dòng mới là phí mới, bản sửa của dòng cũ hay chứng từ điều chỉnh?
- Bản ghi quét có phải bản truyền lại của cùng sự kiện nguồn không?

Có hai mức chống trùng: **trùng bản ghi** khi nhập hoặc đồng bộ lại, và **trùng nghiệp vụ** khi hai mã dòng khác nhau vẫn đòi tiền cho cùng một dịch vụ. Chặn được mức thứ nhất chưa đủ.

### Bước 4: Tái lập phí kỳ vọng

Từ vận đơn, kiện, sự kiện và biểu phí đã chốt, tạo tập phí kỳ vọng độc lập với bảng kê đối tác. Việc độc lập này giúp tìm khoản thực sự phát sinh nhưng đối tác chưa kê.

Mỗi khoản cần giải thích được: sự kiện đủ điều kiện nào, cân nặng nào, bậc giá nào, số lần nào và quy tắc miễn phí nào. Nếu thiếu bằng chứng bắt buộc, ghi “chưa đủ căn cứ”, không dùng số 0 thay cho kết luận chưa biết.

### Bước 5: Đối chiếu ba chiều

Thực hiện lần lượt:

1. Nghiệp vụ thực hiện ↔ phí nội bộ đã tính, để tìm cả lỗi nội bộ.
2. Phí kỳ vọng đã kiểm chứng ↔ bảng kê đối tác, để phân loại từng khoản.
3. Bảng kê được chấp nhận ↔ hóa đơn và điều chỉnh liên quan, để kiểm soát tính đầy đủ, giá trị và ghi nhận trùng.

So tiền trước thuế với trước thuế, thuế với thuế và tổng với tổng nếu hồ sơ có các thành phần đó. Không so tổng đã gồm thuế trên một nguồn với cước chưa thuế ở nguồn khác. Việc xác định tính hợp lệ của chứng từ thuộc người phụ trách được phân công và quy định thực tế áp dụng, không suy từ công thức cước.

### Bước 6: Xử lý ngoại lệ và chốt phiên bản

Mỗi ngoại lệ có mã, loại nguyên nhân, khoản tiền, tham chiếu chứng từ/sự kiện, người xử lý và kết luận. Chỉ sau khi đủ căn cứ mới chọn chấp nhận, yêu cầu bổ sung, yêu cầu điều chỉnh hoặc chuyển kiểm tra nội bộ.

Chốt kết quả là một thao tác có thẩm quyền, tách khỏi nhập tệp và tính lại. Hồ sơ duyệt cần thể hiện cả phần còn tranh chấp. Thanh toán sau đó tham chiếu phiên bản đã duyệt, không tham chiếu một màn hình tổng tiền có thể thay đổi liên tục.

### Sơ đồ luồng kiểm soát đối chiếu

```mermaid
flowchart TD
    A["Nhận bảng kê và hóa đơn được phép truy cập"] --> B["Kiểm soát tệp, phiên bản và tổng đầu vào"]
    B --> C["Chuẩn hóa mã và phát hiện trùng bản ghi, trùng dịch vụ"]
    D["Biểu phí, bàn giao, POD và khoản thực thu"] --> E["Tái lập tập phí kỳ vọng độc lập"]
    C --> F["Ghép từng khoản và đối chiếu ba chiều"]
    E --> F
    F --> G{"Đủ bằng chứng và khớp từng khoản?"}
    G -->|Không| H["Lập ngoại lệ, giao người xác minh"]
    H --> I["Bổ sung hoặc điều chỉnh có dấu vết"]
    I --> F
    G -->|Có| J["Chốt phiên bản hồ sơ chờ duyệt"]
    J --> K["Người có thẩm quyền quyết định thanh toán"]
    D --> L["Đối chiếu COD thực thu và tiền chuyển riêng"]
```

Nhánh COD không đi tắt sang bù trừ phí. Nhánh đã khớp chỉ tạo hồ sơ chờ duyệt; sơ đồ không cấp quyền tự thanh toán hoặc tự yêu cầu đối tác sửa chứng từ.

## 6. Sản phẩm mẫu: tổng lệch nhỏ nhưng có nhiều lỗi khác nhau

### 6.1. Phạm vi và biểu phí giả định

Đối tác `DT-A` vận chuyển cho tài khoản `KHO-A`. Kỳ dịch vụ từ 00:00 ngày 01/06 đến hết ngày 07/06/2026, múi giờ `Asia/Ho_Chi_Minh`. Hạn nhận dữ liệu trước lần khóa là 10:00 ngày 09/06/2026. Các sự kiện trong bảng dưới đã được kiểm chứng, đều đến trước hạn này.

Tất cả số tiền là VND, **chưa thuế**. Phần thuế và điều kiện pháp lý của hóa đơn nằm ngoài phép tính của tình huống. Mọi vận đơn cùng tuyến, dịch vụ và phiên bản giá; không có phụ phí khác, miễn giảm hoặc phí hoàn.

| Khoản phí | Quy tắc đã thống nhất trong tình huống |
|---|---|
| Cước đi | Thu đúng một lần trên vận đơn khi đối tác đã nhận bàn giao hợp lệ; không phụ thuộc đã giao đủ người nhận hay chưa |
| Trọng lượng tính cước | Lấy lớn hơn giữa tổng cân nặng thực của các kiện và tổng trọng lượng quy đổi của các kiện thuộc vận đơn, sau đó làm tròn lên bội số 0,5 kg |
| Quy đổi | Mỗi kiện: dài × rộng × cao theo cm / 5.000, kết quả kg; cộng các kiện trước khi so với tổng cân nặng thực |
| Mức cước | Đến 2 kg: 22.000; mỗi 0,5 kg vượt 2 kg: thêm 3.000 |
| Giao lại | 7.000 cho mỗi lần giao lại thực sự đủ điều kiện: có lần trước thất bại hợp lệ, có phê duyệt điều phối trước lượt giao lại và có bằng chứng lượt giao lại |
| Phí COD | Khi giao đủ toàn vận đơn và có khoản thực thu hợp lệ: lớn hơn giữa 1% số thực thu và 5.000; chưa thỏa điều kiện thì chưa phát sinh phí này |
| Chuyển tiền COD | Chuyển nguyên số thực thu; phí dịch vụ lập riêng, không tự khấu trừ vào tiền chuyển |
| Sai số tự chấp nhận | 0 VND trong bài tập; không bù sai lệch giữa các loại phí |

Công thức minh họa với vận đơn đã đủ điều kiện thu cước đi:

```text
W = làm tròn lên bội 0,5 của max(tổng kg thực, tổng kg quy đổi)
Cước đi = 22.000 + max(0, (W - 2) / 0,5) × 3.000
```

### 6.2. Dữ liệu nghiệp vụ đã kiểm chứng

| Vận đơn | Số kiện | Tổng kg thực | Tổng kg quy đổi | Bằng chứng vận hành và COD |
|---|---:|---:|---:|---|
| VD-001 | 1 | 1,6 | 1,2 | Đã nhận bàn giao, đã giao đủ; thực thu COD 500.000, đã chuyển 500.000 |
| VD-002 | 2 | 3,1 | 4,2 | Đã nhận đủ hai kiện từ kho; mới giao K-21, K-22 chưa giao; COD dự kiến 800.000 nhưng chưa thu khoản nào |
| VD-003 | 1 | 2,0 | 1,5 | Đã nhận bàn giao; lượt L-31 thất bại, lượt L-32 giao đủ sau phê duyệt hợp lệ; thực thu COD 200.000, đã chuyển 198.000 |
| VD-004 | 1 | 1,2 | 1,0 | Đã nhận bàn giao, đã giao đủ; không COD; chỉ có một sự kiện phát sinh cước đi |
| VD-005 | 1 | 2,4 | 2,2 | Nhận bàn giao lúc 20:00 ngày 07/06; đồng bộ lúc 08:00 ngày 08/06 sau mất kết nối; không COD |

`VD-001` và `VD-002` thuộc cùng đơn `DH-100`, nhưng mỗi vận đơn được tính cước đi riêng theo thỏa thuận. `VD-003` có hai bản truyền của cùng sự kiện giao lại `E-32`, cùng mã lần giao `L-32`; bản thứ hai là đồng bộ lại, không phải lượt giao mới. Khoản COD đã đến hạn chuyển và các số “đã chuyển” đã được ghép với giao dịch ngân hàng hợp lệ trước lần khóa. Chưa có căn cứ giải thích 2.000 thiếu ở `VD-003`.

### 6.3. Dữ liệu đối tác kê

Bảng kê `BK-0607-v1` gồm các dòng sau. Hóa đơn giả định `HD-0607` tham chiếu đúng bảng kê này với tổng trước thuế 154.000; chưa có chứng từ điều chỉnh. Tổng tiền giữa hóa đơn và bảng kê vì vậy đang khớp.

| Dòng | Vận đơn | Khoản kê | Số tiền |
|---|---|---|---:|
| 01 | VD-001 | Cước đi | 22.000 |
| 02 | VD-001 | Phí COD | 5.000 |
| 03 | VD-002 | Cước đi, đối tác dùng 4,0 kg | 34.000 |
| 04 | VD-002 | Phí COD tính trên 800.000 dự kiến | 8.000 |
| 05 | VD-003 | Cước đi | 22.000 |
| 06 | VD-003 | Giao lại, tính hai lần từ hai bản truyền E-32 | 14.000 |
| 07 | VD-003 | Phí COD | 5.000 |
| 08 | VD-004 | Cước đi | 22.000 |
| 09 | VD-004 | Cước đi, mã dòng khác nhưng cùng dịch vụ dòng 08 | 22.000 |

Không có dòng của `VD-005`. Khi đối chiếu, cần tạo ngoại lệ “thiếu khoản trên bảng kê” từ tập phí kỳ vọng, thay vì chỉ duyệt chín dòng nhận được.

### 6.4. Câu hỏi tự giải

1. Tính trọng lượng làm tròn và cước đi đúng của từng vận đơn.
2. Khoản giao lại và phí COD nào đủ điều kiện? Bằng chứng nào quyết định?
3. Tính tổng kỳ vọng, tổng đối tác kê, tổng kê cao, tổng kê thấp và sai lệch ròng.
4. Vì sao hóa đơn khớp bảng kê vẫn chưa thể coi là đối chiếu xong?
5. Khoản COD thiếu 2.000 có được dùng để bù phí dịch vụ đang tranh chấp không?

## 7. Sản phẩm đầu ra và phân tích thiết kế

<details>
<summary>Xem lời giải và hồ sơ đối chiếu hoàn chỉnh cho năm yêu cầu ở mục 6.4</summary>

### 7.1. Tái tính theo đúng đối tượng

- `VD-001`: max(1,6; 1,2) làm tròn thành 2 kg, cước 22.000. Phí COD max(5.000; 1% × 500.000) = 5.000. Tổng phí kỳ vọng 27.000.
- `VD-002`: max(3,1; 4,2) làm tròn thành 4,5 kg. Cước = 22.000 + 5 × 3.000 = 37.000. Giao một kiện chưa thỏa điều kiện thu COD toàn vận đơn; không có thực thu, nên phí COD kỳ vọng bằng 0 theo dữ kiện đã biết. Tổng kỳ vọng 37.000.
- `VD-003`: trọng lượng 2 kg, cước 22.000. Chỉ `L-32` là một lần giao lại đủ điều kiện, phí 7.000. Phí COD max(5.000; 1% × 200.000) = 5.000. Tổng kỳ vọng 34.000.
- `VD-004`: làm tròn thành 1,5 kg, vẫn ở bậc đến 2 kg, cước 22.000. Không phát sinh cước đi lần thứ hai.
- `VD-005`: làm tròn thành 2,5 kg, cước 25.000. Sự kiện phát sinh trong kỳ và đến trước hạn khóa nên phải có trong tập phí kỳ vọng của kỳ này.

### 7.2. Bảng kết quả theo khoản phí

| Vận đơn / khoản | Kỳ vọng | Đối tác kê | Sai lệch | Nhận định |
|---|---:|---:|---:|---|
| VD-001 / cước đi | 22.000 | 22.000 | 0 | Khớp |
| VD-001 / COD | 5.000 | 5.000 | 0 | Khớp |
| VD-002 / cước đi | 37.000 | 34.000 | -3.000 | Sai trọng lượng tính cước hoặc làm tròn |
| VD-002 / COD | 0 | 8.000 | +8.000 | Chưa đủ điều kiện phát sinh |
| VD-003 / cước đi | 22.000 | 22.000 | 0 | Khớp |
| VD-003 / giao lại | 7.000 | 14.000 | +7.000 | Kê trùng cùng lượt giao lại |
| VD-003 / COD | 5.000 | 5.000 | 0 | Phí đúng; tiền thu hộ vẫn có ngoại lệ riêng |
| VD-004 / cước đi | 22.000 | 44.000 | +22.000 | Trùng dịch vụ giữa dòng 08 và 09 |
| VD-005 / cước đi | 25.000 | 0 | -25.000 | Thiếu khoản phí của sự kiện trong kỳ |
| **Tổng** | **145.000** | **154.000** | **+9.000** | Có nhiều nguyên nhân, không kết luận chỉ từ tổng |

Kiểm tra chéo:

```text
Tổng cước đi kỳ vọng = 22.000 + 37.000 + 22.000 + 22.000 + 25.000 = 128.000
Tổng giao lại kỳ vọng = 7.000
Tổng phí COD kỳ vọng = 10.000
Tổng kỳ vọng = 145.000

Tổng khoản kê cao = 8.000 + 7.000 + 22.000 = 37.000
Tổng khoản kê thấp/thiếu = 3.000 + 25.000 = 28.000
Sai lệch ròng = 37.000 - 28.000 = 9.000
```

Không chỉ đề nghị đối tác giảm 9.000 rồi bỏ các dòng sai. Cần sửa hoặc giải trình từng khoản để hồ sơ vẫn phản ánh đúng dịch vụ, kỳ và loại phí.

Về số học, lấy 154.000 trừ 37.000 khoản đang kê cao còn 117.000 trên các khoản đã kê. Thêm 28.000 phí kỳ vọng còn thiếu mới đạt 145.000. **117.000 không phải số tiền tự động được duyệt; 145.000 cũng không phải căn cứ tự thanh toán phần chưa có hồ sơ phù hợp.** Việc chấp nhận một phần dòng/hóa đơn hay chờ hồ sơ sửa phải theo quy trình chứng từ và thẩm quyền thực tế đã thống nhất.

### 7.3. Tách đối chiếu COD khỏi đối chiếu phí

Trong tập dữ kiện này:

```text
Tổng COD thực thu = 500.000 + 200.000 = 700.000
Tổng đã chuyển = 500.000 + 198.000 = 698.000
COD đến hạn còn chưa khớp = 2.000
```

800.000 COD dự kiến của `VD-002` chưa thu, không được cộng vào thực thu hoặc khoản thiếu chuyển. Khoản 2.000 của `VD-003` phải gắn với mã khoản thu, bảng kê chuyển tiền và giao dịch ngân hàng để điều tra. Chưa đủ căn cứ gọi đó là mất tiền, sai người thu hay phí bị khấu trừ.

Theo thỏa thuận của bài tập, phí dịch vụ được lập riêng nên không có quyền tự lấy 2.000 làm phí hoặc bù vào sai lệch phí 9.000. Kết quả cần hai luồng theo dõi: **sai lệch phí dịch vụ** và **sai lệch nghĩa vụ chuyển tiền thu hộ**. Một luồng đã khớp không tự đóng luồng còn lại.

### 7.4. Hồ sơ kết quả có thể bàn giao

Bảng ở mục 7.2 là chi tiết khoản phí của hồ sơ minh họa `DS-DTA-0607-v1`. Phần tổng hợp và phân việc dưới đây đi cùng bảng đó, không thay thế chi tiết:

| Trường / nhóm xử lý | Giá trị đầu ra hoặc quyết định đề xuất |
|---|---|
| Phạm vi | DT-A / KHO-A; kỳ 01–07/06/2026; VND trước thuế; dữ liệu nhận trước 10:00 ngày 09/06 |
| Chuỗi hồ sơ | BK-0607-v1 → HD-0607; chưa có điều chỉnh; lưu phiên bản giá của tình huống |
| Tổng đối chiếu | Kỳ vọng 145.000; bảng kê và hóa đơn 154.000; kê cao 37.000; kê thấp/thiếu 28.000; ròng +9.000 |
| VD-002 / cước đi | Đối soát xác minh cơ sở 4,5 kg từ tổng kiện, đề xuất bổ sung 3.000 theo hồ sơ phù hợp |
| VD-002 / phí COD | Vận hành xác nhận mới giao K-21, chưa thu COD; đề xuất bỏ/điều chỉnh 8.000 chưa phát sinh |
| VD-003 / giao lại | Vận hành xác nhận E-32 và L-32 là một lượt; đề xuất bỏ/điều chỉnh 7.000 kê trùng |
| VD-004 / cước đi | Đối soát nối dòng 08 và 09 về cùng dịch vụ; đề xuất bỏ/điều chỉnh 22.000 dòng thừa |
| VD-005 / cước đi | Đối soát giữ sự kiện 07/06, bản nhận 08/06 trước hạn khóa; đề xuất bổ sung hồ sơ 25.000 trong kỳ |
| Luồng COD riêng | Thực thu 700.000, đã chuyển 698.000; quản lý COD xác minh 2.000 thiếu chuyển của VD-003, không bù phí |
| Trạng thái hồ sơ | Chờ kết luận ngoại lệ và hoàn thiện hồ sơ chứng từ; chưa ghi nhận đã duyệt hoặc đã thanh toán |
| Điều kiện chuyển bước | Mỗi khoản có kết luận, bằng chứng trong quyền truy cập, người xác nhận và hồ sơ điều chỉnh cần thiết; sau đó người có thẩm quyền chốt phiên bản duyệt |

Như vậy, người nhận bàn giao có đủ phạm vi, số kiểm soát, từng khoản cần xử lý, đầu mối và điều kiện chuyển bước. Hồ sơ không khẳng định hóa đơn đã hợp lệ về pháp lý, cũng không gửi yêu cầu điều chỉnh cho đối tác khi chưa được người phụ trách cho phép.

### 7.5. Vì sao chọn thiết kế này và cách xử lý biên

1. **Dựng phí kỳ vọng độc lập:** tập sự kiện bàn giao có VD-005 dù bảng kê không có. Nếu lấy bảng kê làm danh sách gốc duy nhất thì không tìm thấy 25.000 bị thiếu.
2. **Gắn khóa với đơn vị phát sinh:** cước đi theo vận đơn; giao lại theo L-32 và sự kiện E-32. Cùng đơn DH-100 không được gộp cước VD-001 với VD-002, còn hai bản truyền E-32 không được nhân đôi phí.
3. **Tách điều kiện từng khoản khỏi trạng thái tổng:** VD-002 đã phát sinh cước đi 37.000 từ nhận bàn giao, nhưng chưa phát sinh phí COD. POD một kiện không nâng toàn vận đơn lên giao đủ.
4. **Tách phép tính khỏi quyền duyệt:** 145.000 là tổng phí kỳ vọng được tái lập, không phải lệnh trả tiền. Khoản thu hộ thiếu 2.000 cần kết luận riêng ngay cả khi sau đó hồ sơ phí đã được sửa khớp.

**Nhánh biên độc lập:** nếu bằng chứng bàn giao của VD-005 chỉ đến sau 10:00 ngày 09/06, khác dữ kiện chính, không ghi đè hồ sơ đã khóa để thêm 25.000. Tạo ngoại lệ dữ liệu muộn, giữ cả hai thời điểm, trình quyết định mở lại hoặc ghi điều chỉnh ở kỳ phù hợp; giữ nguyên phiên bản cũ để truy vết. Nhánh này không được cộng thêm vào tổng 145.000 của dữ kiện chính.

</details>

## 8. Ngoại lệ, trách nhiệm và dấu vết xử lý

| Ngoại lệ | Kiểm tra đầu tiên | Đầu mối xác minh | Điều kiện đóng |
|---|---|---|---|
| Chênh cân hoặc quy đổi | Danh sách kiện, đơn vị đo, phiếu cân, thứ tự cộng và làm tròn | Kho và người quản lý biểu phí | Có số đo được chấp nhận và tái tính được |
| Phí không có dịch vụ | Sự kiện phát sinh, phạm vi POD, điều kiện thu | Vận hành giao nhận | Chứng minh dịch vụ hoặc loại bỏ/điều chỉnh khoản kê |
| Trùng lượt giao, trùng cước | Mã sự kiện, lần giao, chặng, kỳ và lịch sử đã kê | Vận hành và đối soát | Xác định khoản duy nhất hợp lệ, xử lý dòng thừa có lưu dấu |
| Thiếu khoản phí | Tập phí kỳ vọng và thời điểm sự kiện/nhận dữ liệu | Đối soát và đầu mối hồ sơ | Có quyết định bổ sung đúng hồ sơ/kỳ hoặc kết luận không phát sinh |
| Hóa đơn không khớp bảng kê | Phiên bản bảng kê, dòng tổng hợp, điều chỉnh, thuế và tiền tệ | Kế toán/đầu mối chứng từ | Đủ chuỗi tham chiếu và giá trị khớp theo quy tắc áp dụng |
| COD chưa khớp | Khoản thực thu, hạn chuyển, bảng kê, giao dịch ngân hàng | Bộ phận quản lý COD/tài chính | Ghép đủ tiền hoặc có kết luận điều chỉnh được duyệt |

Một hồ sơ ngoại lệ nên có các trạng thái như `Mới phát hiện → Đang xác minh → Chờ bổ sung/Đang tranh chấp → Đã có kết luận`. “Đã có kết luận” phải nêu rõ chấp nhận số gốc, chấp nhận giá trị sửa hay bác bỏ khoản phí. Nó khác với trạng thái `Đã duyệt thanh toán` và `Đã thanh toán` của hồ sơ tài chính.

Không để thao tác đóng tranh chấp tự sửa trạng thái giao hàng. Tương tự, người sửa kết quả giao không được tự phê duyệt khoản phí tăng thêm do chính sửa đổi đó. Có thể một người kiêm vai trò trong đơn vị nhỏ, nhưng quyền và bước kiểm soát vẫn cần được xác định rõ.

Dấu vết tối thiểu của một lần điều chỉnh gồm giá trị trước/sau, lý do, bằng chứng, người đề xuất, người duyệt, thời điểm và khoản gốc bị ảnh hưởng. Không xóa dòng gốc hoặc sửa nhật ký quét để làm mất chênh lệch. Khi dùng chứng từ điều chỉnh, phải tính tác động thuần của gốc và điều chỉnh, không cộng như hai khoản phí độc lập.

## 9. Quy tắc đặc biệt cho giao một phần, quét trùng và mất kết nối

### Giao một phần

Trạng thái kiện và vận đơn cần tách riêng. Trước khi tính phí theo “giao thành công”, BA phải xác định thành công toàn vận đơn hay từng kiện và trường hợp thiếu kiện được xử lý ra sao. Trong bài tập, cước đi đã phát sinh khi nhận bàn giao, nhưng phí COD chưa phát sinh nếu chưa giao đủ và chưa có thực thu hợp lệ. Không lấy cùng một trạng thái chung để quyết định mọi khoản phí.

Nếu hợp đồng khác cho phép thu COD một phần, phải bổ sung khoản thu riêng, số được phép thu, phần hàng tương ứng, bằng chứng chấp thuận và quy tắc tính phí. Không áp dụng ngầm quy tắc đó cho ví dụ hiện tại.

### Quét trùng

Truyền lại cùng `source_event_id` phải giữ nguyên hiệu lực nghiệp vụ, không tăng số lần giao hoặc số lần thu phí. Nếu hai sự kiện có mã khác nhau nhưng nghi cùng một lượt thực tế, cần kiểm tra ngữ nghĩa theo vận đơn, lần giao, thiết bị, thời gian và bằng chứng; không xóa tự động chỉ vì chúng gần nhau về thời gian. Hai lượt hợp lệ cũng có thể xảy ra gần nhau.

### Cập nhật sai thứ tự

Một bản ghi “giao thất bại” đến muộn sau POD giao đủ không được tự hạ trạng thái cuối cùng hoặc tạo lại phí giao lại. Đánh giá theo mã lần giao, thứ tự thực hiện, thời điểm có độ tin cậy phù hợp và quy tắc sửa sai. Sự kiện mâu thuẫn cần được treo xác minh, không giải bằng cách luôn lấy bản ghi nhận gần nhất.

### Mất kết nối và dữ liệu đến sau khi khóa

Sự kiện trong kỳ đồng bộ trước hạn khóa được xử lý theo quy tắc của kỳ. Sự kiện đến sau hạn phải mang dấu “đến muộn”, giữ cả thời điểm xảy ra và nhận. Nếu ảnh hưởng hồ sơ đã duyệt, phát sinh yêu cầu mở lại hoặc khoản điều chỉnh có phê duyệt; không thay đổi hồi tố không dấu vết.

### COD bị sửa sau giao

Sửa số COD dự kiến không được tự sửa số đã thu. Sửa số thực thu phải có hồ sơ chứng minh và kiểm soát quyền; sau đó tính lại tác động đến phí COD và nghĩa vụ chuyển tiền ở các hồ sơ liên quan. Không đóng ngoại lệ tiền chỉ vì tổng cước đã khớp.

## 10. Tiêu chí nghiệm thu có thể kiểm chứng

Các tiêu chí dưới đây kiểm tra quy tắc logistics, không chỉ kiểm tra giao diện có hiển thị số tiền.

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả cần có |
|---|---|---|
| Một đơn, hai vận đơn | DH-100 có VD-001, VD-002 theo dữ kiện bài | Tính cước từng vận đơn; không gộp hai vận đơn thành một bậc cân |
| Nhiều kiện một vận đơn | VD-002 có tổng quy đổi 4,2 kg | Làm tròn thành 4,5 kg sau khi cộng theo quy tắc; cước 37.000 |
| Giao một phần | Chỉ K-21 được POD, COD chưa thu | Không đánh dấu toàn VD-002 giao đủ; phí COD bằng 0; cước đi vẫn 37.000 |
| Giao lại hợp lệ | Có L-31 thất bại và phê duyệt trước L-32 | Ghi nhận đúng một phí 7.000 cho L-32 |
| Đồng bộ quét lặp | Nhận hai bản E-32, cùng L-32 | Không tạo lần giao mới hoặc thêm 7.000 phí; vẫn tra được lịch sử nhận dữ liệu |
| Sự kiện khác mã nhưng nghi trùng | Hai mã dòng phí cùng một dịch vụ VD-004 | Đưa ra ngoại lệ trùng nghiệp vụ, không duyệt chỉ vì mã dòng khác nhau |
| Bản ghi sai thứ tự | Bản thất bại của lượt trước đến sau POD lượt sau | Không hạ trạng thái giao đủ hoặc sinh thêm phí khi không có căn cứ |
| Mất kết nối | VD-005 xảy ra 07/06, nhận 08/06 trước hạn khóa | Có 25.000 trong tập kỳ vọng của kỳ đang xét, dù bảng kê chưa có |
| Sự kiện đến sau khóa | Thêm sự kiện ảnh hưởng hồ sơ đã duyệt | Tạo ngoại lệ và phiên bản/điều chỉnh có kiểm soát; số đã duyệt không tự đổi |
| Biểu phí đổi hiệu lực | Hai sự kiện ở hai phía mốc đổi giá giả định | Chọn giá theo mốc phát sinh đã thỏa thuận, lưu phiên bản; không dùng giá hiện tại cho mọi kỳ |
| Nhập lại bảng kê | Nhập lại BK-0607-v1 không đổi nội dung | Số dòng có hiệu lực, nghĩa vụ phí và tổng không tăng |
| Khớp tổng nhưng lệch dòng | Hóa đơn và bảng kê cùng 154.000 như bài | Vẫn phát hiện từng sai lệch; không tự đóng đối chiếu |
| Kiểm soát tổng | Chạy toàn bộ bộ dữ kiện | Kỳ vọng 145.000; đối tác kê 154.000; kê cao 37.000; kê thấp 28.000; ròng +9.000 |
| COD thiếu chuyển | Thực thu VD-003 là 200.000, đã chuyển 198.000 | Ngoại lệ COD 2.000 riêng; không đổi phí COD 5.000 hoặc bù sang phí dịch vụ |
| Thiếu bằng chứng | Có dòng giao lại nhưng chưa có phê duyệt/POD cần thiết | Trạng thái chưa đủ căn cứ; không tự coi là hợp lệ, cũng không tự khẳng định phí bằng 0 |
| Quyền và kiểm toán | Người không có quyền cố đóng tranh chấp/duyệt tiền | Không đổi kết quả có hiệu lực; lưu sự kiện kiểm soát phù hợp, không lộ bằng chứng ngoài quyền |

Đối với một phép tính thay đổi do sửa nội bộ, nghiệm thu thêm khả năng giải thích vì sao số cũ khác số mới. Người xử lý cần nhìn được thay đổi trọng lượng, loại phí hoặc sự kiện nguồn, thay vì chỉ thấy tổng tiền được tính lại.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Coi mọi dòng bảng kê là dịch vụ đã thực hiện | Bảng kê là yêu cầu tính tiền, có thể chứa phí chưa phát sinh hoặc thiếu chứng minh | Nối từng khoản về mốc thu phí và bằng chứng bắt buộc; dòng thiếu hồ sơ mang trạng thái chưa đủ căn cứ, không tự duyệt |
| Chỉ so các dòng đối tác đã gửi | Không có tập kỳ vọng độc lập nên bỏ sót dịch vụ như VD-005 | Tạo tập phí từ sự kiện đủ điều kiện rồi ghép hai chiều; sinh ngoại lệ cho khoản kỳ vọng không có trên bảng kê |
| Dùng mã đơn hàng cho mọi loại phí | Một đơn có nhiều vận đơn, một vận đơn có nhiều kiện; gộp sai bậc cân hoặc nhân sai sản lượng | Xác định khóa theo loại phí: cước đi theo vận đơn, xử lý kiện theo kiện, giao lại theo mã lần giao đủ điều kiện |
| Dùng trạng thái giao đủ để quyết định tất cả phí | Cước đi có thể đã phát sinh từ bàn giao trong khi COD chưa đủ điều kiện; bỏ hoặc thu sai khoản | Lập điều kiện riêng cho từng loại phí; VD-002 giữ cước đi 37.000 nhưng không tạo phí COD từ 800.000 dự kiến |
| Duyệt theo tổng ròng +9.000 | Kê cao và kê thiếu bù nhau che lỗi dòng, để lại lịch sử sai và nguy cơ trả trùng | Báo cáo đồng thời kê cao 37.000, kê thấp 28.000 và ròng +9.000; kết luận từng khoản trước khi chốt |
| Tính phí COD bằng số tiền chuyển ròng hoặc lấy thiếu chuyển để bù cước | Trộn cơ sở tính phí với nghĩa vụ chuyển tiền, che khoản chưa chuyển | Tính phí theo khoản thực thu đủ điều kiện; ghép tiền chuyển riêng với ngân hàng; VD-003 vẫn có phí 5.000 và ngoại lệ tiền 2.000 |
| Dùng thời gian nhận dữ liệu làm kỳ dịch vụ hoặc luôn lấy cập nhật mới nhận | Mất kết nối làm sai kỳ; trạng thái thất bại đến muộn có thể hạ trạng thái giao đủ | Giữ occurred_at và received_at, xét hạn khóa và trình tự lần giao; dữ liệu sau khóa qua ngoại lệ, không âm thầm sửa phiên bản duyệt |
| Cho một trạng thái “đã khớp” đại diện cả thanh toán | Khớp số không chứng minh đủ hồ sơ, có quyền duyệt hoặc đã trả tiền | Tách kết quả đối chiếu, tình trạng bằng chứng, phê duyệt và thanh toán; chỉ đổi từng trạng thái khi đủ căn cứ tương ứng |
| Xóa dòng trùng hoặc sửa nhật ký để tổng tiền khớp | Mất dấu vết nguồn và trách nhiệm bàn giao, không còn tái lập được số cũ | Giữ bản gốc, đánh dấu bản truyền lặp/dòng bị thay thế, liên kết điều chỉnh với khoản gốc và lưu giá trị trước/sau cùng người duyệt |

## Bài thực hành

Bốn bài dưới đây độc lập, dùng hàng thông thường và hồ sơ giả định đã được phép đối chiếu. Không cộng số liệu giữa các bài; mọi số tiền là VND trước thuế, sai số chấp nhận là 0.

### Bài 1 — Tái tính một khoản cước

Vận đơn `BT1-A` đã được đối tác nhận bàn giao đủ điều kiện. Tổng cân thực 2,2 kg, tổng quy đổi 2,6 kg. Quy tắc: lấy số lớn hơn, làm tròn lên bội 0,5 kg; đến 2 kg thu 22.000, mỗi 0,5 kg vượt thêm 3.000. Bảng kê thu 31.000 vì dùng 3,5 kg; hóa đơn tham chiếu bảng kê cũng ghi 31.000, không có phí khác.

**Đầu ra:** trọng lượng tính cước, tiền kỳ vọng, sai lệch có dấu và kết luận về việc “hóa đơn khớp bảng kê”. Nêu đúng căn cứ cần giữ để đề xuất sửa.

### Bài 2 — Phân biệt truyền lặp và nghi trùng nghiệp vụ

Vận đơn `BT2-A` có L-61 thất bại hợp lệ. L-62 đã được phê duyệt trước lượt giao lại và có POD; sự kiện E-62 được nhận hai lần với cùng nội dung. Bảng kê có ba dòng 7.000: hai dòng cùng tham chiếu E-62/L-62, một dòng tham chiếu E-63/L-63. Dòng thứ ba có mã khác nhưng thiếu POD và thiếu chứng minh là lượt thực tế riêng; hiện chưa kết luận trùng hay phát sinh mới. Phí giao lại là 7.000 mỗi lượt đủ điều kiện, cần cả phê duyệt và bằng chứng lượt giao.

**Đầu ra:** bảng phân loại ba dòng thành đủ căn cứ, trùng xác định hoặc chờ xác minh; tổng từng nhóm; các kiểm tra cần có để đóng dòng E-63. Không tự giả định mọi mã khác nhau là lượt khác.

### Bài 3 — Mất kết nối, khóa kỳ và cập nhật sai thứ tự

Kỳ dịch vụ kết thúc hết 07/06/2026, hạn nhận dữ liệu là 10:00 ngày 09/06/2026, cùng múi giờ Asia/Ho_Chi_Minh. Cước phát sinh khi nhận bàn giao. `BT3-A` bàn giao lúc 18:00 ngày 07/06, nhận dữ liệu lúc 08:00 ngày 08/06, cước đã kiểm chứng 22.000. `BT3-B` bàn giao lúc 21:00 ngày 07/06, chỉ đồng bộ lúc 11:00 ngày 09/06, cước đã kiểm chứng 25.000. Hồ sơ kỳ đã khóa và duyệt 22.000 lúc 10:00 ngày 09/06. Với BT3-A, POD giao đủ lúc 20:00 ngày 07/06 đã được xác nhận trước khóa; bản ghi lần giao trước thất bại lúc 19:00 ngày 07/06 đến lúc 12:00 ngày 09/06. Không có yêu cầu hay bằng chứng dịch vụ mới.

**Đầu ra:** phân loại kỳ và cách xử lý hai khoản cước; số tiền của phiên bản đã duyệt trước/sau khi nhận dữ liệu muộn; quyết định trạng thái giao của BT3-A và hồ sơ cần tạo nếu muốn sửa số tiền.

### Bài 4 — Thiết kế hồ sơ đối chiếu phí và COD riêng

Cước đã kiểm chứng của `BT4-A`, `BT4-B`, `BT4-C` lần lượt là 22.000, 31.000 và 25.000, đều đủ điều kiện trong kỳ. BT4-A giao đủ, thực thu COD 500.000, đã đến hạn chuyển nhưng ngân hàng mới xác nhận 498.000. BT4-B mới giao một phần, COD dự kiến 800.000 và thực thu 0. BT4-C không COD. Quy tắc phí COD: chỉ khi giao đủ và có thực thu hợp lệ, lấy lớn hơn giữa 1% thực thu và 5.000. Phí lập riêng, không được khấu trừ vào tiền chuyển.

| Dòng bảng kê | Đối tượng và khoản phí | Tiền kê |
|---|---|---:|
| 1 | BT4-A / cước đi | 22.000 |
| 2 | BT4-A / phí COD | 5.000 |
| 3 | BT4-B / cước đi | 28.000 |
| 4 | BT4-B / phí COD trên dự kiến | 8.000 |
| 5 | BT4-A / cùng cước đi dòng 1, không có dịch vụ thứ hai | 22.000 |

Hóa đơn ghi đúng 85.000 trước thuế và tham chiếu năm dòng này; chưa có điều chỉnh. Không có dòng BT4-C. Mọi dữ kiện đã kiểm chứng ngoài khoản thiếu chuyển chưa có giải trình.

**Đầu ra:** bảng kỳ vọng–kê–sai lệch từng khoản; tổng kỳ vọng, tổng kê cao, tổng kê thấp và ròng; hồ sơ ngoại lệ COD riêng; ít nhất ba tiêu chí Given–When–Then để nghiệm thu giao một phần, nhập lặp hoặc thiếu khoản và tiền chuyển COD. Ghi điều kiện trước khi hồ sơ được chuyển duyệt, không tự tuyên bố đã thanh toán.

<details>
<summary>Đáp án gợi ý bốn bài thực hành</summary>

**Bài 1:** max(2,2; 2,6) = 2,6 kg, làm tròn thành 3,0 kg. Cước = 22.000 + 2 × 3.000 = **28.000**; sai lệch = 31.000 − 28.000 = **+3.000**. Hóa đơn khớp bảng kê nhưng cùng chứa sai cơ sở cân nên chưa thể đóng đối chiếu. Giữ danh sách kiện, số đo đã chấp nhận, quy tắc làm tròn và phiên bản biểu phí để đề xuất điều chỉnh đúng khoản; người có thẩm quyền xử lý chứng từ quyết định bước tiếp theo.

**Bài 2:**

| Dòng | Phân loại | Giá trị | Lý do / hướng xử lý |
|---|---|---:|---|
| E-62/L-62 thứ nhất | Đủ căn cứ | 7.000 | Có thất bại trước, phê duyệt trước và POD |
| E-62/L-62 thứ hai | Trùng xác định | 7.000 | Chỉ là cùng lượt và cùng sự kiện được truyền lại; giữ dấu vết nhưng không nhân nghĩa vụ |
| E-63/L-63 | Chờ xác minh | 7.000 | Khác mã không chứng minh khác lượt, nhưng thiếu hồ sơ cũng chưa chứng minh là trùng |

Tổng kê 21.000 gồm **7.000 đủ căn cứ, 7.000 trùng và 7.000 chờ xác minh**. Để đóng E-63 cần kiểm tra trình tự lượt, nhật ký giao, phê duyệt trước, POD và liên hệ với L-62; kết luận hoặc là lượt riêng đủ điều kiện, hoặc bản ghi trùng, hoặc không đủ căn cứ thu theo quy trình. Không gán phần chưa biết thành phí 0 đã xác nhận và không tự duyệt nó.

**Bài 3:** BT3-A phát sinh trong kỳ, nhận trước khóa nên 22.000 nằm trong phiên bản duyệt. BT3-B cũng có mốc phát sinh trong kỳ nhưng nhận sau khóa, phải vào ngoại lệ dữ liệu muộn; ngày nhận không tự biến nó thành dịch vụ kỳ sau. Phiên bản đã duyệt giữ **22.000 trước và sau** khi nhận dữ liệu muộn. Muốn đưa thêm 25.000 vào hồ sơ phải có quyết định mở lại/phiên bản mới hoặc điều chỉnh kỳ phù hợp theo thỏa thuận, không tự nâng số duyệt lên 47.000. Bản thất bại lúc 19:00 thuộc lượt trước POD lúc 20:00, nên không hạ trạng thái giao đủ và không tạo phí mới chỉ vì nhận muộn; giữ thứ tự sự kiện để giải thích.

**Bài 4:**

| Khoản | Kỳ vọng | Kê | Sai lệch |
|---|---:|---:|---:|
| BT4-A / cước đi, gồm dòng 1 và 5 | 22.000 | 44.000 | +22.000 |
| BT4-A / phí COD | 5.000 | 5.000 | 0 |
| BT4-B / cước đi | 31.000 | 28.000 | -3.000 |
| BT4-B / phí COD | 0 | 8.000 | +8.000 |
| BT4-C / cước đi | 25.000 | 0 | -25.000 |
| **Tổng** | **83.000** | **85.000** | **+2.000** |

Kê cao **30.000**, kê thấp/thiếu **28.000**, ròng **+2.000**. BT4-A có phí COD max(1% × 500.000; 5.000) = 5.000; thiếu chuyển **2.000** (500.000 − 498.000) là ngoại lệ COD riêng. BT4-B chưa giao đủ và chưa thực thu nên chưa phát sinh phí COD, không cộng 800.000 dự kiến vào COD thực thu.

Bộ tiêu chí nghiệm thu mẫu:

1. **Given** BT4-B mới giao một phần và thực thu 0, **When** tái tính, **Then** giữ cước đi 31.000, phí COD 0 và không chuyển toàn vận đơn sang giao đủ.
2. **Given** cùng bảng kê được nhập lại không đổi, **When** tiếp nhận lần hai, **Then** tổng kê có hiệu lực vẫn 85.000, không thành 170.000 và vẫn phát hiện dòng 5 trùng dịch vụ dòng 1. Nhập chống lặp không được hợp thức hóa dòng trùng sẵn có trong tệp.
3. **Given** BT4-C có bàn giao đủ điều kiện nhưng không có dòng kê, **When** ghép hai chiều, **Then** sinh ngoại lệ thiếu 25.000, không bỏ qua BT4-C.
4. **Given** BT4-A thực thu 500.000 và chuyển 498.000, **When** đối chiếu COD, **Then** mở ngoại lệ 2.000, không giảm phí COD hoặc bù vào chênh phí ròng.

Chuyển hồ sơ duyệt chỉ sau khi kết luận từng ngoại lệ phí, có bằng chứng và hồ sơ sửa/bổ sung cần thiết, lưu phiên bản cùng người xác nhận theo thẩm quyền. Trạng thái và người xử lý COD còn mở được thể hiện riêng; việc có cho phép duyệt phần phí trong khi COD còn mở hay không phải theo quy trình đã thống nhất, không suy ra từ tổng 83.000.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một mã vận đơn vẫn có thể có nhiều đơn vị đối chiếu phí khác nhau?
2. Tổng hóa đơn bằng tổng bảng kê có chứng minh từng dịch vụ hợp lệ hoặc đủ điều kiện thanh toán không? Vì sao?
3. Khác nhau giữa trùng bản ghi và trùng nghiệp vụ là gì? Vì sao kiểm tra mã dòng duy nhất chưa đủ?
4. Khi thiếu bằng chứng giao lại bắt buộc, tại sao “chưa đủ căn cứ” không đồng nghĩa với “phí chắc chắn bằng 0”?
5. Vì sao phải giữ cả thời điểm thực hiện, thời điểm nhận dữ liệu và phiên bản chốt khi thiết bị mất kết nối?
6. Một ngoại lệ phí đã đóng có tự đóng ngoại lệ COD hoặc thay trạng thái giao hàng không? Giải thích cách tách trách nhiệm.

<details>
<summary>Đáp án gợi ý sáu câu hỏi tự kiểm tra</summary>

1. **Vận đơn chỉ là đối tượng vận chuyển chung.** Cước đi có thể theo vận đơn, xử lý theo kiện, giao lại theo lượt và hoàn theo chặng. Khóa đối chiếu phải theo đơn vị tính của từng phí để không nhân sai sản lượng hoặc ghép nhầm dịch vụ.
2. **Không.** Hai nguồn có thể cùng sai, kê trùng hoặc bù khoản thừa với thiếu. Cần đối chiếu với hoạt động và biểu phí, kiểm tra từng khoản và hồ sơ chứng từ; phê duyệt thanh toán vẫn là bước có thẩm quyền riêng.
3. **Trùng bản ghi** là nhận lại cùng bản truyền; **trùng nghiệp vụ** là nhiều dòng hoặc mã khác nhau cùng yêu cầu trả cho một dịch vụ. Mã dòng duy nhất chỉ ngăn một phần lỗi nhập, nên còn phải kiểm tra khóa dịch vụ và lịch sử qua kỳ/hóa đơn.
4. **Vì chưa biết đủ điều kiện hay không.** Phê duyệt hoặc POD có thể tồn tại nhưng chưa được cung cấp. Treo khoản với lý do, đầu mối và yêu cầu bằng chứng; chỉ kết luận chấp nhận hoặc loại/điều chỉnh khi đã xác minh theo quy trình.
5. **Để không nhầm kỳ và không sửa hồ sơ đã duyệt ngoài kiểm soát.** Thời điểm thực hiện xác định mốc dịch vụ theo thỏa thuận, thời điểm nhận xác định có kịp khóa không; phiên bản chốt lưu căn cứ đã dùng để tái lập và xử lý dữ liệu muộn có dấu vết.
6. **Không.** Khoản phí, nghĩa vụ chuyển COD và kết quả giao nhận có căn cứ, người chịu trách nhiệm và trạng thái riêng. Đóng tranh chấp phí chỉ có hiệu lực trên khoản đó; quản lý COD vẫn phải xác minh tiền thiếu, còn vận hành chỉ sửa giao hàng dựa trên bằng chứng và quyền phù hợp.

</details>

## Checklist nghiệm thu

- [ ] Mỗi loại phí đã xác định rõ đơn vị vận đơn/kiện/chặng/lần giao và sự kiện đủ điều kiện phát sinh.
- [ ] Tập phí kỳ vọng được tạo độc lập từ hoạt động, tìm được cả khoản đối tác chưa kê.
- [ ] Danh sách kiện, số đo, đơn vị, thứ tự cộng/làm tròn và phiên bản biểu phí tái lập được từng khoản.
- [ ] Nhập lại cùng tệp hoặc cùng sự kiện nguồn không tăng nghĩa vụ; kiểm tra được cả trùng dịch vụ với mã dòng khác nhau và qua các kỳ.
- [ ] Giao một phần không nâng toàn vận đơn thành giao đủ; mỗi loại phí áp dụng đúng điều kiện riêng.
- [ ] Bản ghi thất bại đến sau POD được xét theo lần giao và trình tự thực hiện, không tự hạ trạng thái hoặc sinh phí mới.
- [ ] Lưu thời điểm thực hiện, nhận dữ liệu và hạn khóa; dữ liệu muộn ảnh hưởng hồ sơ duyệt chỉ qua phiên bản/điều chỉnh được phép.
- [ ] Ghép được bảng kê với hóa đơn và các điều chỉnh; so đúng tiền tệ, trước thuế/thuế/tổng và kiểm soát dấu cộng trừ.
- [ ] Báo cáo riêng kê cao, kê thấp và sai lệch ròng; khoản thiếu bằng chứng không bị biến thành giá trị 0 đã xác nhận.
- [ ] COD dự kiến, thực thu, đã chuyển và phí COD tách biệt; thiếu chuyển có hồ sơ và người xử lý riêng, không tự bù phí.
- [ ] Mỗi ngoại lệ có bằng chứng trong quyền truy cập, kết luận, đầu mối và lịch sử; không xóa bản gốc hoặc lộ POD ngoài phạm vi cần thiết.
- [ ] Hồ sơ chốt lưu phiên bản cùng phạm vi và số kiểm soát; trạng thái khớp, đủ chứng từ, đã duyệt và đã thanh toán không bị nhập làm một.

## Kết luận

Đối chiếu phí logistics phải đi từ dịch vụ và trách nhiệm bàn giao đến khoản phí, bảng kê rồi chứng từ. Hãy xác định đúng vận đơn, kiện và lần giao; dùng biểu phí đúng hiệu lực; kiểm tra nhật ký quét, POD, khoản thu COD và thời điểm khóa dữ liệu; sau đó mới so tiền và xử lý sai lệch.

Một kết quả tốt không chỉ nói “lệch 9.000”. Nó giải thích được khoản nào lệch, vì sao lệch, thuộc dịch vụ và kỳ nào, ai cần xác minh, bằng chứng gì còn thiếu và phiên bản nào đủ điều kiện đưa vào quy trình duyệt.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu mô hình dữ liệu và dấu vết đối chiếu. Chỉ áp dụng chuẩn tích hợp mà các bên đã thống nhất; không coi tài liệu kỹ thuật là quy định thuế hoặc biểu phí bắt buộc cho tình huống giả định.

1. [UNECE — UN/EDIFACT, thông điệp INVOIC và REMADV](https://unece.org/): từ trang chính thức tra cứu danh mục UN/EDIFACT, đặc biệt tham chiếu chứng từ, khoản tiền và liên kết giữa hóa đơn INVOIC với giấy báo thanh toán REMADV; chọn đúng phiên bản các bên sử dụng.
2. [OpenPeppol — BIS Billing 3.0](https://docs.peppol.eu/poacc/billing/3.0/): tra cứu cấu trúc hóa đơn/ghi giảm, tham chiếu chứng từ, khoản cộng trừ và quy tắc kiểm tra tổng tiền; hữu ích khi đặc tả ghép dòng và kiểm soát tổng, không thay thế yêu cầu pháp lý tại nơi áp dụng.
3. [GS1 — EPCIS](https://www.gs1.org/standards/epcis): tra cứu cách biểu diễn sự kiện theo dõi hàng, thời gian, vị trí và bối cảnh nghiệp vụ để nối khoản phí với bằng chứng vận hành thay vì chỉ dựa vào bảng kê.
4. [ISO 20022 — Message definitions](https://www.iso20022.org/iso-20022-message-definitions): tra cứu nhóm thông điệp quản lý tiền mặt, gồm camt.053/camt.054, để xác định dữ liệu sao kê, giao dịch và tham chiếu khi ghép tiền COD đã chuyển; phải xác nhận cấu trúc ngân hàng thực tế cung cấp.
