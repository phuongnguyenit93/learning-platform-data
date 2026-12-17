# Thực hành xử lý hàng có trên hệ thống nhưng không thấy tại vị trí

> **Trọng tâm bài học:** Từ báo cáo không thấy hàng ở ô lấy, lập được hồ sơ đối chiếu theo đúng chủ hàng, SKU, lô, vị trí và mốc thời gian để tách chuyển vị trí chưa ghi nhận khỏi thiếu thực còn lại. **Nguyên tắc cốt lõi:** Chỉ làm thay đổi tồn bằng nghiệp vụ có bằng chứng và đúng thẩm quyền; số khớp trên màn hình không thay thế được xác nhận hàng đang ở đâu, ai đang giữ và phần nhu cầu nào đã được thực hiện.

Một nhiệm vụ lấy hàng chỉ đến ô A01, nhưng nhân viên không tìm thấy đủ số lượng hệ thống đang ghi ở đó. Kết luận đúng lúc này là **có chênh lệch cần xác minh tại một phạm vi cụ thể**, chưa phải “hàng đã mất” và càng chưa phải quyền xóa tồn cho hết cảnh báo. Hàng có thể đang trên xe đẩy, đã sang vị trí khác nhưng chứng từ chưa được chấp nhận, bị giữ cho một đơn khác hoặc thực sự thiếu sau khi đã đối chiếu.

Bài thực hành đặt người phân tích nghiệp vụ logistics vào ca lệch vị trí có ảnh hưởng đến một đơn đang chờ xuất. Đầu ra cần bảo vệ đồng thời ba việc: không giao trùng hoặc giao nhầm hàng, không điều chỉnh tồn để che chênh lệch, và vẫn tiếp tục phần vận hành có đủ bằng chứng. Tất cả mã, thời điểm, số lượng và chính sách phê duyệt trong tình huống dưới đây là dữ liệu giả định phục vụ học tập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định đủ phạm vi kho, chủ hàng, SKU, lô, đơn vị tính, vị trí và điểm cắt trước khi kết luận một khoản thiếu.
2. Tính chênh lệch theo vị trí và tổng kho, tách tác động của di chuyển nội bộ khỏi điều chỉnh thiếu được phê duyệt.
3. Thiết kế điều kiện dừng nhiệm vụ cũ, thay phân bổ và tiếp tục phục vụ phần đã xác minh mà không tạo lấy trùng.
4. Viết tiêu chí nghiệm thu cho quét gửi lại, sự kiện đến muộn, xung đột nội dung và hàng tìm thấy sau điều chỉnh.
5. Đối chiếu riêng số hàng đã giao, số thu COD duy nhất và số thực nộp, chỉ rõ người nhận xử lý từng phần còn mở.

## 1. Xác định đúng điều đang thiếu

### 1.1. “Có trên hệ thống” là có ở đâu, theo nghĩa nào?

Một con số tổng trên màn hình không đủ làm căn cứ cử người đến lấy hàng. Trước khi mở hồ sơ chênh lệch, cần xác định mức chi tiết của số tồn và ý nghĩa của nó.

| Thành phần cần chốt | Câu hỏi phải trả lời trong ca xử lý | Vì sao ảnh hưởng quyết định |
|---|---|---|
| Kho và vị trí | Đang xem kho K1 hay toàn mạng lưới? A01 là ô kệ, khu vực hay một vị trí tạm? | Hàng còn trong kho nhưng sai ô khác với hàng đã ra khỏi kho |
| Chủ hàng | Hàng thuộc CH-A hay một chủ hàng khác dùng cùng mã SKU? | Không được dùng hàng của chủ khác để làm đẹp số tồn hoặc giao bù |
| Mặt hàng, biến thể, lô | Đúng SKU, màu, quy cách, lô cần giao không? Có quản lý số sê-ri không? | Tổng SKU khớp vẫn có thể sai lô hoặc sai từng đơn vị định danh |
| Đơn vị tính | Số hiển thị là chiếc, hộp hay thùng? Quan hệ quy đổi đang áp dụng là gì? | Một thùng thiếu nhãn không đồng nghĩa một chiếc thiếu vật lý |
| Trạng thái sử dụng | Hàng đạt chất lượng, cách ly, hỏng, chờ kiểm hay đã dành cho đơn? | Tồn vật lý không đồng nghĩa được phép lấy giao |
| Mốc số liệu | Số tồn được chụp lúc nào? Có giao dịch chưa truyền về hoặc chưa được duyệt không? | So hai thời điểm khác nhau có thể tạo ra một chênh lệch giả |
| Công việc đang giữ hàng | Có nhiệm vụ lấy, di chuyển, đóng gói hoặc bàn giao đang thực hiện không? | Hàng trên xe lấy hàng có thể vẫn bị ghi tại ô nguồn nếu tác nghiệp chưa hoàn tất |

Cần phân biệt **số ghi nhận**, **số quan sát thực tế** và **kết luận đã được chấp nhận**. Người đếm báo “A01 có 18 chiếc” là một quan sát có thời điểm, phạm vi và người thực hiện. Nó không tự chứng minh rằng 12 chiếc trong số ghi sổ 30 đã mất. Một giao dịch di chuyển hợp lệ đến muộn có thể giải thích 10 chiếc; phần còn lại mới tiếp tục được xem xét.

Không lấy việc hai ô có chênh lệch trái dấu làm bằng chứng duy nhất rằng đã có một lần chuyển hàng. Cần kiểm tra mã hàng, chủ hàng, lô, số lượng, nguồn, đích và dấu vết bàn giao. Hai sai sót độc lập có thể tình cờ bù nhau ở cấp tổng kho.

### 1.2. Không trộn đối tượng kho với đối tượng giao nhận

- **Đơn hàng** ghi yêu cầu phục vụ: cần giao mặt hàng nào, bao nhiêu, điều kiện nào. Một đơn có thể chưa có kiện hoặc có nhiều kiện.
- **Kiện hàng** là đơn vị đã đóng gói có mã nhận diện và danh sách hàng bên trong. In lại nhãn cho cùng kiện không tạo ra một kiện mới.
- **Vận đơn** ghi quan hệ vận chuyển và theo dõi theo quy tắc dịch vụ. Trong tình huống này, một vận đơn gom hai kiện; không mặc định mọi doanh nghiệp đều dùng quan hệ đó.
- **Lần giao** là một lần thực hiện giao nhận cho kiện hoặc phạm vi đã định. Giao thất bại rồi giao lại là hai lần giao, không phải hai lần xuất thêm hàng từ kho.
- **Đơn vị tồn tại vị trí** mô tả hàng theo chủ hàng, SKU, lô, đơn vị tính và vị trí. Trước khi đóng gói, 20 chiếc dành cho đơn chưa tự động trở thành 20 kiện.

Một ca thiếu tại ô lấy hàng có thể làm chậm đơn hàng, nhưng không vì vậy mà được đổi trạng thái kiện sang “đã giao”, xác nhận vận đơn hoàn tất hoặc ghi đã thu COD. Mỗi trạng thái cần bằng chứng đúng khâu của nó.

## 2. Hồ sơ tình huống: lệch 12 chiếc ở nguồn nhưng chưa chắc mất 12

### 2.1. Bối cảnh và ràng buộc

Kho K1 đang phục vụ chủ hàng CH-A. Mặt hàng HOP-X là hộp nhựa gia dụng, lô L01, quản lý theo chiếc, không quản lý sê-ri trong bài này. Khu QC01 chứa hàng chờ xử lý chất lượng, không được dùng để giao. A01 và B02 là hai vị trí lưu trữ cùng kho. ST01 là vị trí tập kết trước xuất, vẫn nằm trong ranh giới tồn của K1.

Lúc 08:30, hệ thống có ảnh chụp số liệu sau. Đây là số vật lý theo sổ tại các vị trí, không phải số khả dụng để hứa giao.

| Vị trí | Số ghi sổ lúc 08:30 | Tình trạng sử dụng | Ghi chú |
|---|---:|---|---|
| A01 | 30 chiếc | Được phép giao nếu xác minh đủ | Đã dành 12 chiếc cho đơn DH-510 |
| B02 | 12 chiếc | Được phép giao nếu xác minh đủ | Đã dành 8 chiếc cho đơn DH-510 |
| QC01 | 6 chiếc | Không được giao | Không thuộc phạm vi giải tỏa chất lượng của ca này |
| ST01 | 0 chiếc | Chưa có hàng của ca này | Nằm trong kho |
| **Tổng K1** | **48 chiếc** | Không đồng nghĩa 48 chiếc khả dụng | Tất cả cùng chủ hàng, SKU và lô đã nêu |

Đơn DH-510 cần 20 chiếc HOP-X/L01. Nhiệm vụ lấy ban đầu dự kiến lấy A01 12 chiếc và B02 8 chiếc. Khi kiểm tra trước khi lấy, nhân viên báo A01 chỉ có 18 chiếc, khác số ghi sổ 30. Để tập trung vào xử lý chênh lệch, bài giả định nhiệm vụ cũ **chưa lấy bất kỳ chiếc nào**, người đang giữ nhiệm vụ đã xác nhận dừng và không có kiện nào được bàn giao.

Chính sách giả định của kho yêu cầu giám sát duyệt việc tạm dừng di chuyển đối với đúng CH-A/HOP-X/L01 tại A01 và B02 trong khoảng kiểm đếm 08:35–09:10. Các giao dịch khác của phạm vi này trong khoảng đó bằng không; QC01 cũng không phát sinh biến động. Mọi ngoại lệ phải được ghi nhận để quy về cùng mốc. Đây là biện pháp kiểm soát vận hành được phê duyệt riêng, **không phải giả định rằng mở một công việc kiểm kê sẽ tự khóa hàng**.

### 2.2. Bằng chứng thu được sau khi mở ca CL-510

| Mã bằng chứng | Nội dung | Thời điểm và giới hạn diễn giải |
|---|---|---|
| SNAP-0830 | Ảnh chụp số tồn theo vị trí trong bảng trên | Phản ánh dữ liệu đã được hệ thống chấp nhận đến 08:30 |
| COUNT-A1, COUNT-A2 | Hai lượt đếm độc lập A01 đều được 18 chiếc | Thực hiện trong khoảng kiểm soát; xác nhận đúng chủ, SKU, lô, đơn vị và ô |
| COUNT-B1, COUNT-B2 | Hai lượt đếm độc lập B02 đều được 22 chiếc | Cùng điều kiện đối chiếu với A01; không lấy số tổng khu làm số riêng của ô |
| COUNT-Q1 | QC01 có 6 chiếc, trạng thái chất lượng giữ nguyên | Không có quyền giải tỏa để bù đơn |
| MOVE-071 | Di chuyển vật lý 10 chiếc A01 → B02 lúc 08:05; có xác nhận giao và nhận gắn đúng mã hàng/lô | Thiết bị mất kết nối; bản ghi đến lúc 08:55, được kiểm tra và chấp nhận lúc 09:05 |
| STOP-P1 | Người giữ nhiệm vụ lấy cũ xác nhận dừng trước khi lấy | Là căn cứ cho việc thay phân bổ, không chỉ dựa vào trạng thái “thiết bị không phản hồi” |
| TRACE-01 | Kiểm tra các vị trí đệm, nhiệm vụ mở, chứng từ và bàn giao được phép tra cứu | Chưa tìm được bằng chứng giải thích 2 chiếc còn thiếu; không có kết luận về người gây ra |

Quan sát A01 18, B02 22 và QC01 6 cho tổng thực đếm 46 chiếc. Tuy nhiên, lúc 08:45 chưa được phép nhảy ngay đến kết luận “điều chỉnh giảm 2”. Khi đó MOVE-071 chưa có trên hệ thống trung tâm và cần tiếp tục xác minh. Kết luận sau khi chứng từ hợp lệ được chấp nhận khác với nhận định tạm thời khi mới mở ca.

Trong bài, bằng chứng di chuyển được người có thẩm quyền xác nhận đầy đủ, không có giao dịch khác bị bỏ sót. Nếu thiếu xác nhận nhận tại B02, sai lô hoặc chưa chốt được điểm cắt, người học phải giữ kết luận ở mức đang điều tra; không được tự bổ sung bằng chứng để có đáp án đẹp.

## 3. Tổ chức một lần xử lý có thể truy vết

### 3.1. Mở ca, giữ nguyên dấu vết, khoanh phạm vi

Hồ sơ CL-510 phải chỉ rõ ai phát hiện, thời điểm phát hiện, ảnh chụp số liệu tham chiếu, đối tượng tồn chi tiết, số dự kiến, số quan sát và đơn/nhiệm vụ bị ảnh hưởng. Giữ lại bản ghi ban đầu kể cả khi sau đó phát hiện lỗi bộ lọc. Ghi “quan sát ban đầu chưa xác minh” thay vì sửa lịch sử thành con số sau kiểm đếm.

Thông báo dừng phải tới người đang thực hiện nhiệm vụ, nêu phạm vi và điểm bắt đầu có hiệu lực. Nếu thiết bị của họ đang mất kết nối, “đã gửi lệnh dừng” không có nghĩa “đã dừng”. Giám sát cần xác nhận bằng kênh vận hành được phép hoặc đưa trường hợp vào trạng thái chờ làm rõ trước khi giao một nhiệm vụ lấy thay thế có khả năng lấy trùng.

Không khóa toàn bộ kho vì một ô lệch nếu không có căn cứ và thẩm quyền. Ngược lại, nếu không thể tách riêng hàng cùng ô theo chủ/lô một cách tin cậy, phạm vi kiểm soát thực tế có thể phải rộng hơn phạm vi dòng số liệu. Người chịu trách nhiệm phải ghi lý do, ảnh hưởng, thời hạn xem xét lại và người được quyền mở khóa.

### 3.2. Kiểm tra danh tính hàng trước khi đếm lại

Đối chiếu nhãn vị trí với sơ đồ vận hành hiện hành, nhãn hàng với mã trong nhiệm vụ và dấu nhận diện lô/chủ hàng. Kiểm tra có đang đứng nhầm A01 của một khu khác, có hàng bị che sau pallet hoặc đã sang xe đẩy hay không, nhưng chỉ trong khu vực được phép và theo quy tắc an toàn của kho. Bài phân tích không yêu cầu tự ý mở khu vực hạn chế hoặc tra cứu thông tin cá nhân ngoài phạm vi công việc.

Nếu hàng có nhiều đơn vị tính, biểu mẫu cần tách số thùng nguyên và số chiếc lẻ, kèm quan hệ quy đổi đã được chấp nhận. Không cộng 2 thùng và 5 chiếc thành 7. Nếu một thùng bằng 10 chiếc thì tổng là 25 chiếc; phải tránh đếm cả thùng nguyên lẫn những chiếc đã nằm trong chính thùng đó hai lần.

Kết quả đếm phải ghi người thực hiện, khoảng thời gian, phương pháp và phạm vi đã kiểm. Một quan sát “không thấy ở mặt trước kệ” không tương đương “đã kiểm hết ô và các vùng đệm liên quan”. Người đếm lần hai nên xác nhận độc lập, tránh chỉ chép lại con số của lượt đầu.

### 3.3. Chốt điểm cắt và dựng lại đường đi của hàng

Có ít nhất ba mốc cần giữ riêng cho một tín hiệu:

| Mốc | Ý nghĩa | Dùng sai sẽ dẫn đến gì? |
|---|---|---|
| Thời điểm nghiệp vụ xảy ra | Khi người vận hành thực sự chuyển, lấy hoặc bàn giao hàng theo bằng chứng | Bỏ sót một lần di chuyển đã xảy ra trước khi đếm |
| Thời điểm dữ liệu đến | Khi bản ghi được hệ thống tiếp nhận | Coi sự kiện đến sau là hoạt động vật lý mới xảy ra |
| Thời điểm được chấp nhận | Khi bản ghi đủ điều kiện tạo hiệu lực nghiệp vụ hoặc được người có quyền duyệt | Cho hàng khả dụng chỉ vì đã nhận một tín hiệu chưa xác minh |

MOVE-071 có ba mốc tương ứng 08:05, 08:55 và 09:05. Nó giải thích một lần chuyển trước ảnh chụp 08:30 nhưng chưa nằm trong ảnh chụp đó. Lần gửi lại cùng MOVE-071 không phải một lần chuyển thêm 10 chiếc. Nếu nội dung gửi lại khác bản cũ, đó là xung đột cần xử lý, không phải lý do để dùng bản đến cuối cùng một cách máy móc.

Nếu không dừng được vận hành trong khi đếm, vẫn có thể đối chiếu nhưng cần ghi đầy đủ các biến động đã xác nhận giữa mốc sổ và mốc đếm. Ví dụ một xe đã lấy 3 chiếc khỏi ô sau khi chụp sổ thì phải xác định xe ở đâu, nhiệm vụ nào chịu trách nhiệm và 3 chiếc còn nằm trong kho hay đã xuất. Không lấy số đếm lúc 09:15 so trực tiếp với số sổ lúc 09:00 rồi gọi toàn bộ khác biệt là thiếu.

### 3.4. Luồng quyết định của ca lệch vị trí

```mermaid
flowchart TD
    A[Phát hiện không thấy đủ hàng tại ô] --> B[Mở ca và giữ ảnh chụp số liệu]
    B --> C[Khoanh phạm vi và xác nhận dừng nhiệm vụ liên quan]
    C --> D[Kiểm tra đúng hàng đúng ô đúng đơn vị]
    D --> E[Đếm lại độc lập và chốt điểm cắt]
    E --> F[Đối chiếu di chuyển và bàn giao đang chờ]
    F --> G{Bằng chứng đã đủ?}
    G -- Chưa --> H[Giữ kiểm soát có chủ trách nhiệm và hạn xem xét]
    H --> F
    G -- Đủ --> I[Phân loại lệch vị trí và thiếu thực còn lại]
    I --> J[Phê duyệt nghiệp vụ sửa phù hợp]
    J --> K[Đối chiếu tồn và nhiệm vụ sau ghi nhận]
    K --> L{Đủ điều kiện giải tỏa?}
    L -- Chưa --> H
    L -- Có --> M[Tiếp tục phần phục vụ đã xác minh]
    M --> N[Đóng phần đã xử lý và theo dõi phần còn mở]
```

Sơ đồ không bắt buộc phải tìm ra nguyên nhân cuối cùng của mọi chiếc thiếu mới được tiếp tục toàn bộ kho. Nó yêu cầu quyết định nào cũng có phạm vi, bằng chứng và người có quyền. Có thể giải tỏa B02 đã xác minh để phục vụ đơn, trong khi phần xác định nguyên nhân thiếu tại A01 vẫn do một người khác theo dõi.

## 4. Ví dụ hoàn chỉnh: đối chiếu CL-510 và chốt nghiệp vụ sửa

Đầu vào của sản phẩm mẫu là SNAP-0830 ghi A01/B02/QC01 tương ứng 30/12/6 chiếc, hai lượt đếm xác nhận 18/22/6, MOVE-071 chuyển 10 chiếc A01 → B02 có đủ xác nhận nhưng đến muộn, và STOP-P1 xác nhận chưa lấy hàng cho DH-510. Giả định kiểm soát điểm cắt, quyền duyệt giảm 2 và phạm vi hàng đúng như mục 2; nếu thiếu một điều kiện thì không tự thay bằng giả định thuận lợi.

### 4.1. Tính chênh lệch tại cùng phạm vi

Sau khi kiểm tra danh tính và điểm cắt, bảng đối chiếu ban đầu là:

| Vị trí | Sổ theo SNAP-0830 | Thực đếm | Thực đếm trừ sổ | Diễn giải trước khi xác minh MOVE-071 |
|---|---:|---:|---:|---|
| A01 | 30 | 18 | -12 | Chênh thiếu tại ô nguồn, chưa biết đầy đủ nguyên nhân |
| B02 | 12 | 22 | +10 | Chênh thừa tại ô đích, chưa tự coi là hàng nhập mới |
| QC01 | 6 | 6 | 0 | Đúng số; vẫn không được giao |
| **Tổng** | **48** | **46** | **-2** | Tổng lệch không tự giải thích đường đi 10 chiếc |

Khi MOVE-071 được chấp nhận, ghi nhận đúng một lần tác động của giao dịch chuyển vị trí: A01 giảm 10, B02 tăng 10. Tổng K1 không đổi. Số sổ sau ghi nhận giao dịch này là A01 20, B02 22 và QC01 6, tổng vẫn 48. So với thực đếm, chỉ A01 còn thiếu 2 chiếc.

```text
Sổ A01 trước đối chiếu:             30
Chuyển hợp lệ A01 → B02:           -10
Sổ A01 sau nhận đủ giao dịch:       20
Thực đếm A01 đã xác nhận:           18
Chênh lệch chưa giải thích còn lại:  -2

Sổ B02: 12 + 10 = 22 = thực đếm B02
Tổng kho: 48 + (-10 + 10) = 48, chưa có giảm tổng kho
```

Đó là hai loại vấn đề khác nhau trong một ca: **10 chiếc lệch do thời điểm ghi nhận di chuyển**, và **2 chiếc thiếu sau đối chiếu nhưng chưa xác định nguyên nhân**. Mã lý do “chưa xác định nguyên nhân sau đối chiếu” phải phản ánh đúng tình trạng đó. Không chọn “hư hỏng”, “mất cắp” hay quy trách nhiệm cho ca trước nếu không có bằng chứng.

### 4.2. Chỉ thực hiện nghiệp vụ sửa đã được cho phép

Tình huống giả định giám sát có thẩm quyền duyệt giảm tồn 2 chiếc A01 lúc 09:15, sau khi đã nhận MOVE-071, kiểm lại hai lượt đếm và TRACE-01. Quyết định ghi rõ phần nguyên nhân vẫn đang điều tra, người theo dõi và hạn xử lý; không biến việc cho phép ghi nhận thiếu thành kết luận bồi thường.

| Nghiệp vụ | Tác động vị trí | Tác động tổng tồn K1 | Điều kiện trong ca này |
|---|---|---:|---|
| Nhận giao dịch MOVE-071 hợp lệ đúng một lần | A01 -10; B02 +10 | 0 | Đủ chứng từ chuyển và nhận, đúng đối tượng tồn |
| Điều chỉnh thiếu ADJ-510 được duyệt | A01 -2 | -2 | Có kết quả đếm, đối chiếu và quyết định người có quyền |
| Chuyển 20 chiếc từ B02 ra ST01 để tập kết | B02 -20; ST01 +20 | 0 | Nhiệm vụ mới hợp lệ và xác nhận vật lý |
| Bàn giao xuất 20 chiếc cho vận chuyển | ST01 -20 | -20 | Đúng kiện, đúng bảng kê và bằng chứng bàn giao |

Không dùng cặp “điều chỉnh giảm 12 ở A01” và “điều chỉnh tăng 10 ở B02” để thay giao dịch chuyển đã chứng minh được. Dù tổng cuối có thể cùng là 46, cách ghi đó làm mất quan hệ nguồn–đích và tạo ấn tượng có hai biến cố kiểm kê độc lập. Cũng không lập phiếu nhập mua 10 chiếc B02 vì hàng không phải một lần nhận thêm từ bên ngoài.

Sau ADJ-510, số sổ bằng số đã xác minh: A01 18, B02 22, QC01 6, tổng 46. Việc đếm trùng khớp là một điều kiện kiểm tra, không phải mục tiêu để người vận hành tùy ý chọn giao dịch cho ra kết quả mong muốn.

### 4.3. Dấu vết tối thiểu cần có sau sửa

Một người không tham gia ca phải trả lời được bốn câu: số ban đầu là gì; bằng chứng nào làm thay đổi hiểu biết; ai cho phép nghiệp vụ nào; số sau đó được kiểm lại ra sao. Vì vậy hồ sơ cần liên kết SNAP-0830, các lượt đếm, MOVE-071, ADJ-510 và các nhiệm vụ ảnh hưởng, thay vì chỉ ghi “đã xử lý xong”.

Bản ghi sai được sửa bằng cơ chế sửa hoặc đảo nghiệp vụ có kiểm soát của hệ thống đang dùng, kèm tham chiếu bản gốc và lý do. Không xóa nhật ký quét hoặc sửa trực tiếp số tồn nền để mất dấu vết. Một thay đổi màn hình hiển thị không đủ chứng minh giao dịch đã được chấp nhận thành công; cần đối chiếu số hiệu lực và lịch sử liên quan sau xử lý.

### 4.4. Sản phẩm chốt ca, lý do thiết kế và nhánh ngoại lệ

Bản chốt nghiệp vụ gửi giám sát và nhóm kiểm thử phải đủ để thực hiện, không chỉ ghi một số cuối:

| Thành phần đầu ra của CL-510 | Kết quả và điều kiện chấp nhận |
|---|---|
| Phân loại chênh lệch | 10 chiếc được giải thích bằng chuyển vị trí hợp lệ; 2 chiếc thiếu sau đối chiếu, chưa kết luận nguyên nhân hay người bồi thường |
| Nghiệp vụ có hiệu lực | Nhận MOVE-071 một lần; chỉ sau phê duyệt mới ghi ADJ-510 giảm 2 ở A01; không ghi nhập mới tại B02 |
| Số kiểm sau sửa, trước lấy | A01 18, B02 22, QC01 6; tổng 46; QC01 vẫn không được giao |
| Quyền thực hiện công việc | Nhiệm vụ cũ thực lấy 0 và không được lấy tiếp; nhu cầu DH-510 giữ nguyên 20, chuyển phân bổ thành B02 20 sau khi nguồn được giải tỏa |
| Bằng chứng và phần còn mở | Liên kết ảnh chụp, lượt đếm, MOVE-071, STOP-P1, ADJ-510; giám sát chỉ định người điều tra nguyên nhân 2 chiếc và ghi hạn xem xét trong hồ sơ thực tế |
| Điều kiện kết thúc phần đối chiếu tồn | Số có hiệu lực khớp bảng trên, nhiệm vụ cũ không còn quyền lấy, quyết định giải tỏa nêu rõ phạm vi; không vì thế đóng thay hồ sơ giao hàng hoặc COD |

Bốn lựa chọn thiết kế cần giải thích được:

1. **Giữ riêng chuyển vị trí và điều chỉnh thiếu:** Chuyển 10 chỉ đổi nơi giữ, còn giảm 2 làm đổi tổng kho. Tách chúng bảo toàn đường đi của hàng và tránh nhận MOVE-071 lần nữa sau một lần giảm gộp 12.
2. **Chốt sự kiện có hiệu lực thay vì lấy bản tin đến cuối:** Mất kết nối chỉ làm chậm dữ liệu, không tự tạo thêm lần di chuyển. Liên kết cùng chứng từ giúp ngăn tác động lặp nhưng vẫn giữ được lịch sử gửi lại để kiểm tra.
3. **Thay quyền lấy theo nhu cầu, không phát hành thêm nhu cầu:** Xác nhận phần thực lấy và vô hiệu quyền lấy tiếp của nhiệm vụ cũ trước khi chuyển việc là điều ngăn hai người cùng lấy 20 cho một đơn chỉ cần 20.
4. **Đóng theo từng phần trách nhiệm:** Cho phép ghi nhận thiếu đúng số không đồng nghĩa đã xác định nguyên nhân. Tách hai kết quả giúp kho tiếp tục phần đã kiểm chứng mà không mất người theo dõi phần chưa giải quyết.

**Nhánh ngoại lệ:** Nếu MOVE-071 có xác nhận giao nhưng chưa có xác nhận nhận tại B02, con số thừa 10 tại đích chưa đủ chứng minh cùng chuyến. Chưa chấp nhận MOVE-071 để kết luận thiếu cuối 2; giữ ca ở trạng thái chờ xác minh, ghi người bổ sung xác nhận và hạn xem xét. Phần phục vụ nào được tiếp tục phải dựa trên nguồn đã xác minh và quyết định riêng, không tự sử dụng QC01 hoặc giải tỏa toàn bộ A01/B02.

## 5. Tiếp tục phục vụ DH-510 mà không tạo một lần lấy trùng

### 5.1. Thay phân bổ, không cộng thêm một phân bổ mới

Sau khi B02 được xác minh có 22 chiếc đủ điều kiện giao và lệnh dừng nhiệm vụ cũ đã được xác nhận, ca quyết định lấy toàn bộ 20 chiếc của DH-510 tại B02. Đây là một phương án được phép trong giả định của bài, không phải quy tắc mọi đơn đều được tự đổi nguồn.

| Phạm vi dành hàng cho DH-510 | Trước xử lý | Thay đổi được chấp nhận | Sau xử lý |
|---|---:|---:|---:|
| A01 | 12 | Giải phóng 12 | 0 |
| B02 | 8 | Bổ sung 12 vào phân bổ B02 | 20 |
| **Tổng dành cho đơn** | **20** | **0 ròng** | **20** |

Nhiệm vụ cũ phải có kết quả rõ ràng: đã dừng/hủy hoặc điều chỉnh theo quy trình, số đã lấy bằng 0, không còn quyền lấy thêm 12 tại A01. Nhiệm vụ mới trỏ về cùng nhu cầu 20 chiếc, không tạo một nhu cầu độc lập khác. Nếu nhiệm vụ cũ đã lấy một phần thì phải xác minh phần đó và chuyển trách nhiệm đúng cách, không áp dụng máy móc bảng trên.

“B02 có 22” không có nghĩa mọi đơn khác đều được dùng cả 22. Trong ca này sau khi dành 20 cho DH-510, chỉ còn 2 chiếc tại B02 chưa dành cho đơn đó, với giả định không có giữ hàng khác. QC01 6 chiếc vẫn bị giữ vì chất lượng. Số A01 18 chỉ được đưa lại vào nguồn giao khi quyết định kiểm soát của ca cho phép; việc hệ thống đã điều chỉnh khớp không tự giải tỏa mọi hạn chế vận hành.

### 5.2. Lấy ra vị trí tập kết khác với xuất khỏi kho

Lúc 09:20, 20 chiếc được lấy từ B02 sang ST01. Đây vẫn là chuyển nội bộ, nên tồn K1 không giảm:

| Thời điểm nghiệp vụ đã chấp nhận | A01 | B02 | QC01 | ST01 | Tổng còn trong K1 |
|---|---:|---:|---:|---:|---:|
| Sau ADJ-510, trước lấy | 18 | 22 | 6 | 0 | 46 |
| Sau chuyển tập kết | 18 | 2 | 6 | 20 | 46 |
| Sau bàn giao xuất 20 chiếc lúc 10:00 | 18 | 2 | 6 | 0 | 26 |

Nếu hệ thống doanh nghiệp dùng điểm ghi giảm khác, người phân tích phải mô tả rõ ranh giới vật lý, chứng từ và điểm hiệu lực đang sử dụng. Với giả định bài này, quét lấy B02 không đủ làm bằng chứng rằng đơn vị vận chuyển đã nhận hàng. Khi 20 chiếc đang ở ST01, phải biết ai đang giữ, đang chờ nhiệm vụ nào, không được coi vừa biến mất khỏi B02 là mất khỏi kho.

Phương trình đối chiếu sau bàn giao là:

```text
48 chiếc ban đầu - 2 chiếc thiếu được duyệt = 46 chiếc cần giải trình
26 chiếc còn trong K1 + 20 chiếc đã bàn giao xuất = 46 chiếc
```

Không cộng thêm 20 chiếc ở ST01 vào 26 chiếc còn kho sau xuất vì đó là hai thời điểm khác nhau. Cũng không giảm thêm 20 khi có bằng chứng giao tận người nhận: với ranh giới của bài, kho đã ghi xuất tại lần bàn giao vận chuyển lúc 10:00.

### 5.3. Đóng gói, giao một phần và COD là những hồ sơ liên quan nhưng riêng biệt

DH-510 được đóng thành kiện K-A chứa 12 chiếc và K-B chứa 8 chiếc, cùng vận đơn VD-510. Hai mã kiện được liên kết với danh sách hàng và lần bàn giao lúc 10:00. Trước bàn giao, kiểm tra tổng nội dung hai kiện là 20 chiếc; không dùng tổng số kiện là 2 thay cho số lượng hàng là 20.

Dữ liệu giao nhận tiếp theo của ca:

| Kiện | Lần giao | Kết quả được xác minh | COD theo lần giao có thu |
|---|---|---|---:|
| K-A, 12 chiếc | LG-A1 | Giao thành công, có bằng chứng giao hàng hợp lệ | 240.000 đồng, phiếu PT-A |
| K-B, 8 chiếc | LG-B1 | Giao không thành công, vẫn theo dõi người giữ kiện | 0 đồng |
| K-B, 8 chiếc | LG-B2 | Giao lại thành công, có bằng chứng giao hàng hợp lệ | 160.000 đồng, phiếu PT-B |

Giá thu hộ giả định là 20.000 đồng/chiếc, không có phí hoặc khoản điều chỉnh khác. Sau LG-A1 nhưng trước LG-B2, chỉ có 12/20 chiếc giao thành công; không được đánh dấu cả đơn đã giao đủ chỉ vì một kiện của VD-510 thành công. K-B có một lần giao thất bại và một lần giao lại, không phải hai kiện khác nhau hay một lần xuất kho mới.

Nếu bản tin thất bại của LG-B1 đến sau bản tin thành công LG-B2, hệ thống phải giữ lịch sử đúng lần giao và không hạ kết quả hiện tại của K-B về chưa giao một cách máy móc. Nếu một bằng chứng thành công bị tranh chấp, cần mở xử lý tranh chấp theo thẩm quyền; “đến muộn” không tự chứng minh bản tin đúng hay sai.

Bảng kê COD nhận được có ba dòng: PT-A 240.000 đồng, bản gửi lại của chính PT-A 240.000 đồng và PT-B 160.000 đồng. Tổng cộng dòng thô là 640.000 đồng, nhưng hai chứng từ thu duy nhất hợp lệ chỉ là 400.000 đồng. Việc xác định trùng phải dựa vào cùng chứng từ/lần thu và phạm vi nghiệp vụ, không phải chỉ vì hai số tiền bằng nhau. Trong giả định không có khấu trừ, bù trừ hoặc số dư kỳ trước, thực nộp 390.000 đồng tạo chênh thiếu nộp 10.000 đồng cần đối soát riêng.

Chênh 10.000 đồng này không làm phát sinh một chiếc HOP-X thiếu mới, không đảo kết quả đã giao và không được cộng vào ADJ-510. Chênh tồn, kết quả giao hàng và chênh nộp COD phải liên kết để truy vết nhưng có căn cứ, người chịu trách nhiệm và điều kiện đóng khác nhau.

## 6. Bản ghi nghiệp vụ để nhóm vận hành và kiểm thử cùng dùng

### 6.1. Phân tách trạng thái của hồ sơ, hàng và công việc

Không nên dùng một nhãn “xong” cho cả ca. Có thể số tồn đã được ghi nhận đúng nhưng nguyên nhân vẫn chưa rõ; có thể kho đã xuất đủ trong khi giao nhận và COD còn mở. Trong bài, các nhánh trạng thái cần được ghi độc lập:

| Đối tượng | Trạng thái/nhận định sau xử lý tương ứng | Bằng chứng kết thúc phần việc |
|---|---|---|
| Ca lệch vị trí CL-510 | Đã đối chiếu và ghi nhận; phần nguyên nhân thiếu 2 còn mở | Bảng so sổ–đếm, MOVE-071, ADJ-510 và người nhận theo dõi |
| Kiểm soát tạm thời A01/B02 | Được giải tỏa toàn phần hoặc từng phần theo quyết định riêng | Quyết định nêu phạm vi, thời điểm và người có quyền |
| Nhiệm vụ lấy cũ | Không còn quyền lấy hàng; thực lấy 0 | STOP-P1 và kết quả đóng/hủy nhiệm vụ |
| Nhiệm vụ lấy mới | Hoàn tất lấy 20 từ B02 sang ST01 | Quét và xác nhận đúng hàng, nguồn, đích, số lượng |
| Bàn giao xuất | Đã bàn giao 2 kiện chứa tổng 20 chiếc | Bảng kê và xác nhận nhận của bên vận chuyển |
| Giao hàng | Một phần sau LG-A1; đủ sau LG-B2 nếu không có tranh chấp khác | Bằng chứng từng kiện và đúng lần giao |
| COD | Đã ghi thu duy nhất 400.000; còn lệch nộp 10.000 | PT-A, PT-B, chứng từ nộp và hồ sơ đối soát riêng |

Không phải mọi doanh nghiệp phải dùng đúng tên trạng thái trong bảng. Điều cần giữ là ý nghĩa không nhập nhằng và điều kiện chuyển có thể kiểm chứng. Đặc biệt, “đã tìm thấy tại B02” chưa đồng nghĩa “đã cho phép giao”, và “đã cho phép điều chỉnh tồn” chưa đồng nghĩa “đã kết luận nguyên nhân”.

### 6.2. Nội dung tối thiểu của một hồ sơ truy vết

Hồ sơ nghiệp vụ có thể nằm trong nhiều màn hình hoặc chứng từ, nhưng phải ghép lại được theo mã ca và đối tượng liên quan.

```text
Ca: CL-510
Phạm vi: K1 / CH-A / HOP-X / L01 / chiếc / A01, B02
Phát hiện: A01 quan sát 18 so với sổ 30 tại SNAP-0830
Kiểm soát: phạm vi, người duyệt, hiệu lực, người đã xác nhận dừng
Kiểm đếm: mã lượt, người đếm, khoảng thời gian, kết quả, ngoại lệ
Dấu vết liên quan: MOVE-071; thời điểm xảy ra / đến / chấp nhận
Kết luận số lượng: 10 chuyển chậm ghi nhận; 2 thiếu chưa rõ nguyên nhân
Nghiệp vụ được duyệt: nhận MOVE-071; ADJ-510 giảm 2 tại A01
Công việc ảnh hưởng: nhiệm vụ cũ dừng trước lấy; phân bổ mới B02 = 20
Kiểm sau ghi nhận: A01 18; B02 22; QC01 6; tổng 46 trước lấy
Phần còn mở: điều tra nguyên nhân 2 chiếc; người nhận việc và hạn xem xét
Liên kết sau đó: DH-510; K-A, K-B; VD-510; các lần giao và hồ sơ COD
```

Thông tin “ai chịu trách nhiệm” ở đây là người đang nắm phần việc hoặc quyền giữ hàng, không phải mặc nhiên người phải bồi thường. Chỉ cấp quyền xem dữ liệu cần thiết cho ca; bằng chứng giao hàng và chứng từ tiền có thể cần phân quyền khác nhật ký vị trí kho. Khi chuyển hồ sơ cho nhóm khác, ưu tiên mã tham chiếu và phần dữ liệu cần dùng thay vì xuất toàn bộ lịch sử không liên quan.

### 6.3. Tiêu chí nghiệm thu bám vào ngoại lệ thực tế

Các tiêu chí dưới đây dùng chính giả định của ca, không phải đặc tính mặc định của một phần mềm cụ thể.

| Mã | Điều kiện và tác động cần quan sát được |
|---|---|
| AC01 | Khi mở CL-510, ảnh chụp 08:30 và quan sát ban đầu được giữ nguyên; chưa có giao dịch giảm tồn chỉ do nhân viên báo không thấy đủ |
| AC02 | Khi xác nhận kiểm soát, phạm vi chủ/SKU/lô/vị trí và nhiệm vụ liên quan được chỉ rõ; mở công việc đếm riêng lẻ không được coi là đã chặn mọi thao tác |
| AC03 | Khi thiết bị người giữ nhiệm vụ cũ chưa xác nhận dừng, chưa phát hành nhiệm vụ lấy thay thế có nguy cơ trùng cho cùng phần nhu cầu |
| AC04 | Khi đếm A01 hai lượt 18 và B02 hai lượt 22, kết quả ghi đúng đơn vị và khoảng đếm; mọi biến động giữa các mốc phải được giải trình trước kết luận |
| AC05 | Khi MOVE-071 được xác minh hợp lệ, hiệu lực duy nhất là A01 -10 và B02 +10, không làm tăng hoặc giảm tổng tồn K1 |
| AC06 | Khi cùng MOVE-071 được truyền lại do mất kết nối, không chuyển thêm 10; nếu nội dung khác bản đã nhận thì giữ xung đột để xử lý có kiểm soát |
| AC07 | Khi đã đối chiếu chuyển và đếm, người không có thẩm quyền không ghi ADJ-510; sau duyệt giảm 2, số sổ là 18/22/6 và tổng 46 |
| AC08 | Khi đổi phân bổ DH-510, tổng dành hàng vẫn là 20; A01 không còn 12 đã dành trước đó và nhiệm vụ cũ không còn quyền lấy tiếp |
| AC09 | Khi chuyển B02 → ST01 số lượng 20, tổng K1 vẫn 46; chỉ sau bàn giao xuất theo ranh giới bài mới còn 26 |
| AC10 | Khi mới K-A giao thành công, đơn còn 8 chiếc chưa giao thành công; bản tin thất bại muộn của LG-B1 không ghi đè kết quả hợp lệ của LG-B2 |
| AC11 | Khi PT-A xuất hiện hai dòng do gửi lại, tổng thu hợp lệ vẫn 400.000; thực nộp 390.000 để lại chênh 10.000 riêng, không sửa tồn kho |
| AC12 | Khi kết thúc phần đối chiếu tồn, hồ sơ vẫn thể hiện phần nguyên nhân chưa rõ và người theo dõi; nếu hàng xuất hiện lại sau điều chỉnh phải mở xem xét liên quan chứ không tự tăng tồn |

Với các tiêu chí quan trọng, bằng chứng kiểm thử không chỉ là nhãn trên màn hình. Cần kiểm số hiệu lực theo vị trí, tổng dành hàng, khả năng thực hiện nhiệm vụ cũ, quan hệ kiện–nội dung và lịch sử chứng từ. Một thông báo “thành công” đi cùng số tồn bị trừ hai lần vẫn là không đạt.

## Lỗi thường gặp và cách sửa

### Tám lỗi dễ gặp

| Lỗi xử lý | Hậu quả vận hành | Cách xử lý đúng trọng tâm |
|---|---|---|
| Giảm ngay 12 ở A01 khi thấy 18 thay vì 30 | Xóa mất khả năng nhận diện 10 chiếc đã chuyển; nhận MOVE-071 sau đó có thể trừ tiếp | Dừng kết luận, đối chiếu giao dịch đang chờ và tách thiếu sau đối chiếu |
| Thấy B02 thừa 10 nên nhập tăng 10 như hàng mới | Làm sai nguồn hàng và chứng từ, dù số tổng tạm khớp | Nếu chứng minh là chuyển, ghi đúng quan hệ A01 → B02 một lần |
| Lấy 6 chiếc QC01 để kịp đơn | Giao hàng chưa đủ điều kiện, phá ranh giới trách nhiệm chất lượng | Chỉ dùng nguồn đã được phép; việc giải tỏa QC là quyết định khác |
| Đếm ở nhiều thời điểm rồi cộng tổng như cùng lúc | Tạo thiếu/thừa giả khi hàng đang di chuyển | Chốt điểm cắt hoặc giải trình các biến động giữa mốc |
| Mở nhiệm vụ mới khi người giữ nhiệm vụ cũ đang mất kết nối | Hai người có thể cùng lấy cho một nhu cầu | Xác nhận quyền thực hiện và phần đã lấy trước khi chuyển việc |
| Coi quét lặp là thêm một lần chuyển hoặc thêm một kiện | Tồn bị tác động lặp, giao hoặc thu tiền trùng | Nhận diện đúng cùng sự kiện/đối tượng; lưu dấu gửi lại nhưng không lặp hiệu lực |
| Dùng bản tin đến cuối cùng để quyết định trạng thái giao | Kết quả thành công có thể bị hạ bởi thất bại của lần giao trước | Đối chiếu đúng mã kiện, mã lần giao, mốc và bằng chứng |
| Đóng mọi nhánh khi đã sửa tồn khớp | Bỏ quên nguyên nhân thiếu, kiện chưa giao hoặc COD chưa nộp đủ | Đóng theo từng đối tượng và bàn giao rõ các phần còn mở |

### Nếu 2 chiếc xuất hiện lại vào ca sau

Giả sử sau khi ADJ-510 giảm 2, ca sau phát hiện một hộp có 2 chiếc HOP-X/L01 ở xe đẩy. Không được tự động ghi tăng 2 rồi coi ca cũ chưa từng xảy ra. Cần xác minh đúng chủ hàng/lô, nơi phát hiện, người bàn giao xe, có thuộc một đơn đã lấy hay hàng hoàn chưa nhập, và liệu số phát hiện đã nằm trong một số ghi sổ nào khác hay chưa.

Nếu xác nhận đó đúng là phần thiếu của CL-510 và chưa được tính ở đâu khác, người có thẩm quyền chọn nghiệp vụ thu hồi/đảo hoặc điều chỉnh phù hợp với hệ thống, liên kết ADJ-510 và giữ nguyên lịch sử. Nếu không chứng minh được quan hệ, mở nhánh điều tra liên quan; số lượng bằng nhau không đủ xác nhận cùng nguồn. Tồn khả dụng chỉ thay đổi theo nghiệp vụ đã được chấp nhận, không theo lời nhắn “đã tìm thấy”.

### Nếu không tìm ra nguyên nhân trong thời hạn vận hành

Một cuộc tìm kiếm không thể kéo dài vô hạn mà không có chủ trách nhiệm. Tại hạn xem xét, giám sát cần quyết định phần nào tiếp tục giữ, phần nào đủ bằng chứng giải tỏa, có được điều chỉnh theo thẩm quyền không và khi nào chuyển cấp. Ghi lại nguy cơ chậm đơn hoặc thiếu hàng, không hứa giao từ số chưa được xác minh.

Hồ sơ có thể đóng phần kiểm đếm và ghi nhận tồn nhưng vẫn mở phần xác định nguyên nhân. Ngược lại, nếu chưa biết còn giao dịch nào đang chờ từ thiết bị thì chưa đủ điều kiện xác nhận số cuối chỉ vì đã tìm ở nhiều ô. Cần nói rõ thiếu bằng chứng gì và ai chịu trách nhiệm bổ sung, thay vì đổi nhãn thành “đã kiểm tra” để tránh quá hạn.

## Bài thực hành

Bốn bài dưới đây là bốn tình huống riêng, không cộng dồn với CL-510 hoặc với nhau. Hãy viết quyết định và phép đối chiếu trước khi xem gợi ý. Nếu dữ kiện chỉ đủ cho kết luận tạm thời, nêu giới hạn đó thay vì tự thêm một giao dịch.

### Bài 1. Tổng khớp nhưng vị trí sai

Kho K2 có một chủ hàng, SKU LY-Z, lô L09, đơn vị chiếc. Ảnh chụp 13:00 ghi C01 có 40, C02 có 10. Hai lượt đếm trong khoảng đã kiểm soát 13:05–13:15 đều cho C01 có 25, C02 có 25; không có biến động trong khoảng này. Chứng từ MOVE-204 chứng minh 15 chiếc được giao từ C01 và nhận tại C02 lúc 12:50, dữ liệu đến 13:18 do mất kết nối, chưa tạo hiệu lực. Một lần gửi lại cùng chứng từ đến lúc 13:20 với nội dung giống hệt. Giám sát đã xác nhận chứng từ hợp lệ và có quyền cho ghi nhận.

Yêu cầu:

1. Lập bảng lệch theo vị trí và tổng trước khi nhận MOVE-204.
2. Chọn nghiệp vụ cần làm, tính số sổ cuối và nêu có cần điều chỉnh thiếu/thừa không.
3. Nêu tác động của lần gửi lại lúc 13:20 và một bằng chứng cần có để biết nó là gửi lại chứ không phải chuyến chuyển thứ hai.

### Bài 2. Đếm sau khi hàng đã lên xe nhưng nhiệm vụ chưa phản hồi

Kho K3 có SKU KHAY-M, một chủ hàng và một lô, cùng đơn vị chiếc. Ảnh chụp 09:00 ghi D01 có 20. Lúc 09:10, người lấy hàng đã đưa 3 chiếc từ D01 lên xe đẩy nội bộ theo nhiệm vụ PICK-8, chưa ra khỏi kho; thiết bị đang mất kết nối. Người đếm lúc 09:15 thấy tại D01 có 17 chiếc, chưa kiểm chiếc xe đẩy. Không có chứng từ nào khác được biết. Giám sát vừa gửi yêu cầu dừng PICK-8 nhưng chưa nhận xác nhận. Đơn đang cần 5 chiếc, trong đó 3 chiếc của PICK-8 thuộc chính nhu cầu này. Một nhân viên đề nghị giảm D01 3 và giao cho người khác nhiệm vụ lấy đủ 5 từ ô khác.

Yêu cầu:

1. Giải thích vì sao chưa có căn cứ điều chỉnh giảm tổng kho 3.
2. Nêu các xác minh phải hoàn thành trước khi giao lại phần việc; phân biệt thiếu tại ô với đang do người lấy giữ.
3. Nếu sau đó xác nhận xe thực có đúng 3 chiếc, nhiệm vụ cũ dừng ở mức đã lấy 3 và không có biến động khác, nhu cầu còn phải lấy là bao nhiêu? Nêu cách duy trì trách nhiệm đối với 3 chiếc trên xe.

### Bài 3. Nguồn thay thế không cùng chủ hàng và COD có dòng lặp

Ca E01 của kho K4 ghi chủ CH-N thiếu 4 chiếc SKU TUI-R sau khi đã kiểm đếm và đối chiếu đầy đủ. Ô E02 có 4 chiếc cùng SKU/lô nhưng thuộc chủ CH-P. Chưa có thỏa thuận chuyển quyền sở hữu hoặc quyền dùng hàng giữa hai chủ. Đơn DH-900 của CH-N cần 10 chiếc; mới có 6 chiếc của CH-N được phép giao. Khách đã chấp thuận giao một phần 6 trước và chờ 4 sau; điều kiện COD của phần giao trước là 180.000 đồng, không có phí hoặc điều chỉnh khác.

Sáu chiếc được đóng vào một kiện K-900A. Lần giao LG-91 thất bại, lần giao lại LG-92 thành công với bằng chứng hợp lệ và phiếu thu PT-92 là 180.000 đồng. Bảng kê có hai dòng cùng PT-92 do gửi lại, mỗi dòng 180.000 đồng. Chứng từ nộp thực có 175.000 đồng và không có số dư hoặc khấu trừ khác. Bản tin thất bại của LG-91 đến sau bản tin thành công LG-92.

Yêu cầu:

1. Có được lấy 4 chiếc E02 để bù không? Số lượng bằng nhau có giải thích được thiếu của CH-N không?
2. Mô tả trạng thái kiện K-900A và mức hoàn thành đơn DH-900 sau hai lần giao, kể cả khi bản tin đến sai thứ tự.
3. Tính tổng dòng thô, số thu duy nhất, chênh nộp và nêu những phần việc vẫn còn mở. Có nghiệp vụ điều chỉnh tồn nào phát sinh chỉ vì chênh COD không?

### Bài 4. Thiết kế hồ sơ xử lý xung đột và hàng xuất hiện lại

Kho K5, chủ CH-T, SKU BIN-V, lô L03, đơn vị chiếc, có sổ F01 = 60 và F02 = 20 lúc 14:30. Trong khoảng được giám sát kiểm soát 14:30–15:15 không có biến động vật lý. Hai lượt đếm độc lập lúc 15:00 đều xác nhận F01 = 52, F02 = 26. Nhiệm vụ lấy cũ đã dừng, thực lấy bằng 0. Nhật ký có MOVE-88 ghi chuyển 6 từ F01 sang F02 lúc 14:00, đến lúc 15:05; lúc 15:08 lại có bản cùng mã nhưng ghi 8 chiếc. Chưa có bản nào tạo hiệu lực khi phát hiện xung đột.

Tại thời điểm T1, chưa xác minh được bản nào đúng. Tại T2, giám sát đối chiếu chứng từ giao và nhận xác nhận chỉ có một chuyến 6 chiếc, phê duyệt nhận bản 6 và loại bản 8 khỏi hiệu lực nhưng giữ lịch sử; đồng thời cho phép điều chỉnh thiếu còn lại nếu kết quả đối chiếu đúng và không có biến động khác. Sau nghiệp vụ sửa, T3 phát hiện 2 chiếc cùng SKU/lô trên xe đẩy ở khu hàng hoàn, mang nhãn hàng hoàn chưa đối chiếu với sổ; chưa chứng minh được chúng thuộc phần thiếu của ca này. Các mốc T1, T2, T3 là thứ tự quyết định của bài, không phải ba lần kiểm kê độc lập.

Yêu cầu:

1. Lập bảng quyết định cho T1, T2 và T3: bằng chứng đã có, được làm gì, chưa được làm gì, phần còn mở và vai trò nhận xử lý. Không tự quy đổi bản ghi xung đột thành chuyến thứ hai.
2. Tính số sau nhận chuyển hợp lệ và số sau điều chỉnh được duyệt tại T2; giải thích vì sao T3 chưa cho phép tự tăng 2 hoặc tự đảo phiếu cũ.
3. Viết 4 tiêu chí Given–When–Then kiểm chứng được, lần lượt cho xung đột cùng mã, nhận đúng bản được duyệt, số sau điều chỉnh và hàng xuất hiện lại chưa rõ nguồn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án Bài 1

C01 lệch -15, C02 lệch +15 và tổng vẫn 50. Sau khi chấp nhận đúng một lần MOVE-204, số sổ C01 = 40 - 15 = 25, C02 = 10 + 15 = 25; tổng 50, khớp đếm. Không cần điều chỉnh thiếu/thừa nếu các giả định đủ bằng chứng và không có chênh khác đều đúng.

Bản gửi lại không chuyển thêm 15. Căn cứ nhận diện phải gắn với cùng chứng từ và cùng lần thực hiện đã xác minh, không chỉ cùng người quét hoặc cùng số lượng. Nếu hai chuyến thực sự khác nhau thì phải có định danh và bằng chứng riêng; nếu cùng mã nhưng nội dung khác phải xử lý xung đột, không tùy tiện bỏ qua phần khác.

### Đáp án Bài 2

D01 từ 20 còn 17 có thể được giải thích bởi 3 chiếc đã lấy lên xe. Vì xe vẫn trong ranh giới kho, riêng việc chuyển đó không làm giảm tổng vật lý K3. Tuy nhiên, quan sát ô 17 chưa đủ khẳng định xe có 3; cần xác minh đúng hàng, số lượng, chủ/lô, vị trí xe, người đang giữ, phần nhiệm vụ đã thực hiện và các mốc tác nghiệp.

Chưa có xác nhận dừng thì không được giả định PICK-8 mất hiệu lực chỉ do mất kết nối. Sau khi xác minh 3 chiếc trên xe và chốt nhiệm vụ cũ không lấy tiếp, nhu cầu còn lại là 5 - 3 = 2 chiếc, không phải 5. Ba chiếc phải tiếp tục gắn với nhu cầu đơn, nhiệm vụ đã thực hiện và người/vị trí đang giữ; xác nhận bàn giao trách nhiệm nếu người khác tiếp tục đóng gói. Không giảm tồn kho rồi lấy 5 mới để bù một cách vô căn cứ.

### Đáp án Bài 3

Không được dùng hàng CH-P khi chưa có quyền phù hợp. Bốn chiếc ở E02 không chứng minh đã tìm thấy phần thiếu của CH-N. Phần thiếu của CH-N cần quyết định theo hồ sơ riêng; bài không cung cấp quyết định phê duyệt điều chỉnh nên không tự sinh giao dịch.

K-900A có hai lần giao, cuối cùng giao thành công theo LG-92; bản tin thất bại muộn của LG-91 chỉ cập nhật lịch sử lần đó. DH-900 mới giao 6/10, còn 4 chưa giao, dù kiện của phần giao trước đã hoàn tất. Dòng thô COD là 360.000, số thu duy nhất 180.000, chênh thiếu nộp 5.000 đồng. Còn mở phần 4 chiếc chưa phục vụ, hồ sơ thiếu của CH-N và đối soát 5.000 đồng; không điều chỉnh tồn chỉ vì tiền nộp lệch.

### Đáp án Bài 4

1. Bảng quyết định mẫu:

| Mốc | Bằng chứng và quyết định được phép | Việc chưa được phép | Phần còn mở và vai trò nhận việc |
|---|---|---|---|
| T1 | Giữ ảnh chụp, hai lượt đếm và cả hai biến thể MOVE-88; đánh dấu xung đột cần xét duyệt | Không nhận cả hai, không lấy bản đến cuối là 8, không điều chỉnh theo kết luận thiếu cuối khi xung đột chưa giải quyết | Giám sát đối chiếu giao/nhận để xác định giao dịch hợp lệ; duy trì kiểm soát đúng phạm vi |
| T2 | Nhận duy nhất chuyển 6 theo quyết định; lưu lý do loại bản 8; tính thiếu còn lại và ghi giảm đúng 2 theo quyền đã cấp | Không xóa dấu vết bản 8, không giảm gộp 8 ở F01, không dùng việc khớp số làm kết luận nguyên nhân | Giám sát kiểm số sau sửa, chỉ định người theo dõi nguyên nhân thiếu 2 và quyết định giải tỏa riêng |
| T3 | Ghi quan sát xe hàng hoàn, xác minh nguồn, đối tượng tồn, chứng từ hoàn và việc đã tính số hàng này ở nơi khác chưa | Không tự tăng 2, không tự đảo phiếu thiếu, không dùng ngay cho đơn chờ | Người phụ trách hàng hoàn cung cấp chứng từ; người phụ trách ca lệch đối chiếu liên kết; người có quyền duyệt chọn nghiệp vụ sau xác minh |

2. Nhận chuyển 6 làm F01 = 60 - 6 = 54, F02 = 20 + 6 = 26, tổng vẫn 80. So với đếm 52/26, thiếu còn lại là 2 ở F01; sau điều chỉnh được duyệt, sổ = 52/26, tổng 78. T3 không đủ chứng minh đúng phần thiếu, và nhãn hàng hoàn còn có thể dẫn tới chứng từ khác đã ghi sổ; tự tăng sẽ có nguy cơ tính hai lần. Nếu sau này chứng minh đúng phần thiếu và chưa nằm trong số sổ nào, cần một nghiệp vụ sửa/đảo được duyệt liên kết ca cũ, không viết lại lịch sử như chưa có chênh lệch.

3. Bốn tiêu chí mẫu:

   - **Given** hai bản MOVE-88 cùng mã nhưng số lượng 6 và 8, chưa có bản hiệu lực; **When** phát hiện xung đột tại T1; **Then** giữ hai bản để xét duyệt và tồn hiệu lực vẫn 60/20, không phát sinh hai chuyến chuyển.
   - **Given** giám sát đã xác nhận chỉ chuyến 6 hợp lệ và loại bản 8; **When** ghi nhận quyết định tại T2; **Then** sổ là 54/26, tổng 80, chỉ một giao dịch chuyển có hiệu lực và lịch sử vẫn tra được lý do loại bản 8.
   - **Given** sổ sau chuyển là 54/26, đếm hợp lệ 52/26 và quyền giảm 2 đã cấp; **When** ghi điều chỉnh một lần; **Then** sổ là 52/26, tổng 78, phiếu giảm liên kết ca và không tác động F02.
   - **Given** 2 chiếc tìm ở xe hàng hoàn chưa xác minh nguồn và chưa đối chiếu sổ; **When** tiếp nhận báo tìm thấy tại T3; **Then** lưu quan sát và người nhận xác minh, chưa có phiếu tăng hoặc đảo tự động, sổ vẫn 52/26.

Các tiêu chí cố ý kiểm số có hiệu lực cùng lịch sử và quyền quyết định. Một nhãn “đã xử lý” không đủ chứng minh hệ thống đã loại tác động lặp hoặc giữ đúng bằng chứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “A01 thiếu 12 so với số hiển thị” chưa phải kết luận “kho mất 12”?
2. Khác nhau về tổng tồn giữa chuyển nội bộ B02 → ST01 và bàn giao xuất theo ranh giới của bài là gì?
3. Nếu một ca kiểm đếm đã được mở, vì sao vẫn cần xác nhận nhiệm vụ lấy cũ đã dừng?
4. Hai dòng COD cùng số tiền có đủ căn cứ loại một dòng là trùng không? Cần phân biệt với hai dòng cùng PT-A thế nào?
5. Vì sao bản tin thất bại đến sau không đương nhiên thay thế kết quả giao thành công trước đó?
6. Điều chỉnh tồn đã được duyệt và số đã khớp có đóng luôn việc xác định nguyên nhân, quyền giải tỏa và chênh COD không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đó mới là chênh tại một vị trí và một mốc dữ liệu. Cần xác minh đúng đối tượng tồn, kiểm đếm, giao dịch đang chờ và nơi giữ hàng; MOVE-071 giải thích 10 chuyển sang B02 nên thiếu sau đối chiếu chỉ còn 2, không phải mất 12.
2. B02 → ST01 chỉ đổi vị trí trong K1 nên tổng kho không đổi, nhưng trách nhiệm giữ hàng và nhiệm vụ phải theo được. Bàn giao xuất hợp lệ đưa hàng ra khỏi ranh giới tồn bài đã chọn, vì vậy mới giảm tổng K1; không giảm lần nữa khi giao tận người nhận.
3. Công việc kiểm đếm không mặc nhiên chặn quyền lấy hàng hoặc ngăn thiết bị ngoại tuyến thực hiện nhiệm vụ. Phải xác nhận hiệu lực dừng và phần thực lấy trước khi giao thay thế để không có hai người lấy cho cùng nhu cầu.
4. Không. Hai lần thu khác nhau có thể bằng tiền; cần đối chiếu mã chứng từ, lần thu, kiện/lần giao và phạm vi nghiệp vụ. Hai dòng cùng PT-A trong ca là bản gửi lại của chính một chứng từ đã xác minh nên chỉ tạo một khoản thu, còn dấu vết gửi lại vẫn giữ.
5. Thứ tự nhận dữ liệu khác thứ tự các lần giao. Bản tin thất bại của LG-B1 phải gắn với LG-B1; kết quả hợp lệ của LG-B2 không bị hạ chỉ vì bản tin cũ đến muộn. Nếu có tranh chấp bằng chứng thì mở xét duyệt, không dùng riêng thứ tự đến để kết luận.
6. Không. Duyệt điều chỉnh trả lời được phép ghi nhận số thiếu nào; nguyên nhân, giải tỏa vận hành và đối soát COD có bằng chứng, quyền quyết định và điều kiện kết thúc riêng. Hồ sơ phải giữ người nhận xử lý và hạn xem xét cho từng phần còn mở thay vì gom thành một nhãn “xong”.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ kho, chủ hàng, SKU, lô/sê-ri nếu áp dụng, đơn vị tính và vị trí của cả số sổ lẫn số đếm; không bù bằng hàng khác chủ hoặc khác lô.
- [ ] Lưu ảnh chụp số ban đầu, các lượt đếm độc lập và điểm cắt; mọi biến động giữa mốc sổ và mốc đếm được giải trình hoặc ghi là chưa đủ bằng chứng.
- [ ] Nêu người có quyền và phạm vi kiểm soát tạm thời; xác nhận người giữ nhiệm vụ đã dừng cùng số thực lấy, không coi gửi lệnh hay mở việc đếm là đã khóa thành công.
- [ ] Bảng đối chiếu tách rõ lệch từng vị trí, tác động chuyển nội bộ bằng 0 ở cấp kho và phần thiếu/thừa còn lại sau nhận đủ giao dịch hợp lệ.
- [ ] Kiểm thử bản gửi lại cùng nội dung không tạo hiệu lực lần hai; bản cùng mã khác nội dung phải có kết quả xét xung đột và vẫn giữ lịch sử.
- [ ] Mỗi điều chỉnh thiếu có căn cứ đếm/đối chiếu, lý do đúng bằng chứng, người duyệt và liên kết chứng từ; người không có quyền không ghi nhận được.
- [ ] Đối chiếu số sau sửa theo từng vị trí và tổng; khi tìm thấy hàng sau điều chỉnh, chưa tự tăng hoặc đảo trước khi xác minh nguồn và nguy cơ đã tính ở nơi khác.
- [ ] Khi thay nguồn lấy, tổng phân bổ vẫn đúng nhu cầu còn lại, phần đã lấy được giữ trách nhiệm và nhiệm vụ cũ không còn quyền lấy tiếp phần đã chuyển giao.
- [ ] Phân biệt số chiếc, số kiện, vận đơn và từng lần giao; giao một phần, thất bại đến muộn và thực nộp COD lệch không làm sai tổng xuất kho hoặc số thu duy nhất.
- [ ] Ghi riêng điều kiện đóng và người theo dõi phần nguyên nhân, quyền giải tỏa, hàng chưa giao và COD còn lệch; quyết định tiếp tục phục vụ không che mất những phần chưa giải quyết.

## Tài liệu tham khảo

- [Microsoft Learn: Cycle counting](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/cycle-counting) mô tả kiểm kê luân phiên và bước xem xét chênh lệch. Tài liệu cũng cho thấy ở sản phẩm được mô tả, tạo công việc kiểm kê không tự chặn đặt giữ hoặc xử lý xuất; vì vậy bài tách kiểm đếm khỏi quyết định kiểm soát vận hành.
- [Microsoft Learn: Transfer physical inventory within the warehouse](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/tasks/transfer-physical-inventory-within-warehouse) là ví dụ về ghi nhận chuyển tồn từ vị trí nguồn sang vị trí đích. Bài chỉ dùng sự phân biệt giữa di chuyển và điều chỉnh tổng, không yêu cầu thao tác theo một giao diện cụ thể.
- [GS1: EPCIS and CBV](https://ref.gs1.org/epcis/) cung cấp khung chuẩn để diễn tả và chia sẻ sự kiện truy xuất trong chuỗi cung ứng. Việc dùng mã sự kiện, mốc thời gian và ngữ cảnh bàn giao trong bài nhằm giữ khả năng truy vết, không hàm ý cứ có một bản quét là đã đủ bằng chứng kết thúc nghiệp vụ.

Quyền phê duyệt, ngưỡng chênh lệch, cách khóa hàng, phương thức sửa chứng từ và thời hạn điều tra phụ thuộc quy trình thực tế. Khi áp dụng, phải xác nhận các quy định này với người có trách nhiệm. Điều không được đánh đổi là ranh giới đối tượng, bảo toàn quan hệ nguồn–đích, dấu vết của quyết định và bằng chứng cho từng lần chuyển trạng thái.
