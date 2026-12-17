# Sự kiện giao thất bại đến muộn sau khi lần giao sau đã thành công

> **Trọng tâm bài học:** Xác định thất bại đến muộn thuộc lần giao nào để bổ sung đúng lịch sử, không làm kiện đã giao hợp lệ quay lại thất bại. **Nguyên tắc cốt lõi:** Quyết định tác động bằng phạm vi kiện, chuỗi phân công và bàn giao cùng bằng chứng được chấp nhận; tách kết quả giao hàng khỏi nghĩa vụ thu, nộp và đối soát COD.

## Mục tiêu học tập

- Phân biệt kết quả của từng lần giao với trạng thái hiện tại của kiện, vận đơn và đơn hàng khi dữ liệu đến sai thứ tự.
- Lập bảng quyết định cho thất bại lịch sử, ghi nhận gửi lại, thiếu mã lần giao và xung đột trong cùng lần giao.
- Kiểm chứng chuỗi trách nhiệm bằng nhật ký quét mã, bàn giao và POD trước khi cho kết quả tác động đến điều phối hoặc tồn kho.
- Tính số COD còn phải thu và chênh lệch nộp tiền mà không suy ngược trạng thái giao hàng từ số tiền.
- Viết tiêu chí nghiệm thu bao quát lịch sử, trạng thái hiện tại, thông báo và việc không phát sinh giao lại hoặc hoàn hàng sai.

## Bài toán: lịch sử đến sau không làm kết quả hiện tại quay ngược

Trong giao nhận, một lần giao không thành công có thể được ghi nhận trên thiết bị khi mất kết nối. Kiện hàng được mang về điểm giao, phân công lại rồi giao thành công ở lần tiếp theo. Khi thiết bị cũ có mạng, kết quả thất bại của lần giao trước mới được đồng bộ về hệ thống.

Nếu hệ thống lấy thông báo đến cuối cùng làm trạng thái hiện tại, kiện đã giao có thể bị đổi về “giao thất bại”, phát sinh lịch giao lại, yêu cầu hoàn hàng hoặc báo cáo sai cho chủ hàng. Ngược lại, nếu xóa mọi sự kiện thất bại đến sau thành công, doanh nghiệp mất lịch sử phục vụ phân tích chất lượng giao, xử lý phản ánh và đối soát trách nhiệm.

Bài toán nghiệp vụ cần giải đồng thời hai yêu cầu:

- **Giữ đúng lịch sử:** lần giao trước thực sự thất bại thì kết quả đó vẫn phải có trong hồ sơ của lần giao trước.
- **Giữ đúng hiện tại:** kết quả hợp lệ của lần giao sau không bị hạ xuống chỉ vì thông tin cũ đến muộn.

Đây không đơn thuần là sắp xếp lại bản tin. BA phải xác định mỗi kết quả thuộc lần giao nào, ảnh hưởng đến kiện nào, ai đã nhận trách nhiệm và chứng cứ nào đủ để công nhận kết quả. Bài học tập trung vào hàng hóa thông thường và mất kết nối trong vận hành bình thường; không coi mọi cập nhật muộn là gian lận.

## 1. Đặt kết quả vào đúng đối tượng nghiệp vụ

Không dùng “đơn”, “kiện”, “vận đơn” và “lần giao” như các tên thay thế cho nhau.

| Đối tượng | Vai trò trong bài toán | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán hoặc giao nhận của khách hàng, có thể gồm nhiều kiện | Một kiện giao xong không chứng minh toàn bộ đơn đã giao đủ |
| Kiện hàng | Đơn vị vật lý được nhận, quét mã, bàn giao và giao cho người nhận | Trạng thái của một kiện không tự áp dụng cho kiện khác cùng đơn |
| Vận đơn | Hồ sơ chuyên chở và theo dõi theo mô hình của doanh nghiệp | Không mặc định mỗi vận đơn chỉ có đúng một kiện hoặc một lần giao |
| Lần giao | Một lượt được giao nhiệm vụ và thực hiện việc giao một phạm vi kiện xác định | Kết quả thất bại ở lần trước không phải là thất bại của lần sau |
| Sự kiện | Ghi nhận một việc xảy ra đối với đối tượng và phạm vi xác định | Thứ tự nhận sự kiện không phải thứ tự diễn biến vật lý |

Trong ví dụ của bài này, một vận đơn gắn với một kiện để dễ theo dõi. Khi vận đơn có nhiều kiện, phải lưu phạm vi kiện của từng kết quả rồi tổng hợp lên vận đơn. Quan hệ thực tế này cần được xác nhận khi khảo sát doanh nghiệp, không được mặc định thành quy tắc chung.

Một lần giao nên có mã nhận diện ổn định do quy trình phân công quản lý. Số thứ tự hiển thị như “lần 1”, “lần 2” chỉ hỗ trợ con người; không dùng riêng ngày giao, tên nhân viên hoặc thời điểm nhận bản tin để đoán lần giao. Nếu có chuyển nhân viên trong cùng một lượt, BA phải chốt đó là bàn giao trong lần giao hiện tại hay mở lần giao mới.

### Các mốc phải phân biệt

- **Thời điểm nghiệp vụ xảy ra:** thời điểm thiết bị hoặc người có trách nhiệm ghi nhận việc giao, theo nguồn được lưu.
- **Thời điểm hệ thống nhận:** thời điểm thông tin được gửi tới hệ thống sau khi có kết nối.
- **Thời điểm được xác minh hoặc điều chỉnh:** thời điểm một kết quả được chấp nhận hay sửa theo quy trình xử lý ngoại lệ.

Cả ba mốc đều hữu ích nhưng trả lời câu hỏi khác nhau. Thời điểm nhận giúp theo dõi độ trễ. Thời điểm xảy ra giúp dựng lịch sử. Việc xác định lần giao và bằng chứng nghiệp vụ giúp quyết định kết quả nào được phép ảnh hưởng tới trạng thái hiện tại. Đồng hồ thiết bị có thể lệch nên chỉ so sánh hai mốc thời gian là chưa đủ.

## 2. Sản phẩm mẫu: lần giao thứ nhất đồng bộ sau

Dữ liệu dưới đây là tình huống giả định độc lập, không phải một quy định áp dụng cho mọi hãng vận chuyển.

- Đơn hàng `DH-520` gồm một kiện `K-520-A`.
- Vận đơn `VD-520` theo dõi kiện đó.
- Số tiền phải thu hộ là **480.000 đồng** cho toàn bộ kiện. Không có phí bổ sung, giảm tiền hay giao một phần trong tình huống chính.
- `LG-01` và `LG-02` là hai lần giao riêng, được phân công hợp lệ.
- Quy ước của tình huống: giao thành công được công nhận khi có bằng chứng giao hàng được chấp nhận. Thu tiền được ghi nhận riêng theo bằng chứng và bảng kê COD; nhân viên giao chưa nộp tiền thì chưa được coi là đã đối soát xong.

| Diễn biến ngày 12/05/2026 | Thông tin nghiệp vụ | Thời điểm hệ thống nhận |
|---|---|---|
| 08:00 | Nhân viên An nhận `K-520-A` cho `LG-01`; có quét nhận bàn giao | 08:00 |
| 10:10 | An ghi “không liên hệ được người nhận”; không giao hàng, không thu tiền; thiết bị đang mất mạng | 15:20 |
| 11:15 | Kiện được trả về điểm giao và bàn giao lại; sổ bàn giao xác nhận `LG-01` đã kết thúc. Bộ phận điều phối biết kết quả qua quy trình tại điểm giao | 11:15 |
| 12:30 | Nhân viên Bình nhận kiện cho `LG-02`; có phân công và quét nhận bàn giao | 12:30 |
| 14:05 | Bình giao thành công, có POD hợp lệ và chứng từ thu 480.000 đồng | 14:06 |
| 15:20 | Thiết bị của An đồng bộ sự kiện thất bại lúc 10:10, kèm mã `LG-01` | 15:20 |

POD là bằng chứng giao hàng, chẳng hạn xác nhận nhận hàng theo chính sách của doanh nghiệp. POD không tự chứng minh mọi khoản tiền đã được nộp đủ. Nhật ký quét mã chứng minh các bước tiếp nhận hoặc bàn giao trong phạm vi quy trình, không tự thay thế cho bằng chứng giao cho người nhận.

### Kết quả mong muốn sau 15:20

| Phạm vi | Kết quả đúng |
|---|---|
| `LG-01` | Lưu kết quả thất bại “không liên hệ được người nhận”, xảy ra 10:10, nhận lúc 15:20 |
| `LG-02` | Giữ kết quả giao thành công đã được chấp nhận |
| `K-520-A` | Vẫn là đã giao; không tạo nhiệm vụ giao lại hoặc hoàn hàng từ sự kiện cũ |
| `VD-520` và `DH-520` | Giao đủ trong tình huống một kiện này; không bị đổi thành thất bại |
| COD | Ghi nhận 480.000 đồng đã thu nếu chứng từ được chấp nhận; tình trạng nộp và đối soát vẫn theo bảng kê thực tế |
| Trách nhiệm hàng hóa | Giữ chuỗi An → điểm giao → Bình → người nhận theo các bàn giao đã được xác nhận |

Sự kiện thất bại là **hợp lệ đối với lịch sử của `LG-01` nhưng không có tác dụng thay đổi trạng thái hiện tại của kiện**. “Không đổi trạng thái hiện tại” không có nghĩa là “bỏ qua sự kiện”.

### Các quyết định thiết kế và nhánh ngoại lệ của sản phẩm mẫu

Bảng kết quả trên là hồ sơ đầu ra sau khi xử lý đầy đủ chuỗi dữ kiện. Bộ quy tắc ở mục 3.3 và bộ tiêu chí AC-01 đến AC-12 ở mục 7 cụ thể hóa hồ sơ này thành yêu cầu để điều phối, kho và đối soát cùng nghiệm thu.

1. **Khóa kết quả theo kiện và mã lần giao:** `K-520-A` có hai kết quả ở hai lượt khác nhau; giữ cả hai thay vì lấy kết quả nhận sau cùng. Thiết kế này phản ánh được lần giao đầu thất bại nhưng không tạo tranh chấp giả với POD của lần sau.
2. **Lưu riêng thời điểm xảy ra và nhận:** giữ 10:10 cho lịch sử `LG-01`, 15:20 cho độ trễ đồng bộ. Không đổi một mốc thành mốc kia để làm thứ tự hiển thị có vẻ thuận mắt.
3. **Tách quyền bổ sung lịch sử khỏi quyền tạo hành động mới:** tiếp nhận kết quả cũ chỉ bổ sung `LG-01`; không có lần giao mới, nhập kho hay hoàn hàng mới. Điều này bảo vệ vận hành thực tế sau khi hàng đã đến người nhận.
4. **Giữ hồ sơ tiền độc lập:** chứng từ thu của Bình vẫn là 480.000 đồng; không thu ở `LG-01` không phải khoản giảm trừ. Bảng kê nộp tiền mới quyết định phần đã nộp, tránh báo hoàn tất đối soát chỉ vì có POD.

**Nhánh ngoại lệ:** nếu thông tin nhận lúc 15:20 không có mã lần giao và không đủ căn cứ phân biệt `LG-01` với `LG-02`, lưu chờ xác minh liên kết, giao điều phối đối chiếu phân công và bàn giao. Đầu ra tạm thời vẫn giữ kiện đã giao theo `LG-02`, COD đã thu 480.000 đồng theo chứng từ, đồng thời hiển thị có thông tin chờ kiểm tra. Chỉ bổ sung vào `LG-01` sau khi liên kết được xác nhận; không gán vào `LG-02` bằng thứ tự nhận tin.

## 3. Quy tắc xử lý: kiểm tra lần giao trước khi xét tác động

### 3.1. Các thông tin BA cần yêu cầu

Không nhất thiết mọi thông tin phải nằm trong cùng một bản tin, nhưng hồ sơ liên quan cần tra được:

| Thông tin | Mục đích nghiệp vụ |
|---|---|
| Mã sự kiện hoặc định danh lần ghi nhận tại nguồn | Đối chiếu cùng nguồn và định danh ổn định để nhận diện lần gửi lại, tránh tính thêm lần thất bại |
| Kiện, vận đơn và mã lần giao | Gắn kết quả vào đúng đối tượng và đúng lượt thực hiện |
| Nhân viên, đơn vị, nguồn ghi nhận | Đối chiếu phân công và trách nhiệm tại lần giao đó |
| Loại kết quả, lý do thất bại | Phân biệt thất bại thực sự với một ghi chú hoặc cập nhật trung gian |
| Thời điểm xảy ra và thời điểm nhận | Dựng lịch sử và đánh giá độ trễ mà không ghi đè lẫn nhau |
| Tham chiếu quét mã, bàn giao, POD nếu có | Kiểm chứng chuỗi thực hiện và kết quả được công nhận |
| Số tiền COD phải thu, số đã thu và tham chiếu chứng từ | Tránh suy tiền từ trạng thái giao hàng |
| Kết quả kiểm tra và lý do áp dụng hoặc không áp dụng | Giải thích cho điều phối, đối soát và người xử lý khiếu nại |

Một sự kiện có nhiều kiện phải chỉ rõ kết quả cho từng kiện hoặc phạm vi kiện áp dụng. Chỉ có mã vận đơn nhưng không xác định được kiện nào trong vận đơn nhiều kiện là một thiếu sót cần xử lý, không phải lý do để sửa tất cả kiện.

### 3.2. Trình tự quyết định nghiệp vụ

1. **Nhận diện ghi nhận trùng.** Nếu đúng là lần gửi lại của cùng sự kiện, không tạo thêm một thất bại, một lần giao hay một bút toán tiền. Có thể cập nhật thông tin tiếp nhận phục vụ kiểm tra đồng bộ.
2. **Xác định đối tượng và lần giao.** Đối chiếu kiện, vận đơn, phân công và nhật ký bàn giao. Không tự gán sang lần giao đang mở chỉ vì lần trước đã đóng.
3. **Đánh giá sự phù hợp của kết quả.** Sự kiện có khớp với kết quả và trách nhiệm của `LG-01` không? Có phải chỉ bổ sung lý do còn thiếu hay đang mâu thuẫn với bằng chứng đã được chấp nhận của chính lần giao đó?
4. **So với chuỗi lần giao được công nhận.** Xác định có lần giao sau cho cùng kiện, và kết quả lần giao sau đã đủ điều kiện công nhận hay chưa. “Sau” ở đây là quan hệ nghiệp vụ qua phân công và bàn giao, không phải thứ tự bản tin đến.
5. **Tách tác động theo phạm vi.** Cập nhật lịch sử `LG-01` nếu đủ căn cứ; chỉ cho phép ảnh hưởng đến trạng thái hiện tại, lịch điều phối, hàng tồn hoặc tiền khi quy tắc của đúng phạm vi cho phép.
6. **Đưa ngoại lệ tới người có trách nhiệm.** Nếu không đủ căn cứ, lưu thông tin nhận được ở trạng thái chờ kiểm tra. Không tự hạ trạng thái đã giao và cũng không tuyên bố mâu thuẫn đã được giải quyết.

Trong tình huống chính, thất bại thuộc `LG-01`, còn thành công thuộc `LG-02`. Hai kết quả mô tả hai lượt khác nhau nên không mâu thuẫn. Không cần mở tranh chấp POD chỉ vì sự kiện thất bại đến sau.

```mermaid
flowchart TD
    A["Nhận kết quả thất bại đến muộn"] --> B{"Định danh trong cùng nguồn đã xử lý?"}
    B -->|Có| C{"Nội dung nghiệp vụ giống nhau?"}
    C -->|Có| D["Ghi nhận tiếp nhận lại; không thêm tác động nghiệp vụ"]
    C -->|Không| E["Mở ngoại lệ; giữ dấu vết và kiểm tra bằng chứng"]
    B -->|Không| F{"Xác định được kiện, lần giao và nguồn phù hợp?"}
    F -->|Không| G["Lưu chờ xác minh; không tự hạ trạng thái đã giao"]
    F -->|Có| H{"Mâu thuẫn với kết quả của chính lần giao đó?"}
    H -->|Có| E
    H -->|Không| I["Bổ sung lịch sử đúng lần giao và hai mốc thời gian"]
    I --> J{"Lần giao sau của cùng kiện đã thành công hợp lệ?"}
    J -->|Có| K["Giữ đã giao; không tạo giao lại, hoàn hoặc nhập kho"]
    J -->|Không| L["Xét hiện trạng theo hồ sơ đang có; không mặc định đã giao"]
    K --> M["Kiểm tra COD riêng theo chứng từ thu, nộp và bảng kê"]
    L --> M
```

Sơ đồ mô tả quyết định nghiệp vụ, không phải thiết kế hạ tầng đồng bộ. Trường hợp cùng định danh nhưng khác nội dung phải qua nhánh kiểm tra mâu thuẫn, không đi vào nhánh ghi nhận gửi lại thông thường.

### 3.3. Bảng quyết định cho những trường hợp gần nhau

| Điều kiện khi nhận sự kiện thất bại | Xử lý lịch sử | Trạng thái hiện tại và việc tiếp theo |
|---|---|---|
| Xác định đúng lần giao cũ; lần sau đã thành công hợp lệ | Bổ sung kết quả hoặc lý do của lần cũ, giữ cả thời điểm xảy ra và nhận | Giữ đã giao; không tạo giao lại, hoàn hàng hay hủy kết quả COD |
| Cùng mã sự kiện, cùng nội dung nghiệp vụ đã xử lý | Ghi nhận là lần gửi lại, không tạo thêm kết quả | Không có tác động nghiệp vụ lần hai |
| Cùng định danh nhưng nội dung kết quả khác bản đã nhận | Giữ thông tin mâu thuẫn để kiểm tra, không coi là trùng thông thường | Không ghi đè tự động; chuyển ngoại lệ |
| Không có mã lần giao, có nhiều lần giao có thể phù hợp | Chờ xác minh liên kết lần giao; giữ thông tin gốc đã nhận | Không tự gán vào lần cuối và không hạ trạng thái đã giao |
| Thất bại và thành công cùng thuộc một lần giao, cùng một kiện | Đánh dấu xung đột kết quả của chính lần giao đó | Kiểm tra POD và nguồn ghi nhận; giữ kết quả đã công nhận trong khi xử lý, đồng thời thể hiện đang có ngoại lệ |
| Thành công của lần sau mới được gửi lên nhưng POD chưa đạt điều kiện công nhận | Lưu thất bại cũ nếu hợp lệ; hồ sơ thành công vẫn chờ kiểm tra | Không gọi kiện là đã giao chắc chắn chỉ vì nhận được bản tin “thành công” |
| Mã kiện hoặc vận đơn không khớp với phân công của lần giao | Giữ sự kiện chờ xử lý liên kết sai | Không cập nhật trạng thái bất kỳ kiện nào bằng cách đoán |
| Thành công lần sau đã bị thu hồi qua quy trình điều chỉnh hợp lệ | Lưu thất bại cũ, nhưng không dùng nó làm lệnh tự động khôi phục kết quả cũ | Xác định hiện trạng bằng hồ sơ điều chỉnh và bàn giao mới nhất được công nhận |

Không nên đặt quy tắc “thành công luôn thắng mọi thất bại”. Quy tắc đúng hẹp hơn: **thất bại của lần giao trước không được tự động phủ định thành công hợp lệ của lần giao sau trên cùng phạm vi kiện**. Nếu POD của lần sau bị phản ánh sai, đó là một hồ sơ xác minh khác với thẩm quyền và chứng cứ riêng.

## 4. Không để cập nhật lịch sử kích hoạt lại hành động vật lý

Một cập nhật trạng thái thường kéo theo nhiều việc: gửi thông báo, mở nhiệm vụ giao lại, xếp hàng hoàn, thay đổi vị trí tồn hoặc thêm số tiền phải thu. Vì vậy, chỉ sửa ô trạng thái hiển thị là chưa đủ.

BA cần liệt kê tác động của “thất bại ở lần giao đang có hiệu lực” rồi tách chúng khỏi việc “bổ sung thất bại lịch sử”. Với tình huống chính:

- **Điều phối:** không mở `LG-03`, không phân công lại kiện đã giao cho nhân viên khác.
- **Kho và điểm giao:** không đưa kiện về danh sách tồn vật lý chỉ vì nhận một thất bại cũ. Bản ghi bàn giao về điểm giao lúc 11:15 đã mô tả việc trả kiện ở thời điểm đó; không được cộng thêm một lần nhập kho nữa lúc 15:20.
- **Hoàn hàng:** không tạo yêu cầu hoàn cho người gửi khi kiện đã giao thành công. Nếu trước đó đã có nhiệm vụ dự kiến theo lịch sử cũ, cần kiểm tra trạng thái nhiệm vụ hiện hành để hủy hoặc đóng đúng quy trình, không xóa dấu vết.
- **Thông báo:** không gửi cho người nhận hoặc chủ hàng thông báo mới rằng kiện hiện tại giao thất bại. Nếu có lịch sử cho khách hàng xem, nên ghi rõ đó là kết quả của lần trước và thời điểm xảy ra.
- **Báo cáo:** có thể bổ sung số lần giao thất bại của `LG-01`; không trừ một kiện đã giao khỏi tổng giao thành công hiện tại chỉ vì thứ tự nhận tin.

Nếu phát hiện hệ thống đã lỡ tạo nhiệm vụ giao lại, người xử lý phải rà soát việc nhiệm vụ đó đã được nhận hay đã có hành động vật lý chưa. Đóng một nhiệm vụ chưa thực hiện khác với xử lý một kiện bị phát nhầm thêm lần nữa. Không cam kết “tự sửa toàn bộ” chỉ bằng cách cập nhật lại trạng thái kiện.

### Cách hiển thị giúp người vận hành không hiểu nhầm

Hồ sơ của `K-520-A` có thể thể hiện:

> Hiện tại: Đã giao, lần giao `LG-02`, lúc 14:05.  
> Lịch sử bổ sung: `LG-01` không liên hệ được người nhận lúc 10:10; đồng bộ lúc 15:20. Không thay đổi kết quả hiện tại.

Màn hình điều phối có thể ưu tiên trạng thái hiện tại, còn màn hình điều tra cần tra được cả hai trục thời gian. Báo cáo vận hành nên cho biết đang tính theo ngày xảy ra hay ngày tiếp nhận. Nếu số liệu lịch sử đã chốt được điều chỉnh do dữ liệu đến muộn, cần có quy tắc phiên bản hoặc ghi nhận bổ sung để giải thích chênh lệch, thay vì âm thầm sửa báo cáo đã gửi.

## 5. COD, bàn giao trách nhiệm và giao một phần

### COD không đi lùi theo thất bại cũ

Trong tình huống chính, `LG-01` không thu tiền. `LG-02` có chứng từ thu 480.000 đồng. Thông tin “không thu” của lần thứ nhất không phải một khoản âm và không phải lệnh xóa số tiền lần thứ hai đã thu.

| Nội dung | Trước khi nhận thất bại muộn | Sau khi nhận thất bại muộn |
|---|---|---|
| Phải thu từ người nhận | 480.000 đồng | 480.000 đồng |
| Đã thu có chứng từ được chấp nhận ở `LG-02` | 480.000 đồng | 480.000 đồng |
| Còn phải thu từ người nhận | 0 đồng | 0 đồng |
| Tiền nhân viên đã nộp | Theo chứng từ nộp thực tế | Không đổi vì sự kiện thất bại cũ |
| Đối soát COD | Theo bảng kê và giao dịch liên quan | Không tự đóng hoặc mở lại chỉ do cập nhật `LG-01` |

Không gộp “đã giao”, “đã thu”, “đã nộp” và “đã đối soát” thành một trạng thái. Nếu bảng kê chỉ xác nhận Bình nộp 470.000 đồng, khoản lệch cần kiểm tra là **10.000 đồng**. Kiện vẫn có thể đã giao hợp lệ trong khi đối soát COD đang có chênh lệch. Không sửa trạng thái giao thành thất bại để che chênh lệch tiền.

Nếu một thất bại cũ khai có thu tiền dù quy trình và chứng từ sau đó đang thể hiện thu đủ ở lần sau, cần mở ngoại lệ tài chính để kiểm tra có thu trùng hay gán nhầm chứng từ. Không tự cộng hai khoản thu chỉ từ hai thông điệp kết quả, cũng không xóa khoản trước để làm số liệu khớp.

### Bàn giao trách nhiệm không được viết lại

Việc `LG-01` thất bại không có nghĩa nhân viên An còn giữ kiện ở thời điểm 15:20. Chuỗi quét mã và bàn giao đã xác nhận kiện về điểm giao rồi sang Bình trước khi được giao cho người nhận. Kết quả đến muộn phải gắn vào trách nhiệm của An tại thời điểm `LG-01`, không làm nhân viên hiện tại hoặc điểm giao “nhận lại” kiện trên sổ.

Nếu thiếu bằng chứng bàn giao giữa hai lần giao, cần theo dõi ngoại lệ trách nhiệm. Tuy vậy, thiếu một bước chứng từ không tự chứng minh POD sau là giả hoặc hàng vẫn còn trong kho. BA cần tách “đã giao theo bằng chứng được chấp nhận” khỏi “chuỗi bàn giao đang thiếu chứng từ”, rồi chỉ rõ bộ phận nào phải bổ sung.

### Khi đơn hàng có nhiều kiện hoặc cho phép giao một phần

Giả sử biến thể độc lập: đơn `DH-630` có `K-A` và `K-B`, tổng COD 700.000 đồng. Hợp đồng cho phép giao từng kiện và đã quy định COD cho `K-A` là 300.000 đồng, `K-B` là 400.000 đồng. Lần sau giao thành công chỉ có `K-A`; `K-B` còn ở điểm giao.

Một thất bại muộn của lần trước đối với cả hai kiện phải được phân rã theo từng kiện:

- `K-A` giữ đã giao; không mở lại số tiền 300.000 đồng đã thu hợp lệ.
- `K-B` chưa giao thì vẫn theo trạng thái và nhiệm vụ hiện hành của riêng nó. Không được đánh dấu đã giao theo `K-A`, cũng không tự tạo thêm nhiệm vụ nếu đã có nhiệm vụ hợp lệ đang mở.
- Đơn và vận đơn tổng hợp phải thể hiện giao một phần theo quy tắc đã thống nhất, không chỉ ghi “thành công” hoặc “thất bại” cho toàn bộ.
- COD còn phải thu là 400.000 đồng nếu chưa có khoản thu hợp lệ khác. Đây là số tiền được phân bổ từ trước trong biến thể, không phải chia đều theo số kiện.

Nếu chưa có thỏa thuận phân bổ COD khi giao một phần, BA phải đặt vấn đề đó thành quy tắc còn thiếu. Không lấy tỷ lệ số kiện, khối lượng hay giá trị ước đoán để tự tách nghĩa vụ thu hộ.

## 6. Hồ sơ ngoại lệ và quyền điều chỉnh

Không phải sự kiện đến muộn nào cũng có thể tự xử lý. Doanh nghiệp cần một lối đi rõ ràng cho trường hợp không xác định được lần giao, kết quả của cùng lần giao mâu thuẫn, POD bị khiếu nại hoặc tiền thu không khớp.

Một hồ sơ ngoại lệ nên trả lời được:

1. Kiện nào, lần giao nào và những sự kiện nào đang cần kiểm tra?
2. Điều gì chưa rõ: liên kết sai, thiếu bàn giao, hai kết quả trái nhau hay chênh tiền?
3. Trong lúc chờ, kết quả hiện tại nào đang được giữ và việc nào bị chặn để tránh tác động sai?
4. Điều phối, phụ trách điểm giao, chăm sóc khách hàng hay đối soát COD chịu trách nhiệm phần nào?
5. Bằng chứng nào đã được xem và ai có quyền phê duyệt sửa kết quả?
6. Kết luận cuối cùng thay đổi đối tượng nào và có cần xử lý nhiệm vụ, thông báo hoặc báo cáo đã phát sinh không?

Đối với sự kiện cũ hợp lệ, quy trình tự động có thể bổ sung lịch sử mà không cần người duyệt từng trường hợp. Đối với việc thu hồi một thành công đã được công nhận, cần thẩm quyền và lý do điều chỉnh rõ ràng. Lưu dấu kết quả ban đầu và quyết định điều chỉnh để có thể giải thích lại; không sửa thời điểm gốc cho vừa thứ tự mong muốn.

Thời hạn xử lý ngoại lệ, ngưỡng cảnh báo đồng bộ chậm và quy định cập nhật báo cáo sau chốt là lựa chọn của doanh nghiệp. BA phải lấy quyết định từ chủ quy trình tương ứng. Không tự đặt một khoảng thời gian cố định rồi coi mọi sự kiện ngoài khoảng đó là không có giá trị.

## 7. Tiêu chí nghiệm thu có thể kiểm tra được

Các tiêu chí dưới đây dựa trên dữ liệu của tình huống chính, trừ khi có ghi biến thể. Kiểm tra cả kết quả hiển thị và tác động phía sau, không chỉ một nhãn trạng thái.

| Mã | Điều kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | `LG-02` đã giao thành công hợp lệ; nhận thất bại của `LG-01` lúc 15:20 | `LG-01` có lịch sử thất bại lúc 10:10 và mốc nhận 15:20; kiện vẫn đã giao theo `LG-02` |
| AC-02 | Thực hiện AC-01 rồi xem điều phối, kho và danh sách hoàn | Không có lần giao mới, phiếu nhập kho mới hoặc yêu cầu hoàn mới do sự kiện muộn |
| AC-03 | Gửi lại đúng cùng sự kiện thất bại đã xử lý | Chỉ tính một kết quả thất bại cho `LG-01`; không tăng số lần giao hoặc số tiền |
| AC-04 | Nhận hai kết quả khác nhau dùng cùng định danh sự kiện | Có ngoại lệ để kiểm tra nội dung mâu thuẫn; không ghi đè lặng lẽ |
| AC-05 | Nhận thất bại không có mã lần giao, có hai lượt có thể phù hợp | Sự kiện được giữ chờ xác minh; không tự gắn vào `LG-02`, không đổi đã giao thành thất bại |
| AC-06 | Nhận thất bại và thành công cho cùng một lần giao, cùng kiện | Có xung đột kết quả để kiểm tra POD và nguồn; không xử lý như thất bại lịch sử bình thường |
| AC-07 | Sau AC-01, kiểm tra COD | Đã thu vẫn là 480.000 đồng; còn phải thu là 0 đồng; tình trạng nộp và đối soát theo chứng từ thực tế |
| AC-08 | Bảng kê nộp chỉ có 470.000 đồng trong khi chứng từ thu là 480.000 đồng | Có lệch 10.000 đồng cần đối soát; không đổi kết quả giao để bù tiền |
| AC-09 | Biến thể hai kiện: lần sau chỉ giao `K-A`, nhận thất bại cũ cho cả hai | `K-A` giữ đã giao, `K-B` theo hiện trạng riêng, đơn thể hiện giao một phần và COD còn lại 400.000 đồng |
| AC-10 | Mốc trên thiết bị lệch so với chuỗi bàn giao; mã lần giao vẫn xác định được | Không đảo quan hệ hai lần giao chỉ vì đồng hồ; ghi nhận bất nhất thời gian để kiểm tra nếu cần |
| AC-11 | Đối chiếu thông báo và báo cáo sau AC-01 | Không báo mới rằng kiện hiện tại thất bại; báo cáo lịch sử phản ánh đúng lần giao, có giải thích dữ liệu đến muộn theo chính sách chốt số |
| AC-12 | Tra cứu sau xử lý hoặc sau điều chỉnh có duyệt | Thấy được thông tin gốc, kết quả kiểm tra, lý do giữ hoặc sửa và người phê duyệt nếu có |

Một kiểm tra bổ sung hữu ích là cho cùng tập dữ kiện hợp lệ đến theo hai thứ tự nhận khác nhau: thất bại cũ đến trước thành công mới và thất bại cũ đến sau thành công mới. Sau khi đã nhận và xử lý đầy đủ, lịch sử các lần giao và kết quả hiện tại phải giống nhau. Thông tin về độ trễ tiếp nhận vẫn được giữ đúng thực tế của từng lượt kiểm tra. Nếu dùng bộ dữ liệu thử, chỉ mô phỏng các tình huống mất kết nối trong môi trường kiểm thử được phép.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy thất bại nhận lúc 15:20 làm trạng thái hiện tại | Nhầm thứ tự nhận với thứ tự thực hiện; kiện đã giao bị đưa vào kế hoạch giao lại | Sai: bản tin cuối quyết định. Đúng: gắn thất bại vào `LG-01`, giữ đã giao theo `LG-02` có POD hợp lệ |
| Xóa thất bại cũ vì kiện đã giao | Đồng nhất lịch sử với hiện tại; mất lý do giao lại và bằng chứng đánh giá chất lượng | Lưu kết quả của `LG-01` cùng hai mốc thời gian, nhưng không cho nó tạo hành động vật lý mới |
| Gán kết quả thiếu mã lần giao vào lượt đang mở hoặc lượt mới nhất | Không đối chiếu phân công, bàn giao; tạo xung đột sai ở `LG-02` | Giữ thông tin chờ kiểm tra và yêu cầu điều phối xác nhận liên kết trước khi công nhận kết quả cho một lượt |
| Đếm mỗi lần thiết bị đồng bộ lại là thêm một thất bại | Nhầm số lần tiếp nhận với số lượt thực hiện; báo cáo thất bại và nhiệm vụ bị nhân đôi | Đối chiếu định danh tại nguồn và nội dung; cùng ghi nhận chỉ tính một lần, khác nội dung chuyển ngoại lệ |
| Coi mọi thành công luôn thắng, kể cả hai kết quả trái nhau trong cùng lần giao | Bỏ qua phạm vi và điều kiện công nhận POD; che một hồ sơ chưa được giải quyết | Phân biệt hai lần giao với cùng một lần giao; trường hợp cùng lượt phải kiểm tra POD, nguồn ghi nhận và thẩm quyền điều chỉnh |
| Đổi số COD đã thu về 0 vì lần trước khai không thu | Gộp kết quả giao với sổ thu hộ; làm mất khoản Bình đã thu và đòi người nhận trả lần nữa | Giữ chứng từ 480.000 đồng của `LG-02`; khoản không thu của `LG-01` không sinh bút toán âm |
| Gán đã giao cho cả đơn khi chỉ một kiện có POD | Tổng hợp trước khi xác định phạm vi; bỏ sót kiện còn ở điểm giao và số tiền còn phải thu | Tính theo từng kiện rồi tổng hợp; ở biến thể `DH-630`, giữ giao một phần và còn thu 400.000 đồng |

## Bài thực hành

Mỗi bài dưới đây là một tình huống giả định độc lập. Không cộng tiền, số lần giao hoặc kết quả giữa các bài.

### Bài 1. Dựng lại lịch sử và trạng thái hiện tại

Một tình huống giả định độc lập có đơn `DH-810`, kiện `K-810`, vận đơn `VD-810`, phải thu hộ 620.000 đồng. Không giao một phần.

- `LGA` do nhân viên Mai thực hiện. Thất bại lúc 09:40 vì người nhận vắng mặt; không thu tiền; thiết bị mất mạng.
- Điểm giao có xác nhận nhận lại kiện lúc 10:30. `LGB` được mở hợp lệ sau đó, có quét bàn giao kiện cho nhân viên Nam lúc 11:20.
- `LGB` giao thành công lúc 13:10. POD và chứng từ thu 620.000 đồng đã được chấp nhận lúc 13:12. Chưa có chứng từ nhân viên nộp tiền.
- Lúc 16:00, hệ thống nhận thất bại của `LGA` có đủ mã liên kết. Lúc 16:02, nhận lại đúng sự kiện đó một lần nữa.

Hãy xác định:

1. Kết quả của từng lần giao và trạng thái hiện tại của kiện lúc 16:03.
2. Số lần giao thất bại được ghi nhận từ dữ kiện trên.
3. Phải thu, đã thu, còn phải thu và điều chưa thể kết luận về COD.
4. Ba hành động hệ thống không được phát sinh từ sự kiện lúc 16:00.
5. Nếu bản tin lúc 16:00 thiếu mã lần giao và không đủ căn cứ liên kết, quyết định nào phải hoãn? Có được hạ trạng thái đã giao không?

### Bài 2. Phân loại các thông tin còn thiếu hoặc được gửi lại

Đơn `DH-820`, vận đơn `VD-820` chỉ có kiện `K-820`. Lượt `T-1` đã kết thúc và bàn giao về điểm giao; lượt `T-2` giao thành công với POD được chấp nhận. COD phải thu và đã thu có chứng từ ở `T-2` đều là 250.000 đồng. Định danh ghi nhận được đối chiếu trong phạm vi nguồn thiết bị.

| Thông tin nhận theo thứ tự | Dữ kiện |
|---|---|
| R1 | Nguồn máy A, mã `E-820-1`, kiện `K-820`, lượt `T-1`, thất bại do người nhận vắng; nội dung phù hợp bàn giao |
| R2 | Cùng nguồn máy A, cùng mã và toàn bộ nội dung nghiệp vụ của R1 |
| R3 | Nguồn máy B, mã `E-820-2`, kiện `K-820`, thất bại nhưng thiếu mã lượt; không có thêm chứng cứ đủ để liên kết |

**Đầu ra cần nộp:** bảng ba dòng ghi cách xử lý R1/R2/R3, số kết quả thất bại đã được công nhận cho một lượt cụ thể, trạng thái kiện và COD còn phải thu. Nêu một đầu mối cùng hai loại hồ sơ phải tra để giải quyết R3; không đoán lượt của R3 từ thời điểm nhận.

### Bài 3. Hai kết quả trái nhau trong cùng lần giao

Đơn `DH-830`, vận đơn `VD-830` có một kiện `K-830`, COD 360.000 đồng. Lượt cũ `U-1` kết thúc bằng bàn giao về điểm giao. Lượt `U-2` có POD và chứng từ thu 360.000 đồng đã được công nhận; bảng kê xác nhận nhân viên mới nộp 350.000 đồng. Sau đó nhận một ghi nhận thất bại mang mã lượt `U-2`, cùng kiện và nguồn được phân công, với lý do người nhận vắng; đây không phải bản gửi lại của sự kiện đã có. Chưa có quyết định điều chỉnh POD, không có khoản khấu trừ được duyệt.

**Đầu ra cần nộp:** một hồ sơ ngoại lệ ngắn gồm phạm vi xung đột, kết quả đang giữ, bằng chứng cần xem, bộ phận xử lý, số tiền lệch và điều kiện được đóng hồ sơ. Viết hai tiêu chí Given–When–Then: một cho xung đột kết quả, một cho lệch tiền. Giải thích vì sao không xử lý giống thất bại của lượt cũ `U-1`.

### Bài 4. Thiết kế nghiệm thu cho giao một phần

Đơn `DH-840`, vận đơn `VD-840` gồm `K-840-A` và `K-840-B`. Hợp đồng cho phép giao từng kiện, COD phân bổ sẵn lần lượt 300.000 đồng và 450.000 đồng; không có phí hay khấu trừ khác. Lượt `V-1` giao không thành công cho cả hai kiện, không thu tiền và đã bàn giao về điểm giao. Lượt `V-2` sau đó chỉ giao `K-840-A`, có POD và chứng từ thu 300.000 đồng được chấp nhận. `K-840-B` vẫn ở điểm giao, đã có nhiệm vụ hợp lệ đang mở; chưa có khoản thu cho kiện B và chưa có chứng từ nhân viên nộp tiền. Thiết bị của lượt `V-1` kết nối lại, gửi kết quả cũ có đủ mã lượt và phạm vi hai kiện, rồi gửi lại đúng ghi nhận đó.

**Đầu ra cần nộp:** bảng hiện trạng của từng kiện, đơn và COD; ít nhất bốn tiêu chí nghiệm thu bao phủ lịch sử theo kiện, lần nhận lại, nhiệm vụ của B và số tiền. Nêu cách thể hiện trên thông báo cho chủ hàng để không làm họ hiểu cả đơn đã thất bại hoặc đã giao đủ.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1 đến Bài 4</summary>

**Bài 1.**

1. `LGA` thất bại; `LGB` thành công. Kiện vẫn đã giao theo `LGB`. Hồ sơ `LGA` thể hiện xảy ra 09:40, nhận 16:00; lần nhận lại không tạo một kết quả mới.
2. Có **một lần giao thất bại**, không phải hai. Hai lần tiếp nhận thông tin không phải hai lần thực hiện giao hàng.
3. Phải thu 620.000 đồng; đã thu hợp lệ 620.000 đồng; còn phải thu từ người nhận 0 đồng. Chưa thể kết luận nhân viên đã nộp tiền hoặc đối soát hoàn tất. Không có chứng từ nộp chưa đủ để kết luận tiền bị thiếu hay đã quá hạn.
4. Không mở lần giao tiếp theo, không tạo yêu cầu hoàn và không tạo nhập kho vật lý mới. Các hành động khác như gửi thông báo thất bại hiện tại hoặc xóa khoản thu cũng không được phép phát sinh từ thất bại lịch sử.
5. Phải hoãn việc công nhận liên kết của sự kiện đó với một lần giao cụ thể. Lưu thông tin nhận được và chuyển xác minh. Không được đổi kiện đã giao thành thất bại chỉ vì bản tin đến muộn đang thiếu liên kết.

**Bài 2.**

| Thông tin | Xử lý và lý do |
|---|---|
| R1 | Công nhận một thất bại lịch sử ở `T-1` vì đủ liên kết và phù hợp bàn giao; không phủ định POD của `T-2` |
| R2 | Ghi nhận tiếp nhận lại, không thêm kết quả hoặc hành động vì cùng nguồn, định danh và nội dung R1 |
| R3 | Giữ chờ xác minh liên kết, chưa tính là một kết quả thất bại của lượt cụ thể vì chưa biết thuộc lượt nào |

Đã công nhận **một** kết quả thất bại lịch sử; kiện vẫn đã giao theo `T-2`, COD còn phải thu từ người nhận bằng 250.000 − 250.000 = **0 đồng**. Điều phối tra hồ sơ phân công và nhật ký bàn giao/quét mã của các lượt; việc đó nhằm xác định đúng trách nhiệm, không tự tạo thêm lượt để chứa R3. Không suy rằng nhân viên đã nộp tiền khi đề chưa cho chứng từ nộp.

**Bài 3.** Xung đột nằm ở `K-830` và chính lượt `U-2`, không phải lịch sử của `U-1`. Giữ kết quả đã giao đã được công nhận và gắn cảnh báo đang xác minh, không tuyên bố xung đột đã hết. Người có thẩm quyền kiểm tra POD, nguồn kết quả thất bại, phân công và bàn giao; điều phối/chăm sóc khách hàng xử lý phần giao, đối soát xử lý chứng từ tiền. Chênh tiền là 360.000 − 350.000 = **10.000 đồng**; không phải còn đòi người nhận 10.000 đồng vì chứng từ đã xác nhận thu đủ.

- **Given** POD thành công của `U-2` đã được chấp nhận, **When** nhận thất bại cho cùng kiện và `U-2`, **Then** mở ngoại lệ có tham chiếu cả hai kết quả, không tự hạ trạng thái, không sinh giao lại hoặc hoàn trong khi chờ xử lý.
- **Given** đã thu 360.000 đồng, bảng kê nộp 350.000 đồng và chưa có khoản khấu trừ hợp lệ, **When** đối chiếu COD, **Then** hiển thị lệch 10.000 đồng cần xử lý, tách khỏi xung đột POD và không tự đóng đối soát.

Chỉ đóng phần xung đột khi có kết luận và phê duyệt hợp lệ, ghi lý do cùng tác động cần sửa; chỉ đóng phần lệch tiền khi đã có chứng từ hoặc điều chỉnh được duyệt giải thích đủ số lệch. Đóng một phần không mặc nhiên đóng phần còn lại. Quy tắc giữ thành công của lượt sau trước thất bại lượt cũ không giải quyết được hai kết quả trái nhau trong cùng `U-2`.

**Bài 4.**

| Phạm vi | Kết quả sau cả hai lần tiếp nhận ghi nhận cũ |
|---|---|
| `K-840-A` | Đã giao theo `V-2`; giữ thất bại lịch sử của `V-1` |
| `K-840-B` | Vẫn ở điểm giao và theo nhiệm vụ hiện hành; giữ thất bại lịch sử của `V-1` |
| `DH-840`, `VD-840` | Giao một phần, không phải toàn bộ đã giao hoặc toàn bộ thất bại |
| COD | Phải thu 750.000 đồng; đã thu hợp lệ 300.000 đồng; còn thu người nhận 450.000 đồng; chưa kết luận đã nộp hoặc đối soát xong |

Bốn tiêu chí có thể dùng: (1) Khi nhận kết quả `V-1`, mỗi kiện có đúng một kết quả thất bại ở lượt đó, A giữ đã giao theo `V-2`. (2) Khi nhận lại đúng ghi nhận, số kết quả của `V-1` không tăng ở cả A và B, không phát sinh thêm chứng từ tiền. (3) B giữ nhiệm vụ hợp lệ đang mở, không tạo trùng nhiệm vụ hay phiếu nhập kho do thông tin cũ. (4) COD còn phải thu đúng 450.000 đồng theo phân bổ đã thỏa thuận, không chia đều 750.000 đồng cho hai kiện và không xóa 300.000 đồng đã thu. Mỗi tiêu chí phải kiểm tra được cả màn hình lẫn danh sách nhiệm vụ/chứng từ liên quan.

Thông báo phù hợp: “Đã giao kiện A; kiện B đang ở điểm giao theo nhiệm vụ hiện hành. Lịch sử lượt V-1 được bổ sung, không thay đổi kết quả hiện tại.” Không gửi một thông báo thất bại mới cho cả đơn chỉ vì thiết bị vừa kết nối lại, vì đó không phải diễn biến vật lý mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một thất bại đến muộn có thể hợp lệ về lịch sử nhưng không có quyền đổi trạng thái hiện tại?
2. Thời điểm xảy ra, thời điểm nhận và thời điểm phê duyệt điều chỉnh trả lời ba câu hỏi khác nhau nào?
3. Một POD hợp lệ của một kiện có đủ để kết luận cả đơn nhiều kiện đã giao và COD đã đối soát xong không?
4. Cùng mã sự kiện nhưng nội dung khác có được xem là một lần gửi lại thông thường không? Vì sao?
5. Tại sao chỉ kiểm tra trạng thái hiển thị là chưa đủ để nghiệm thu việc tiếp nhận thất bại lịch sử?
6. Nếu thành công của lần giao sau chưa được công nhận vì POD còn thiếu, có được áp dụng ngay quy tắc “giữ đã giao” không?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra</summary>

1. Vì kết quả gắn với một lượt thực hiện cụ thể. Thất bại ở lượt cũ bổ sung chất lượng lịch sử, trong khi thành công hợp lệ ở lượt sau của cùng kiện vẫn là căn cứ của hiện trạng; hai kết quả không tự mâu thuẫn.
2. Thời điểm xảy ra cho biết việc được ghi nhận đã diễn ra khi nào; thời điểm nhận cho biết hệ thống biết tin khi nào; thời điểm phê duyệt cho biết khi nào quyết định điều chỉnh được công nhận. Không dùng một mốc thay cho cả ba vì sẽ mất khả năng giải thích độ trễ và trách nhiệm.
3. Không. POD chỉ có hiệu lực trong phạm vi kiện được xác nhận; đơn cần tổng hợp đủ phạm vi theo quy tắc giao một phần, còn COD cần chứng từ thu, nộp và đối chiếu bảng kê riêng.
4. Không. Khác nội dung có thể là ghi sai hoặc yêu cầu điều chỉnh chưa rõ; phải giữ dấu vết và xác minh, thay vì tự chọn bản mới hoặc âm thầm bỏ bản khác đi.
5. Vì một cập nhật lịch sử vẫn có thể sinh nhiệm vụ giao lại, hoàn hàng, nhập kho hoặc thông báo sai dù ô trạng thái còn đúng. Nghiệm thu phải quan sát cả các tác động không được phép phát sinh.
6. Không. Bản tin thành công chưa đủ điều kiện không chứng minh đã giao hợp lệ; giữ hồ sơ chờ kiểm tra và xác định hiện trạng theo bằng chứng đang được công nhận, không nâng trạng thái chỉ để chống thất bại cũ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết quả đã được đối chiếu đúng kiện, vận đơn và mã lần giao; trường hợp thiếu liên kết có danh sách chờ xác minh riêng.
- [ ] Hồ sơ giữ nguyên thời điểm xảy ra, thời điểm nhận và quyết định điều chỉnh nếu có; không dùng mốc nhận thay mốc xảy ra.
- [ ] Thất bại hợp lệ của lượt cũ vẫn tra được cùng lý do và trách nhiệm, kể cả khi lượt sau đã thành công.
- [ ] Thành công hợp lệ của lượt sau trên cùng kiện không bị hạ bởi thất bại cũ; trường hợp POD chưa được công nhận không bị nâng thành đã giao chắc chắn.
- [ ] Cùng ghi nhận gửi lại không tăng số thất bại, số lần giao hoặc số chứng từ; cùng định danh khác nội dung được chuyển kiểm tra.
- [ ] Hai kết quả trái nhau trong cùng lượt có hồ sơ xung đột, bằng chứng, đầu mối và điều kiện phê duyệt rõ ràng.
- [ ] Không có nhiệm vụ giao lại, yêu cầu hoàn, phiếu nhập kho hoặc thông báo thất bại hiện tại mới chỉ do bổ sung lịch sử.
- [ ] Chuỗi quét mã và bàn giao không bị viết lại; thiếu chứng từ trách nhiệm được tách khỏi kết quả POD đã công nhận.
- [ ] Giao một phần được kiểm tra theo từng kiện, tổng hợp đúng cho đơn/vận đơn và không tạo trùng nhiệm vụ của kiện chưa giao.
- [ ] COD đã thu, còn phải thu, đã nộp và chênh lệch được kiểm tra bằng chứng từ và bảng kê, không suy từ nhãn giao hàng.
- [ ] Hai thứ tự tiếp nhận của cùng tập dữ kiện hợp lệ cho cùng lịch sử nghiệp vụ và hiện trạng sau khi xử lý đầy đủ; nhật ký tiếp nhận vẫn đúng thực tế từng trường hợp.
- [ ] Báo cáo lịch sử theo ngày xảy ra hoặc ngày nhận đã được ghi rõ; bổ sung sau chốt có dấu giải thích theo chính sách doanh nghiệp.

## Kết luận

Một thất bại đến muộn có thể là lịch sử đúng nhưng không còn là kết quả hiện tại. BA cần chốt được ba lớp riêng: **kết quả của từng lần giao, trạng thái của từng kiện và nghĩa vụ COD**. Dùng mã lần giao cùng nhật ký quét mã, chuỗi bàn giao, POD và bảng kê tiền để xác định tác động; không để thứ tự nhận thông báo quyết định lại diễn biến đã xảy ra. Khi thiếu hoặc xung đột bằng chứng, giữ dấu vết và xử lý ngoại lệ đúng thẩm quyền thay vì tự suy đoán hoặc âm thầm ghi đè.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard 2.0](https://ref.gs1.org/standards/epcis/). Tra phần EPCISEvent về `eventTime`, `recordTime` và nhận diện sự kiện để đối chiếu hai trục thời gian trong hồ sơ truy vết; thời điểm được kho dữ liệu ghi nhận không thay thế diễn biến thực tế.
2. [GS1 — Core Business Vocabulary Standard 2.0](https://ref.gs1.org/standards/cbv/). Tra khái niệm bước nghiệp vụ (`bizStep`) và trạng thái nghiệp vụ (`disposition`) để thống nhất nghĩa của quét nhận, bàn giao và kết quả, tránh dùng một nhãn cho nhiều loại thông tin.
3. [CNCF CloudEvents — Core Specification 1.0](https://github.com/cloudevents/spec/blob/v1.0/spec.md). Tra thuộc tính `source`, `id` và quy định nhận diện sự kiện gửi lại để thảo luận yêu cầu không tính lặp một ghi nhận khi thiết bị có mạng trở lại.

Các nguồn trên hỗ trợ mô hình và ngữ nghĩa dữ liệu sự kiện. Quy tắc công nhận POD, phân biệt lần giao, phân bổ COD và thẩm quyền điều chỉnh trong bài là quy tắc nghiệp vụ của các tình huống giả định, không phải quy định bắt buộc do các chuẩn này đặt ra.
