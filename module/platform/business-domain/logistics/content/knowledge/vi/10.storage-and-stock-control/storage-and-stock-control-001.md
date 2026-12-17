# Vị trí lưu trữ, sức chứa và khu vực hạn chế trong kho

> Một ô còn chỗ nhìn thấy chưa chắc là vị trí được phép đưa hàng vào, còn hàng đã nằm trong kho chưa chắc được phép lấy để giao. Phân tích nghiệp vụ phải nối đúng vị trí, phần hàng, sức chứa còn có thể cam kết và các điều kiện đang hạn chế thao tác; không dùng một mã quét hoặc một tên khu vực để thay cho tất cả các kết luận đó.

## Mục tiêu học tập

- Phân biệt vị trí được xác nhận, trách nhiệm nhận giữ, tình trạng hàng và quyền cấp dùng của đúng kiện hoặc đơn vị gom.
- Tính phần sức chứa còn có thể cam kết theo số chỗ, khối lượng và thể tích, có xét công việc đã dành và giới hạn cấp cha.
- Lập điều kiện giao việc, xác nhận nguồn–đích và chuyển phần đã dành thành phần chiếm chỗ mà không trừ hoặc cộng hai lần.
- Thiết kế quyết định khi vị trí bị chặn, hàng còn nhiều lý do hạn chế hoặc nhân viên đang làm việc ngoại tuyến.
- Kiểm chứng bảng vị trí và hồ sơ công việc theo mốc biết dữ liệu; giữ riêng kết quả giao hàng, POD và đối soát COD.


Trong kho logistics, ba câu hỏi “hàng ở đâu?”, “còn nhận thêm được bao nhiêu?” và “được phép làm gì với hàng?” liên quan chặt chẽ nhưng không phải một câu hỏi. Một pallet có thể đang được kho nhận giữ tại khu kiểm tra, chiếm chỗ thật nhưng chưa được cấp cho đơn xuất. Một vị trí trống có thể đang được dành cho hàng trên đường đưa tới hoặc bị ngừng sử dụng để sửa chữa. Nếu mô hình chỉ có mã vị trí và số lượng tồn, những khác biệt này sẽ bị che khuất.

Bài học tập trung vào yêu cầu vận hành và bằng chứng để quản lý không gian kho. Mọi mã, thời điểm, tải trọng, thể tích, hạn mức và chính sách trong các ví dụ là dữ liệu giả định đã được phê duyệt cho bài tập, không phải hướng dẫn thiết kế kệ, tính tải kết cấu hay quy định áp dụng cho mọi kho. Việc xác lập giới hạn an toàn thực tế thuộc người có chuyên môn và thẩm quyền; người phân tích không suy giới hạn từ diện tích trống hoặc sửa hạn mức chỉ để hệ thống nhận lệnh.

## 1. Vị trí là một đối tượng nghiệp vụ, không chỉ là nhãn trên kệ

Một vị trí lưu trữ là một phạm vi vật lý được nhận diện đủ rõ để giao việc, xác nhận hàng đến/rời và chịu trách nhiệm về dữ liệu. Ví dụ `WH-A/R1` phải chỉ được một phạm vi tại kho A, không chỉ là tên “kệ R1” có thể lặp ở nhiều kho.

Cấu trúc thường dùng có thể gồm kho, khu, dãy, khoang, tầng và ô. Không phải kho nào cũng cần đủ các cấp. Với kho chuyển tiếp, một làn chia chọn hoặc ô sàn có thể là cấp quản lý phù hợp; với kho hoàn tất đơn, cần định vị sâu hơn để lấy đúng mã hàng, lô hoặc cá thể. Chọn độ chi tiết theo quyết định phải thực hiện và bằng chứng có thể ghi được ngoài hiện trường.

| Thành phần | Câu hỏi nghiệp vụ | Ví dụ trong một kho giả định |
| --- | --- | --- |
| Mã vị trí ổn định | Đang nói đến đúng phạm vi nào? | `WH-A/R1` khác `WH-B/R1` |
| Tên và cấu trúc hiển thị | Người thực hiện tìm đến đâu? | Khu thường, dãy A, ô sàn 01 |
| Loại vị trí | Vị trí phục vụ công đoạn gì? | Nhận vào, chờ kiểm, lưu thường, lấy hàng, chờ xuất |
| Hồ sơ khả năng | Có thể tiếp nhận đơn vị hàng nào? | Pallet nguyên, hàng lẻ, kiện chuyển tiếp |
| Giới hạn được duyệt | Tối đa bao nhiêu theo từng chiều? | Số vị trí pallet, khối lượng cả bì, thể tích sử dụng |
| Trạng thái khai thác | Có được đưa vào hoặc lấy ra ở mốc xét không? | Hoạt động, chặn vào, chặn ra, ngừng cả hai |
| Quy tắc tương thích | Những phần hàng nào được đặt cùng? | Theo chủ hàng, tình trạng, điều kiện đã chấp thuận |
| Người quản lý và hiệu lực | Ai được thay đổi, áp dụng từ khi nào? | Quản lý kho duyệt, có mốc hiệu lực và lý do |

Không đổi mã vị trí cũ thành một ô khác để tiết kiệm thao tác cấu hình. Lịch sử “K-01 đã ở R1” sẽ trở nên không thể giải thích nếu R1 hôm qua là khu nhận vào còn hôm nay chỉ một tầng kệ ở khu khác mà không có quan hệ và hiệu lực rõ ràng. Nếu đổi cách chia không gian, cần giữ dấu vết cấu hình cũ, xử lý hàng và công việc đang mở, rồi mới áp dụng cấu trúc mới.

Một nhãn vị trí được in lại không tạo thêm vị trí. Hai nhãn vô tình cùng mã cũng không chứng minh hai ô vật lý là một. Khi phát hiện mâu thuẫn, khoanh phạm vi bị ảnh hưởng, ngừng giao việc dựa trên nhận diện chưa rõ và giao người xác minh; không chọn tùy ý ô mà nhân viên vừa quét được.

## 2. Tách vị trí vật lý, nhận giữ và quyền sử dụng hàng

Để không gán sai ý nghĩa cho thao tác nhập vị trí, cần giữ ít nhất bốn lớp thông tin:

1. **Nhận diện:** đây là kiện, pallet, mã hàng hay phần lượng nào.
2. **Vị trí/nhận giữ:** phần hàng đang được xác nhận ở đâu, ai hoặc bộ phận nào nhận giữ.
3. **Tình trạng và điều kiện:** hàng đã được kiểm đến mức nào, có lý do chặn gì.
4. **Quyền cấp cho công việc:** phần hàng có được đưa đi tiếp, lấy theo đơn hoặc bàn giao xuất không.

Ví dụ kho chấp nhận giữ hai kiện `K-05`, `K-06` nhưng đang chờ kiểm ngoại quan. Hai kiện phải có trong số hàng kho đang giữ và trong phần không gian bị chiếm. Chúng chưa được cấp cho một lệnh lấy hàng thường. Nếu bỏ chúng khỏi tồn chỉ vì “chưa đạt”, báo cáo nhận giữ và sức chứa đều sai; nếu đưa vào lượng cấp dùng chỉ vì “đã nhập kho”, công việc xuất có thể lấy nhầm hàng đang bị giữ lại.

Cũng phải giữ đúng các đối tượng logistics:

| Đối tượng | Vai trò trong quản lý vị trí | Không được suy ra |
| --- | --- | --- |
| Đơn hàng | Nhu cầu thương mại và phần hàng cần thực hiện | Một kiện vào vị trí nghĩa là cả đơn đã đủ |
| Kiện hàng | Vật thể có định danh được theo dõi khi nhận, lưu, giao | Quét một kiện đại diện cho mọi kiện cùng vận đơn |
| Vận đơn | Phạm vi dịch vụ vận chuyển liên kết các kiện | Mọi kiện của vận đơn phải luôn ở cùng ô |
| Lần giao | Lượt thực hiện giao có phạm vi và kết quả riêng | Chuyển kiện trong kho tạo thêm một lần giao người nhận |
| Đơn vị gom như pallet | Phạm vi gom vật lý theo thành phần có hiệu lực | Quét pallet đã mở vẫn chứng minh toàn bộ kiện cũ còn bên trong |
| Dòng hàng/lô/cá thể | Phạm vi nội dung để cấp dùng và kiểm đếm khi dịch vụ yêu cầu | Nhận giữ kiện kín là đã kiểm đủ mọi sản phẩm bên trong |

Vị trí lấy hàng là nơi được bố trí phục vụ thao tác lấy, không phải một trạng thái chất lượng. Một kiện có tranh chấp vẫn có thể bị đặt nhầm tại khu lấy; kiểm soát cấp hàng phải dựa cả vào phần hàng và các điều kiện hiện tại, không chỉ dựa vào việc mã vị trí thuộc khu “được lấy”.

Ngược lại, khi hàng đạt nhưng đang ở khu chờ chuyển, quyền đưa đến vị trí thường chưa chứng minh thao tác đã xảy ra. Lệnh di chuyển, xác nhận lấy khỏi nguồn và xác nhận đặt đến đích là những mốc khác nhau cần được nhận diện.

## 3. Đọc sức chứa theo nhiều chiều và đúng cấp

### 3.1. Một tỷ lệ lấp đầy không đủ cho quyết định nhận thêm

Ba giới hạn thường xuất hiện trong bài toán nghiệp vụ là chỗ đặt, khối lượng và thể tích. Ngoài ra còn có kích thước đơn vị hàng, khả năng tiếp cận, loại phương tiện được dùng và điều kiện tương thích. Các giới hạn này không tự thay thế nhau.

Một ô còn 40% thể tích nhưng đã hết số chỗ pallet được duyệt không thể nhận thêm nguyên pallet chỉ bằng kết luận “còn rộng”. Một ô còn chỗ pallet nhưng lượng khối lượng còn lại nhỏ hơn pallet sắp đến cũng không phù hợp. Một kiện có thể tích nhỏ vẫn có một cạnh không phù hợp với cấu hình vị trí.

Người phân tích cần hỏi rõ:

- Hạn mức áp dụng cho ô, khoang, tầng, khu hay toàn kho?
- Khối lượng là tịnh, cả bì hay gồm cả pallet/thiết bị chứa? Dữ liệu mới có cùng cơ sở không?
- Thể tích đang dùng là kích thước bao ngoài sau đóng gói hay tổng thể tích sản phẩm?
- Một chỗ pallet nghĩa là loại nào, có cho phép chia nhỏ hoặc trộn loại không?
- Có giới hạn cấp cha cần kiểm đồng thời với từng ô hay không?
- Hệ thống đã tính cả nhiệm vụ đưa hàng vào chưa hoàn thành như thế nào?
- Khi số đo thiếu, sai đơn vị hoặc không chắc, ai quyết định giữ chờ?

Trong ví dụ giả định, một pallet chiếm một chỗ đã được cấu hình cho loại pallet đó; không suy rằng hai pallet nhỏ luôn được tính thành một chỗ hoặc có thể xếp chồng. Khả năng sắp đặt thực tế cần căn cứ riêng đã được duyệt, không tính bằng phép chia thể tích đơn giản.

### 3.2. Số dư phải trừ cả năng lực đã dành

Với một chiều sức chứa và một mốc đánh giá, có thể dùng mô hình nghiệp vụ:

```text
Khả năng còn có thể cam kết
= Giới hạn sử dụng đang có hiệu lực
- Phần đã bị chiếm theo căn cứ được chấp nhận
- Phần đã dành cho công việc khác còn hiệu lực
```

Đây là cách diễn đạt yêu cầu, không phải thuật toán chung cho mọi sản phẩm WMS. Cần định nghĩa rõ mỗi thành phần để không trừ hai lần cùng một pallet hoặc bỏ sót hàng đang di chuyển đến.

Khi công việc đến đích được chấp nhận, phần đã dành cho chính công việc ấy phải được chuyển thành phần bị chiếm tương ứng. Không giữ cả hai như hai lô hàng khác nhau. Nếu chỉ hủy dòng dành chỗ rồi mới cập nhật phần bị chiếm ở một thời điểm không được kiểm soát, một công việc khác có thể giành năng lực vừa tưởng được giải phóng.

Một hồ sơ dành chỗ nên nối được với công việc, phần hàng, số đo dùng, vị trí đích, phiên bản và điều kiện kết thúc. “Còn một ô” nhưng ô đó đã được chấp thuận cho pallet trên đường tới không phải năng lực rảnh cho yêu cầu mới.

### 3.3. Không lấy hàng dự kiến rời đi để làm chỗ đã trống

Nếu có lệnh lấy pallet ra khỏi R1 nhưng chưa có căn cứ xác nhận rời nguồn, R1 chưa được coi là trống chỉ vì lịch đã đến giờ. Dự kiến xuất và thực tế di chuyển có thể khác nhau do nhân viên chưa đến, hàng không tìm thấy hoặc thiết bị mất mạng.

Có thể doanh nghiệp cho phép hoạch định năng lực theo khung thời gian tương lai. Khi đó phải tách rõ **phương án dự kiến** với **quyền đưa hàng vào hiện tại**, nêu các phụ thuộc và kiểm lại trước thực hiện. Không biến một kế hoạch tương lai thành bằng chứng hàng đã rời ô.

Nếu dữ liệu nhận được không xác định nổi hàng đang ở nguồn, trên phương tiện nội bộ hay tại đích, tạo ngoại lệ vị trí và giữ năng lực liên quan ở mức kiểm soát thận trọng theo chính sách. Không nhân đôi hàng vật lý trong tổng tồn; cũng không giải phóng cả nguồn lẫn đích chỉ vì chưa nhận được bản tin cuối.

## 4. Khu vực hạn chế cần quy tắc thao tác cụ thể

“Khu hạn chế” có thể nói về mục đích khu, quyền tiếp cận, điều kiện hàng hoặc trạng thái khai thác. Một nhãn chung “restricted” không trả lời được nhân viên có được nhận vào, chuyển nội bộ, kiểm đếm hay lấy để xuất hay không.

| Dạng hạn chế | Ví dụ thông thường | Yêu cầu cần ghi rõ |
| --- | --- | --- |
| Hạn chế theo mục đích | Khu chờ kiểm, khu hàng trả | Được nhận giữ nhưng chưa được cấp cho đơn thường; điều kiện để ra khu |
| Hạn chế theo vị trí | Ô sàn đang sửa hoặc có chướng ngại | Chặn đưa vào/lấy ra hay cả hai, hiệu lực, người xử lý hàng đang có |
| Hạn chế theo phần hàng | Hai kiện có hồ sơ tranh chấp | Đúng mã/đúng lượng bị chặn; phần khác không tự bị kéo theo |
| Hạn chế theo chủ hàng | Không đặt lẫn hai chủ trong một ô | Căn cứ chủ hàng, cấu hình trộn và ngoại lệ được duyệt nếu có |
| Hạn chế theo quyền | Chỉ nhóm được giao kiểm mới vào xử lý | Ai được thao tác gì, với công việc nào, trong hiệu lực nào |
| Hạn chế theo điều kiện bảo quản | Một nhóm hàng thông thường cần môi trường đã chấp thuận | Yêu cầu đã duyệt, khả năng đáp ứng và hồ sơ khi không còn đáp ứng |

Trong bài này, khu chờ kiểm chỉ áp dụng hàng thông thường. Hàng chưa xác định hoặc có dấu hiệu không an toàn phải theo quy trình của bộ phận có chuyên môn, không tự mở, thử hoặc đưa vào luồng thường dựa trên ví dụ học tập.

Một quyết định chặn vị trí nên trả lời đủ:

- Phạm vi và lý do chặn là gì?
- Chặn thao tác nào, có cho chuyển đến vị trí thay thế theo lệnh riêng không?
- Bắt đầu khi nào, ai duyệt, điều kiện xem xét mở lại là gì?
- Công việc đã giao nhưng chưa làm phải xử lý thế nào?
- Hàng đang nằm ở đó do ai tiếp tục nhận giữ?
- Thiết bị đang ngoại tuyến cần kiểm tra hoặc xác nhận bổ sung gì trước thao tác?

Không coi việc thêm một dòng chữ “không sử dụng” vào tên vị trí là đã chặn được công việc. Cũng không coi bỏ biển báo là đủ điều kiện mở lại. Phải nghiệm thu cả cấu hình, chỉ dẫn hiện trường, danh sách công việc bị ảnh hưởng và bằng chứng người thực hiện nhận thay đổi trong phạm vi yêu cầu.

Đối với hàng, nhiều lý do hạn chế có thể đồng thời tồn tại: chờ kiểm chất lượng và chờ xác minh chủ hàng chẳng hạn. Xử lý xong một lý do không được xóa lý do còn lại. Chuyển vật thể từ khu Q sang R cũng không tự đóng hồ sơ chất lượng hoặc xác lập quyền sử dụng.

## 5. Đưa hàng vào và di chuyển phải kiểm lại ở mốc thực hiện

Quy trình hữu ích không dừng ở việc hệ thống đề xuất một ô. Giữa lúc đề xuất và lúc nhân viên đặt pallet có thể xuất hiện hàng mới, thay đổi tình trạng, lệnh hủy hoặc chặn vị trí.

```mermaid
flowchart TD
    A["Xác định phần hàng và mục đích lưu"] --> B["Kiểm danh tính, tình trạng và điều kiện"]
    B --> C["Tìm vị trí phù hợp đang được khai thác"]
    C --> D["Kiểm sức chứa nhiều chiều và phần đã dành"]
    D --> E{"Có phương án đủ căn cứ?"}
    E -->|Chưa| F["Giữ hàng tại nơi được xác nhận và giao xử lý"]
    E -->|Có| G["Dành năng lực cho đúng công việc"]
    G --> H["Giao chỉ dẫn có phiên bản cho người thực hiện"]
    H --> I["Đối chiếu nguồn, hàng và đích trước di chuyển"]
    I --> J{"Điều kiện thực hiện còn phù hợp?"}
    J -->|Không| F
    J -->|Có| K["Ghi nhận rời nguồn và đặt đúng đích"]
    K --> L["Đối chiếu bằng chứng và chuyển dành chỗ thành chiếm chỗ"]
    L --> M["Theo dõi vị trí, hạn chế và phần việc còn mở"]
```

Những điều cần thống nhất khi diễn đạt yêu cầu:

**Đơn vị di chuyển.** Nếu giao chuyển nguyên pallet, cần biết thành phần có hiệu lực và điều kiện xác nhận nguyên. Nếu pallet bị tháo, không được dùng bản quét pallet cũ để suy mọi kiện đã cùng đến đích. Việc chuyển từng kiện cần phạm vi mới và kiểm lại sức chứa tương ứng.

**Định danh nguồn và đích.** Điểm quét là nơi thiết bị tạo quan sát, không tự chứng minh hàng đang được lưu tại đó. Nhân viên quét biển R1 trước khi lấy pallet từ khu nhận vẫn chưa xác nhận pallet đã đặt vào R1.

**Trách nhiệm trong khoảng di chuyển.** Cần chỉ ra bộ phận/người thực hiện nhận công việc nào, ai giữ hàng khi công việc chưa hoàn thành và điều kiện chuyển giao. Đóng nhiệm vụ hành chính không được làm pallet biến mất khỏi báo cáo phần đang cần đối chiếu.

**Kết quả từng phần.** Nếu nhiệm vụ có ba đơn vị gom nhưng chỉ hai được đặt đúng đích, ghi nhận hai phần có căn cứ và giữ đơn vị còn lại mở. Không đổi toàn bộ nhiệm vụ sang hoàn tất bằng số lượng kế hoạch.

**Nguồn lực thay đổi.** Nếu đích bị chặn, không tự chọn một ô gần đó rồi sửa dữ liệu cho khớp. Cần phương án mới được phép, xác nhận danh tính, năng lực và cập nhật hồ sơ thay đổi. Không có đích phù hợp thì duy trì nơi giữ an toàn theo quy trình và giao người quyết định.

## 6. Ví dụ hoàn chỉnh: hai vị trí thường và một khu chờ kiểm

### 6.1. Dữ kiện và chính sách đã chốt

Kho `WH-A` nhận giữ sáu kiện `K1` đến `K6` của đơn `DH-91`, vận đơn `VD-91`. Đây là hàng thông thường được đóng thành ba pallet nguyên có danh sách thành phần đã xác minh:

| Pallet | Thành phần | Khối lượng cả bì | Thể tích bao ngoài | Tình trạng khi nhận |
| --- | --- | ---: | ---: | --- |
| `PA` | K1, K2 | 180 kg | 0,80 m³ | Đủ điều kiện lưu thường |
| `PB` | K3, K4 | 250 kg | 0,90 m³ | Đủ điều kiện lưu thường |
| `PC` | K5, K6 | 100 kg | 0,50 m³ | Đã nhận giữ, chờ kiểm ngoại quan theo hồ sơ Q-91 |
| Tổng | Sáu kiện riêng biệt | 530 kg | 2,20 m³ | Không đồng nhất tình trạng |

Khối lượng trong bài đã gồm bao bì và pallet; thể tích dùng cùng cơ sở bao ngoài. Không có tháo pallet hoặc xếp chồng trong tình huống. Mỗi pallet này chiếm một chỗ của đúng loại vị trí được phê duyệt.

Trước khi dành chỗ cho ba pallet trên, trạng thái tại 08:30 là:

| Vị trí | Mục đích và điều kiện | Giới hạn chỗ / kg / m³ | Đã chiếm | Đã dành cho việc khác |
| --- | --- | --- | --- | --- |
| R1 | Lưu thường, hoạt động | 4 / 1.200 / 4,00 | 2 / 800 / 2,00 | 1 / 200 / 1,00 cho X3 |
| R2 | Lưu thường, hoạt động | 2 / 600 / 2,00 | 0 / 0 / 0 | 1 / 300 / 1,00 cho Y1 |
| Q1 | Chờ kiểm, chưa cấp cho đơn xuất | 2 / 400 / 2,00 | 0 / 0 / 0 | 0 / 0 / 0 |
| R3 | Ngừng đưa vào do sửa chữa | 1 / 400 / 1,50 | 0 / 0 / 0 | 0 / 0 / 0 |

Các vị trí trong bảng đều tương thích về loại đơn vị và chủ hàng của tình huống, trừ điều kiện chất lượng khiến PC chưa được lưu thường. Vị trí R3 không được dùng dù trống. Giới hạn cấp khu và phương tiện đã được người có thẩm quyền xác nhận phù hợp với phương án mẫu; không dùng ví dụ để bỏ qua việc kiểm cấp cha trong một kho khác.

### 6.2. Sản phẩm đầu ra trước thực hiện

Khả năng còn có thể cam kết của R1 là `1 chỗ / 200 kg / 1,00 m³`. PA phù hợp cả ba chiều; PB vượt phần khối lượng còn lại nên không được gán R1 chỉ vì PB chiếm một chỗ. Sau khi dành cho PA, R1 không còn chỗ pallet để cam kết thêm, dù vẫn còn 20 kg và 0,20 m³ theo hai chiều khác.

R2 còn `1 chỗ / 300 kg / 1,00 m³`; PB phù hợp. PC phải vào Q1 theo hồ sơ chờ kiểm, không được tận dụng phần “còn kg” của vị trí thường. Phương án được duyệt:

| Công việc | Phạm vi | Nguồn | Đích | Điều kiện hoàn tất |
| --- | --- | --- | --- | --- |
| CV-A | PA, đúng K1/K2 | IN1 | R1 | Xác nhận đúng pallet/thành phần và đặt đến R1 |
| CV-B | PB, đúng K3/K4 | IN1 | R2 | Xác nhận đúng pallet/thành phần và đặt đến R2 |
| CV-C | PC, đúng K5/K6 | IN1 | Q1 | Nhận giữ tại Q1, giữ hồ sơ Q-91 và chặn cấp xuất thường |

Ba công việc có hồ sơ dành năng lực riêng. Việc PA và PB đã có vị trí đích chưa làm tổng sáu kiện thành “đã giao” cho người nhận; đây là công việc lưu trữ nội bộ.

### 6.3. Nhật ký và kết quả được phép ghi

| Sự việc | Dữ liệu và bằng chứng | Kết quả nghiệp vụ |
| --- | --- | --- |
| 09:10, PA được đặt R1 | Nhân viên đối chiếu nguồn/đích và PA; thiết bị mất mạng, lưu EV-A tại chỗ | Sự việc ngoài hiện trường đã có bản ghi nguồn nhưng máy chủ chưa được giả định biết đầy đủ |
| 09:15, PB được đặt R2; máy chủ nhận 09:16 | EV-B đủ căn cứ, nhiệm vụ CV-B khớp | Chuyển phần dành PB thành phần chiếm R2, không tăng hai lần |
| 09:17, thiết bị gửi lại EV-B | Cùng định danh và nội dung của EV-B | Lưu dấu gửi lại nếu cần; không thêm pallet, kiện hay khối lượng |
| 09:20, PC được đặt Q1; nhận dữ liệu 09:21 | EV-C và hồ sơ Q-91 liên kết K5/K6 | Q1 chiếm một chỗ, 100 kg, 0,50 m³; K5/K6 chưa được cấp cho đơn thường |
| 09:30, EV-A được tiếp nhận, kiểm và chấp nhận | Thời điểm sự việc 09:10, bằng chứng phù hợp | R1 xác nhận có PA; dành chỗ CV-A chuyển thành chiếm chỗ |
| 09:32, bản ghi “bắt đầu CV-A” của 09:05 đến muộn | Bản ghi trước việc đặt đích | Bổ sung lịch sử, không kéo PA về IN1 hoặc mở lại phần đã hoàn tất có căn cứ |
| 10:00, kiểm PC đạt và được duyệt | Kết quả Q-91 đủ phạm vi K5/K6 | Đóng lý do chờ kiểm đã giải quyết; PC vẫn ở Q1 cho đến khi di chuyển được xác nhận |
| 10:05, chủ việc Y1 xác nhận chưa xuất phát, chưa nhận giữ/di chuyển; quản lý hủy dành chỗ Y1 | Có căn cứ giải phóng đúng hồ sơ, không phải hết giờ tự xóa | R2 có khả năng tiếp nhận thêm PC; R1 vẫn hết chỗ vì X3 còn hiệu lực |
| 10:20, PC rời Q1 và được đặt R2 theo CV-C2 | Đích mới đã dành năng lực, phạm vi PC không đổi | Giải phóng phần chiếm Q1 sau đối chiếu; R2 có PB và PC; lịch sử PC từng ở Q1 còn nguyên |

Tại 09:35, bảng vị trí phải cho kết quả:

| Vị trí | Chiếm chỗ sau đối chiếu | Dành cho việc khác | Khả năng còn có thể cam kết |
| --- | --- | --- | --- |
| R1 | 3 / 980 kg / 2,80 m³ | X3: 1 / 200 kg / 1,00 m³ | 0 / 20 kg / 0,20 m³: không đủ chỗ nhận thêm pallet |
| R2 | 1 / 250 kg / 0,90 m³ | Y1: 1 / 300 kg / 1,00 m³ | 0 / 50 kg / 0,10 m³: không đủ chỗ nhận thêm pallet |
| Q1 | 1 / 100 kg / 0,50 m³ | Không | 1 / 300 kg / 1,50 m³, chỉ cho mục đích chờ kiểm phù hợp |
| R3 | Không | Không | Không được cấp vào vì vị trí đang bị chặn |

Tại 10:25, R2 chiếm `2 chỗ / 350 kg / 1,40 m³`, không còn dành Y1 hoặc CV-C2; Q1 không còn PC. R1 không đổi. Riêng ba pallet của VD-91 đối chiếu được `530 = 180 + 250 + 100 kg`, `2,20 = 0,80 + 0,90 + 0,50 m³`, sáu mã kiện không bị nhân đôi. Hai pallet cũ tại R1 và các công việc X3/Y1 không thuộc sáu kiện này, không trộn vào báo cáo của VD-91.

Nếu Y1 chỉ im lặng hoặc thiết bị của người thực hiện không kết nối, không đủ căn cứ dùng mốc 10:05 trên. Nhánh thay thế là giữ PC tại Q1 theo điều kiện đang được phép, giao người xác minh Y1 hoặc phê duyệt phương án khác. Kết quả kiểm đạt không tạo ra một chỗ trống thật và không cho phép tự đẩy PC vào R3.

### 6.4. Vì sao thiết kế phương án như vậy?

1. **Dùng đồng thời nhiều chiều** để ngăn quyết định “còn một chỗ nên nhận pallet nào cũng được”. PB không phù hợp R1 ở mốc đầu nhưng phù hợp R2.
2. **Giữ riêng phần đã dành** để hai công việc không cùng tiêu thụ năng lực cuối. X3 và Y1 vẫn có quyền sử dụng trước khi được giải phóng có căn cứ.
3. **Tách tình trạng hàng và vị trí** để kiểm PC đạt không bị diễn giải thành PC đã nằm ở R2, hoặc chuyển PC khỏi Q1 tự xóa việc chờ kiểm chưa giải quyết.
4. **Lưu hai mốc thời gian** để giải thích tại sao báo cáo máy chủ 09:20 chưa đủ căn cứ cho PA, trong khi báo cáo hồi cứu sau 09:30 xác định việc đặt xảy ra 09:10. Không sửa lịch sử biết dữ liệu để giả rằng hệ thống đã biết sớm hơn.
5. **Giữ nhận giữ xuyên ngoại lệ** để có người xử lý phần hàng khi chưa biết chỗ thực tế hoặc công việc đích chưa thể thực hiện, thay vì làm mất pallet khỏi báo cáo.

### 6.5. Kiểm tra tiếp sang giao nhận và COD mà không nhầm phạm vi

Ngày tiếp theo, các pallet được tháo theo hồ sơ hợp lệ; sáu kiện giữ định danh riêng để giao theo dịch vụ cho phép giao tách từng kiện. K1/K2 có COD phân bổ 200.000 đồng, K3/K4 là 300.000 đồng, K5/K6 là 100.000 đồng. Tổng kế hoạch là 600.000 đồng, phí vận chuyển được thanh toán riêng.

- Lần giao LG-1 có POD hợp lệ cho K1–K4, thực thu 500.000 đồng. K5/K6 chưa giao; không thu 100.000 đồng còn lại.
- Cùng kết quả K3/K4 được gửi lại, không tạo lần giao hoặc khoản thu thứ hai.
- Quỹ nhận bảng kê nộp đúng 490.000 đồng, nên chênh nộp chưa giải thích là `500.000 - 490.000 = 10.000 đồng`.
- Yêu cầu hoàn cho K5/K6, nếu được duyệt, vẫn chưa phải chứng minh đã nhận hoàn. Cần theo dõi chặng hoàn và bằng chứng nhận tương ứng.

Không dùng kết quả “R2 đã lưu PB/PC” để khẳng định cả vận đơn đã giao, không dùng trạng thái “rời kho” để kết luận COD đã thu đủ, và không sửa kết quả lưu kho để làm bảng kê tiền khớp. Vị trí, giao nhận và tiền có thể liên kết bằng định danh nhưng cần căn cứ riêng.

## 7. Quy tắc nghiệm thu có thể kiểm bằng tình huống

| Mã | Dữ kiện thử | Kết quả cần quan sát |
| --- | --- | --- |
| AC-01 | R1 còn một chỗ nhưng chỉ còn 200 kg; đề nghị PB 250 kg | Không cấp R1; nêu chiều sức chứa không đạt, không chỉ báo “hết chỗ” chung chung |
| AC-02 | Hai công việc cùng xin chỗ cuối tại R2 | Chỉ năng lực được cam kết hợp lệ cho một phạm vi; công việc còn lại có kết quả chờ/đích khác, không giao hai lệnh chồng |
| AC-03 | PA đặt đích và gửi lại EV-A | Một PA, hai mã kiện, 180 kg; phần dành cho CV-A không còn bị tính thêm |
| AC-04 | PC đang chờ kiểm tại Q1 | Có trong hàng nhận giữ và chiếm chỗ Q1; bị chặn cấp cho đơn thường đúng K5/K6 |
| AC-05 | Kiểm PC đạt nhưng R2 chưa được giải phóng Y1 | PC vẫn Q1; không tự chuyển vị trí hoặc bỏ qua hạn mức |
| AC-06 | Y1 mất kết nối khi hết thời hạn dự kiến | Không tự xác nhận chỗ đã trống; có người xác minh công việc và khả năng đang thực hiện |
| AC-07 | R3 bị chặn đưa vào, vẫn còn trống | Đề xuất/lệnh mới không cấp vào; công việc cũ liên quan có kết quả xử lý cụ thể |
| AC-08 | Một phần của nhiệm vụ nhiều pallet chưa có bằng chứng đặt | Chỉ hoàn tất phạm vi đã xác nhận, phần còn lại có nhận giữ và công việc mở |
| AC-09 | Bản ghi bắt đầu đến sau xác nhận đặt | Bổ sung lịch sử, không kéo lùi vị trí hiện tại đã có căn cứ |
| AC-10 | Pallet đã tháo rồi quét mã pallet cũ | Không tự chuyển mọi kiện cũ; phải xét cấu trúc thành phần có hiệu lực và bằng chứng phù hợp |
| AC-11 | Đổi giới hạn khi đang có hàng và việc đã dành | Có đánh giá phần vi phạm/công việc ảnh hưởng; không làm hàng biến mất hoặc tự coi mọi việc cũ hợp lệ |
| AC-12 | K1–K4 giao thành công còn K5/K6 chưa giao | Vận đơn có kết quả hỗn hợp; thực thu 500.000, nộp 490.000, chênh 10.000 tách khỏi vị trí lưu |

Đây là bộ nghiệm thu minh họa cho cấu hình giả định. Khi áp dụng vào một kho cụ thể, cần bổ sung biên số đo, quyền phê duyệt, quy tắc chủ hàng và phương án khi không có đích phù hợp; không tự đưa các hạn mức của bài vào vận hành.

## 8. Sửa sai, kiểm đếm và thay đổi cấu hình

Một vị trí hiển thị không đúng cần phân loại trước khi sửa:

- **Hàng ở đúng nơi, dữ liệu chậm:** thu thập bản ghi và bằng chứng, chấp nhận theo quy tắc; không tạo một di chuyển vật lý giả để đưa dữ liệu đến hiện tại.
- **Hàng ở sai nơi thật:** xác minh mã và nơi giữ, kiểm điều kiện của nơi hiện tại, mở sai lệch và giao phương án di chuyển được phép. Cần lịch sử nhận diện sai và khắc phục, không chỉ thay trường vị trí.
- **Hàng không tìm được:** giữ rõ nơi xác nhận gần nhất và điều chưa biết, xác định người tìm/đối chiếu; không tự chuyển sang “đã xuất” để cân tồn.
- **Số đo hoặc thành phần sai:** sửa bằng hồ sơ có căn cứ và xem tác động đến sức chứa, công việc đã cấp, báo cáo chủ hàng. Không dùng kết quả cân lại của một pallet cho pallet khác có nhãn gần giống.

Kiểm đếm một ô không mặc nhiên xác nhận chất lượng, quyền sở hữu hay tính đầy đủ bên trong kiện kín. Một lần đếm xác nhận ba pallet không được biến thành “đã kiểm sáu kiện” nếu chỉ quan sát ba tải hàng nguyên và quy trình không cho phép suy xuống cấp trong.

Khi chặn tạm vị trí để kiểm kê, phải nêu rõ có ngừng mọi di chuyển hay chỉ ngừng cấp mới, xử lý công việc đang thực hiện và mốc chụp số liệu. Không cho vừa đếm vừa ghi chuyển mà không có quy tắc đối chiếu, rồi quy mọi chênh lệch cho mất hàng.

Thay đổi giới hạn hay cấu trúc khu cần rà soát hàng đang có, năng lực đã dành và nhiệm vụ đang ngoài hiện trường. Nếu giới hạn mới thấp hơn phần đã chiếm, phải ghi sai lệch và phương án do người có thẩm quyền quyết định; không sửa số chiếm chỗ để làm tỷ lệ dưới 100%. Các tình huống nguy cơ an toàn xử lý theo quy trình chuyên trách của kho, không chờ một công thức phần mềm cho phép.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng phần trăm thể tích làm điều kiện duy nhất | Nhận thêm dù hết chỗ loại pallet, quá khối lượng hoặc sai kích thước | Kiểm độc lập mọi chiều cùng điều kiện tương thích và giới hạn cấp cha |
| Chỉ trừ hàng hiện có, bỏ qua công việc đã dành | Hai nhiệm vụ cùng được giao vào chỗ cuối | Hồ sơ dành năng lực theo công việc/phạm vi; chuyển sang chiếm khi đặt đích được chấp nhận |
| Hết giờ là tự xóa dành chỗ dù người làm ngoại tuyến | Cấp trùng trong khi pallet đã trên đường hoặc đã đặt | Xác minh kết quả và quyền thực hiện, giữ ngoại lệ khi chưa đủ căn cứ |
| Gộp “đã nhận giữ” với “được lấy xuất” | Hàng chờ kiểm được cấp cho đơn thường | Tách nhận giữ, tình trạng, hạn chế và quyền cấp dùng ở đúng phần hàng |
| Chuyển khỏi khu Q thì tự bỏ chặn chất lượng | Một thao tác vị trí làm mất yêu cầu kiểm còn mở | Mỗi lý do chặn có điều kiện kết thúc riêng, không dựa duy nhất vào nơi đặt |
| Sửa tên ô thành “không dùng” nhưng vẫn để giao việc | Nhân viên nhận chỉ dẫn trái biển báo | Kiểm chặn thao tác thật, công việc cũ, xác nhận ngoài hiện trường và hiệu lực |
| Cộng bản quét gửi lại như thêm pallet | Tồn, khối lượng và sức chứa bị tăng giả | Dùng danh tính sự kiện và kết quả nghiệp vụ để nhận diện gửi lại; giữ dấu vết không nhân đôi |
| Quét pallet cũ sau khi tháo rồi chuyển mọi kiện theo | Các kiện đã tách bị đổi vị trí hàng loạt sai | Xét thành phần có hiệu lực, chỉ áp dụng phạm vi bằng chứng đủ xác nhận |

## Bài thực hành

### Bài 1 — Còn thể tích nhưng không đủ điều kiện

Vị trí L1 được duyệt 3 chỗ pallet, 900 kg, 3,00 m³; đang chiếm 1 chỗ/420 kg/1,10 m³, đã dành 1 chỗ/260 kg/0,90 m³ cho việc A. Pallet B cần 1 chỗ/230 kg/0,70 m³; pallet C cần 1 chỗ/180 kg/0,60 m³. Hai đề nghị cùng đến sau A, không có hủy hoặc di chuyển đã xác nhận.

Lập bảng phần còn có thể cam kết trước đề nghị. Xác định B có phù hợp không, C có phù hợp không nếu xét từng đề nghị riêng, và nếu đã cấp C thì còn có thể cấp thêm một pallet 1 chỗ/20 kg/0,10 m³ hay không. Nêu điều kiện nào ngăn việc chỉ nhìn thể tích để quyết định.

### Bài 2 — Hàng đạt nhưng chưa có quyền đi tiếp

K1 và K2 nằm trong Q2, đã được kho nhận giữ. Lý do chặn gồm kiểm ngoại quan chưa xong và chờ xác minh phạm vi chủ hàng. Lúc 10:00, người có quyền duyệt kiểm ngoại quan đạt cho cả hai. Nhân viên thấy R4 trống và tự tạo đề nghị chuyển. R4 hoạt động, tương thích sức chứa nhưng hồ sơ chủ hàng vẫn đang mở.

Viết quyết định tại 10:05 cho vị trí hiện tại, quyền lấy xuất, người xử lý tiếp và điều kiện xem xét chuyển. Phân biệt việc phê duyệt chất lượng với việc xác minh chủ hàng. Nếu có chính sách cho chuyển sang một vị trí chờ khác, cần giữ thông tin nào để không biến di chuyển thành giải phóng hàng?

### Bài 3 — Bản tin đến muộn và chỗ được giải phóng sai

Vị trí R5 có một chỗ duy nhất, đang được dành cho PA. Người thực hiện đặt PA lúc 09:10 khi ngoại tuyến. Máy chủ chưa có sự kiện đặt; lúc 09:15 một bộ phận đề nghị hủy việc do thấy hết giờ dự kiến, muốn dành R5 cho PB. Lúc 09:30 nhận được bản ghi đặt PA đúng phạm vi, sau đó 09:32 có bản ghi bắt đầu di chuyển xảy ra 09:05 và 09:33 bản gửi lại sự kiện đặt.

Lập hai bảng: quyết định nên có tại 09:15 với thông tin khi đó, và trạng thái sau kiểm chứng tại 09:35. Giải thích vì sao không được coi PB có chỗ chỉ vì hết giờ, không đếm hai PA và không đưa PA về nguồn khi bản ghi bắt đầu đến sau.

### Bài 4 — Chặn đích khi pallet đã trên đường

Đây là tình huống độc lập với ba bài trước. L6 có giới hạn 3 chỗ/800 kg/3,00 m³, đang chiếm 2 chỗ/500 kg/1,60 m³ và dành 1 chỗ/180 kg/0,80 m³ cho PA trong công việc A. PA đã rời nguồn lúc 10:55. Lúc 11:00, quản lý chặn đưa hàng vào L6 để sửa chữa; chưa xác nhận PA đã đặt đích. Một yêu cầu B xin đưa pallet 1 chỗ/100 kg/0,40 m³ vào L6.

Lúc 11:10, tổ M đối chiếu đúng PA và xác nhận đang giữ tại điểm chờ S đã được duyệt đủ điều kiện và sức chứa. Lúc 11:15, quản lý hủy riêng chỉ dẫn đến L6 của A sau khi xác minh người thực hiện đã dừng, PA còn ở S và không có kết quả đặt L6 cần xử lý. Chặn vào L6 vẫn hiệu lực.

L7 có giới hạn 2 chỗ/500 kg/2,00 m³; đang chiếm 1 chỗ/220 kg/0,70 m³ và dành 1 chỗ/100 kg/0,50 m³ cho việc R không liên quan. Lúc 11:20, chủ việc R xác nhận chưa xuất phát và đã dừng, quản lý giải phóng đúng phần dành R. L7 hoạt động và tương thích PA. Sau khi duyệt và dành chỗ cho A2 tại L7, PA được đặt L7 lúc 11:30. Hai bản gửi có cùng định danh sự kiện đặt và nội dung; kiểm chứng chấp nhận lúc 11:35.

Nộp: (a) bảng quyết định tại 11:00, 11:15, trước và sau giải phóng R; (b) bảng chiếm/dành/còn có thể cam kết cho L6 và L7 tại 11:35; (c) ba tiêu chí nghiệm thu ngăn cấp trùng và mất dấu PA. Nêu vì sao hủy A không tự mở lại L6, giải phóng R không chuyển PA, và gửi hai lần không tạo hai pallet.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Kiểm từng chiều:** trước hai đề nghị, L1 còn như bảng dưới. B không đạt khối lượng dù còn thể tích; C phù hợp khi xét riêng trước cấp. Không cộng cả B và C như hai khả năng cùng được chấp thuận.

   | Mốc | Còn chỗ | Còn kg | Còn m³ | Quyết định |
   | --- | ---: | ---: | ---: | --- |
   | Sau phần chiếm và A đã dành | 1 | 220 | 1,00 | B cần 230 kg nên bị chặn; C cần 180 kg có thể được cấp nếu các điều kiện khác vẫn đạt |
   | Sau dành thêm cho C | 0 | 40 | 0,40 | Pallet 20 kg vẫn không phù hợp vì cần một chỗ |

   Số chỗ là một ràng buộc độc lập. Không chia thể tích còn lại để tự sinh thêm quyền đặt pallet, cũng không giải phóng phần A khi chưa có căn cứ.

2. **Bài 2 — Kết thúc từng lý do chặn:** tại 10:05, kho vẫn nhận giữ K1/K2 ở Q2; đã có quyết định ngoại quan đạt nhưng lý do xác minh chủ hàng còn mở. Chưa cấp xuất thường và chưa coi đề nghị chuyển là đã thực hiện. Giao người có thẩm quyền về hồ sơ chủ hàng xử lý, lưu phạm vi K1/K2, căn cứ và thời hạn giải quyết. Trước khi chuyển phải kiểm chính sách có cho phép chuyển phần đang chờ, quyền người duyệt, sức chứa còn có thể cam kết của R4 và mức hạn chế cần tiếp tục. R4 trống về vật lý chưa tự chứng minh rảnh cho công việc mới.

   Nếu có lệnh hợp lệ chuyển sang một vị trí chờ khác, hồ sơ phải nối mã kiện, vị trí nguồn/đích, người nhận giữ, công việc, bằng chứng rời/đến và toàn bộ lý do chặn còn hiệu lực. Đóng kiểm ngoại quan không được đóng hồ sơ chủ hàng. Di chuyển đúng không đồng nghĩa phần hàng được cấp cho đơn xuất.

3. **Bài 3 — Không lấy hết giờ làm bằng chứng trống:** hai bảng phải phản ánh khác nhau giữa thiếu thông tin tại mốc đầu và kết quả đã được kiểm chứng sau đó.

   | Tại 09:15 | Điều được biết | Quyết định |
   | --- | --- | --- |
   | Công việc PA | Đã dành R5; máy chủ chưa có kết quả đặt | Giữ nghĩa vụ kiểm soát chỗ và giao người liên hệ/đối chiếu; chưa đủ căn cứ kết luận PA chưa làm |
   | Đề nghị PB | Cùng xin chỗ duy nhất | Không cấp chồng; có thể chờ hoặc tìm đích khác được phép |
   | Lệnh hủy | Mới là đề nghị do quá giờ | Chưa được dùng để xác nhận ngừng thực hiện hoặc giải phóng R5 |

   | Sau kiểm chứng tại 09:35 | Chiếm | Dành của chính việc PA | Kết quả khác |
   | --- | --- | --- | --- |
   | R5 | Một PA theo sự việc đặt 09:10 | Đã chuyển thành chiếm, không tính thêm một PA | PB chưa có chỗ tại R5 |
   | Bản bắt đầu 09:05 đến muộn | Không tạo hàng | Không mở lại phần dành đã kết thúc | Bổ sung lịch sử, không kéo PA về nguồn |
   | Gửi lại sự kiện đặt | Không thêm PA | Không thêm phần dành | Giữ dấu gửi lại mà không nhân kết quả |

   Báo cáo lập theo dữ liệu được biết tại 09:15 phải giữ trạng thái chưa đủ căn cứ; báo cáo hồi cứu sau kiểm chứng có thể xác nhận đặt lúc 09:10 nhưng không được giả rằng máy chủ biết sớm hơn.

4. **Bài 4 — Chuyển chỉ dẫn không thay chuyển hàng:** tại 11:00 chưa giải phóng phần A chỉ vì L6 vừa bị chặn. Phải dừng/chuyển hướng qua người có quyền và xác nhận nơi giữ PA; không cho B vào vị trí đang chặn.

   | Mốc quyết định | L6 / A | L7 / A2 | Người và phần việc cần giữ |
   | --- | --- | --- | --- |
   | 11:00 | Chặn đưa vào; A chưa được coi đã ngừng hoặc đã đặt | Chưa có đích thay thế được chấp thuận | Điều phối và người thực hiện xác minh PA; B không được cấp vào L6 |
   | 11:15 | Hủy chỉ dẫn A có căn cứ; bỏ đúng phần dành A, không giảm hai pallet đang chiếm | Trước giải phóng R còn 0 chỗ/180 kg/0,80 m³; PA không có chỗ dù các chiều khác đủ | Tổ M tiếp tục giữ PA ở S; không đóng nhiệm vụ theo dõi PA |
   | Sau 11:20 | Vẫn chặn vào, không tự mở lại | R được giải phóng: còn 1 chỗ/280 kg/1,30 m³, đủ PA; duyệt và dành cho A2 | Giao chỉ dẫn mới và xác nhận người thực hiện nhận; chưa ghi PA ở L7 |
   | 11:35 | Không có PA ở L6 theo căn cứ đã đối chiếu | Chấp nhận một kết quả đặt PA 11:30; chuyển dành A2 thành chiếm | Kết thúc phần việc đến L7; giữ lịch sử A/S/A2 và dấu hai bản gửi |

   | Vị trí tại 11:35 | Chiếm chỗ / kg / m³ | Đã dành | Số dư theo ba chiều | Khả năng giao lệnh mới |
   | --- | --- | --- | --- | --- |
   | L6 | 2 / 500 / 1,60 | Không còn A | 1 / 300 / 1,40 | Không cấp vào khi chặn vẫn hiệu lực; đây không phải chỗ sẵn dùng |
   | L7 | 2 / 400 / 1,50 | Không còn R hoặc A2 | 0 / 100 / 0,50 | Không cấp thêm pallet cần một chỗ |

   Ba tiêu chí có thể kiểm: (i) chặn L6 và hủy A không làm hai pallet cũ biến mất, B vẫn bị từ chối cấp vào; (ii) trước giải phóng R, không cấp PA vào chỗ đã dành, và sau giải phóng chỉ tạo một phần dành A2; (iii) gửi lại sự kiện đặt không tăng chiếm chỗ và không làm PA đồng thời có tại S/L6/L7 trong tổng vật lý. Giải phóng năng lực là thay đổi quyền cam kết, không phải bằng chứng pallet đã di chuyển; sau xác nhận A2 phải đối chiếu giải phóng phần giữ tại S theo đúng phạm vi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai ô cùng mã R1 tại hai kho không nên được coi là cùng một vị trí?
2. Khi công việc đặt đến đích được chấp nhận, tại sao phải chuyển phần đã dành của chính việc đó thành phần chiếm thay vì cộng cả hai?
3. Vì sao một vị trí còn 30% thể tích vẫn có thể không được nhận thêm một pallet?
4. Kết quả kiểm chất lượng đạt có tự chứng minh hàng đang ở vị trí thường hoặc đã được phép cấp cho mọi đơn không?
5. Quét một pallet sau khi đã tháo có đủ để chuyển vị trí của mọi kiện từng thuộc pallet đó không?
6. Vì sao POD của một phần hàng và khoản COD thực thu không được suy trực tiếp từ kết quả lưu kho?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Không, vì phạm vi vật lý khác nhau.** Cần khóa nhận diện có kho/phạm vi ổn định để công việc và lịch sử chỉ đúng nơi; tên hiển thị giống không hợp nhất hai ô.
2. **Để không đếm đôi cùng một nhu cầu sức chứa.** Phần dành bảo vệ chỗ khi việc chưa hoàn tất; khi hàng đã chiếm theo căn cứ được chấp nhận, cùng phạm vi ấy không còn là một lô dự kiến độc lập. Phải thực hiện có kiểm soát để không xuất hiện khoảng trống giả cho việc khác.
3. **Vì mọi giới hạn bắt buộc đều phải đạt.** Số chỗ, khối lượng, kích thước, cấp cha, tương thích hoặc chặn đưa vào có thể không đạt dù thể tích còn. Không dùng chiều dư bù cho chiều thiếu.
4. **Không.** Quyết định chất lượng kết thúc đúng lý do kiểm của đúng phần hàng; vị trí cần bằng chứng di chuyển, còn quyền cấp dùng còn phụ thuộc các lý do chặn khác và phạm vi dịch vụ/chủ hàng.
5. **Không.** Cần quan hệ thành phần có hiệu lực tại mốc sự việc và bằng chứng đúng phạm vi. Giữ lịch sử gom không có nghĩa quan hệ chứa cũ vẫn còn hiệu lực sau khi tháo.
6. **Vì xác nhận lưu kho, giao người nhận và thu tiền là những kết luận khác nhau.** Việc đặt PB tại R2 chưa tạo POD hay khoản thu; trong ví dụ chỉ K1–K4 có bằng chứng giao và thực thu 500.000, còn quỹ nhận 490.000 tạo chênh nộp riêng 10.000 đồng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi vị trí có định danh ổn định trong đúng kho; đổi cấu trúc giữ được lịch sử và hiệu lực.
- [ ] Giới hạn, số đo và đơn vị có cùng cơ sở bao bì; kiểm mọi chiều bắt buộc và giới hạn cấp cha trước khi cấp đích.
- [ ] Sức chứa còn có thể cam kết đã trừ công việc khác còn hiệu lực, không dùng hàng dự kiến rời làm chỗ đã trống.
- [ ] Công việc đến đích chuyển phần dành của chính nó sang chiếm chỗ một lần, có phạm vi và căn cứ đối chiếu.
- [ ] Quyết định chặn nêu rõ chiều vào/ra, người duyệt, hiệu lực và cách xử lý hàng/công việc đang có.
- [ ] Nhận giữ, tình trạng hàng, vị trí và quyền cấp dùng được kiểm riêng; đóng một lý do không xóa các lý do còn mở.
- [ ] Bản quét vị trí hoặc pallet chỉ tác động đến phần hàng và cấu trúc thành phần có hiệu lực mà bằng chứng xác nhận.
- [ ] Bản tin trùng/muộn và công việc ngoại tuyến không tạo pallet, giải phóng chỗ hoặc kéo lùi vị trí đã được xác minh.
- [ ] Phần việc chưa biết hàng ở đâu có người nhận xử lý; hủy chỉ dẫn không làm mất nhận giữ hoặc đóng sai công việc theo dõi.
- [ ] Báo cáo theo mốc biết dữ liệu giữ được căn cứ nguồn; kết quả lưu kho không tự đóng giao từng kiện, POD hoặc chênh COD.

## 9. Ghi nhớ khi mô tả kho

Mô hình vị trí dùng được phải trả lời được **phần hàng nào, đang ở đâu theo căn cứ nào, chiếm hoặc đã dành bao nhiêu năng lực, đang bị hạn chế thao tác gì và ai phải xử lý tiếp**. Chỗ trống vật lý, khả năng còn có thể cam kết và quyền cấp hàng là ba kết quả riêng.

Khi có nhận tách, tháo pallet, bản tin trùng, dữ liệu đến muộn hoặc mất mạng, hãy bảo toàn danh tính và lịch sử trước khi tổng hợp. Đối chiếu từng phạm vi nhận giữ, dành chỗ và công việc; chỉ kết luận hàng đã rời hoặc đến khi có căn cứ phù hợp. Những nguyên tắc đó giúp nối vận hành kho với hành trình giao nhận mà không kéo trạng thái đơn, vận đơn hay COD sang một kết luận không được bằng chứng hỗ trợ.

## Tài liệu tham khảo

1. [Microsoft Learn — Location stocking limits](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/location-stocking-limits): tham khảo cách một WMS biểu diễn hạn mức theo vị trí, sản phẩm/đơn vị và phần công việc đang mở. Các phép tính nhiều chiều trong bài là quy tắc giả định riêng, không khẳng định mọi cấu hình sản phẩm tính giống nhau.
2. [Microsoft Learn — Control warehouse work by using work templates and location directives](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/control-warehouse-location-directives): tra cứu sự phân biệt giữa công việc kho và quy tắc chọn nguồn/đích cho lấy, đặt và di chuyển; dùng để đặt câu hỏi về phạm vi và điều kiện chỉ dẫn.
3. [Microsoft Learn — Inventory locations](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-locations): tham khảo nhận diện vị trí theo cấu trúc và khả năng chặn chiều vào/ra; tài liệu này nói về kho không dùng quy trình WMS nâng cao, không nên trộn máy móc với cấu hình của nguồn trước.
4. [GS1 — EPCIS ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): đối chiếu khái niệm điểm đọc, vị trí nghiệp vụ, thời điểm sự việc và thời điểm ghi nhận khi phân tích nhật ký. Các tên sự kiện và chính sách dành chỗ trong bài không phải một schema EPCIS bắt buộc.
