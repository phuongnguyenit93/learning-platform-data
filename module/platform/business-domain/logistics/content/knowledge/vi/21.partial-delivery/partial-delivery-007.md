# Theo dõi lần giao tiếp theo cho phần hàng chưa hoàn tất

> **Trọng tâm bài học:** Xác định đúng phần hàng còn trách nhiệm giao và nối phần đó với lần giao tiếp theo, người giữ hàng, bằng chứng bàn giao và số COD được phép thu. **Nguyên tắc cốt lõi:** Chỉ xuất phần hàng đủ điều kiện cho một nhiệm vụ có hiệu lực; không dùng việc tạo lần giao mới để nhân đôi nghĩa vụ giao, khoản thu hoặc xóa lịch sử lần trước.

## Mục tiêu học tập

- Phân biệt phần hàng chưa giao, phần còn trách nhiệm xử lý và phần đủ điều kiện giao tiếp bằng mã kiện, số lượng và bằng chứng.
- Thiết kế vòng đời yêu cầu còn lại và lần giao mới với điều kiện xuất hàng, người chịu trách nhiệm và phiên bản nhiệm vụ rõ ràng.
- Tính COD còn được thu theo phạm vi từng lần giao, tách khoản khách đã trả khỏi khoản người giao chưa nộp.
- Xử lý quét trùng, POD đến muộn và thay đổi nhiệm vụ khi thiết bị ngoại tuyến mà không ghi đè lịch sử.
- Kiểm chứng luồng giao tiếp bằng tiêu chí nghiệm thu đối chiếu đồng thời hàng, lần giao, bàn giao và bảng kê COD.

Sau một lần giao một phần, công việc không dừng ở việc gắn nhãn “giao chưa đủ”. Đơn vị vận chuyển phải biết chính xác phần nào còn trách nhiệm giao, phần đó đang do ai giữ, khi nào đủ điều kiện đi tiếp và lần giao mới được phép thu bao nhiêu tiền. Nếu chỉ sao chép vận đơn sang một chuyến giao khác, kho có thể xuất lại kiện đã giao, người giao thu trùng COD hoặc bộ phận chăm sóc khách hứa lịch khi hàng chưa về điểm khai thác.

Bài học này tập trung vào việc nối tiếp quá trình giao nhận: từ kết quả của lần giao trước đến việc chuẩn bị, thực hiện và đóng lần giao tiếp theo cho phần hàng còn lại. Các mã, số tiền, thời điểm và quy định vận hành trong ví dụ đều là giả định học tập, không phải quy định chung của mọi doanh nghiệp vận chuyển.

## 1. Xác định đúng thứ đang được theo dõi

### 1.1. Không đồng nhất đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Vai trò trong việc giao tiếp | Điều không được suy ra tự động |
|---|---|---|
| Đơn hàng | Phản ánh hàng khách đặt và phạm vi nghĩa vụ thương mại | Một đơn chưa hoàn tất không có nghĩa tất cả hàng của đơn đều phải giao lại |
| Kiện hàng | Đơn vị đóng gói vật lý được quét mã, lưu kho và bàn giao | Một kiện xuất kho chưa có nghĩa người nhận đã nhận hàng |
| Vận đơn | Hồ sơ vận chuyển liên kết hàng, địa chỉ, dịch vụ và các mốc xử lý | Một vận đơn có nhiều lần giao không có nghĩa có nhiều khoản COD gốc |
| Lần giao | Một đợt thực hiện giao nhận có mã riêng, phạm vi hàng, người phụ trách và kết quả | Lần giao thất bại không tự làm toàn bộ vận đơn thất bại cuối cùng |
| Kế hoạch hẹn giao | Thời gian dự kiến hoặc đã xác nhận để giao phần còn lại | Thay đổi giờ hẹn chưa chắc là một lần giao mới đã thực hiện |

Trong một doanh nghiệp, một vận đơn có thể gồm một hoặc nhiều kiện; ở doanh nghiệp khác, mỗi kiện có một vận đơn riêng và các vận đơn được nhóm theo đơn hàng. BA phải ghi rõ mô hình đang dùng. Quy tắc nghiệp vụ nên bám vào định danh kiện hoặc dòng hàng, không chỉ vào nhãn trạng thái ở cấp vận đơn.

Bài này giả định một vận đơn có thể liên kết nhiều kiện. Mỗi lần giao có mã độc lập, không ghi đè lần giao cũ. Nếu doanh nghiệp bắt buộc phát hành vận đơn mới cho phần còn lại, phải giữ liên kết vận đơn gốc, vận đơn kế tiếp và phần hàng được chuyển trách nhiệm; không nhân bản nghĩa vụ giao hoặc COD.

### 1.2. Phạm vi còn lại là một tập hàng, không phải một con số mơ hồ

Một câu như “còn 2 kiện” chưa đủ để tạo nhiệm vụ. Cần có:

- Mã kiện hoặc dòng hàng và số lượng được phép giao tiếp.
- Lần giao tạo ra phần tồn này và kết quả đã được xác nhận.
- Trạng thái vật lý, vị trí và người đang giữ hàng.
- Hướng xử lý hiện tại: giao tiếp, chờ chỉ dẫn, kiểm tra, hoàn hoặc điều tra.
- Phần COD còn phải thu và cơ sở phân bổ cho hàng đó.
- Điều kiện đi tiếp, hạn xử lý và người chịu trách nhiệm.

Nếu chỉ giao nguyên kiện, kiện là đơn vị kiểm soát nhỏ nhất. Nếu được mở kiện để giao một phần số lượng, phải ghi nhận số lượng ở cấp dòng hàng, kiểm đếm phần còn lại, đóng gói lại và giữ liên kết kiện cũ với kiện mới. Không dùng cùng một mã kiện với hai số lượng khác nhau mà không có sự kiện thay đổi đóng gói.

## 2. Lập số dư nghĩa vụ giao trước khi lập lần giao mới

### 2.1. Phân biệt hàng chưa giao với hàng đủ điều kiện giao tiếp

Có ít nhất ba tập cần tách riêng:

1. **Hàng chưa giao thành công:** chưa có kết quả nhận hàng hợp lệ.
2. **Hàng còn trong trách nhiệm xử lý:** chưa giao và chưa kết thúc bằng một hướng xử lý hợp lệ khác.
3. **Hàng đủ điều kiện giao tiếp:** còn trách nhiệm giao, đã xác định được hàng và đáp ứng đủ điều kiện tác nghiệp.

Kiện đang chờ điều tra thất lạc thuộc nhóm chưa giao, nhưng không được đưa vào tuyến giao tiếp. Kiện đã được duyệt hoàn vẫn chưa giao cho người nhận, nhưng phải theo luồng hoàn thay vì tự động tái giao. Việc phê duyệt hoàn chưa chứng minh hàng đã được bàn giao trả lại cho chủ hàng.

Với một đơn vị hàng xác định, có thể đối chiếu số lượng như sau:

```text
Số lượng nhận trách nhiệm ban đầu
= Đã giao thành công hợp lệ
+ Đã kết thúc trách nhiệm bằng xử lý khác hợp lệ
+ Còn phải xử lý
```

“Xử lý khác hợp lệ” phải được doanh nghiệp định nghĩa, chẳng hạn đã hoàn trả và có bằng chứng bàn giao, hoặc đã kết thúc hồ sơ bồi hoàn theo phê duyệt. Không đưa hàng chỉ mới “chờ hoàn” vào nhóm đã kết thúc trách nhiệm.

Trong nhóm còn phải xử lý, tại một thời điểm phải xác định được hướng xử lý chính, ví dụ giao tiếp, chờ xác minh, kiểm tra hư hỏng hoặc đang hoàn. Các nhãn phụ như “quá hạn” và “lệch COD” có thể cùng tồn tại, nhưng không được khiến cùng một kiện đồng thời xuất cho cả giao tiếp và hoàn.

### 2.2. Điều kiện mở phần hàng sang lần giao tiếp theo

Một phần hàng chỉ nên được đưa vào danh sách sẵn sàng khi:

- Kết quả lần trước đã đủ căn cứ để xác định đây là phần chưa được nhận.
- Không có bằng chứng giao thành công đang mâu thuẫn hoặc chờ xác minh.
- Mã kiện, số lượng và tình trạng hàng đã được kiểm soát.
- Vị trí và người giữ hàng được xác định; nếu cần quay về kho thì đã nhận lại hoặc có kế hoạch bàn giao rõ ràng trước khi xuất.
- Người nhận hoặc bên có thẩm quyền đã cung cấp chỉ dẫn phù hợp với chính sách dịch vụ.
- Địa chỉ, vùng phục vụ và thời gian giao có thể đáp ứng.
- Chưa bị khóa do yêu cầu hoàn, nghi thất lạc, hư hỏng hoặc tranh chấp cần xử lý trước.
- Chưa được giữ chỗ cho một nhiệm vụ giao đang hoạt động khác.
- Số tiền được phép thu ở lần tiếp theo đã được xác định, kể cả khi số đó bằng không.

Tạo yêu cầu theo dõi sớm là hữu ích, nhưng yêu cầu “chờ nhận lại hàng” không được hiển thị như nhiệm vụ đã sẵn sàng xuất kho. Tách hai trạng thái này giúp điều phối chuẩn bị tuyến mà không hứa chắc khi chưa có hàng.

## 3. Thiết kế vòng đời riêng cho lần giao tiếp theo

### 3.1. Từ kết quả lần trước đến lần giao mới

Một luồng tham chiếu có thể là:

```mermaid
flowchart TD
    A["Lần giao trước kết thúc"] --> B["Xác nhận phần chưa hoàn tất"]
    B --> C["Tạo yêu cầu theo dõi phần còn lại"]
    C --> D{"Đủ điều kiện lập kế hoạch?"}
    D -->|Chưa đủ| E["Chờ xác minh, nhận lại hoặc chỉ dẫn"]
    E -->|Có bằng chứng bổ sung| D
    D -->|Đủ| F["Đã lên lịch"]
    F --> G["Đã phân công và chốt phiên bản"]
    G --> H{"Đủ điều kiện xuất và không trùng nhiệm vụ?"}
    H -->|Không| E
    H -->|Có| I["Đã bàn giao đi giao"]
    I --> J["Ghi nhận kết quả và COD theo phạm vi"]
    J --> K{"Còn phần hàng phải xử lý?"}
    K -->|Không| L["Hoàn tất nghĩa vụ giao của phần hàng"]
    K -->|Có| M["Đánh giá hướng xử lý mới"]
    M -->|Tiếp tục giao| C
    M -->|Hoàn hoặc điều tra| N["Chuyển luồng và kiểm soát bàn giao"]
```

Đây là luồng của yêu cầu và lần giao, không phải một chuỗi trạng thái duy nhất áp cho mọi đối tượng. Tại cùng thời điểm, vận đơn có thể là “giao một phần”, lần giao mới là “đã lên lịch”, còn một kiện vẫn là “chờ kiểm tra tại kho”.

### 3.2. Khi nào tạo mã lần giao mới?

BA cần thống nhất mốc “một lần giao đã phát sinh” vì mốc này ảnh hưởng chỉ số, giới hạn số lần giao và phí dịch vụ.

| Tình huống | Cách xử lý cần làm rõ |
|---|---|
| Đổi giờ hẹn khi chưa xuất hàng | Sửa phiên bản kế hoạch, lưu lịch sử; không mặc nhiên tính thêm một lần giao thực hiện |
| Hủy phân công trước khi nhận hàng | Ghi nhận hủy nhiệm vụ; không ghi thành kết quả khách từ chối |
| Đã nhận hàng đi tuyến nhưng chưa đến điểm giao | Là một nhiệm vụ đã triển khai; có tính là lần giao tính phí hay không là quy tắc riêng |
| Đã thực hiện giao và có bằng chứng không thành công | Đóng kết quả lần đó, sau đó xem xét tạo lần tiếp theo |
| Gửi lại bản tin do thiết bị mất kết nối | Giữ nguyên sự kiện và mã lần giao; không tạo lần giao mới |

Có thể cấp mã nhiệm vụ ngay từ bước lên lịch, nhưng cần lưu riêng thời điểm triển khai và điều kiện được tính là lần giao hợp lệ. Không dùng số bản ghi nhiệm vụ thay cho số lần đã tiếp cận người nhận.

### 3.3. Không làm mất dấu phần hàng qua các lần giao

Mỗi lần giao phải chụp lại phạm vi được giao tại thời điểm phát hành nhiệm vụ:

- Danh sách kiện hoặc số lượng dòng hàng.
- Mã yêu cầu còn lại mà lần này xử lý.
- Địa chỉ, người liên hệ và khung giờ áp dụng.
- Người giao, đơn vị giao và điểm xuất hàng.
- Số tiền được phép thu theo từng phần hàng.
- Điều kiện giao một phần và điều kiện từ chối giao.
- Phiên bản dữ liệu cùng thời điểm chốt nhiệm vụ.

Nếu phát hiện thay đổi trước khi xuất, phát hành phiên bản mới và thu hồi bản cũ. Nếu hàng đã ra tuyến, cần có xác nhận người giao đã nhận thay đổi; chỉ đổi dữ liệu ở màn hình điều phối chưa đủ để ngăn thao tác theo bản cũ trên thiết bị ngoại tuyến.

## 4. Theo dõi đồng thời lịch hẹn và trách nhiệm giữ hàng

### 4.1. Hai dòng thời gian không được nhập làm một

**Dòng kế hoạch** trả lời: dự kiến giao khi nào, ai đồng ý, có thay đổi gì?

**Dòng bàn giao** trả lời: kiện ở đâu, ai đang giữ, đã kiểm đếm và xác nhận ra sao?

Ví dụ, người nhận đồng ý giao sáng ngày mai không chứng minh kho đã nhận lại đủ hàng hôm nay. Ngược lại, quét nhập lại kho không chứng minh khách đã đồng ý nhận lại trong khung giờ dự kiến.

| Điểm kiểm soát | Bằng chứng tối thiểu theo thiết kế nghiệp vụ | Ngoại lệ cần theo dõi |
|---|---|---|
| Người giao khai báo phần chưa giao | Kết quả lần giao, mã kiện, lý do và thời điểm | Thiếu mã kiện hoặc kết quả chung chung |
| Bàn giao về kho | Nhật ký quét nhận, đối chiếu bảng kê, người giao và người nhận bàn giao | Bảng kê có nhưng thiếu kiện thực tế |
| Giữ hàng để giao tiếp | Vị trí lưu, tình trạng và hướng xử lý | Hàng lẫn luồng hoàn hoặc hư hỏng |
| Xuất cho lần giao mới | Danh sách đã chốt, quét xuất, xác nhận nhận trách nhiệm | Thiếu kiện, quét nhầm hoặc quét trùng |
| Nhận hàng tại địa chỉ giao | POD theo phạm vi hàng nhận và kết quả từng phần | POD chỉ ghi vận đơn, không rõ khách nhận những kiện nào |

POD là bằng chứng giao hàng, ví dụ xác nhận điện tử, chữ ký hoặc ảnh theo chính sách doanh nghiệp. Nó phải xác định được phạm vi hàng người nhận đã nhận. Một ảnh chung của địa điểm không tự đủ để suy ra tất cả kiện trong vận đơn đã giao.

### 4.2. Có nhất thiết phải đưa hàng về kho không?

Không nên thiết kế mặc định “mọi lần giao tiếp đều phải qua nhập lại kho”. Một số dịch vụ cho phép người giao giữ hàng qua đêm hoặc chuyển trực tiếp sang người giao khác. Khi đó vẫn cần:

- Quy định người chịu trách nhiệm bảo quản và thời hạn giữ.
- Bảng kê hàng đang giữ, tình trạng và vị trí quản lý.
- Bằng chứng bàn giao nếu đổi người giữ.
- Kiểm soát tiền COD đã thu độc lập với phần hàng chưa giao.
- Điều kiện cho phép xuất hiện trên tuyến tiếp theo.

Nếu chính sách yêu cầu phải quay về kho thì hệ thống phải chặn xuất lần mới khi chưa nhận lại. Không được bỏ qua mốc này chỉ vì cần đạt lịch hẹn.

### 4.3. Trách nhiệm xử lý không chỉ thuộc người giao

- **Điều phối:** chốt tuyến, người giao, năng lực phục vụ và tránh phân công trùng.
- **Kho:** đối chiếu nhận lại, bảo quản, xử lý thiếu thừa và xuất đúng phạm vi.
- **Chăm sóc khách hàng:** xác nhận chỉ dẫn, ghi nhận người cung cấp chỉ dẫn và thông báo thay đổi khi được phép.
- **Người giao:** nhận đúng kiện, thực hiện theo phiên bản nhiệm vụ còn hiệu lực, ghi nhận kết quả và COD thực tế.
- **Bộ phận đối soát:** kiểm tra khoản đã thu, khoản đã nộp và chênh lệch; không sửa kết quả giao hàng để làm khớp tiền.
- **Người phụ trách ngoại lệ:** quyết định với bằng chứng đến muộn, hư hỏng hoặc tranh chấp theo thẩm quyền.

Mỗi phần tồn nên có một người hoặc nhóm chủ trì bước tiếp theo, một hạn xử lý và một hành động cụ thể. “Đang xử lý” không đủ để biết ai cần làm gì.

## 5. Giữ COD nhất quán qua nhiều lần giao

### 5.1. Không thu lại khoản đã thu hợp lệ

Cần tách ít nhất ba đại lượng:

1. Tiền người nhận còn phải trả theo thỏa thuận hiện hành.
2. Tiền người giao đã thu từ người nhận.
3. Tiền người giao đã nộp và được đối soát xác nhận.

Nếu người giao đã thu nhưng chưa nộp, người nhận không vì thế phải trả lại ở lần giao sau. Chênh lệch giữa đã thu và đã nộp là vấn đề trách nhiệm tiền của người giao, không phải số dư COD khách cần trả.

Trước khi chia giao nhiều lần, cần có quy tắc phân bổ COD theo kiện hoặc phần hàng. Quy tắc phải xử lý giá hàng, giảm giá, phí thu cùng vận đơn và làm tròn, nếu có. Không chia đều số COD gốc cho số kiện khi giá trị các kiện khác nhau. Phí tái giao, nếu được phép thu, là khoản có căn cứ riêng; không tự thêm vào COD còn lại.

```text
COD còn được phép thu từ người nhận
= Tổng nghĩa vụ thu hiện hành
- Khoản đã thu hợp lệ từ người nhận
- Khoản đã thanh toán hợp lệ qua kênh khác mà nghĩa vụ thu chưa trừ
```

Công thức phải tránh khấu trừ một khoản hai lần. Hủy hàng, đổi giá, miễn giảm, hoàn tiền hoặc bù trừ chỉ được phản ánh bằng điều chỉnh có căn cứ, người phê duyệt và dấu vết riêng. Với thanh toán đang nghi trùng hoặc chưa xác minh, cần hiển thị trạng thái chờ đối soát thay vì tự cho rằng chắc chắn đã thu hoặc chắc chắn chưa thu.

### 5.2. Lần tiếp theo cần biết số tiền của phần nào

Mỗi nhiệm vụ nên thể hiện:

- COD gốc hoặc nghĩa vụ thu hiện hành ở cấp vận đơn để đối chiếu.
- Phần đã thu và phần còn lại.
- Số tiền tối đa được phép thu trong nhiệm vụ này.
- Quan hệ giữa số tiền và kiện hoặc dòng hàng được giao.
- Cách xử lý nếu người nhận chỉ nhận một phần trong phạm vi nhiệm vụ mới.
- Trạng thái xác minh nếu bằng chứng thanh toán và bảng kê chưa khớp.

Việc cho phép giao tiếp khi còn lệch tiền là một quyết định nghiệp vụ riêng. Có thể chặn thu tiền và cho giao nếu đã có xác nhận trả trước, hoặc giữ toàn bộ nhiệm vụ chờ xử lý. Không nên áp một cơ chế cho mọi dạng lệch COD mà không nêu rõ rủi ro và người có quyền mở khóa.

## 6. Ví dụ hoàn chỉnh: một vận đơn đi qua ba lần giao

### 6.1. Dữ kiện và chính sách giả định

Đơn hàng `DH-507` có 4 sản phẩm A và 3 sản phẩm B. Vận đơn `VD-507` gồm 4 kiện nguyên niêm phong. Trong tình huống này chỉ được giao nguyên kiện, được phép giao nhiều đợt, không có phí tái giao, không có giảm giá hoặc thanh toán trước. COD được phân bổ cố định:

| Kiện | Nội dung | Số lượng sản phẩm | COD phân bổ |
|---|---|---:|---:|
| K1 | 2 sản phẩm A | 2 | 240.000 đồng |
| K2 | 2 sản phẩm A | 2 | 240.000 đồng |
| K3 | 2 sản phẩm B | 2 | 300.000 đồng |
| K4 | 1 sản phẩm B | 1 | 150.000 đồng |
| **Tổng** | **4 A và 3 B** | **7** | **930.000 đồng** |

Giới hạn nghiệp vụ của ví dụ: mỗi kiện chỉ thuộc một nhiệm vụ giao đang hoạt động; phải nhập lại kho trước khi xuất cho lần sau; thời gian hẹn giao là khung giờ thỏa thuận trong ngày kế tiếp. Không suy ra các quy định này áp dụng cho dịch vụ khác.

### 6.2. Kết quả lần thứ nhất

Ngày D, lần giao `LG-01` có phạm vi K1, K2, K3, K4:

- Người nhận lấy K1 và K3, có POD chỉ rõ hai kiện này.
- Đã thu 540.000 đồng từ người nhận.
- Người nhận yêu cầu giao K2 và K4 vào ngày D+1; chỉ dẫn được lưu kèm nguồn và người xác nhận.
- K2 và K4 chưa được nhận; nhiệm vụ cũ kết thúc với kết quả giao một phần.

Sau khi kết quả được xác nhận:

| Chỉ tiêu | Giá trị |
|---|---|
| Đã giao | K1, K3; tổng 4 sản phẩm |
| Còn phải giao nếu không có điều chỉnh mới | K2, K4; tổng 3 sản phẩm |
| COD đã thu | 540.000 đồng |
| COD còn phải thu | 390.000 đồng |
| Trạng thái tổng hợp vận đơn | Giao một phần, còn phần chờ giao tiếp |

K2 được kho nhận lại lúc 17:10, K4 vẫn do người giao giữ đến 18:00 mới có xác nhận kho nhận. Trong khoảng đó có thể đặt kế hoạch dự kiến cho cả hai kiện, nhưng không được phát hành danh sách xuất đã xác nhận đủ hàng. Nếu chỉ dùng dấu quét K2 để đánh dấu toàn bộ vận đơn “đã về kho”, nhiệm vụ tiếp theo sẽ che giấu thiếu hụt K4.

Lúc 18:05, thiết bị gửi lại sự kiện xác nhận giao K3 do trước đó mất kết nối. Đây là bản gửi lại của cùng sự kiện, không phải một lần giao khác và không tạo thêm 300.000 đồng đã thu. COD đã thu vẫn là 540.000 đồng.

### 6.3. Lần thứ hai chỉ xử lý đúng phần còn lại

Sau khi K2 và K4 đủ điều kiện xuất, tạo `LG-02` cho ngày D+1 với:

- Phạm vi: K2 và K4, không có K1 hoặc K3.
- COD tối đa của nhiệm vụ: 390.000 đồng.
- Nguồn phát sinh: phần chưa hoàn tất của `LG-01`.
- Người giao, địa chỉ, khung giờ và phiên bản kế hoạch đã xác nhận.

Tại điểm giao, người nhận nhận K2 và trả 240.000 đồng; tiếp tục đề nghị lùi K4. Bằng chứng của `LG-02` phải ghi rõ K2 đã nhận, K4 chưa nhận. Sau khi xác nhận kết quả, `LG-02` kết thúc, nhưng vận đơn chưa hoàn tất:

| Chỉ tiêu | Sau LG-01 | Sau LG-02 |
|---|---:|---:|
| Số kiện đã giao lũy kế | 2 | 3 |
| Số sản phẩm đã giao lũy kế | 4 | 6 |
| COD đã thu lũy kế | 540.000 đồng | 780.000 đồng |
| Kiện còn phải giao | K2, K4 | K4 |
| COD còn phải thu | 390.000 đồng | 150.000 đồng |

Không giữ `LG-02` mở vô thời hạn chỉ để chờ K4 vào ngày khác. Việc đóng lần đã thực hiện giúp phân biệt rõ ai đã giữ hàng, ai đã thu tiền và phần nào sẽ chuyển sang nhiệm vụ mới.

### 6.4. Lần thứ ba và điều kiện kết thúc

Sau khi nhận lại K4, xác nhận lịch và kiểm tra điều kiện, `LG-03` chỉ mang K4, được phép thu 150.000 đồng. Khi K4 có POD hợp lệ và tiền được ghi nhận, số lượng đã giao là 7 sản phẩm, COD đã thu là 930.000 đồng, không còn phần hàng chờ giao tiếp.

Nếu người giao chưa nộp đủ 150.000 đồng của `LG-03`, không mở lại nghĩa vụ thu từ người nhận. Kết quả giao hàng có thể đã hoàn tất, trong khi đối soát tiền vẫn chưa hoàn tất. Hệ thống cần thể hiện hai trạng thái này riêng.

### 6.5. Sản phẩm phân tích đầu ra và lý do thiết kế

Bảng chốt dưới đây là đầu ra nghiệp vụ của toàn bộ ca, không phải ba nghĩa vụ vận chuyển độc lập. Các khoản thu là khoản thực thu hợp lệ của từng lần, không phải khoản người giao đã nộp về quỹ.

| Lần giao | Phạm vi phát hành | Kết quả có POD | Thu hợp lệ lần này | Phần còn lại sau khi xác nhận | Điều kiện nối sang bước sau |
|---|---|---|---:|---|---|
| LG-01 | K1, K2, K3, K4; 930.000 đồng tối đa | K1, K3 đã nhận; K2, K4 chưa nhận | 540.000 đồng | K2, K4; COD 390.000 đồng | Kho nhận lại từng kiện, chốt lịch D+1 và giữ chỗ độc quyền trước khi xuất LG-02 |
| LG-02 | K2, K4; 390.000 đồng tối đa | K2 đã nhận; K4 chưa nhận | 240.000 đồng | K4; COD 150.000 đồng | Đóng LG-02, nhận lại K4 và xác nhận lịch mới trước khi xuất LG-03 |
| LG-03 | K4; 150.000 đồng tối đa | K4 đã nhận | 150.000 đồng | Không còn hàng phải giao, COD khách còn trả bằng 0 | Đóng nghĩa vụ giao; tiếp tục đối soát khoản nộp nếu còn chênh lệch |

**Các quyết định thiết kế cần giải thích khi bàn giao đặc tả:**

1. **Phạm vi theo mã kiện và số lượng, không sao chép vận đơn:** LG-02 chỉ chứa K2, K4 vì K1, K3 đã có POD. Cách này ngăn xuất lại hàng đã giao và cho phép đối chiếu riêng số kiện với số sản phẩm.
2. **Mỗi lần giao có hồ sơ bất biến về phạm vi đã phát hành:** LG-02 kết thúc khi đã có kết quả thực hiện, dù còn K4. LG-03 liên kết phần tồn của LG-02 thay vì sửa LG-02 thành lần giao ngày khác, nhờ đó truy được ai nhận hàng và thu tiền ở từng lần.
3. **Điều kiện vật lý và lịch hẹn được kiểm tra riêng:** K2 về kho lúc 17:10 không đại diện cho K4. Cho phép lập lịch dự kiến nhưng chặn xuất khi K4 chưa được kiểm nhận giúp điều phối chuẩn bị tuyến mà không tạo xác nhận đủ hàng giả.
4. **Số dư thu từ khách độc lập với số dư nộp quỹ:** Tổng 540.000 + 240.000 + 150.000 = 930.000 đồng đã thu làm nghĩa vụ khách về 0. Thiếu nộp của người giao phải có hồ sơ đối soát riêng, không cộng trở lại vào COD nhiệm vụ mới.

**Nhánh biên và kết quả phải giữ:** Khi bản gửi lại sự kiện giao K3 đến lúc 18:05, nhận diện cùng mã sự kiện đã xử lý và không cộng lại 300.000 đồng hoặc tạo lần giao mới. Nếu thay vì bản gửi lại là một POD khác mâu thuẫn với K4 đang chờ xuất, khóa riêng K4 để xác minh theo mục 7.3; không dùng kết quả của nhánh giả định này để sửa các tổng đã chốt của ca chính.

## 7. Nhật ký sự kiện phải chịu được quét trùng và sai thứ tự

### 7.1. Những thông tin cần giữ lại

Một sự kiện vận hành phục vụ truy vết thường cần:

| Nhóm thông tin | Nội dung cần xác định |
|---|---|
| Định danh | Mã sự kiện, vận đơn, kiện hoặc dòng hàng, mã lần giao |
| Nguồn | Thiết bị hoặc kênh gửi, nhân sự thực hiện, đơn vị chịu trách nhiệm |
| Thời gian | Thời điểm nghiệp vụ xảy ra, thời điểm gửi/nhận tại hệ thống |
| Kết quả | Loại hành động, số lượng, lý do, tình trạng hàng |
| Bằng chứng | Tham chiếu POD, bảng kê, biên bản hoặc xác nhận có liên quan |
| Phiên bản | Phiên bản nhiệm vụ hoặc chỉ dẫn mà người thao tác đang dùng |
| Tiền | Khoản thu, phương thức và tham chiếu giao dịch nếu sự kiện liên quan COD |

Không xóa lịch sử để “làm sạch” màn hình sau khi đổi kết quả. Việc sửa phải liên kết với sự kiện bị điều chỉnh, nêu lý do, thẩm quyền và tác động đến kế hoạch còn lại.

### 7.2. Không lấy bản tin đến sau cùng làm sự thật sau cùng

Thời điểm hệ thống nhận bản tin không phải lúc nghiệp vụ thực sự xảy ra. Một quét nhập kho có thể đến trước bản tin kết quả giao vì điện thoại người giao ngoại tuyến. Không vì vậy mà kết luận kho đã xuất phát hàng cho một lần mới.

Các trường hợp cần quyết định rõ:

| Hiện tượng | Xử lý nghiệp vụ mong muốn |
|---|---|
| Gửi lại cùng mã sự kiện | Lưu dấu tiếp nhận nếu cần; không cộng số lượng, không cộng tiền và không tạo nhiệm vụ mới |
| Hai sự kiện khác mã nhưng cùng báo giao một kiện | Kiểm tra quan hệ và bằng chứng; không xem hai mã sự kiện là hai lần giao thành công |
| Bản tin đến muộn bổ sung kết quả còn thiếu | Đối chiếu trình tự nghiệp vụ, người giữ hàng và nhiệm vụ hiện tại trước khi áp dụng |
| POD đến muộn mâu thuẫn với phần đã lên lịch giao lại | Khóa phần hàng bị ảnh hưởng để xác minh; không tự xuất tiếp, không tự xóa POD |
| Sự kiện của LG-01 đến khi đang xử lý LG-02 | Gắn về LG-01; không mặc nhiên cập nhật kết quả LG-02 |
| Quét xuất một kiện đã được giao hợp lệ | Chặn xuất hoặc tạo ngoại lệ cần xác minh, không tự đưa kiện trở lại “chưa giao” |

Cơ chế xử lý bản gửi lại chỉ giải quyết việc không thực hiện lặp cùng một tác động. Nó không thay thế kiểm tra nội dung mâu thuẫn giữa hai bản ghi khác nhau.

### 7.3. Nhánh ngoại lệ độc lập: POD đến muộn khi đã có kế hoạch mới

Giả sử ở một ca khác, kiện X đang được lên lịch giao lại nhưng hệ thống nhận POD của lần trước cho chính kiện X. Trước khi áp dụng cần kiểm tra:

1. POD thuộc kiện, vận đơn và lần giao nào?
2. Người nhận đã nhận toàn bộ hay một phần số lượng?
3. Có sự kiện bàn giao vật lý nào mâu thuẫn với POD không?
4. Đã thu COD chưa, bằng chứng thu có tương ứng không?
5. Nhiệm vụ mới chỉ lên lịch, đã xuất hay đã phát sinh kết quả?

Nếu xác minh POD hợp lệ và nhiệm vụ mới chưa xuất, loại X khỏi phạm vi nhiệm vụ mới, tính lại tiền và lưu phiên bản thay đổi. Nếu X đã bị xuất hoặc có hai bằng chứng nhận khác nhau, chuyển thành hồ sơ ngoại lệ, thông báo người đang giữ trách nhiệm và giữ lịch sử. Không “ưu tiên ngày mới nhất” để tự giải quyết một mâu thuẫn vật lý.

## 8. Điều phối khi mất kết nối, đổi lịch hoặc phát sinh hướng xử lý khác

### 8.1. Thiết bị người giao chưa đồng bộ

Trong thời gian ngoại tuyến, thiết bị có thể đang giữ danh sách cũ gồm K2 và K4, trong khi điều phối đã rút K4 do yêu cầu chờ. BA phải làm rõ:

- Phần nào được phép thực hiện khi chưa nhận được phiên bản mới.
- Thay đổi nào bắt buộc có xác nhận từ người giao trước khi có hiệu lực tác nghiệp.
- Có cho tiếp tục thu COD khi số tiền trên thiết bị có nguy cơ lỗi thời không.
- Cách xử lý kết quả đã xảy ra trước khi người giao biết việc hủy hoặc điều chỉnh.
- Kênh vận hành thay thế được phép sử dụng và cách ghi lại xác nhận.

Một bản ghi hủy thành công trên hệ thống trung tâm chưa chứng minh người giao đã dừng thực hiện. Với thay đổi có rủi ro giao nhầm hoặc thu sai, cần hiển thị rõ “chờ xác nhận thu hồi nhiệm vụ” thay vì tạo cảm giác đã an toàn.

### 8.2. Đổi địa chỉ cho phần còn lại

Địa chỉ mới chỉ áp dụng cho phạm vi chưa hoàn tất đã được phép thay đổi. Không sửa địa chỉ lịch sử của kiện đã giao. Trước khi xác nhận lịch mới, kiểm tra vùng phục vụ, yêu cầu chuyển điểm khai thác, thời gian dự kiến và khoản phí nếu có thỏa thuận. Khi đổi sang vùng khác, trách nhiệm giữ hàng phải được chuyển bằng bàn giao, không chỉ bằng thao tác đổi tên người giao.

### 8.3. Quá số lần giao, quá hạn lưu hoặc yêu cầu hoàn

Đạt ngưỡng không có nghĩa được tự động hoàn hàng nếu chính sách còn cần chỉ dẫn của chủ hàng. Cần xác định:

- Ngưỡng tính theo vận đơn, kiện hay số lượng còn lại.
- Loại sự kiện nào được tính là một lần giao.
- Khoảng thời gian nào tính vào hạn lưu hoặc cam kết dịch vụ.
- Ai quyết định giao ngoại lệ thêm lần nữa hoặc chuyển hoàn.
- Khi chuyển hướng, nhiệm vụ giao đang mở được thu hồi thế nào.

Không khởi động lại toàn bộ đồng hồ cam kết chỉ vì tạo mã lần giao mới. Có thể có hạn xử lý riêng cho phần còn lại, nhưng vẫn phải giữ được thời gian chờ tính từ mốc cam kết gốc theo chính sách.

## 9. Dữ liệu và màn hình cần giúp người vận hành hành động

Một danh sách theo dõi phần hàng chưa hoàn tất nên trả lời ngay bốn câu hỏi: **còn gì, ở đâu, ai xử lý, bao giờ phải làm?**

### 9.1. Thông tin ở cấp phần còn lại

| Trường hoặc nhóm dữ liệu | Ý nghĩa nghiệp vụ |
|---|---|
| Mã yêu cầu phần còn lại | Gom các bước xử lý cùng phạm vi nghĩa vụ |
| Đơn hàng, vận đơn liên quan | Truy về yêu cầu gốc, không dùng thay mã kiện |
| Kiện/dòng hàng và số lượng tồn | Cơ sở kiểm đếm, xuất hàng và tổng hợp |
| Kết quả lần gần nhất | Biết vì sao chưa hoàn tất, không chỉ biết số lần |
| Người giữ hàng, vị trí, lần bàn giao cuối | Xác định nơi phải tìm và người chịu trách nhiệm |
| Hướng xử lý và lý do giữ | Phân biệt giao tiếp với hoàn, kiểm tra, điều tra |
| Hẹn giao, mức xác nhận, hạn xử lý | Phân biệt lịch dự kiến với lịch đã cam kết |
| Nhiệm vụ đang hoạt động | Ngăn phân công trùng, truy vết phiên bản |
| COD còn được thu | Tránh thu lại nghĩa vụ đã hoàn thành |
| Người xử lý kế tiếp | Gắn trách nhiệm cụ thể cho phần việc tồn |

Chỉ hiển thị dữ liệu người nhận và bằng chứng cần thiết cho vai trò đang xử lý. Người kho thường cần mã kiện, tuyến và tình trạng hàng; không cần xem mọi nội dung trao đổi hoặc thông tin thanh toán không liên quan.

### 9.2. Cảnh báo hữu ích hơn một hàng màu đỏ

Mỗi cảnh báo nên có lý do, phạm vi bị ảnh hưởng và bước xử lý:

- “K4 chưa có xác nhận nhận lại kho; liên hệ người giữ hàng trước hạn chốt tuyến.”
- “Kiện đã thuộc nhiệm vụ đang hoạt động; không tạo thêm nhiệm vụ giao.”
- “POD đến muộn mâu thuẫn với kế hoạch mới; chờ người có thẩm quyền xác minh.”
- “Đã thu từ khách nhưng thiếu tiền nộp; không đưa khoản thiếu vào COD lần sau.”

Cảnh báo chỉ nói “lỗi trạng thái” không giúp kho biết nên giữ hàng, giao tiếp hay bàn giao cho bộ phận nào.

### 9.3. Theo dõi hiệu quả mà không làm đẹp số liệu sai

Một số chỉ số có thể dùng:

- Tỷ lệ phần hàng giao tiếp hoàn tất trong khung giờ đã xác nhận.
- Thời gian từ lúc kết thúc lần trước đến lúc có quyết định xử lý phần còn lại.
- Tuổi tồn của phần chưa hoàn tất theo nhóm lý do và người phụ trách.
- Số phần hàng quá hạn chờ nhận lại kho hoặc chờ chỉ dẫn.
- Số trường hợp phân công trùng, xuất nhầm phần đã giao hoặc thu COD trùng.

Mỗi chỉ số phải ghi đơn vị đếm, mốc thời gian và phạm vi loại trừ. Đếm theo kiện khác đếm theo vận đơn. Một vận đơn có ba lần giao không được nhân ba tổng lượng hàng phải giao, và đổi lịch chưa triển khai không được tính như một lần tiếp cận người nhận thành công.

## 10. Tiêu chí nghiệm thu cho luồng giao tiếp

Các tiêu chí dưới đây sử dụng dữ kiện của `VD-507`, trừ khi ghi rõ là ca độc lập.

| Điều kiện và hành động | Kết quả cần quan sát |
|---|---|
| LG-01 xác nhận giao K1, K3 và thu 540.000 đồng | Phần còn lại chỉ có K2, K4; 3 sản phẩm; COD còn 390.000 đồng |
| K2 đã nhập kho, K4 chưa nhận lại; yêu cầu xuất LG-02 gồm cả hai | Không xác nhận đã đủ hàng để xuất; chỉ ra chính K4 và người đang giữ |
| K2, K4 đã đủ điều kiện và tạo LG-02 | Nhiệm vụ không chứa K1, K3; số được phép thu là 390.000 đồng |
| K2 đang thuộc LG-02 còn hiệu lực, điều phối khác thêm K2 vào nhiệm vụ mới | Không có hai nhiệm vụ giao có quyền xuất cùng K2; hiển thị nhiệm vụ đang giữ phần hàng |
| Nhận lại sự kiện giao K3 đã xử lý | Số lượng đã giao và tiền đã thu không thay đổi; không sinh lần giao mới |
| LG-02 giao K2, chưa giao K4, thu 240.000 đồng | Đã giao lũy kế 6 sản phẩm; còn K4; COD còn 150.000 đồng |
| Đổi giờ trước khi LG-03 triển khai | Giữ lịch sử thay đổi và phiên bản; không tự tăng số lần giao thực hiện |
| LG-03 giao K4 và ghi nhận thu 150.000 đồng, chưa nộp tiền | Không còn COD phải thu từ người nhận; phần nộp tiền vẫn được theo dõi riêng |
| Ca độc lập: POD hợp lệ của lần trước đến sau khi đã lên lịch giao lại nhưng chưa xuất | Tạm giữ phần mâu thuẫn để xác minh; sau quyết định có căn cứ thì cập nhật phạm vi, tiền và phiên bản nhiệm vụ |
| Ca độc lập: thu hồi nhiệm vụ khi thiết bị ngoại tuyến | Phân biệt đã yêu cầu thu hồi và người giao đã xác nhận; không báo giả rằng việc giao đã dừng |
| Ca độc lập: phần tồn được duyệt chuyển hoàn | Không tiếp tục xuất giao cùng phần đó; chưa ghi kết thúc trách nhiệm chỉ từ quyết định hoàn |
| Ca độc lập: có người sửa kết quả lần cũ | Giữ bằng chứng và bản ghi trước sửa, thẩm quyền, lý do; đánh giá lại tác động đến nhiệm vụ mới và COD |

Khi nghiệm thu, phải kiểm tra đồng thời màn hình vận đơn, danh sách kiện, lịch sử bàn giao, POD, nhiệm vụ đang hoạt động và bảng kê COD. Chỉ thấy nhãn “giao tiếp thành công” là chưa đủ nếu số lượng, vị trí hàng hoặc tiền còn mâu thuẫn.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Sao chép tất cả kiện của vận đơn sang lần giao mới | Dùng vận đơn thay phạm vi nghĩa vụ; có thể xuất lại kiện đã giao và thu trùng | Sai: LG-03 mang K1 đến K4. Đúng: chỉ K4 sau khi đối chiếu POD, phần tồn và nhiệm vụ đang hoạt động |
| 2 | Một kiện có quét nhập lại là đánh dấu cả vận đơn đã về kho | Tổng hợp quá sớm từ một dấu quét; điều phối phát hành tuyến thiếu hàng | Kiểm nhận từng mã kiện với bảng kê; K2 về kho không mở khóa K4 khi K4 vẫn do người giao giữ |
| 3 | Cộng khoản người giao thiếu nộp vào COD lần sau | Nhập nghĩa vụ khách với trách nhiệm tiền của người giao; khách bị đòi trả lần hai | Sai: COD LG-03 là 190.000 đồng do thiếu nộp 40.000 đồng. Đúng: vẫn 150.000 đồng, mở chênh lệch nộp 40.000 đồng riêng |
| 4 | Cộng tiền và số lượng lần nữa khi thiết bị gửi lại | Không nhận diện bản gửi lại của sự kiện đã xử lý; số dư và chỉ số bị nhân đôi | Đối chiếu mã sự kiện và giao dịch gốc; gửi lại sự kiện K3 chỉ ghi dấu tiếp nhận, không tăng thêm 300.000 đồng |
| 5 | Bản tin đến cuối cùng luôn ghi đè kết quả hiện tại | Nhầm thời điểm nhận tin với thời điểm nghiệp vụ; POD cũ có thể thay sai lần giao mới | Gắn sự kiện về đúng lần, kiểm tra thời gian xảy ra, chuỗi giữ hàng và bằng chứng; giữ phần mâu thuẫn chờ xác minh |
| 6 | Trung tâm hủy nhiệm vụ rồi lập tức giao cùng kiện cho người khác | Thiết bị ngoại tuyến chưa nhận hủy; hai người cùng có nhiệm vụ tưởng còn hiệu lực | Tách yêu cầu thu hồi và xác nhận thu hồi, giữ khóa phạm vi tới khi xác nhận dừng và bàn giao trách nhiệm theo chính sách |
| 7 | Đổi giờ hẹn là tăng số lần giao; tạo mã mới là đặt lại hạn cam kết | Lấy số bản ghi kế hoạch làm số lần thực hiện; làm sai phí, ngưỡng tái giao và tuổi tồn | Lưu phiên bản lịch, mốc triển khai và mốc được tính lần giao riêng; giữ mốc cam kết gốc để đối chiếu |
| 8 | Được duyệt hoàn là đóng ngay trách nhiệm hàng | Quyết định nghiệp vụ bị dùng thay bằng chứng chuyển giao; mất dấu kiện vẫn còn giữ | Chặn luồng giao tiếp nhưng giữ trách nhiệm đang hoàn; chỉ kết thúc khi có bằng chứng xử lý cuối phù hợp chính sách |

## Bài thực hành

Các bài 1–4 là các ca độc lập, không cộng tiền, hàng hoặc sự kiện giữa các ca. Chỉ áp dụng chính sách được nêu trong từng bài.

### Bài 1. Xác định phần còn lại và số tiền được phép thu

**Đầu vào:** `DH-507` / `VD-507` có K1 chứa 2 A, K2 chứa 2 A, K3 chứa 2 B, K4 chứa 1 B; COD lần lượt là 240.000, 240.000, 300.000, 150.000 đồng. LG-01 đã giao K1, K3 và thu hợp lệ 540.000 đồng; LG-02 đã giao K2, thu 240.000 đồng, K4 chưa nhận. Hai lần đều đã đóng. Người giao LG-01 mới nộp 500.000 đồng. K4 hiện chỉ có tên trên bảng kê đưa về kho, chưa được kiểm nhận. Chính sách chỉ giao nguyên kiện, phải nhập lại kho trước lần sau, không phí tái giao và không điều chỉnh nghĩa vụ thu.

**Yêu cầu đầu ra:** Trả lời năm câu dưới đây, kèm một dòng kết luận “được lập kế hoạch hay đã đủ điều kiện xuất”.

1.1. Có nên tạo LG-03 bằng cách sao chép nguyên danh sách 4 kiện của vận đơn rồi để người giao tự bỏ qua kiện đã giao không? Nêu rủi ro.

1.2. LG-03 được phép mang những kiện nào, bao nhiêu sản phẩm và thu bao nhiêu tiền khi đủ điều kiện xuất?

1.3. Có tăng COD của LG-03 thêm 40.000 đồng do người giao LG-01 chưa nộp đủ không? Phân loại khoản chênh lệch.

1.4. K4 mới có tên trong bảng kê đưa về kho nhưng chưa có xác nhận kiểm nhận có đủ điều kiện xuất không?

1.5. Khi tạo LG-03, cần giữ những liên kết nào để lần lại lịch sử từ kiện tới kết quả giao và khoản thu?

### Bài 2. Đọc nhật ký quét trùng và POD đến muộn

**Đầu vào:** `VD-608` gồm M1, M2, COD tương ứng 120.000 và 180.000 đồng; lần giao cũ `L608-1`. Dịch vụ bắt buộc kiểm nhận về kho trước khi giao tiếp. Hệ thống nhận dữ liệu theo thứ tự sau, mọi mốc giờ trong cùng ngày:

| Thứ tự nhận | Nội dung |
|---|---|
| 1 | Sự kiện E2: kho thực nhận M2 lúc 16:00, nhận bản tin lúc 16:02, có bảng kê và người giao/nhận bàn giao |
| 2 | Điều phối lúc 16:10 lập lịch dự kiến `L608-2` cho M2; chưa xuất, chưa xác nhận kết quả lần cũ |
| 3 | Sự kiện E1 đến lúc 17:00: M1 được nhận lúc 14:00, POD hợp lệ và thu 120.000 đồng ở L608-1 |
| 4 | Bản gửi lại cùng mã E1 đến lúc 17:05, nội dung không đổi |
| 5 | POD P2 đến lúc 17:10, khai M2 đã được người nhận giữ lại lúc 14:15 ở L608-1; chưa xác minh và mâu thuẫn với biên bản thực nhận kho E2 |

**Yêu cầu đầu ra:**

2.1. Lập bảng năm dòng: bản ghi nhận được, tác động đến phạm vi giao tiếp, tác động đến tiền đã thu và hành động tiếp theo.

2.2. Chốt số kiện chắc chắn đã giao, COD chắc chắn đã thu và trạng thái của M2 sau dòng cuối. Nêu bằng chứng cần đối chiếu trước khi cho L608-2 xuất.

### Bài 3. Thu hồi một phần nhiệm vụ khi người giao ngoại tuyến

**Đầu vào:** `LG-710-2` phiên bản 3 đã xuất P1, P2; COD P1 là 200.000 đồng, P2 là 100.000 đồng. Người giao đang giữ cả hai kiện và thiết bị mất kết nối. Lúc 10:00 trung tâm ghi chỉ dẫn hợp lệ tạm giữ P2, phát hành phiên bản 4 chỉ còn P1 nhưng người giao chưa xác nhận. Lúc 10:05 người giao thực giao P1, thu 200.000 đồng và có POD theo phiên bản 3. Lúc 10:20 thiết bị kết nối lại; chưa có bằng chứng P2 đã giao. Trong ca này, chỉ dẫn thu hồi phải được người giao xác nhận và phải kiểm soát bàn giao trước khi cấp quyền xuất P2 cho người khác.

**Yêu cầu đầu ra:**

3.1. Viết quy trình tối đa sáu bước để xử lý phiên bản, kết quả đã xảy ra, trách nhiệm giữ P2 và quyền phân công lại.

3.2. Viết ba tiêu chí Given–When–Then cho: chưa xác nhận thu hồi, POD P1 đến sau thay đổi phiên bản, và hoàn tất bàn giao P2. Nêu dữ liệu cần kiểm chứng, không chỉ nêu nhãn trạng thái.

### Bài 4. Thiết kế hồ sơ giao tiếp và nghiệm thu tổng hợp

**Đầu vào:** `DH-820` / `VD-820` có ba kiện nguyên niêm phong R1, R2, R3, COD phân bổ lần lượt 100.000, 250.000, 150.000 đồng. `LG-820-1` đã đóng: R1 có POD và thu hợp lệ 100.000 đồng; R2 chưa giao, đã được kho kiểm nhận nguyên vẹn; R3 chưa giao, kho đang giữ chờ kiểm tra hư hỏng. Nhật ký bàn giao xác nhận R2 tại kho H820, ô A02, người giữ TK820; R3 tại kho H820, ô QC03, người giữ KT820. Người giao mới nộp 80.000 đồng. Khách xác nhận nhận R2 ngày mai, R3 chờ kết luận kiểm tra. Chính sách bắt buộc kho kiểm nhận trước khi xuất, cấm xuất kiện đang chờ kiểm tra, mỗi kiện chỉ có một nhiệm vụ được quyền xuất; không phí bổ sung, không thanh toán trước, không điều chỉnh COD.

**Yêu cầu đầu ra:**

4.1. Lập hồ sơ yêu cầu còn lại với phạm vi, vị trí/người giữ, hướng xử lý, điều kiện mở khóa, người xử lý kế tiếp và số COD tương ứng.

4.2. Lập bảng quyết định cho R2 và R3, nêu phạm vi và trần thu của nhiệm vụ mới; tách rõ COD còn có thể thu toàn vận đơn, COD của nhiệm vụ mới và chênh lệch nộp.

4.3. Viết ba tiêu chí Given–When–Then kiểm tra phân công trùng, xuất hàng chờ kiểm tra và ghi nhận lần giao R2 thành công. Chỉ rõ bằng chứng bàn giao, POD và bảng kê tiền cần đối chiếu.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

### Đáp án Bài 1

1.1. Không. Danh sách tác nghiệp phải phản ánh đúng nghĩa vụ còn lại. Sao chép cả bốn kiện tạo khả năng xuất nhầm, quét thành công lần nữa và thu trùng tiền; người giao không nên phải tự suy luận từ lịch sử để biết phần nào còn hiệu lực.

1.2. Chỉ K4, chứa 1 sản phẩm B, COD 150.000 đồng. Đã thu lũy kế 540.000 + 240.000 = 780.000 đồng trên tổng 930.000 đồng; vẫn phải kiểm tra hàng thực tế, lịch, người nhận và nhiệm vụ không trùng trước khi xuất.

1.3. Không. Khoản 40.000 đồng là chênh lệch thu/nộp cần xử lý với người chịu trách nhiệm, không phải nghĩa vụ trả thêm của người nhận. COD lần sau vẫn 150.000 đồng.

1.4. Chưa đủ. Chính sách bắt buộc nhận lại kho trước khi xuất; bảng kê dự kiến không thay thế xác nhận hàng thực nhận. Cần xác minh K4 đang ở đâu, ai giữ và đối chiếu kiểm nhận.

1.5. Giữ liên kết tới DH-507, VD-507, K4, kết quả chưa hoàn tất của LG-01 và LG-02, yêu cầu theo dõi phần còn lại, các bàn giao kho, lịch hẹn, phiên bản nhiệm vụ, POD và giao dịch COD liên quan. Quan hệ giữa các đối tượng quan trọng hơn việc nhét mọi dữ liệu vào một nhãn trạng thái.

**Kết luận:** Có thể lập kế hoạch dự kiến cho K4, chưa được xác nhận đủ điều kiện xuất vì còn thiếu kiểm nhận kho; lịch hẹn cũng phải được xác nhận trước triển khai.

### Đáp án Bài 2

2.1. Bảng xử lý gợi ý:

| Bản ghi | Phạm vi giao tiếp | Tiền đã thu được công nhận | Hành động tiếp theo và lý do |
|---|---|---|---|
| E2 | M2 đã về kho, chưa đủ kết luận để xuất lần mới | Chưa ghi nhận khoản thu nào từ dữ kiện này | Giữ biên bản thực nhận và người giữ; nhập kho không chứng minh kết quả lần giao cũ |
| Kế hoạch L608-2 | M2 chỉ nằm trong lịch dự kiến | Không phát sinh tiền thu | Chờ xác nhận kết quả cũ và các điều kiện xuất, không nâng kế hoạch thành đã xuất |
| E1 | M1 đã giao, không nằm trong phạm vi giao tiếp | 120.000 đồng ở L608-1 | Gắn POD và khoản thu về lần cũ dù nhận tin sau quét kho |
| E1 gửi lại | Không thay đổi | Vẫn 120.000 đồng lũy kế | Không cộng lần hai vì cùng sự kiện đã xử lý; giữ dấu nhận lại nếu cần truy vết |
| P2 | Khóa M2 khỏi xuất L608-2 để xác minh mâu thuẫn | Vẫn chỉ chắc chắn 120.000 đồng | POD chưa xác minh không đủ để tự tăng số giao hoặc suy ra thêm khoản đã thu |

2.2. Chắc chắn đã giao M1, tức 1 kiện; đã thu hợp lệ 120.000 đồng. M2 đang chờ xác minh, kho là người giữ theo bằng chứng thực nhận hiện có, không phải “sẵn sàng xuất”. Phải đối chiếu mã kiện/lần giao trên P2, phạm vi nhận, bản gốc POD, chuỗi bàn giao E2, người thao tác và giao dịch COD liên quan. Nếu P2 hợp lệ thì cập nhật phạm vi cùng phiên bản L608-2 theo quyết định; nếu P2 sai thì giữ dấu điều chỉnh có thẩm quyền rồi đánh giá lại điều kiện xuất. Không chọn một bản tin chỉ vì nó đến sau cùng.

### Đáp án Bài 3

3.1. Quy trình sáu bước:

1. Lưu phiên bản 3, chỉ dẫn thu hồi P2 và phiên bản 4 cùng thời điểm; trung tâm chỉ biết “đã yêu cầu thu hồi”, chưa biết người giao đã dừng.
2. Giữ P2 dưới trách nhiệm người đang giữ và chặn cấp quyền xuất cho nhiệm vụ khác khi chưa xác nhận/bàn giao; không coi thay đổi màn hình là chuyển giao vật lý.
3. Khi kết nối lại, nhận POD P1, giao dịch 200.000 đồng và thời điểm thực hiện 10:05 vào LG-710-2; kiểm tra bằng chứng, không loại kết quả thật chỉ vì thiết bị dùng phiên bản 3.
4. Đối chiếu P2 trên thiết bị với hàng người giao đang giữ, yêu cầu xác nhận nhận chỉ dẫn và dừng giao/thu P2. Nếu có kết quả P2 mới phát hiện thì chuyển xác minh thay vì xóa kết quả.
5. Ghi bàn giao P2 về người/điểm giữ được chỉ định bằng mã kiện, thời gian và hai bên xác nhận; phân biệt việc đã nhận chỉ dẫn với việc đã bàn giao xong.
6. Chốt P1 đã giao, COD đã thu 200.000 đồng; P2 còn nghĩa vụ 100.000 đồng nhưng bị giữ theo chỉ dẫn. Chỉ cho phân công lại sau khi đủ điều kiện chính sách và có chỉ dẫn cho phép giao tiếp; đối chiếu riêng khoản người giao nộp.

3.2. Ba tiêu chí:

1. **Given** P2 đã xuất ở phiên bản 3, người giao ngoại tuyến; **When** trung tâm phát hành phiên bản 4; **Then** hiển thị yêu cầu thu hồi chưa xác nhận, vẫn ghi người giao giữ P2 và chặn nhiệm vụ khác có quyền xuất P2. Vì chưa có bằng chứng người giao đã biết thay đổi.
2. **Given** P1 có POD hợp lệ lúc 10:05 và khoản thu tham chiếu duy nhất 200.000 đồng; **When** đồng bộ lúc 10:20 theo phiên bản 3; **Then** gắn đúng LG-710-2, P1 đã giao và thu 200.000 đồng một lần, lưu phiên bản gốc cùng thời gian nhận tin. Vì sửa kế hoạch không xóa việc đã xảy ra.
3. **Given** người giao đã xác nhận dừng P2; **When** điểm giữ được chỉ định quét nhận đúng P2 và hai bên xác nhận bàn giao; **Then** đổi người giữ theo biên bản, ghi thu hồi hoàn tất và giữ trạng thái tạm giữ cho đến chỉ dẫn giao mới. Vì xác nhận thu hồi và điều kiện cho giao lại là hai quyết định khác nhau.

### Đáp án Bài 4

4.1. Hồ sơ yêu cầu còn lại có thể đặt mã `YC-820-R`, liên kết DH-820, VD-820 và kết quả LG-820-1. Vị trí và người giữ phải lấy từ nhật ký bàn giao đã xác nhận; khi chuyển người giữ, cập nhật bằng sự kiện bàn giao mới thay vì ghi đè lịch sử.

| Phạm vi còn lại | Vị trí và người giữ đã biết | Hướng xử lý | Điều kiện mở khóa | Người xử lý kế tiếp | COD phần hàng |
|---|---|---|---|---|---:|
| R2, 1 kiện | H820, ô A02, TK820; nguyên vẹn | Giao tiếp ngày mai theo lịch đã xác nhận | Chốt người giao, không trùng nhiệm vụ, quét xuất và nhận trách nhiệm | Điều phối phối hợp kho xuất | 250.000 đồng |
| R3, 1 kiện | H820, ô QC03, KT820; chờ kiểm tra | Kiểm tra hư hỏng, chưa giao tiếp | Kết luận kiểm tra và phê duyệt hướng xử lý; nếu được giao lại phải xác nhận lịch và đủ điều kiện xuất | Người phụ trách kiểm tra/ngoại lệ | 150.000 đồng nghĩa vụ chưa được phép đưa vào nhiệm vụ hiện tại |

4.2. Bảng quyết định:

| Điều kiện | Kết quả |
|---|---|
| R2 nguyên vẹn, đã nhập kho, lịch hợp lệ, chưa bị giữ bởi nhiệm vụ khác | Cho chốt nhiệm vụ mới chỉ gồm R2, tối đa thu 250.000 đồng; vẫn phải kiểm soát quét xuất và nhận trách nhiệm |
| R3 đang chờ kiểm tra, dù cùng vận đơn với R2 | Không cho vào nhiệm vụ; giữ hồ sơ kiểm tra và người xử lý kế tiếp |
| Thiếu nộp 20.000 đồng của LG-820-1 | Lập chênh lệch tiền với người giao, không sửa COD R2 hoặc R3 |

COD còn từ khách toàn vận đơn là 500.000 − 100.000 = 400.000 đồng, gồm R2 250.000 và R3 150.000 đồng. COD nhiệm vụ mới chỉ 250.000 đồng, không phải 400.000 hay 270.000 đồng. Chênh lệch nộp là 100.000 − 80.000 = 20.000 đồng, vì khách đã hoàn thành khoản trả của R1.

4.3. Ba tiêu chí:

1. **Given** R2 đã thuộc nhiệm vụ mới còn hiệu lực; **When** điều phối khác thêm R2 vào nhiệm vụ thứ hai; **Then** chặn cấp quyền xuất trùng và chỉ rõ nhiệm vụ đang giữ R2. Kiểm tra cả hai danh sách nhiệm vụ và nhật ký xuất, không chỉ thông báo trên màn hình.
2. **Given** R3 còn trạng thái chờ kiểm tra; **When** kho quét xuất R3 cho nhiệm vụ R2; **Then** không ghi xuất thành công, giữ người giữ theo bàn giao gần nhất và yêu cầu kết luận kiểm tra theo thẩm quyền. Cùng vận đơn không làm R3 thừa hưởng quyền xuất của R2.
3. **Given** nhiệm vụ R2 có bảng kê xuất và xác nhận người giao nhận đúng R2; **When** POD R2 hợp lệ cùng khoản thu 250.000 đồng được xác nhận; **Then** R2 đã giao, tổng thu từ khách 350.000 đồng, còn R3 và COD 150.000 đồng. Đối chiếu POD, giao dịch thu và bảng kê nộp riêng; thiếu nộp 20.000 đồng cũ không làm tăng số khách còn trả.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao trạng thái vận đơn “giao một phần” chưa đủ để lập danh sách xuất cho lần tiếp theo?
2. Một lần đổi giờ hẹn có nhất thiết tạo thêm một lần giao đã thực hiện không? Mốc nào cần được lưu riêng?
3. Phân biệt hàng chưa giao thành công với hàng đủ điều kiện giao tiếp bằng một phản ví dụ.
4. Vì sao nhận diện cùng mã sự kiện chưa đủ giải quyết mọi trường hợp có hai POD báo cùng một kiện đã giao?
5. Điều gì xảy ra nếu trung tâm coi “đã yêu cầu thu hồi” là “người giao đã dừng giao” khi thiết bị ngoại tuyến?
6. Vì sao COD còn phải thu từ khách không thể tính bằng COD gốc trừ số người giao đã nộp quỹ?
7. Có được sửa địa chỉ trong kết quả lần giao đã hoàn tất để khớp với địa chỉ mới của phần hàng còn lại không? Vì sao?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–7</summary>

1. Nhãn tổng hợp không chỉ rõ mã kiện, số lượng, người giữ và các khóa ngoại lệ. Phải đối chiếu phạm vi còn lại với POD, nhật ký bàn giao và nhiệm vụ đang hoạt động trước khi xuất để tránh giao lại phần đã nhận.
2. Không nhất thiết. Cần lưu phiên bản kế hoạch, mốc triển khai và mốc được tính là lần giao theo chính sách riêng; đổi giờ trước triển khai không chứng minh đã tiếp cận người nhận lần nữa.
3. Kiện đang điều tra thất lạc chưa giao thành công nhưng chưa được xác định vị trí nên không đủ điều kiện giao tiếp. Muốn xuất phải có hàng kiểm soát được và hết các lý do khóa theo chính sách.
4. Hai POD có thể khác mã nhưng cùng mô tả một tác động hoặc mâu thuẫn về người nhận/phạm vi. Phải kiểm tra nội dung, lần giao và bằng chứng; chống lặp mã chỉ chặn bản gửi lại đã biết, không thay thế điều tra mâu thuẫn.
5. Người giao vẫn có thể thực hiện theo bản cũ trong khi trung tâm cấp nhiệm vụ mới, dẫn tới giao/thu trùng và mất dấu trách nhiệm. Cần xác nhận người giao đã nhận chỉ dẫn và kiểm soát bàn giao trước khi giải phóng quyền xuất.
6. Số đã nộp là trách nhiệm tiền giữa người giao và đơn vị vận chuyển, có thể nhỏ hơn số khách thực trả hợp lệ. Dùng số đã nộp sẽ bắt khách trả lại phần thiếu quỹ; phải tính từ nghĩa vụ hiện hành và các khoản thanh toán hợp lệ, tránh trừ lặp.
7. Không. Địa chỉ đã dùng là một phần lịch sử của lần giao và bằng chứng đã thực hiện. Chỉ dẫn mới cần phiên bản và phạm vi áp dụng riêng cho phần chưa hoàn tất để vẫn truy được giao nhận tại địa chỉ nào.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu từng mã kiện hoặc dòng hàng giữa phạm vi nhận trách nhiệm, POD hợp lệ, phần đã kết thúc xử lý khác và phần còn phải xử lý; không thiếu hoặc đếm hai lần.
- [ ] Tách danh sách chưa giao khỏi danh sách đủ điều kiện xuất; hàng chờ hoàn, kiểm tra hoặc điều tra không được tự vào tuyến giao tiếp.
- [ ] Truy được từng kiện còn lại tới lần giao trước, yêu cầu còn lại, lịch hẹn và phiên bản nhiệm vụ mới.
- [ ] Xác minh người giữ, vị trí và bằng chứng kiểm nhận theo chính sách trước khi xác nhận đủ hàng xuất; bảng kê dự kiến không thay dấu thực nhận.
- [ ] Thử hai điều phối cùng cấp nhiệm vụ cho một kiện và xác nhận chỉ một nhiệm vụ có quyền xuất còn hiệu lực.
- [ ] Đối chiếu COD phân bổ, khoản khách đã trả và trần thu nhiệm vụ; khoản người giao thiếu nộp không làm tăng nghĩa vụ khách.
- [ ] Gửi lại cùng sự kiện và kiểm tra số hàng, số lần giao, tiền thu đều không tăng thêm.
- [ ] Thử POD đến muộn mâu thuẫn với kế hoạch mới; phần bị ảnh hưởng phải được giữ để xác minh, không tự ghi đè hoặc xuất tiếp.
- [ ] Thử thu hồi khi thiết bị ngoại tuyến; phân biệt yêu cầu thu hồi, xác nhận chỉ dẫn và bằng chứng bàn giao thực tế.
- [ ] Đổi lịch trước triển khai và kiểm tra số lần giao thực hiện cùng hạn cam kết gốc không tự bị thay sai.
- [ ] Đối chiếu kết quả giao hoàn tất với hồ sơ nộp tiền độc lập; chỉ vai trò cần thiết được xem thông tin người nhận, POD và dữ liệu thanh toán.
- [ ] Kiểm tra mọi sửa kết quả hoặc chuyển hoàn đều giữ bản ghi gốc, lý do, người có thẩm quyền và tác động đến phần tồn/nhiệm vụ đang mở.

## Kết luận

Theo dõi lần giao tiếp theo là quản lý phần nghĩa vụ còn lại cùng hàng hóa, thời gian, bằng chứng và tiền tương ứng. Thiết kế đúng phải chứng minh được mỗi phần hàng chỉ được xuất cho một nhiệm vụ hợp lệ, mỗi kết quả gắn đúng lần giao, mỗi khoản thu chỉ được tính một lần và mọi thay đổi đều lần lại được trách nhiệm. Khi đó, giao một phần trở thành một luồng xử lý có kiểm soát thay vì một chuỗi lần thử khó đối chiếu.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/)
   - Tra cứu mô hình sự kiện truy xuất hàng hóa: định danh đối tượng, thời gian xảy ra/ghi nhận, địa điểm và ngữ cảnh nghiệp vụ; dùng để đối chiếu thiết kế nhật ký quét và bàn giao qua các lần giao.
2. [GS1 — Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/)
   - Tra cứu từ vựng chuẩn về bước nghiệp vụ, tình trạng và các bên liên quan đến sự kiện; dùng để thống nhất nghĩa của quét nhận, xuất và các mốc xử lý thay vì chỉ dùng nhãn tự do.
3. [UNECE — UN/CEFACT, Multi-Modal Transport Reference Data Model](https://unece.org/trade/uncefact)
   - Từ cổng chính thức UN/CEFACT, tra cứu mô hình dữ liệu tham chiếu vận tải đa phương thức để đối chiếu quan hệ hàng hóa, chứng từ vận chuyển, bên tham gia và chặng dịch chuyển khi liên kết các lần giao.

Các nguồn này hỗ trợ chuẩn hóa dữ liệu và ý nghĩa sự kiện, không tự quy định số lần tái giao, quyền mở khóa hàng hay cách phân bổ COD của doanh nghiệp. Những chính sách đó phải được xác nhận riêng và chuyển thành tiêu chí nghiệm thu như trong bài.
