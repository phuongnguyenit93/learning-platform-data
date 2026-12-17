# Theo dõi chặng vận chuyển và quan hệ giữa các chuyến nối tiếp

> **Trọng tâm bài học:** Theo dõi hành trình theo từng kiện và phân biệt kết nối dự kiến với kết nối đã thực hiện giữa các chuyến. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái trên bằng chứng đúng đối tượng và đúng lần bàn giao; xe đến, quét mã hay đổi kế hoạch riêng lẻ không thay thế xác nhận nhận hàng.

## Mục tiêu học tập

- Phân biệt tuyến, chuyến, chặng kiện và phân đoạn chuyến để gắn đúng sự kiện vận hành.
- Thiết kế quan hệ nối chuyến giữ được danh tính kiện, kế hoạch ban đầu, gán thay thế và lịch sử bàn giao.
- Tính khả năng nối chuyến bằng thời điểm sẵn sàng, thời lượng xử lý và hạn chốt xếp.
- Xác định quy tắc nhận một phần, quét trùng, cập nhật sai thứ tự và quét ngoại tuyến mà không nhận khống hoặc lùi trạng thái sai.
- Viết tiêu chí nghiệm thu đối chiếu nhật ký quét, bảng kê hàng, POD và bảng kê COD theo đúng phạm vi nghiệp vụ.

Một kiện hàng có thể đi qua nhiều kho, nhiều chuyến xe và nhiều lần bàn giao trước khi đến đơn vị giao cuối. Biết xe đã đến kho chưa là chưa đủ. Vận hành còn phải biết **kiện nào thực sự ở trên xe, kiện nào đã được kho nhận, kiện nào đủ điều kiện nối chuyến và ai đang chịu trách nhiệm khi thiếu hàng**.

Bài này tập trung vào vận tải giữa các điểm khai thác và hoạt động trung chuyển đối với hàng hóa thông thường. Mục tiêu là phân tích được hành trình theo từng kiện, quan hệ giữa các chuyến nối tiếp, điều kiện chuyển trạng thái và bằng chứng cần có khi kế hoạch khác với thực tế. Không đi sâu vào thuật toán tối ưu tuyến, kỹ thuật định vị hay kiến thức BA nền tảng.

## 1. Đối tượng nào đang được theo dõi?

Cần tách đối tượng thương mại, đơn vị vật lý và hoạt động vận tải ngay từ đầu.

| Đối tượng | Ý nghĩa trong bài | Không được đồng nhất với |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của người gửi hoặc người mua; có thể có nhiều mặt hàng, nhiều kiện | Một kiện hoặc một chuyến xe |
| Kiện hàng | Đơn vị vật lý có mã nhận diện để quét, xếp xe và bàn giao | Toàn bộ đơn hàng |
| Vận đơn | Hồ sơ vận chuyển theo quy ước của doanh nghiệp; trong ví dụ có thể bao gồm nhiều kiện | Một lần quét hay một lần giao |
| Lần giao | Một lần nhân viên giao cố gắng giao cho người nhận cuối | Một chặng vận tải liên kho |
| Chặng hành trình của kiện | Nhu cầu di chuyển kiện từ một điểm đến điểm tiếp theo trong hành trình | Chuyến xe đã thực hiện việc di chuyển |
| Chuyến vận tải | Một lần vận hành phương tiện/dịch vụ vận tải có định danh, lịch và các điểm dừng | Tuyến cố định hoặc tập hợp tất cả hàng đi cùng hướng |
| Bảng kê bàn giao | Tập các kiện được đề nghị giao và đối chiếu tại một lần bàn giao có phiên bản | Bằng chứng mọi kiện đã được bên nhận xác nhận |

Ví dụ, một đơn có ba kiện có thể dùng chung một vận đơn theo cấu hình dịch vụ. Hai kiện đã tới kho phát, kiện còn lại ở kho trung chuyển. Khi đó không thể suy ra cả vận đơn đã đến kho phát chỉ từ một lần quét của một kiện. Với doanh nghiệp cấp một vận đơn cho mỗi kiện, cấu trúc liên kết sẽ khác nhưng nguyên tắc theo dõi từng đơn vị vật lý vẫn giữ nguyên.

### Ba câu hỏi độc lập

1. **Kế hoạch:** Kiện dự kiến đi qua đâu, bằng chuyến nào?
2. **Thực tế vật lý:** Có bằng chứng kiện đã được xếp, rời đi, dỡ xuống hoặc nhận tại đâu?
3. **Trách nhiệm:** Bên nào đã xác nhận nhận hàng, còn chênh lệch bàn giao nào chưa giải quyết?

Một xe đã đến kho không đồng nghĩa toàn bộ hàng trên bảng kê đã vào kho. Một kiện đã được quét ở kho đích nhưng chưa đối chiếu bàn giao cũng có thể đang ở trạng thái chờ nhận trách nhiệm, không phải hoàn tất mọi thủ tục.

## 2. Phân biệt tuyến, chặng và chuyến

### 2.1. Tuyến là mẫu, chuyến là lần vận hành cụ thể

- **Tuyến khai thác:** Mẫu kết nối giữa các điểm, chẳng hạn Kho A → Hub B → Kho C. Mẫu này có thể được dùng nhiều ngày.
- **Chuyến:** Một lần chạy cụ thể, chẳng hạn `CX-101` ngày 15/06/2026 từ A đến B.
- **Chặng của kiện:** Phần hành trình kiện cần hoàn thành, chẳng hạn chặng A → B của kiện `K-01`.
- **Phân đoạn chuyến:** Đoạn giữa hai điểm dừng liên tiếp của một chuyến nhiều điểm dừng.

Không nên dùng duy nhất biển số xe làm mã chuyến: một phương tiện chạy nhiều chuyến; một chuyến có thể phải thay phương tiện. Quan hệ thay xe phải được lưu mà không làm mất lịch sử chuyến và hàng đã bàn giao.

### 2.2. Một chuyến có thể có nhiều điểm dừng

Nếu chuyến `CX-300` chạy A → B → C và kiện vẫn ở trên cùng xe qua B, kiện có thể chiếm tải trên hai phân đoạn A → B và B → C. Không được tự sinh nghiệp vụ “đã dỡ tại B” hay “B đã nhận hàng” chỉ vì xe ghé B.

Ngược lại, nếu kiện được dỡ từ `CX-101` tại B rồi xếp lên `CX-202`, đó là một quan hệ nối chuyến có hoạt động trung chuyển và bằng chứng xuất/nhập tương ứng.

BA cần làm rõ hệ thống đang gọi “chặng” theo nghĩa nào. Trong phần còn lại:

- **Chặng kiện** là một bước từ điểm xuất đến điểm nhận của kiện trong hành trình.
- **Chuyến** là lần vận tải thực tế được gán để thực hiện chặng đó.
- Ví dụ chính dùng các chuyến trực tiếp giữa hai kho để dễ đối chiếu.

### 2.3. Quan hệ nhiều–nhiều là bình thường

Một chuyến chở kiện của nhiều vận đơn. Các kiện trên cùng chuyến đến B có thể nối sang nhiều chuyến khác nhau. Một chuyến rời B có thể gom hàng từ nhiều chuyến đến và hàng phát sinh tại B.

```text
CX-101: A → B ── một phần kiện ──> CX-202: B → C
              └─ phần khác ─────> CX-203: B → D
CX-105: E → B ── một phần kiện ──> CX-202: B → C
Hàng nhận tại B ─────────────────> CX-202: B → C
```

Vì vậy, một trường `chuyến_kế_tiếp` duy nhất trên chuyến đến thường không đủ. Quan hệ nối chuyến cần chỉ rõ **những kiện nào** hoặc tập kiện trong bảng kê nào được chuyển tiếp. Quan hệ ở cấp chuyến chỉ là bản tổng hợp từ các liên kết đó.

## 3. Mô hình hành trình cần giữ được cả dự kiến và thực tế

Một cấu trúc nghiệp vụ tối thiểu có thể tổ chức như sau. Đây là mô hình khái niệm, không bắt buộc tên bảng hay công nghệ triển khai.

| Hồ sơ | Dữ liệu cần giữ | Mục đích vận hành |
|---|---|---|
| Hành trình kiện | Mã kiện, phiên bản kế hoạch, các chặng theo thứ tự, chiều đi/hoàn, hiệu lực | Biết kiện dự kiến đi đâu và kế hoạch nào đang áp dụng |
| Chặng kiện | Mã chặng, kho xuất/nhận, chặng trước, điều kiện hoàn tất, trạng thái | Theo dõi tiến độ của chính kiện đó |
| Chuyến | Mã chuyến, đối tác/chủ vận hành, điểm dừng, lịch dự kiến, mốc thực tế | Điều hành một lần vận tải |
| Gán chặng vào chuyến | Kiện, chặng, chuyến/phân đoạn, trạng thái gán, hiệu lực và lý do thay đổi | Phân biệt giữ chỗ với đã chở thực tế |
| Quan hệ nối chuyến | Chặng trước/sau, điểm nối, chuyến đến/đi dự kiến, thời hạn xử lý | Đánh giá nguy cơ hoặc kết quả nối chuyến |
| Phiên bàn giao | Bên giao/nhận, bảng kê và phiên bản, thời điểm, các dòng xác nhận/chênh lệch | Chốt số lượng, danh tính và trách nhiệm |
| Sự kiện vận hành | Mã sự kiện, đối tượng, loại, địa điểm, thời điểm xảy ra/tiếp nhận, nguồn, chứng từ | Giải thích vì sao hệ thống kết luận một trạng thái |
| Ngoại lệ | Kiện/chặng liên quan, loại lệch, người xử lý, hạn xử lý, kết luận | Theo dõi việc chưa khớp đến khi có quyết định |

### Không ghi đè lịch sử bằng kế hoạch mới

Nếu `K-02` bị lỡ `CX-202` và chuyển sang `CX-204`, cần giữ:

- Gán cũ vào `CX-202` đã bị hủy trước xuất phát hoặc không thực hiện, tùy thực tế.
- Gán mới vào `CX-204` và lý do đổi chuyến.
- Mốc nhận hàng tại B không đổi nếu vẫn là sự kiện hợp lệ.
- Tác động đến giờ dự kiến đến C và cam kết cần theo dõi.

Không sửa `CX-202` thành `CX-204` trên một bản ghi đã dùng để bàn giao. Làm vậy sẽ khiến lịch sử trông như kiện đã luôn đi đúng kế hoạch mới, che mất nguyên nhân chậm và trách nhiệm xử lý.

Đổi chuyến tại cùng một điểm nối có thể chỉ cần thay gán chuyến. Đổi đường đi từ B → C thành B → D → C cần phiên bản hành trình mới cho phần chưa thực hiện. Các chặng đã hoàn thành vẫn thuộc lịch sử, không bị xóa.

## 4. Các mốc nghiệp vụ và bằng chứng tương ứng

Một chuỗi mốc phổ biến cho kiện đi từ A đến B rồi nối chuyến là:

```mermaid
flowchart TD
    A["Kế hoạch chặng kiện A đến B"] --> B["Gán kiện vào chuyến"]
    B --> C["Xếp hợp lệ và chốt danh sách thực xếp"]
    C --> D["Chuyến rời A: kiện đủ bằng chứng đang vận chuyển"]
    D --> E["Chuyến đến B: chưa tự nhận kiện"]
    E --> F["Dỡ và đối chiếu từng mã kiện"]
    F --> G{"Có bằng chứng nhận hợp lệ?"}
    G -->|Không| H["Mở chênh lệch và xác minh"]
    G -->|Có| I["Xác nhận nhận kiện tại B"]
    I --> J{"Đúng hướng, được giải phóng và kịp chốt xếp?"}
    J -->|Có| K["Đủ điều kiện xếp chuyến B đến C"]
    J -->|Không| L["Giữ xử lý hoặc đổi kế hoạch có lưu lịch sử"]
    K --> M["Xếp hợp lệ và chuyến sau rời B: đã nối thực tế"]
```

Nhánh chênh lệch chỉ áp dụng cho những dòng kiện chưa đủ bằng chứng; không chặn việc xác nhận các dòng khớp. Nhánh đủ điều kiện vẫn chưa phải đã nối thực tế cho đến khi có cả bằng chứng xếp và xuất phát của chuyến sau.

Không phải doanh nghiệp nào cũng dùng cùng tên trạng thái. Điều phải thống nhất là **mốc nào áp dụng cho chuyến, mốc nào áp dụng cho kiện và bằng chứng nào cho phép chuyển mốc**.

| Mốc | Phạm vi | Bằng chứng điển hình | Điều không được suy ra |
|---|---|---|---|
| Đã gán chuyến | Chặng kiện | Lệnh điều phối được duyệt | Kiện đã lên xe |
| Đã xếp | Kiện trên chuyến | Quét xếp đúng cửa/khu vực, đối chiếu bảng kê được chấp nhận | Xe đã rời kho |
| Đã xuất phát | Chuyến | Xác nhận rời bến hoặc nguồn vận hành được công nhận | Mọi kiện trong kế hoạch đều đã đi |
| Đang vận chuyển | Chặng kiện | Kiện có bằng chứng xếp hợp lệ và chuyến đã rời điểm xuất | Kiện đã đến kho nhận |
| Chuyến đến | Chuyến/điểm dừng | Xác nhận vào bến, nguồn vị trí nếu quy trình chấp nhận | Từng kiện đã dỡ và kho đã nhận đủ |
| Đã dỡ/đã quan sát tại kho | Kiện | Quét dỡ hoặc kiểm đếm vật lý | Bàn giao đã khớp hoàn toàn |
| Đã nhận tại kho | Kiện và dòng bàn giao | Xác nhận nhận theo quyền hạn và quy tắc của kho | Các kiện khác cùng vận đơn cũng đã được nhận |
| Hoàn tất bàn giao | Phiên bàn giao | Các dòng khớp hoặc có kết luận chênh lệch theo quy định | Mọi chênh lệch đều có thể bỏ qua |
| Sẵn sàng nối chuyến | Chặng tiếp theo | Nhận hợp lệ, đúng hướng, không bị giữ, kịp xử lý | Đã được xếp lên chuyến kế tiếp |

Một tín hiệu GPS có thể hỗ trợ điều hành chuyến. Nó không chứng minh danh tính hay tình trạng của kiện. BA chỉ cần phân tích nguồn tín hiệu đủ đáng tin cho mốc nào, ai được xác nhận thay và ảnh hưởng của việc thiếu tín hiệu đến vận hành.

## 5. Xác định đúng khi nào hai chuyến nối được với nhau

Có ít nhất ba mức kết luận:

1. **Có kết nối trong kế hoạch:** Chuyến đến và chuyến đi gặp nhau tại một điểm nối, lịch còn thời gian xử lý và kiện có kế hoạch đi tiếp.
2. **Có thể nối trên thực tế:** Kiện đã có mặt, đã được nhận theo quy trình, đủ thời gian xử lý, không bị giữ và chuyến đi còn nhận hàng.
3. **Đã nối chuyến thực tế:** Kiện đã được xếp hợp lệ lên chuyến đi và chuyến đó đã xuất phát, theo quy tắc xác nhận của doanh nghiệp.

Không gọi cả ba mức là “đã nối chuyến”. Đặc biệt, xe trước đến đúng giờ không bảo đảm kiện kịp xe sau.

### 5.1. Điều kiện theo địa điểm và chiều hành trình

Điểm đến của chặng trước phải phù hợp điểm xuất của chặng sau. Hai mã kho trong cùng thành phố chưa chắc là cùng một điểm bàn giao. Nếu hàng phải di chuyển từ B1 sang B2, đoạn đó cần được thể hiện thành chặng hoặc công việc nội bộ có trách nhiệm, không biến mất khỏi lịch sử.

Điều kiện tiếp theo phải xét đúng chiều đi/hoàn và phần hành trình còn hiệu lực. Kiện đã chuyển sang luồng hoàn không tự động đi tiếp chuyến của luồng giao chỉ vì trùng điểm xuất.

### 5.2. Điều kiện theo thời gian xử lý

Đặt:

- `T_sẵn_sàng`: thời điểm kiện có thể được xử lý tiếp sau khi nhận và giải phóng các điều kiện giữ.
- `D_xử_lý`: thời lượng cần cho phân loại, chuyển cửa và xếp xe theo điều kiện vận hành.
- `T_chốt_xếp`: hạn cuối chuyến đi còn tiếp nhận hàng.

Khả năng nối chuyến theo thời gian được đánh giá bằng:

```text
T_sẵn_sàng + D_xử_lý ≤ T_chốt_xếp
```

Đây mới là một điều kiện. Vẫn phải xét đúng hướng đi, tải được cấp, tình trạng giữ hàng và khả năng thực hiện tại kho. Thời lượng xử lý và hạn chốt xếp là tham số nghiệp vụ, có thể khác theo kho, ca, loại hàng hoặc dịch vụ; không lấy một con số minh họa làm chuẩn chung.

Trong dự báo, có thể dùng giờ đến dự kiến cộng thời gian nhận/xử lý dự kiến để tính nguy cơ. Khi dữ kiện thực tế xuất hiện phải tính lại. Cần hiển thị rõ kết quả nào dựa trên kế hoạch, dự báo hay sự kiện đã xác nhận.

### 5.3. Ví dụ tính khả năng nối

Giả sử tất cả thời điểm dưới đây ở cùng múi giờ UTC+07:00 ngày 15/06/2026:

- `CX-202` dự kiến rời B lúc 11:00; chốt xếp lúc 10:45.
- Kiện đã nhận và sẵn sàng xử lý tại B lúc 10:20.
- Thời gian phân loại, chuyển cửa và xếp cần 15 phút.

Kiện có thể sẵn sàng xếp xong lúc 10:35, còn dư 10 phút so với chốt xếp. Nếu kiện chỉ sẵn sàng lúc 10:35 thì thời điểm xếp xong là 10:50, muộn 5 phút so với hạn 10:45. Không dùng giờ xe rời 11:00 thay cho hạn chốt xếp để kết luận kiện vẫn nối được.

Nếu điều hành cho phép mở lại bảng kê sau hạn chốt, đó phải là ngoại lệ được phê duyệt và lưu dấu. Không sửa lại hạn cũ âm thầm để báo cáo thành “nối đúng hạn”.

## 6. Quy tắc chuyển trạng thái ở cấp kiện và cấp chuyến

### 6.1. Không dùng một trạng thái chung cho mọi thứ

Một cách tổ chức phù hợp là tách:

- Trạng thái chuyến: đang lập kế hoạch, đang nhận hàng, đã chốt, đã xuất phát, đã đến, đã đóng hoặc đã hủy.
- Trạng thái thực hiện chặng kiện: chờ gán, đã gán, đã xếp, đang vận chuyển, đã quan sát tại điểm nhận, đã nhận.
- Trạng thái bàn giao: chưa đối chiếu, khớp, có chênh lệch, đã có kết luận.
- Trạng thái kết nối: dự kiến nối, có nguy cơ lỡ, đủ điều kiện xếp, đã nối, lỡ chuyến hoặc đổi kế hoạch.
- Ngoại lệ kèm theo: thiếu quét, sai tuyến, thiếu nhận, thừa nhận, hư hỏng, giữ xử lý.

Tên và số trạng thái có thể giản lược. Tuy nhiên, “đã nhận tại B nhưng còn chênh lệch của phiên bàn giao” phải biểu diễn được, thay vì ép mọi việc vào một nhãn mơ hồ như “lỗi”.

### 6.2. Ma trận quy tắc mẫu

Các quy tắc dưới đây là ví dụ chính sách nội bộ cần được vận hành xác nhận, không phải quy định chung của mọi đơn vị.

| Sự kiện nhận được | Điều kiện cần kiểm tra | Kết quả hợp lệ | Khi không đủ điều kiện |
|---|---|---|---|
| Gán kiện vào chuyến | Đúng chặng đang mở, chuyến còn nhận, không có gán thực tế xung đột | Tạo gán dự kiến | Từ chối hoặc yêu cầu giải quyết gán cũ |
| Quét xếp tại A | Đúng mã kiện, chuyến, cửa xếp, chiều hành trình; kiện chưa bị giữ | Xác nhận kiện đã xếp | Giữ bản ghi quét, cảnh báo sai chuyến/sai kho; không hợp thức hóa tự động |
| Xác nhận xuất phát | Danh sách thực xếp được chốt; có quyền xuất bến | Chuyến đã xuất phát; các kiện thực xếp đủ chứng cứ chuyển đang vận chuyển | Kiện chỉ có trong kế hoạch vẫn ở trạng thái chưa xuất |
| Xác nhận chuyến đến B | Đúng điểm dừng và chuyến đang hoạt động | Ghi mốc đến của chuyến | Không tự nhận toàn bộ bảng kê |
| Quét dỡ tại B | Kiện xuất hiện vật lý tại khu nhận; biết chuyến hoặc cần điều tra chuyến nguồn | Ghi nhận đã quan sát/dỡ | Nếu ngoài bảng kê, tạo dòng thừa nhận chờ xử lý |
| Kho B xác nhận nhận | Có bằng chứng kiểm đếm và quyền xác nhận | Kiện đã nhận tại B, ghi mốc trách nhiệm theo chính sách | Tạo chênh lệch, không đánh dấu nhận đủ |
| Xếp kiện sang chuyến sau | Đúng chặng kế tiếp, đã đáp ứng điều kiện nhận/giải phóng theo quy trình | Tạo bằng chứng xếp chuyến sau | Không bỏ qua bước nhận chỉ để khớp kế hoạch |
| Hủy chuyến trước xuất phát | Kiểm kê hàng đã xếp, xác nhận dỡ/giải phóng nếu có | Hủy gán chưa thực hiện, lập phương án thay thế | Không làm kiện “biến mất” khỏi xe/kho |

Quy trình cross-dock có thể cho phép xác nhận nhận và chuyển tiếp trong một thao tác liên hoàn. Khi đó thao tác vẫn phải tạo đủ ý nghĩa nghiệp vụ của cả hai mốc và xác định bên nhận trách nhiệm; không coi cross-dock là lý do bỏ kiểm soát bàn giao.

### 6.3. Trạng thái tổng hợp của vận đơn

Với vận đơn nhiều kiện, nên thể hiện tiến độ bằng phân bố có ý nghĩa, chẳng hạn:

```text
Vận đơn VD-501: 3 kiện
- 1 kiện đã nhận tại C
- 1 kiện đang chờ chuyến tại B
- 1 kiện chênh lệch nhận, đang xác minh
```

Chỉ gọi “tất cả kiện đã nhận tại C” khi tập kiện còn hiệu lực của vận đơn đều đáp ứng điều kiện nhận tại C. Một nhãn như “đang trung chuyển” có thể dùng cho người xem nhanh, nhưng phải mở được phân bố và danh sách ngoại lệ. Không lấy trạng thái tiến xa nhất của một kiện để áp cho cả vận đơn.

Trạng thái “đã giao cho người nhận” cần bằng chứng của nghiệp vụ giao cuối và lần giao liên quan. Hoàn thành chặng liên kho hoặc có chữ ký của thủ kho không phải là POD của người nhận cuối.

## 7. Sản phẩm mẫu: ba kiện đi hai chuyến nối tiếp

### 7.1. Dữ kiện minh họa

Đơn `DH-501`, vận đơn `VD-501` gồm `K-01`, `K-02`, `K-03`, là các kiện hàng may mặc thông thường. Kế hoạch:

| Chặng | Chuyến dự kiến | Xuất phát | Đến | Điểm bàn giao |
|---|---|---|---|---|
| A → B | CX-101 | 08:00 | 10:00 | Kho B |
| B → C | CX-202 | 11:00 | 13:00 | Kho C |

Toàn bộ giờ trong tình huống là ngày 15/06/2026, UTC+07:00. `CX-202` chốt xếp 10:45. Thời gian từ sẵn sàng tại B đến xếp xong là 15 phút. Đây là giả định dành riêng cho ví dụ.

### 7.2. Nhật ký vận hành

| Giờ xảy ra | Sự kiện | Phạm vi và bằng chứng |
|---|---|---|
| 07:45–07:48 | A xác nhận xếp đủ K-01, K-02, K-03 | Ba dòng quét hợp lệ trong bảng kê CX-101 phiên bản chốt |
| 08:05 | CX-101 rời A | Xác nhận xuất bến |
| 10:00 | CX-101 đến B | Mốc chuyến đến, chưa phải nhận kiện |
| 10:10 | B quét dỡ K-01 và K-02 | Hai kiện quan sát được tại khu nhận |
| 10:20 | B xác nhận nhận K-01; kiện không bị giữ | K-01 sẵn sàng nối chuyến |
| 10:20 | K-02 được ghi nhận có mặt nhưng bị giữ kiểm tra bao bì | Chưa sẵn sàng nối chuyến |
| 10:25 | B hoàn tất kiểm đếm phiên nhận, chưa thấy K-03 | Hai kiện quan sát được, một kiện thiếu nhận |
| 10:35 | K-01 hoàn thành xử lý và xếp lên CX-202 | Quét xếp đúng chuyến |
| 10:40 | K-02 được giải phóng giữ và xác nhận nhận | Sẵn sàng từ 10:40; dự kiến xếp xong 10:55 |
| 11:10 | CX-202 rời B | Danh sách thực xếp chỉ có K-01 trong ba kiện này |
| 13:10 | CX-202 đến C | Mốc chuyến đến |
| 13:25 | C xác nhận nhận K-01 | Hoàn thành chặng B → C của K-01 |

### 7.3. Kết luận đúng

- `K-01` đã hoàn thành A → B, nối thực tế sang `CX-202`, sau đó được C nhận. Việc xe đi lúc 11:10 thay vì 11:00 là chậm chuyến 10 phút; kết quả nối chuyến của K-01 vẫn là đã nối.
- `K-02` có mặt tại B nhưng chưa kịp điều kiện xử lý trước hạn. Dù chuyến thực tế rời muộn, không mặc nhiên cho rằng kho được phép tiếp nhận sau 10:45. Nếu không có phê duyệt mở lại, ghi lỡ kết nối dự kiến và chuyển sang chuyến phù hợp khác. Gán sang chuyến mới chưa phải đã đi chuyến mới.
- `K-03` có bằng chứng xếp rời A nhưng thiếu nhận tại B. Cần mở chênh lệch bàn giao và xác minh tại xe/kho theo quy trình. Chưa đủ dữ kiện để kết luận kiện bị mất, xác định vị trí hiện tại chắc chắn hoặc quy trách nhiệm cuối cùng cho một bên.
- Vận đơn có một kiện tại C, một kiện chờ tại B, một kiện thiếu nhận đang xác minh. Không phải “đã tới C đủ ba kiện”.

### 7.4. Câu hỏi nghiệp vụ cần giải quyết

Ai được quyết định giữ `CX-202` chờ `K-02`? Quyền đó có giới hạn theo ảnh hưởng đến các kiện khác và cam kết tuyến không? Nếu đóng phiên bàn giao `CX-101` khi còn thiếu `K-03`, hệ thống có cho phép trạng thái “đóng có chênh lệch” không, và hồ sơ ngoại lệ nào phải còn mở?

Các câu hỏi này tác động trực tiếp đến thao tác điều hành. Chúng không thể được giải quyết chỉ bằng việc thêm một trạng thái “đang xử lý”.

### 7.5. Sản phẩm đầu ra hoàn chỉnh tại 13:30

Bảng sau là bản đặc tả kết quả của tình huống, dùng làm dữ liệu kỳ vọng để nghiệm thu. Chưa có sự kiện giao cuối, POD người nhận hoặc thu COD nào trong đầu vào.

| Kiện | Kết quả chặng A → B | Kết quả nối B → C | Vị trí xác nhận gần nhất và việc tiếp theo |
|---|---|---|---|
| K-01 | Đã nhận tại B lúc 10:20; thực đi CX-101 | Đã nối CX-202 lúc 11:10; C nhận lúc 13:25, chặng hoàn tất | C đã nhận; chờ quy trình giao cuối riêng, chưa được coi là giao khách |
| K-02 | Đã nhận tại B lúc 10:40; thực đi CX-101 | Gán dự kiến CX-202 không thực hiện; 10:40 + 15 phút = 10:55, quá chốt 10:45 | B đã nhận, đã giải phóng giữ; điều phối cần gán chuyến thay thế, chưa có bằng chứng rời B |
| K-03 | Có bằng chứng xếp rời A lúc 08:05; chưa có xác nhận B nhận | Chưa đủ điều kiện nối, không có trên danh sách thực xếp CX-202 | Mốc vật lý được chứng minh gần nhất là xếp rời A; mở thiếu nhận để xác minh, chưa kết luận mất hay vị trí hiện tại |

Bộ quy tắc đầu ra đi kèm bảng:

1. **Bàn giao A → B:** Tập giao chốt là `{K-01, K-02, K-03}`. Đến 13:30, tập nhận hợp lệ là `{K-01, K-02}`, thiếu `{K-03}`, không có thừa nhận. Việc kết thúc kiểm đếm lúc 10:25 không tạo xác nhận nhận K-02 sớm hơn 10:40 và không xóa thiếu nhận K-03. Nếu chính sách cho đóng phiên có chênh lệch, hồ sơ thiếu nhận vẫn có người xử lý và chưa được đóng là khớp đủ.
2. **Bàn giao B → C:** Danh sách thực xếp chốt CX-202 cho vận đơn này chỉ gồm `{K-01}`, khác với danh sách dự kiến ba kiện. C nhận `{K-01}` nên phần hàng thực giao này khớp 1/1; không tạo hai thiếu nhận ở C cho K-02, K-03 vốn chưa được thực giao trên chuyến.
3. **Tổng hợp vận đơn:** Hiển thị `1/3 đã nhận tại C; 1/3 chờ chuyến tại B; 1/3 thiếu nhận tại B đang xác minh`. Bộ đếm đã giao khách và đã thu COD không tăng từ các sự kiện liên kho.
4. **Ngoại lệ lỡ nối:** Giữ gán CX-202 của K-02 là không thực hiện, lý do quá hạn xử lý; không sửa hạn 10:45 theo giờ xe thực rời 11:10. Khi được duyệt gán chuyến khác, giữ liên kết chặng cũ và mới, chưa tạo mốc thực chở nếu chưa xếp và xuất phát.
5. **Trách nhiệm xử lý:** Kho B phụ trách đối chiếu đầu vào và cung cấp bằng chứng nhận; bên vận tải CX-101 cung cấp bằng chứng thực chở, kiểm tra hàng còn trên xe; điều phối xử lý chuyến thay thế cho K-02. Đây là phân công minh họa để xử lý việc, không phải kết luận bên nào phải bồi thường K-03.

### 7.6. Vì sao chọn thiết kế này?

1. **Tách kế hoạch và thực chở:** Hai tập kiện khác nhau cho phép C nhận đúng hàng thực giao trong khi điều phối vẫn nhìn thấy hai kết nối chưa thực hiện. Ghi đè kế hoạch bằng danh sách một kiện sẽ làm mất bằng chứng lỡ nối.
2. **Chốt theo từng dòng kiện:** K-01 có thể đi tiếp trong khi K-03 đang điều tra; một trạng thái duy nhất trên vận đơn sẽ hoặc nhận khống K-03, hoặc giữ sai tiến độ của K-01.
3. **Tách kết luận và bằng chứng:** Quét dỡ, xác nhận nhận và kết luận chênh lệch có mục đích khác nhau. Nhờ đó, K-02 có mặt lúc 10:10 nhưng chỉ sẵn sàng lúc 10:40 mà không phải sửa lịch sử cho khớp thời gian xử lý.
4. **Giữ ngoại lệ có chủ xử lý:** Thiếu nhận chưa đồng nghĩa mất hàng hay lỗi của một bên. Hồ sơ mở giữ được việc cần làm và ngăn thao tác đóng phiên biến một điều chưa biết thành nhận đủ.

## 8. Nhật ký quét mã phải chịu được dữ liệu không hoàn hảo

### 8.1. Thông tin tối thiểu của một sự kiện

Một sự kiện hữu ích cho việc đối chiếu nên có:

- Mã sự kiện ổn định từ nguồn hoặc khóa chống ghi nhận lại theo hợp đồng tích hợp.
- Loại sự kiện, mã kiện; mã chuyến, chặng và phiên bàn giao khi áp dụng.
- Kho/điểm thao tác, cửa hoặc vùng khai thác nếu cần kiểm soát sai vị trí.
- Thời điểm xảy ra, múi giờ hoặc độ lệch giờ; thời điểm hệ thống tiếp nhận.
- Người/thiết bị/đối tác phát sinh, nguồn chứng từ và mức xác thực.
- Kết quả xử lý: được áp dụng, trùng, chờ đối chiếu, bị từ chối hoặc bị thay thế bằng điều chỉnh.
- Mối liên hệ với sự kiện gốc khi sửa sai; lý do và người có thẩm quyền.

Ảnh, bảng kê ký nhận hay ghi chú giúp điều tra, nhưng phải gắn được với đối tượng và mốc cụ thể. Một ảnh xe ở bãi không thay cho danh sách kiện đã nhận.

### 8.2. Quét trùng không phải nhận thêm hàng

Có hai trường hợp khác nhau:

- **Gửi lại cùng sự kiện:** Thiết bị mất phản hồi rồi gửi lại cùng mã sự kiện. Hệ thống trả kết quả đã xử lý, không cộng số lượng hoặc tạo lần bàn giao mới.
- **Quét lại cùng kiện:** Người vận hành quét hai lần, sinh hai mã sự kiện khác nhau. Có thể lưu cả hai để truy vết nhưng chỉ một bằng chứng xếp/nhận có hiệu lực cho cùng kiện, cùng chuyến và cùng thao tác.

Không loại trùng chỉ theo mã kiện cho cả ngày. Kiện có thể được quét nhận, quét chuyển khu, quét xếp, hoặc quay lại cùng kho trong một luồng hoàn hợp lệ. Khóa phân biệt cần dựa trên ý nghĩa nghiệp vụ của thao tác và phiên/chặng liên quan.

Nếu cùng mã kiện xuất hiện đồng thời trên hai chuyến đã rời hai nơi khác nhau, đó là xung đột cần điều tra, không phải cơ hội chọn bản ghi đến sau cho tiện.

### 8.3. Cập nhật sai thứ tự

Giả sử hệ thống trung tâm nhận sự kiện kho B nhận kiện lúc 10:20, rồi đến 10:30 mới nhận sự kiện xuất phát A có thời điểm xảy ra 08:05. Kết quả mong đợi:

1. Giữ cả hai thời điểm xảy ra và tiếp nhận.
2. Đối chiếu kiện, chuyến, địa điểm và chứng từ liên quan.
3. Bổ sung mốc xuất phát vào lịch sử đúng ngữ nghĩa.
4. Không kéo trạng thái hiện tại từ “đã nhận tại B” lùi về “đang vận chuyển A → B”.
5. Nếu trước đó có cảnh báo thiếu mốc xuất, đóng hoặc cập nhật cảnh báo sau khi bằng chứng được chấp nhận, không xóa dấu vết từng có thiếu dữ liệu.

Không chỉ sắp mọi sự kiện theo thời gian trên thiết bị rồi áp dụng mù quáng. Đồng hồ có thể sai; một quét sai kho có thể mang thời gian rất hợp lý. Trình tự phải được kiểm tra bằng quan hệ chặng, địa điểm, nguồn và chứng từ. Sự kiện nhận hợp lệ có thể được giữ kèm ngoại lệ thiếu bằng chứng xuất, thay vì bắt nhân viên nhập một mốc xuất giả để vượt kiểm tra.

### 8.4. Mất kết nối tại kho

Giả sử thiết bị quét xếp lúc 10:35 khi không có mạng và đồng bộ lúc 11:20, sau khi chuyến đã rời lúc 11:10. BA cần xác định:

- Thiết bị có được phép xác nhận ngoại tuyến cho thao tác này không?
- Mã sự kiện và danh sách được phép xếp có được giữ ổn định không?
- Thời gian thiết bị, người thao tác và phiên làm việc có đủ tin cậy không?
- Bảng kê chốt tại điểm xuất có thể đối chiếu với bản ghi ngoại tuyến không?
- Khi chưa đồng bộ, màn hình trung tâm hiển thị “chưa có dữ liệu xác nhận” hay đã có một xác nhận từ nguồn khác?

Không từ chối mọi quét đến muộn, cũng không tự thêm mọi quét đến muộn vào bảng kê đã chốt. Nếu đủ bằng chứng, áp dụng như một bổ sung có kiểm soát và giữ lịch sử phiên bản. Nếu xung đột, mở đối chiếu. Trong thời gian chờ, không khẳng định kiện đã bị bỏ lại chỉ vì trung tâm chưa nhìn thấy lần quét.

### 8.5. Điều chỉnh không được xóa dấu vết

Quét nhầm `K-02` sang `CX-202` phải được hủy hiệu lực bằng một điều chỉnh có lý do, người duyệt và liên kết bản ghi gốc. Sau đó tính lại trạng thái, danh sách thực chở và các báo cáo bị ảnh hưởng.

Nếu xe đã rời, việc sửa dữ liệu không tự chứng minh kiện đang ở đâu. Cần kết hợp kiểm đếm, chứng từ bàn giao hoặc xác minh tại điểm nhận. Không dùng quyền sửa trạng thái để thay thế công việc xác minh vật lý.

## 9. Chênh lệch bàn giao và trách nhiệm tại điểm nối

### 9.1. Đối chiếu theo danh tính trước, tổng số sau

Với bảng kê chốt có tập kiện `E` và tập kiện thực nhận được chấp nhận `R`:

```text
Khớp danh tính = E ∩ R
Thiếu nhận    = E \ R
Thừa nhận     = R \ E
```

Nếu `E = {K-01, K-02, K-03}` và `R = {K-01, K-02, K-99}`, tổng số hai bên đều là ba nhưng vẫn thiếu `K-03` và thừa `K-99`. Vì vậy, tổng “3 giao, 3 nhận” không đủ làm tiêu chí đóng khớp.

Tình trạng bao bì, số niêm phong hoặc trọng lượng có thể là các chiều đối chiếu bổ sung. Chúng không thay thế danh tính kiện. Đối với bao chứa nhiều kiện, phải biết quan hệ bao–kiện tại thời điểm niêm phong và quy tắc cho phép nhận theo bao. Quét bao không mặc nhiên chứng minh đã kiểm đếm từng kiện bên trong nếu quy trình không quy định như vậy.

### 9.2. Tách người giữ hàng và kết luận trách nhiệm

Một hồ sơ bàn giao cần thể hiện được:

- Bên giao khai báo những kiện nào theo phiên bản bảng kê nào.
- Bên nhận đã xác nhận những kiện nào, tình trạng ra sao.
- Chênh lệch phát sinh ở đâu và bằng chứng nào đang thiếu.
- Ai đang xử lý ngoại lệ; hạn xử lý và cấp phê duyệt kết luận.
- Mốc chuyển trách nhiệm theo hợp đồng/quy trình doanh nghiệp.

Không khẳng định một mốc chuyển trách nhiệm có giá trị chung cho mọi hợp đồng. Có nơi xác nhận theo kiện, có nơi theo bao niêm phong với điều kiện cụ thể. BA phải làm rõ chính sách áp dụng và thể hiện đúng trên màn hình, chứng từ và báo cáo.

### 9.3. Các ngoại lệ cần biểu diễn

| Tình huống | Xử lý nghiệp vụ cần hỗ trợ | Bẫy cần tránh |
|---|---|---|
| Nhận thiếu một phần | Xác nhận phần khớp, mở hồ sơ cho phần thiếu | Giữ tất cả kiện ở “chưa đến” hoặc nhận khống phần thiếu |
| Nhận kiện ngoài bảng kê | Ghi nhận có mặt, cách ly luồng nếu cần, xác minh nguồn/chặng | Bỏ qua vì không tìm thấy trên danh sách |
| Sai kho/sai hướng | Giữ sự kiện thực tế, lập phương án chuyển tiếp hoặc quay lại được duyệt | Sửa tên kho thực nhận thành kho đúng kế hoạch |
| Hư hỏng bao bì | Ghi nhận tình trạng, quyết định giữ/đóng gói lại theo quyền hạn | Vẫn tự động cho nối chuyến như hàng bình thường |
| Hủy chuyến khi hàng đã xếp | Kiểm kê dỡ, nhận lại trách nhiệm, gán chuyến khác | Chỉ đổi trạng thái chuyến thành hủy |
| Xe không thể tiếp tục giữa đường | Lập sự cố, bàn giao sang phương tiện/chuyến thay thế với danh sách rõ ràng | Đổi mã xe rồi mất dấu ai giữ kiện trong lúc chuyển tải |

Nếu chuyển tải giữa đường không phải một kho chuẩn, cần có điểm bàn giao sự cố được định danh và người chịu trách nhiệm. Không cần giả lập thành một lần nhập kho thông thường nếu thực tế không có hoạt động đó.

## 10. Mối liên hệ với giao một phần, POD và COD

Chặng liên kho kết thúc ở kho nhận, không kết thúc nghĩa vụ giao người nhận cuối. Cùng một vận đơn nhiều kiện có thể có:

- Kiện đã tới kho phát nhưng chưa có lần giao.
- Kiện đã giao thành công với POD hợp lệ.
- Kiện giao không thành công, đang chờ lần giao tiếp theo.
- Kiện vẫn nằm ở trung chuyển hoặc đang xác minh thiếu nhận.

Nếu chỉ một kiện được giao cho người nhận, quy tắc “giao một phần” phải xét cả tập kiện và chính sách dịch vụ. Không suy từ “đã nhận một phần ở kho trung chuyển” thành “đã giao một phần cho khách”. Cần tách rõ hai ý nghĩa trên giao diện và trong thông báo.

### COD không đi theo trạng thái xe một cách tự động

COD là nghĩa vụ thu và đối soát tiền theo quy định của vận đơn/đơn hàng. Những điểm cần chốt trong phân tích:

1. Kho A giao hàng cho lái xe không phải là khách đã thanh toán COD.
2. Kho C nhận hàng không tạo giao dịch “đã thu COD”.
3. Giao một phần có được thu tiền không, thu bao nhiêu và trên cơ sở phân bổ nào phải theo chính sách đã duyệt; không tự chia đều COD cho số kiện.
4. Tiền đã thu phải gắn với lần giao/giao dịch thu hợp lệ và đối chiếu trên bảng kê COD, tách khỏi bảng kê hàng hóa.
5. Nếu nghiệp vụ có bàn giao túi tiền/chứng từ giữa các điểm, phải theo dõi đối tượng bàn giao và số tiền riêng; xe chở hàng đến không đồng nghĩa tiền đã được bên nhận kiểm đếm.

Ví dụ một lần giao được phép thu 600.000 đồng, bằng chứng thu xác nhận 600.000 đồng nhưng bảng kê nộp tiền chỉ ghi 580.000 đồng. Đây là chênh lệch 20.000 đồng cần đối soát. Không được đổi trạng thái chặng liên kho thành “chưa đến” hoặc sửa số tiền phải thu để làm hai sổ khớp. Ngược lại, có POD giao hàng cũng chưa đủ để chứng minh số tiền đã nộp đủ cho đơn vị quản lý COD.

## 11. Thông tin điều hành nên xem được ngay

Một màn hình điều hành chặng và kết nối nên trả lời được các câu hỏi mà kho thực sự cần hành động.

### 11.1. Theo chuyến đến

- Giờ dự kiến, dự báo và thực tế đến; độ mới của dữ liệu.
- Tập kiện dự kiến bàn giao theo phiên bản chốt.
- Số kiện đã dỡ, đã nhận, thiếu/thừa/hư hỏng; mở được danh sách mã kiện.
- Những kết nối tiếp theo bị đe dọa, theo từng nhóm kiện và hạn chốt xếp.
- Bên đang xử lý từng chênh lệch và thời hạn cần phản hồi.

### 11.2. Theo chuyến đi

- Hạn chốt xếp và quyền mở lại nếu có.
- Kiện đã xếp, kiện còn dự kiến nhưng chưa có mặt, kiện có mặt đang bị giữ.
- Nguồn hàng đến từ những chuyến nào; nguồn nào chậm có thể ảnh hưởng.
- Danh sách gán bị hủy/đổi và bản kê thực chở khi xuất phát.

### 11.3. Theo kiện hoặc vận đơn

- Hành trình dự kiến đang hiệu lực và lịch sử đổi kế hoạch.
- Các chuyến đã đi thực tế, điểm nhận xác nhận và thời gian chờ tại điểm nối.
- Vị trí xác nhận gần nhất, thời điểm xác nhận; tách khỏi vị trí dự đoán hiện tại.
- Ngoại lệ đang mở và bước tiếp theo được duyệt.
- Tiến độ theo từng kiện; không chỉ một nhãn tổng hợp của vận đơn.

Cảnh báo nên có người nhận trách nhiệm, mức ưu tiên và điều kiện đóng. Một cảnh báo “có nguy cơ lỡ nối” không nên lặp lại mỗi lần nhận cùng dữ liệu; khi chuyến đã rời và kiện không đi, cần chuyển sang xử lý lỡ kết nối, không tiếp tục cảnh báo dự báo cũ.

## 12. Đo hiệu quả mà không che khuất ngoại lệ

Các chỉ số cần có định nghĩa tập đối tượng và mốc thời gian, không chỉ tên đẹp trên bảng điều khiển.

| Chỉ số | Cách hiểu cần chốt | Lưu ý |
|---|---|---|
| Thời gian vận tải chặng | Từ mốc xuất thực tế được công nhận đến mốc đến thực tế của chuyến | Không lẫn với thời gian kho nhận xong từng kiện |
| Thời gian chờ trung chuyển của kiện | Từ mốc kiện sẵn sàng tại điểm nối đến mốc xuất phát chuyến tiếp theo | Tách thời gian bị giữ nếu cần phân tích nguyên nhân |
| Thời gian xử lý tại hub | Từ mốc nhận đầu vào đã chọn đến mốc xếp/hoàn tất xử lý đầu ra đã chọn | Công bố rõ mốc, nhất là cross-dock |
| Tỷ lệ nối đúng kế hoạch | Số kiện đi đúng kết nối được cam kết / số kiện trong tập kết nối được xét | Giữ bản kế hoạch gốc hoặc mốc chốt để tránh đổi kế hoạch rồi xóa lỗi |
| Tỷ lệ chênh lệch bàn giao | Số dòng/kiện có chênh lệch trên tập bàn giao xác định | Nêu đếm theo kiện, phiên hay vụ việc |
| Độ trễ ghi nhận | Thời điểm tiếp nhận trừ thời điểm xảy ra sự kiện đáng tin | Phân biệt thiếu dữ liệu với chậm vận hành |

Ví dụ với ba kiện trong tình huống và kế hoạch chốt ban đầu, chỉ `K-01` đi đúng kết nối `CX-202`. Nếu cả ba đều thuộc mẫu số được xét, tỷ lệ là 1/3, khoảng 33,3%. Không loại `K-02`, `K-03` khỏi mẫu số chỉ vì sau đó đã đổi kế hoạch hoặc mở ngoại lệ. Nếu doanh nghiệp có điều kiện loại trừ, điều kiện đó phải được định nghĩa trước và báo cáo minh bạch.

Khi sự kiện đến muộn, báo cáo có thể được tính lại. Cần thể hiện báo cáo là tạm tính hay đã chốt, thời điểm dữ liệu gần nhất và cách xử lý điều chỉnh sau chốt. Không giấu bổ sung bằng chứng bằng cách ghi ngược giờ tiếp nhận.

## 13. Tiêu chí nghiệm thu có thể kiểm chứng

Những ví dụ dưới đây dùng quy tắc mẫu của bài. Khi áp dụng thực tế cần thay bằng chính sách được vận hành xác nhận.

### 13.1. Đúng phạm vi kiện, không lan trạng thái cả vận đơn

```text
Cho VD-501 có K-01, K-02, K-03 cùng dự kiến đến C.
Khi C xác nhận nhận hợp lệ chỉ K-01,
Thì chỉ chặng của K-01 được hoàn tất tại C;
VD-501 hiển thị 1/3 kiện đã nhận tại C và trạng thái của hai kiện còn lại;
không phát sinh trạng thái đã giao người nhận hoặc đã thu COD.
```

### 13.2. Đến chuyến không phải nhận đủ hàng

```text
Cho CX-101 có ba kiện trong bảng kê chốt.
Khi chỉ nhận sự kiện CX-101 đến B,
Thì mốc đến của chuyến được cập nhật;
không tự sinh ba xác nhận kho nhận;
danh sách bàn giao vẫn thể hiện các kiện chưa được đối chiếu.
```

### 13.3. Nhận một phần và chênh lệch theo danh tính

```text
Cho bảng kê giao E = {K-01, K-02, K-03}.
Khi kho xác nhận tập thực nhận R = {K-01, K-02, K-99},
Thì K-01 và K-02 được xác nhận theo điều kiện hợp lệ;
K-03 thuộc thiếu nhận, K-99 thuộc thừa nhận;
phiên không được đóng dưới nhãn khớp đủ chỉ vì hai tổng số đều bằng ba.
```

### 13.4. Gửi lại và quét lặp

```text
Cho sự kiện nhận EV-10 của K-01 đã được áp dụng cho phiên BG-10.
Khi EV-10 được gửi lại ba lần,
Thì chỉ có một hiệu lực nhận và một lần tăng số kiện nhận.
Khi có sự kiện quét nhận khác mã nhưng cùng K-01 và cùng nghiệp vụ BG-10,
Thì lịch sử có thể lưu lần quét lặp nhưng tổng số kiện nhận vẫn không tăng.
```

### 13.5. Sai thứ tự và ngoại tuyến

```text
Cho K-01 đã có xác nhận nhận tại B lúc 10:20.
Khi hệ thống nhận muộn sự kiện xuất phát A xảy ra lúc 08:05,
Thì sự kiện được đối chiếu và bổ sung vào lịch sử nếu hợp lệ;
trạng thái hiện tại không bị lùi về đang vận chuyển A → B.

Cho một quét xếp ngoại tuyến xảy ra lúc 10:35, đồng bộ lúc 11:20.
Khi đối chiếu đủ chứng cứ với chuyến đã xuất phát lúc 11:10,
Thì có thể công nhận theo quy trình bổ sung có kiểm soát;
vẫn giữ cả hai thời điểm và dấu vết thay đổi bảng kê.
Nếu có xung đột, không tự công nhận và phải mở đối chiếu.
```

### 13.6. Chốt xếp và đổi chuyến

```text
Cho hạn chốt CX-202 là 10:45 và thời gian xử lý cần 15 phút.
Khi K-02 chỉ sẵn sàng lúc 10:40,
Thì hệ thống không kết luận đủ thời gian nối chuyến theo quy tắc thông thường.
Khi điều phối chuyển K-02 sang CX-204,
Thì giữ lịch sử gán CX-202 không thực hiện và lý do;
không tạo bằng chứng K-02 đã xuất phát trên CX-204 chỉ từ việc gán mới.
```

### 13.7. Lệch COD không làm sai hành trình hàng

```text
Cho chặng liên kho của K-01 đã hoàn tất và lần giao cuối có bằng chứng hợp lệ.
Khi bảng kê COD cho thấy số nộp thấp hơn số đã thu 20.000 đồng,
Thì tạo chênh lệch đối soát tiền và giữ nguyên bằng chứng hành trình hợp lệ;
không sửa ngược trạng thái nhận kho hay tự giảm nghĩa vụ thu để khớp số tiền.
```

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Nhận sự kiện xe đến B rồi đánh dấu mọi kiện đã được B nhận | Dùng trạng thái chuyến thay cho xác nhận kiện; che thiếu hàng và cho nối chuyến hàng chưa kiểm đếm | Chỉ cập nhật mốc chuyến đến; đối chiếu từng mã kiện với bảng kê chốt. Sai: `CX-101 đến → nhận đủ 3`; đúng: `chuyến đến, 0 xác nhận nhận nếu chưa có bằng chứng kiện` |
| Chọn chuyến sau dựa vào giờ xe rời, bỏ qua hạn chốt xếp | Nhầm lịch vận tải với khả năng kho còn tiếp nhận; K-02 bị báo nối được dù cần đến 10:55 mới xếp xong | Dùng `T_sẵn_sàng + D_xử_lý ≤ T_chốt_xếp`; chỉ vượt hạn nếu có phê duyệt mở lại và dấu vết phiên bản |
| Cộng mỗi bản tin quét thành một kiện nhận mới | Không phân biệt gửi lại sự kiện với quét lại nghiệp vụ; tổng nhận vượt số kiện vật lý | Chống áp dụng lại bằng mã sự kiện; quét khác mã nhưng cùng kiện/cùng phiên/cùng thao tác vẫn chỉ một hiệu lực nhận, giữ lịch sử quét lặp |
| Lấy bản tin đến sau làm trạng thái hiện tại bất kể chặng | Không xét thời điểm xảy ra và quan hệ hành trình; sự kiện xuất A gửi muộn kéo kiện đã nhận B về đang đi A → B | Lưu hai thời điểm, kiểm tra chặng và chứng từ, bổ sung mốc quá khứ hợp lệ mà không lùi trạng thái hiện tại; xung đột phải chờ đối chiếu |
| Đổi trực tiếp CX-202 thành CX-204 trong hồ sơ đã dùng bàn giao | Muốn báo cáo khớp kế hoạch mới; xóa bằng chứng lỡ nối và làm sai chỉ số đúng kế hoạch | Giữ gán cũ không thực hiện, lý do và người duyệt; tạo gán mới cho phần chưa thực hiện, liên kết vào cùng chặng hoặc phiên bản hành trình mới khi đổi đường đi |
| Chốt nhận đủ vì tổng số giao bằng tổng số nhận | Bỏ qua danh tính; giao K-03 nhưng nhận K-99 vẫn bị coi là khớp | So sánh tập mã: thiếu `E ∖ R`, thừa `R ∖ E`; mở hai dòng chênh lệch thay vì bù trừ hai kiện khác nhau |
| Dùng chữ ký thủ kho làm POD khách và ghi đã thu/nộp COD | Gộp bàn giao hàng với giao cuối và sổ tiền; vận đơn bị đóng nghĩa vụ khi khách chưa nhận hoặc tiền chưa nộp đủ | Giữ biên bản kho cho chặng liên kho; chỉ cập nhật giao cuối từ lần giao có POD hợp lệ và đối soát COD theo giao dịch thu cùng bảng kê tiền riêng |

## Bài thực hành

Năm bài dưới đây là các ca độc lập, không cộng dồn dữ kiện bổ sung giữa các bài. Tất cả mốc giờ thuộc ngày 15/06/2026, UTC+07:00; các chính sách nêu trong đề là giả định nội bộ cho bài tập.

1. **Báo cáo đúng phạm vi kiện.** Đầu vào: VD-501 gồm K-01, K-02, K-03; lúc 13:30, K-01 đã được C nhận lúc 13:25, K-02 đã được B nhận nhưng chưa có bằng chứng xếp chuyến tiếp, K-03 có bằng chứng rời A nhưng thiếu nhận tại B. Không có lần giao cuối hoặc giao dịch thu tiền. Đầu ra: viết câu trả lời cho câu hỏi “VD-501 đã tới C chưa?” và bảng ba dòng gồm mã kiện, kết luận được phép, việc cần làm; nêu hai trạng thái không được tự sinh.
2. **Chống tăng nhận do quét lặp.** Đầu vào: phiên BG-10 giao ba kiện K-01, K-02, K-03; chỉ K-01 có xác nhận nhận hợp lệ EV-10. Thiết bị gửi lại EV-10 hai lần, rồi phát EV-11 là lần quét nhận mới của chính K-01 trong BG-10. Không có kiểm đếm điều chỉnh hoặc kiện mới. Đầu ra: tính số kiện đã nhận, số thiếu nhận; lập bảng kết quả xử lý cho EV-10 gốc, hai bản gửi lại và EV-11; đề xuất các trường phân biệt lần gửi lại và quét lặp nghiệp vụ.
3. **Kết thúc kiểm đếm nhưng không nhận khống.** Đầu vào: bảng kê chốt E = {K-01, K-02, K-03}; B đã nhận hợp lệ R = {K-01, K-02}, chưa có bằng chứng vật lý hay chứng từ nhận K-03. Nhân viên muốn sửa K-03 thành đã nhận để đóng phiên. Chính sách giả định cho phép đóng kiểm đếm có chênh lệch nếu người có quyền duyệt và hồ sơ thiếu nhận còn mở. Đầu ra: bảng khớp/thiếu/thừa; quyết định đối với đề nghị sửa; một tiêu chí Cho–Khi–Thì về việc đóng có chênh lệch, có người xử lý và không nhận khống.
4. **Quét ngoại tuyến xung đột và đến muộn.** Đầu vào: K-02 bị giữ tại B đến 10:40 mới được xác nhận nhận và giải phóng. CX-202 chốt xếp 10:45, rời B 11:10; danh sách thực xếp chốt không có K-02. Lúc 13:40 trung tâm nhận sự kiện xếp K-02 lên CX-202, ghi xảy ra 10:35 và nguồn thiết bị ngoại tuyến. Không có xác nhận C nhận K-02. Đầu ra: chỉ ra ít nhất hai xung đột; lập danh sách bằng chứng cần đối chiếu và trạng thái xử lý sự kiện trong khi chờ; viết một tiêu chí không tự nâng thành đã nhận C và một tiêu chí không xóa lịch sử khi điều chỉnh.
5. **Đặc tả đổi chuyến có truy vết.** Đầu vào: K-02 đã đi CX-101 A → B, được B nhận và sẵn sàng lúc 10:40; cần 15 phút xử lý nên lỡ hạn chốt 10:45 của CX-202. Điều phối được quyền hủy gán chưa thực hiện, gán CX-204 B → C dự kiến rời 16:00; chưa có quét xếp hay sự kiện xuất phát CX-204. Kế hoạch chốt ban đầu của VD-501 có ba kiện nối CX-202, chỉ K-01 đi đúng kết nối, K-03 thiếu nhận tại B. Đầu ra: lập bảng các liên kết và trạng thái cần lưu của K-02; tính tỷ lệ nối đúng kế hoạch ban đầu khi không có điều kiện loại trừ; viết hai tiêu chí nghiệm thu cho lúc vừa gán mới và lúc bổ sung đủ bằng chứng thực chở.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1.** Có thể trả lời: “Một trong ba kiện đã được C nhận lúc 13:25; K-02 đang chờ chuyến tiếp tại B, K-03 đang xác minh thiếu nhận tại B.” Bảng kỳ vọng:

   | Kiện | Kết luận được phép | Việc tiếp theo |
   |---|---|---|
   | K-01 | Đã nhận tại C | Theo dõi quy trình giao cuối riêng |
   | K-02 | Đã nhận tại B, chưa chứng minh rời B | Điều phối chuyến phù hợp |
   | K-03 | Thiếu nhận tại B; chỉ có bằng chứng rời A | Xác minh với bên vận tải và kho B |

   Không tự sinh “đã giao khách” hoặc “đã thu COD”, vì sự kiện kho không phải bằng chứng của lần giao hay giao dịch tiền.

2. **Bài 2.** Nhận có hiệu lực là 1 kiện, thiếu nhận là 2 kiện K-02 và K-03. Bốn loại bản ghi phải được xử lý như sau:

   | Bản ghi | Kết quả | Tăng nhận |
   |---|---|---|
   | EV-10 gốc | Áp dụng xác nhận nhận K-01 | +1 |
   | EV-10 gửi lại lần 1 | Trả kết quả đã xử lý, không áp dụng lại | +0 |
   | EV-10 gửi lại lần 2 | Trả kết quả đã xử lý, không áp dụng lại | +0 |
   | EV-11 | Lưu quét lặp nghiệp vụ của K-01/BG-10, không thêm hiệu lực nhận | +0 |

   Mã nguồn và mã sự kiện ổn định phân biệt bản gửi lại; mã kiện, phiên bàn giao, chặng và loại thao tác giúp nhận diện quét lặp nghiệp vụ. Không dùng mỗi mã kiện cho cả ngày, vì các thao tác khác hoặc luồng hoàn hợp lệ vẫn cần được ghi nhận.

3. **Bài 3.** Khớp `{K-01, K-02}`, thiếu `{K-03}`, thừa rỗng. Từ chối tạo nhận K-03 vì thiếu bằng chứng nhận hợp lệ; có quyền đóng phiên cũng không biến hàng chưa thấy thành hàng đã nhận. Tiêu chí mẫu: **Cho** phiên đã kiểm đếm, thiếu K-03 và có hồ sơ ngoại lệ chỉ rõ người xử lý; **Khi** người có quyền duyệt đóng kiểm đếm theo chính sách; **Thì** phiên đóng có chênh lệch, K-03 vẫn thiếu nhận và ngoại lệ vẫn mở, không ghi nhãn khớp đủ. Cách này kết thúc công việc đếm mà không kết luận sai về hàng.

4. **Bài 4.** Quét 10:35 mâu thuẫn với việc kiện bị giữ tới 10:40 và với danh sách thực xếp không có K-02. Không mặc định một quét ngoại tuyến đến muộn là sai, nhưng phải giữ ở trạng thái chờ đối chiếu. Cần kiểm tra giờ thiết bị và độ tin cậy nguồn, mã kiện/chuyến/cửa xếp, người thao tác, bản kê chốt và phiên bản bổ sung, bằng chứng giải phóng giữ và kiểm đếm trên xe/điểm nhận. Tiêu chí thứ nhất: **Cho** quét muộn đang xung đột và chưa có C xác nhận; **Khi** tiếp nhận bản tin; **Thì** lưu cả 10:35 và 13:40, mở đối chiếu, không tự chuyển K-02 thành đã nhận C. Tiêu chí thứ hai: **Cho** xác minh kết luận quét sai; **Khi** người có quyền điều chỉnh; **Thì** giữ sự kiện gốc, ghi điều chỉnh liên kết cùng lý do/người duyệt và tính lại phần bị ảnh hưởng, không xóa dấu vết. Kể cả công nhận được xếp tại B cũng chưa chứng minh C đã nhận.

5. **Bài 5.** Bảng liên kết tối thiểu:

   | Liên kết | Trạng thái cần giữ |
   |---|---|
   | K-02 / chặng A → B / CX-101 | Đã thực hiện; B nhận 10:40 |
   | K-02 / chặng B → C / CX-202 | Gán dự kiến không thực hiện; lý do 10:55 vượt chốt 10:45 |
   | K-02 / chặng B → C / CX-204 | Gán mới đang hiệu lực, dự kiến rời 16:00; liên kết gán bị thay thế và người duyệt |
   | Quan hệ nối tại B | Giữ thời điểm sẵn sàng 10:40 và mốc chờ; khi thực rời mới tính được thời gian chờ thực tế |

   Tỷ lệ đúng kế hoạch gốc là `1/3 ≈ 33,3%`; đổi gán không được loại K-02 hay K-03 khỏi mẫu số đã chốt. Tiêu chí thứ nhất: **Cho** mới gán CX-204 và chưa có bằng chứng thực chở; **Khi** lưu điều phối; **Thì** hiển thị dự kiến, không phát sinh đã xếp/đã xuất phát. Tiêu chí thứ hai: **Cho** đúng chặng và có bằng chứng xếp được chấp nhận; **Khi** CX-204 thực rời B theo xác nhận hợp lệ; **Thì** chuyển chặng K-02 sang đang vận chuyển và đánh dấu đã nối chuyến thay thế, vẫn giữ kết quả lỡ CX-202. Vì chỉ đổi chuyến tại cùng điểm nối, không cần xóa hay làm lại chặng A → B.

</details>

## Câu hỏi tự kiểm tra

1. Một xe chạy A → B → C, kiện không dỡ khỏi xe tại B. Có được tự tạo xác nhận B nhận rồi xếp lại kiện không? Vì sao?
2. “Có kết nối trong kế hoạch”, “đủ điều kiện xếp” và “đã nối chuyến” khác nhau ở bằng chứng nào?
3. Hai mã kho B1 và B2 ở cùng thành phố có đủ điều kiện làm một điểm nối không? Phần di chuyển giữa chúng phải thể hiện thế nào?
4. Vì sao cần lưu cả thời điểm xảy ra và thời điểm tiếp nhận thay vì chỉ sắp sự kiện theo một trong hai mốc?
5. Chữ ký nhận hàng của thủ kho, POD người nhận cuối và bảng kê COD chứng minh ba điều gì khác nhau?
6. Vì sao tỷ lệ nối đúng kế hoạch cần giữ kế hoạch chốt và công bố điều kiện loại trừ trước khi phát sinh đổi chuyến?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1.** Không. Xe ghé B chỉ là mốc chuyến; nếu không có dỡ và bàn giao thực tế thì kiện vẫn đi qua các phân đoạn trên cùng xe. Tạo nhận/xếp lại sẽ dựng nên một lần chuyển trách nhiệm không tồn tại.
2. **Câu 2.** Kết nối kế hoạch dựa trên chặng, lịch và điểm nối; đủ điều kiện xếp cần kiện đã nhận, được giải phóng, đúng hướng và còn kịp hạn chốt; đã nối cần bằng chứng xếp hợp lệ cộng chuyến sau đã rời. Mỗi mức trả lời một câu hỏi điều hành khác nhau nên không thể dùng chung một nhãn hoàn tất.
3. **Câu 3.** Chưa đủ. Phải xác định điểm nhận của chặng trước có khớp điểm xuất của chặng sau và hàng có thực sự được di chuyển giữa hai kho hay không. Nếu có chuyển B1 → B2, biểu diễn bằng chặng hoặc công việc nội bộ có bằng chứng, người chịu trách nhiệm và thời gian xử lý, tránh mất dấu đoạn đó.
4. **Câu 4.** Hai mốc cho biết diễn biến vận hành và độ trễ đồng bộ. Giờ thiết bị có thể sai, còn giờ nhận bản tin có thể đảo thứ tự vật lý; cần kiểm tra thêm chặng, địa điểm và chứng từ rồi mới áp dụng, không dùng một mốc để tự động lùi hay đẩy trạng thái.
5. **Câu 5.** Chữ ký thủ kho chứng minh bàn giao kho trong phạm vi đã ký; POD gắn với lần giao và người nhận cuối theo chính sách; bảng kê COD phục vụ đối chiếu khoản thu/nộp và chênh lệch tiền. Có một loại bằng chứng không thay thế được hai loại còn lại, nên giao hàng hợp lệ vẫn có thể còn ngoại lệ đối soát tiền.
6. **Câu 6.** Nếu thay mẫu số bằng kế hoạch sau điều chỉnh, những kiện lỡ nối bị biến thành chưa từng được cam kết, làm chỉ số đẹp giả và che nguyên nhân chậm. Giữ mốc chốt và quy tắc loại trừ trước giúp so sánh được kết quả, kể cả khi báo cáo cần tính lại do sự kiện muộn.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kiện gắn đúng đơn hàng/vận đơn; trạng thái giao cuối và COD không tự sinh từ mốc chuyến hoặc chữ ký kho.
- [ ] Phân biệt tuyến, chuyến, chặng kiện và phân đoạn; xe ghé điểm trung gian không tự tạo dỡ/nhận nếu không có bàn giao.
- [ ] Mở được danh sách kiện của từng liên kết nối chuyến nhiều–nhiều, không chỉ một trường chuyến sau ở cấp chuyến đến.
- [ ] Lưu đồng thời kế hoạch chốt, danh sách thực xếp và gán thay thế cùng lý do; thay gán không ghi đè lịch sử đã bàn giao.
- [ ] Khả năng nối kiểm tra đúng điểm nối, chiều hành trình, giữ hàng, tải và công thức thời gian; có ca bằng hạn chốt và ca vượt hạn.
- [ ] Chuyến đến không tự nhận đủ hàng; kiểm thử đối chiếu theo mã kiện với trường hợp tổng số bằng nhau nhưng danh tính lệch.
- [ ] Gửi lại cùng mã sự kiện và quét mới cùng nghiệp vụ đều không làm tăng số kiện nhận; quét thao tác khác hợp lệ vẫn được giữ.
- [ ] Sự kiện sai thứ tự hoặc ngoại tuyến giữ hai thời điểm, kiểm tra chứng cứ và không tự lùi trạng thái hay nhận hàng sau chốt khi chưa đối chiếu.
- [ ] Phiên đóng có chênh lệch vẫn giữ phần nhận hợp lệ, dòng thiếu/thừa, người xử lý và dấu vết phê duyệt; điều chỉnh không xóa bản gốc.
- [ ] Báo cáo mở được phân bố từng kiện, chỉ rõ dữ liệu tạm tính/chốt và giữ mẫu số kế hoạch; lệch COD được mở đối soát riêng, không sửa ngược hành trình hàng.

## Kết luận

Theo dõi chặng vận chuyển là quản lý quan hệ giữa **kế hoạch hành trình, bằng chứng di chuyển từng kiện, chuyến thực tế và trách nhiệm bàn giao**. Quan hệ nối chuyến phải trả lời được kiện nào đi tiếp, từ chuyến nào sang chuyến nào, qua điểm nào và đã thực hiện đến đâu.

Một thiết kế tốt không làm dữ liệu trông trơn tru bằng cách nhận khống, đổi lịch sử hay lấy trạng thái xe thay cho trạng thái kiện. Nó cho phép vận hành nhìn rõ phần đã khớp, phần chưa biết, phần đang chờ xử lý và bằng chứng cần bổ sung để tiến tới kết luận đáng tin.

## Tài liệu tham khảo

1. [GS1 — EPCIS](https://www.gs1.org/standards/epcis). Tra cứu mô hình sự kiện chia sẻ khả năng quan sát hàng hóa: đối tượng nào, khi nào, ở đâu và trong bối cảnh nghiệp vụ nào; hữu ích khi đặc tả nhật ký qua các điểm bàn giao.
2. [GS1 — Core Business Vocabulary (CBV), danh mục tiêu chuẩn GS1](https://www.gs1.org/standards). Tra cứu bộ từ vựng CBV cho bước nghiệp vụ, tình trạng đối tượng và địa điểm trong sự kiện EPCIS; dùng để thống nhất ý nghĩa nhận, xếp và vận chuyển giữa các đối tác.
3. [UNECE — UN/CEFACT](https://unece.org/trade/uncefact). Tra cứu **Multimodal Transport Reference Data Model (MMT RDM)** để đối chiếu cách mô tả lô hàng, hành trình vận tải, phương tiện và các bên tham gia khi thiết kế quan hệ chuyến nối tiếp.

Các nguồn chuẩn hóa dữ liệu hỗ trợ đối chiếu mô hình và thuật ngữ; hạn chốt xếp, quyền mở lại, mốc chuyển trách nhiệm và cách thu COD vẫn phải được xác nhận bằng chính sách/hợp đồng áp dụng của doanh nghiệp.
