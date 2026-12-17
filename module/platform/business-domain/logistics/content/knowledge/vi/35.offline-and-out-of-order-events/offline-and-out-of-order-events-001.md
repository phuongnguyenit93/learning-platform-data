# Phân biệt thời điểm sự kiện xảy ra với thời điểm hệ thống nhận được

> **Trọng tâm bài học:** Tách thời điểm hàng được xử lý ngoài thực địa khỏi thời điểm nền tảng nhận thông tin để đọc đúng hành trình, trạng thái và COD. **Nguyên tắc cốt lõi:** Chỉ công nhận tác động trong đúng phạm vi kiện và lần giao khi bằng chứng đáp ứng quy tắc nghiệp vụ; không để bản tin tới muộn hoặc nhận lại tự làm lùi trạng thái hay nhân đôi tiền thu.

## Mục tiêu học tập

- Phân biệt giờ xảy ra, giờ nhận đầu và giờ công nhận trên nhật ký quét mã, POD và biên nhận COD.
- Dựng hai dòng thời gian của cùng một kiện và tính độ trễ tiếp nhận khi các mốc đủ tin cậy.
- Phân loại sự kiện mới, dữ liệu lịch sử tới muộn, bản nhận lại và hồ sơ cần xác minh trước khi đề xuất tác động nghiệp vụ.
- Xác định riêng kết quả từng lần giao, trạng thái vận đơn nhiều kiện và nghĩa vụ COD khi giao một phần.
- Viết tiêu chí nghiệm thu kiểm chứng được trạng thái, thời gian hiển thị, dấu vết bằng chứng và báo cáo sau chốt.

Một kiện hàng có thể đã được giao ngoài thực địa nhưng màn hình điều hành vẫn hiển thị “đang giao” vì điện thoại của nhân viên chưa có mạng. Ngược lại, hệ thống vừa nhận một bản quét “phân loại xong” không có nghĩa kiện hàng vừa quay về bàn phân loại. Hai tình huống này chỉ có thể phân tích đúng khi tách **thời điểm nghiệp vụ xảy ra** khỏi **thời điểm thông tin tới hệ thống**.

Trong nghiệp vụ logistics, việc tách hai thời điểm ảnh hưởng trực tiếp đến trạng thái hàng, đo đúng hạn giao, xử lý bàn giao trách nhiệm, đối soát COD và giải thích khiếu nại. Bài học tập trung vào cách BA xác định ý nghĩa của mốc thời gian, đọc bằng chứng và viết quy tắc nghiệm thu. Các ví dụ dùng hàng hóa thông thường, mất kết nối tự nhiên và dữ liệu giả định để kiểm tra nghiệp vụ.

## 1. Một dòng thời gian không đủ để mô tả hành trình hàng

Hãy phân biệt ba câu hỏi:

- **Ngoài thực địa đã xảy ra việc gì, lúc nào?** Nhân viên giao cho người nhận, kho nhận kiện từ tuyến trung chuyển, hoặc nhân viên thu tiền.
- **Hệ thống biết thông tin đó từ lúc nào?** Thiết bị, đối tác hoặc điểm vận hành gửi dữ liệu và hệ thống tiếp nhận.
- **Từ lúc nào kết quả được công nhận để vận hành?** Bằng chứng đã đủ hay còn chờ kiểm tra, và trạng thái nghiệp vụ đã được cập nhật chưa?

Ví dụ, bằng chứng giao hàng ghi nhận việc giao lúc 11:20. Điện thoại gửi được dữ liệu lúc 11:50. Bộ phận kiểm soát duyệt một sai lệch của bằng chứng lúc 12:05. Đây là ba mốc có ý nghĩa khác nhau, không phải ba lần giao hàng.

Nếu chỉ giữ một trường “ngày cập nhật”, người vận hành sẽ không biết đó là ngày giao thật, ngày dữ liệu về hay ngày được duyệt. BA cần gọi tên đúng mốc trong giao diện, báo cáo và tiêu chí nghiệm thu, thay vì để mỗi bộ phận tự hiểu.

### Vì sao dữ liệu có thể đến muộn hoặc khác thứ tự?

Các nguyên nhân vận hành thông thường gồm:

- Máy quét ở kho lưu bản ghi trong lúc mất mạng rồi gửi khi kết nối trở lại.
- Điện thoại giao nhận gửi phần xác nhận trước, ảnh POD tới sau do dung lượng lớn.
- Đối tác gửi dữ liệu theo đợt, trong khi kho nội bộ gửi ngay từng bản quét.
- Một bản tin chưa có xác nhận tiếp nhận nên thiết bị gửi lại cùng một sự kiện.
- Hai điểm vận hành ghi nhận ở hai thiết bị khác nhau, có độ trễ và độ chính xác đồng hồ khác nhau.

Đến muộn không tự động có nghĩa là sai; đến sớm cũng không tự động có nghĩa là đủ bằng chứng. Thứ tự nhận thông tin chỉ phản ánh thứ tự hệ thống nhìn thấy, không bảo đảm phản ánh thứ tự di chuyển thực tế.

## 2. Xác định đúng đối tượng trước khi đọc thời gian

| Đối tượng | Câu hỏi cần trả lời | Rủi ro nếu gộp nhầm |
|---|---|---|
| Đơn hàng | Người mua đặt những gì, nghĩa vụ giao và thu tiền là gì? | Giao được một kiện nhưng đánh dấu cả đơn hoàn tất. |
| Kiện hàng | Đơn vị hàng hóa vật lý nào được quét, nhận, bàn giao hoặc giao thành công? | Bản quét của kiện thứ nhất làm thay đổi trạng thái kiện thứ hai. |
| Vận đơn | Hồ sơ vận chuyển nào liên kết hàng, tuyến và trách nhiệm theo quy ước của đơn vị? | Mặc định một vận đơn luôn tương đương một kiện, bỏ sót cấu trúc nhiều kiện. |
| Lần giao | Lần thử giao cụ thể nào, cho kiện nào, do ai phụ trách? | Kết quả giao thất bại của lần trước ghi đè kết quả giao thành công của lần sau. |
| Khoản thu COD | Ai ghi nhận thu bao nhiêu, cho nghĩa vụ nào, theo chứng từ nào? | Nhận lại bản tin làm tăng tiền thu hoặc nhầm tiền đã thu với tiền đã nộp. |

Quan hệ giữa đơn hàng, kiện và vận đơn tùy mô hình dịch vụ. Trước khi quy định thứ tự sự kiện, BA phải xác nhận quan hệ mà hệ thống đang áp dụng. Không suy một quan hệ cố định chỉ từ tên “mã vận đơn”.

Một sự kiện cần chỉ rõ phạm vi tác động. “Giao thành công lúc 11:20” chưa đủ nếu không xác định được kiện và lần giao. Với vận đơn nhiều kiện, thời điểm hoàn thành vận đơn chỉ được xác định theo điều kiện tổng hợp đã thống nhất, không lấy thời gian của kiện giao đầu tiên.

**Nguyên tắc:** xác định cùng đối tượng và cùng chuỗi nghiệp vụ trước khi so sánh thời gian. Hai sự kiện của hai kiện khác nhau có thể độc lập; việc sự kiện nào tới trước không tạo ra quan hệ trước–sau giữa hai kiện đó.

## 3. Từ điển thời gian phục vụ phân tích nghiệp vụ

### 3.1. Thời điểm sự kiện xảy ra

Trong bài, gọi là `occurred_at`: thời điểm được nguồn ghi nhận là lúc hành động nghiệp vụ xảy ra. Ví dụ, lúc nhân viên nhận bàn giao kiện hoặc lúc khách nhận hàng theo POD.

Đây là một **khẳng định có nguồn và bằng chứng**, không phải chân lý chỉ vì có định dạng ngày giờ. BA cần hỏi:

- Mốc này do thao tác nào tạo ra: quét tại chỗ, xác nhận giao hay nhập bổ sung sau ca?
- Đồng hồ thuộc thiết bị nào? Múi giờ và độ chính xác đã biết chưa?
- Có bằng chứng liên quan như biên bản bàn giao, POD hoặc biên nhận tiền không?
- Nếu nhân viên thao tác muộn so với hành động thực tế, trường này đang biểu thị hành động hay thời điểm nhập liệu?

Chẳng hạn, nhân viên giao hàng lúc 11:20 nhưng tới 11:35 mới bấm xác nhận. Nếu thiết bị chỉ ghi giờ bấm, không được tự gọi 11:35 là thời điểm khách thực nhận hàng. Có thể cần tách “thời điểm xác nhận trên thiết bị” khỏi “thời điểm giao được khai báo”, đồng thời ghi mức độ tin cậy của thông tin.

### 3.2. Thời điểm hệ thống nhận sự kiện

Gọi là `received_at`: thời điểm một ranh giới tiếp nhận đã xác định nhận được bản ghi. Ví dụ, nền tảng vận hành trung tâm tiếp nhận dữ liệu từ điện thoại.

Trong chuỗi đối tác → cổng tích hợp → nền tảng điều hành, mỗi bên có thể có giờ nhận riêng. Yêu cầu phải chỉ rõ đang nói tới bên nào. Không trộn giờ đối tác nhận với giờ nền tảng nội bộ nhận rồi dùng chúng như cùng một phép đo.

Một sự kiện có thể có nhiều lần chuyển tới. Cần phân biệt:

- **Lần nhận đầu:** lúc nền tảng nhận sự kiện lần đầu.
- **Các lần nhận lại:** các bản gửi lại của cùng sự kiện, được lưu để giải thích việc truyền nhận.
- **Sự kiện nghiệp vụ mới:** một hành động mới có định danh và bằng chứng riêng, không phải bản gửi lại.

Nhận lại một xác nhận giao không tạo thêm lần giao; nhận lại một bản ghi COD không tạo thêm tiền thu.

### 3.3. Thời điểm công nhận và thời điểm xử lý

Gọi là `accepted_at` nếu đơn vị cần lưu mốc sự kiện được chấp nhận theo quy tắc nghiệp vụ. Mốc này có thể muộn hơn giờ nhận khi phải đối chiếu chứng từ hoặc giải quyết xung đột.

Thời điểm hệ thống xử lý bản tin, hoàn tất ảnh hoặc cập nhật màn hình cũng có thể khác giờ nhận. Chúng phục vụ kiểm soát độ trễ nội bộ, không được thay thế giờ giao ngoài thực địa.

Không bắt buộc mọi quy trình phải hiển thị mọi mốc. Tuy nhiên, nếu một quyết định phụ thuộc vào mốc nào thì mốc đó phải có định nghĩa và nguồn kiểm chứng rõ ràng.

### 3.4. Múi giờ, độ chính xác và thông tin còn thiếu

Các mốc so sánh cần quy về cùng cơ sở thời gian nhưng vẫn giữ được giá trị gốc và múi giờ nguồn để giải thích. Với hành trình qua nhiều múi giờ, hai giờ cùng hiển thị “08:00” không nhất thiết cùng thời điểm.

Cũng cần phân biệt:

- Chính xác đến giây khác với bản kê chỉ ghi ngày.
- Giờ thực hiện được xác minh khác với giờ do người dùng khai báo bổ sung.
- Không có giờ sự kiện khác với sự kiện chưa xảy ra.
- Hai mốc bằng nhau do thiết bị chỉ ghi đến phút không chứng minh hai hành động đồng thời.

Nếu giờ nguồn nằm sau giờ hệ thống nhận, hãy kiểm tra múi giờ, đồng hồ và ý nghĩa trường. Không dùng một “độ trễ âm” để kết luận kiện đi ngược hành trình hoặc tự sửa giờ nguồn cho khớp. Hồ sơ chưa đủ tin cậy cần được đánh dấu chờ xác minh theo quy trình.

## 4. Sản phẩm mẫu: đọc hai trục thời gian trên một tình huống nhiều kiện

### 4.1. Dữ kiện và chính sách giả định

Tất cả thời điểm dưới đây thuộc ngày **12/08/2026, múi giờ UTC+07:00**. Đây là tình huống học tập, không phải dữ liệu vận hành thực tế.

- Đơn hàng `DH-410` có hai kiện `K410-1` và `K410-2`.
- Theo quy ước riêng của tình huống, vận đơn tổng `VD-410` liên kết cả hai kiện và cho phép theo dõi riêng từng kiện.
- Lần giao `LG-1A` áp dụng cho `K410-1`; lần giao `LG-1B` áp dụng cho `K410-2`. Hai nhân viên khác nhau phụ trách hai lần giao này.
- Tổng COD dự kiến là 1.000.000 đồng. Phân bổ đã được phê duyệt: `K410-1` thu 600.000 đồng nếu giao thành công; `K410-2` thu 400.000 đồng nếu giao thành công. Không suy quy tắc phân bổ này cho dịch vụ khác.
- Cho phép giao một phần. Chỉ hoàn tất vận đơn khi cả hai kiện được giao thành công theo điều kiện của dịch vụ. Chưa có thỏa thuận kết thúc nghĩa vụ bằng hoàn hàng trong tình huống này.
- POD hợp lệ của `K410-1` đủ để xác nhận kết quả lần giao khi đã có bàn giao cho nhân viên. Kết quả `K410-2` có lý do thất bại hợp lệ.
- Nhật ký phân loại tại kho bị giữ lại do mất kết nối. Xác nhận giao `K410-1` và bản ghi COD về muộn hơn thực tế; nhân viên phụ trách `K410-2` gửi dữ liệu bình thường.

### 4.2. Nhật ký quan sát được

| Mã sự kiện | Nội dung và đối tượng | Giờ xảy ra theo nguồn | Giờ nền tảng nhận | Bằng chứng/phạm vi |
|---|---|---|---|---|
| E01 | Bàn giao `K410-1` cho nhân viên giao | 09:00 | 09:01 | Bảng kê bàn giao đã xác nhận, gắn `LG-1A`. |
| E02 | Bàn giao `K410-2` cho nhân viên giao | 09:02 | 09:03 | Bảng kê bàn giao đã xác nhận, gắn `LG-1B`. |
| E03 | Giao thành công `K410-1` | 11:20 | 11:50 | POD hợp lệ, gắn `LG-1A`. |
| E04 | Giao thất bại `K410-2` | 11:25 | 11:26 | Lý do không gặp người nhận, gắn `LG-1B`. |
| E05 | Phân loại xong `K410-1` tại kho | 08:30 | 12:10 | Bản quét có nguồn xác định; gửi bù sau khi kho có mạng. |
| E06 | Ghi nhận thu COD của `K410-1` | 11:22 | 11:51 | Biên nhận 600.000 đồng, gắn `LG-1A`. |
| E03, bản nhận lại | Cùng xác nhận giao `K410-1` | 11:20 | 12:15 | Cùng định danh sự kiện và cùng POD, không phải lần giao mới. |

Chưa có bằng chứng nhân viên nộp tiền về đơn vị; cũng chưa có sự kiện giao lần sau của `K410-2`.

### 4.3. Những gì đã xảy ra khác với những gì hệ thống biết khi đó

Theo giờ xảy ra của các sự kiện hợp lệ, `K410-1` được phân loại lúc 08:30, bàn giao lúc 09:00, giao thành công lúc 11:20 và ghi nhận thu 600.000 đồng lúc 11:22. `K410-2` được bàn giao lúc 09:02 rồi giao thất bại lúc 11:25.

Theo thứ tự nhận, hệ thống biết kết quả thất bại của `K410-2` trước khi biết kết quả thành công của `K410-1`. Bản quét kho cũ còn tới sau cả POD và thông tin thu tiền.

| Thời điểm quan sát hệ thống | Có thể kết luận từ dữ liệu đã nhận |
|---|---|
| 11:30 | `K410-2` đã có kết quả giao thất bại. `K410-1` chưa có xác nhận giao về nền tảng, không được khẳng định đã giao hoặc chưa giao ngoài thực địa chỉ từ sự thiếu dữ liệu này. |
| 11:50, sau khi E03 được chấp nhận | `K410-1` giao thành công, thời điểm giao theo POD là 11:20. Vận đơn đang giao một phần, chưa hoàn tất. |
| 11:51, sau khi E06 được chấp nhận | Đã ghi nhận thu COD 600.000 đồng; chưa có căn cứ nói tiền đã được nộp hoặc đối soát hoàn tất. |
| 12:10 | E05 bổ sung lịch sử kho. Không đưa `K410-1` từ “giao thành công” trở lại “phân loại xong”. |
| 12:15 | Lưu việc nhận lại E03 nếu cần tra soát; không thêm lần giao, không đổi giờ giao và không phát sinh khoản thu mới. |

Đừng viết lại lịch sử nhận dữ liệu thành “hệ thống đã biết lúc 11:20”. Sau khi dữ liệu tới, hệ thống có thể biết rằng việc giao đã xảy ra lúc 11:20, nhưng nó chỉ biết thông tin đó từ 11:50.

### 4.4. Đo độ trễ tiếp nhận và thời gian nghiệp vụ

Khi các đồng hồ đủ tin cậy và cùng cơ sở thời gian:

```text
Độ trễ tiếp nhận = Thời điểm nhận đầu - Thời điểm xảy ra
```

Trong ví dụ:

- E03: 11:50 − 11:20 = 30 phút.
- E04: 11:26 − 11:25 = 1 phút.
- E05: 12:10 − 08:30 = 3 giờ 40 phút.
- E06: 11:51 − 11:22 = 29 phút.

Khoảng từ bàn giao E01 đến giao E03 là 2 giờ 20 phút theo các mốc nghiệp vụ được chấp nhận. Nếu lấy giờ nhận 11:50 trừ 09:01, kết quả 2 giờ 49 phút bị pha trộn với độ trễ truyền nhận, không còn đo đúng khoảng thời gian từ bàn giao đến giao.

Nếu giờ xảy ra chưa xác minh được, chưa nên tính một chỉ số nghiệp vụ có vẻ chính xác đến từng phút. Có thể báo riêng “thiếu mốc đủ tin cậy” thay vì thay giờ nhận vào mà không công bố.

### 4.5. Bộ quyết định hoàn chỉnh cho ca DH-410

Đầu ra BA của ca này là bảng quyết định bên dưới, dùng cùng các tiêu chí TC1–TC8 ở mục 7 để kiểm thử từ lúc nhận bản ghi đến kết quả hiển thị. Giả định mỗi sự kiện đủ điều kiện được công nhận ngay khi nhận; nếu có bước duyệt riêng, phải bổ sung giờ công nhận thực tế thay vì gộp vào giờ nhận.

| Đầu vào theo thứ tự nhận | Quyết định và bằng chứng | Đầu ra phải kiểm chứng được |
|---|---|---|
| E01, E02 | Công nhận hai bàn giao theo bảng kê, tách đúng kiện và lần giao. | Hai kiện thuộc hai lần giao đang thực hiện; chưa có kết quả cuối và chưa ghi nhận thu COD. |
| E04 lúc 11:26 | Công nhận lý do thất bại của LG-1B, không suy sang LG-1A. | K410-2 có lần giao thất bại; K410-1 chưa có kết quả về nền tảng. |
| E03 lúc 11:50 | Công nhận POD cho LG-1A vì đã có E01. | K410-1 đã giao lúc 11:20, nhận đầu 11:50; VD-410 giao một phần, chưa hoàn tất. |
| E06 lúc 11:51 | Công nhận biên nhận thu 600.000 đồng, khớp phần phân bổ của K410-1. | COD đã ghi nhận thu 600.000 đồng; chênh lệch trên kiện đã giao bằng 0; chưa xác nhận nộp tiền. |
| E05 lúc 12:10 | Công nhận là bản quét lịch sử trước bàn giao, không phải hành động kho mới. | Thêm phân loại lúc 08:30 vào hành trình K410-1, giữ kết quả đã giao và giữ giờ nhận E05 là 12:10. |
| E03 nhận lại lúc 12:15 | Cùng định danh nguồn và POD, chỉ thêm dấu vết nhận lại. | K410-1 vẫn có một kết quả giao thành công, giờ nhận đầu vẫn 11:50; không tạo thêm thông báo giao như sự kiện mới hoặc thêm tiền thu. |

**Kết quả bàn giao cho vận hành lúc 12:20:** DH-410/VD-410 chưa hoàn tất toàn bộ; K410-1 đã giao, lần LG-1B của K410-2 thất bại và chưa có lần giao tiếp theo. Tổng COD có biên nhận thu được công nhận là 600.000 đồng; phần phân bổ 400.000 đồng vẫn gắn với xử lý tiếp K410-2. Chưa được đóng nghĩa vụ nộp tiền hoặc đối soát. Báo cáo hành trình dùng giờ xảy ra đã được chấp nhận; báo cáo dữ liệu tới nền tảng dùng giờ nhận đầu, vì hai báo cáo trả lời hai câu hỏi khác nhau.

Ba lựa chọn thiết kế quan trọng:

1. **Giữ hai trục thời gian:** vừa đo đúng hành trình vật lý, vừa giải thích vì sao điều hành chưa thấy POD tại 11:30; không dựng lại một quá khứ mà hệ thống biết sớm hơn thực tế.
2. **Tổng hợp từ kiện và lần giao:** E03 không đóng toàn bộ đơn/vận đơn vì E04 là kết quả khác trên kiện khác. Cách này giữ được quyền giao một phần và trách nhiệm xử lý tiếp K410-2.
3. **Tách thu COD khỏi nộp tiền và khỏi số lần nhận tin:** biên nhận E06 là căn cứ ghi nhận thu; số bản nhận E03 không phải căn cứ tính tiền. Nhờ vậy dữ liệu gửi bù không tạo doanh số thu ảo hay che việc chưa nộp tiền.

**Nhánh ngoại lệ cần đặc tả thêm:** Nếu E03 tới nhưng thiếu POD bắt buộc, lưu giờ nhận đầu 11:50 và đánh dấu chờ bằng chứng; chưa công nhận giao thành công chỉ để khớp nhật ký. Khi POD bổ sung được xác minh, giữ mốc giao theo bằng chứng và ghi riêng giờ công nhận. Trong thời gian chờ, màn hình nói rõ “đã nhận xác nhận, chờ POD”, không tự chuyển thành thất bại. Đây là nhánh giả định kiểm thử, không thay đổi kết quả chính vốn đã có POD hợp lệ.

## 5. Quy tắc chuyển trạng thái khi dữ liệu đến khác thứ tự

Sơ đồ dưới đây mô tả quyết định nghiệp vụ khi nhận dữ liệu, không phải trình tự di chuyển vật lý của kiện. Thời điểm nhận được giữ ngay từ đầu để việc kiểm tra hoặc chờ bằng chứng không làm mất dấu vết tiếp nhận.

```mermaid
flowchart TD
    A["Nhận bản ghi và giữ giờ nhận đầu"] --> B{"Đúng kiện và lần giao?"}
    B -- "Chưa rõ" --> C["Chờ xác minh, không suy kết quả giao"]
    B -- "Đúng" --> D{"Cùng sự kiện đã có?"}
    D -- "Có" --> E["Lưu lần nhận lại, không thêm tác động"]
    D -- "Không" --> F{"Đủ bằng chứng và quan hệ nghiệp vụ?"}
    F -- "Thiếu hoặc mâu thuẫn" --> C
    F -- "Đủ" --> G{"Vai trò của sự kiện?"}
    G -- "Lịch sử tới muộn" --> H["Bổ sung hành trình, không tự lùi trạng thái"]
    G -- "Kết quả cần công nhận" --> I["Công nhận trong phạm vi kiện và lần giao"]
    H --> J["Tổng hợp vận đơn và COD theo quy tắc riêng"]
    I --> J
```

### 5.1. Không dùng “bản tin đến cuối cùng thắng”

Trạng thái hiện tại phải phản ánh các sự kiện đã được chấp nhận cùng quy tắc chuyển trạng thái, không chỉ phản ánh dòng nhận cuối cùng. E05 tới muộn nhưng là hoạt động kho trước giao hàng, vì vậy không được làm lùi trạng thái đã giao của `K410-1`.

Điều này không có nghĩa trạng thái luôn chỉ được tiến về phía trước. Một kiện đã giao có thể phát sinh nghiệp vụ thu hồi hoặc hoàn theo quy trình riêng. Nhưng đó phải là sự kiện mới, có lý do và bằng chứng phù hợp, không phải hệ quả của một bản quét cũ tới muộn.

### 5.2. Không chỉ sắp xếp giờ xảy ra rồi áp dụng máy móc

Giờ xảy ra giúp dựng hành trình, nhưng không đủ để quyết định mọi chuyển trạng thái. BA còn phải kiểm tra:

1. Đúng kiện, vận đơn và lần giao hay chưa?
2. Nguồn nào chịu trách nhiệm cho sự kiện này?
3. Bằng chứng và các điều kiện chuyển trạng thái đã đủ chưa?
4. Sự kiện là hành động mới, bản nhận lại hay thông tin điều chỉnh?
5. Có quan hệ nghiệp vụ bắt buộc nào bị thiếu hoặc mâu thuẫn không?

Hai sự kiện có cùng giờ vẫn có thể có quan hệ trước–sau theo bảng kê bàn giao. Hai sự kiện có giờ khác nhau vẫn có thể mâu thuẫn nếu cùng một lần giao vừa có POD thành công vừa có kết quả “không gặp người nhận”. Không giải quyết mâu thuẫn bằng cách tự chọn sự kiện có giờ lớn hơn.

### 5.3. Tách kết quả kiểm tra sự kiện khỏi trạng thái hàng

Một mô hình nghiệp vụ có thể phân loại sự kiện thành:

| Kết quả kiểm tra | Ý nghĩa vận hành | Cách tác động đến trạng thái |
|---|---|---|
| Chấp nhận | Đủ điều kiện và bằng chứng theo quy trình. | Tính lại kết quả trong đúng phạm vi đối tượng. |
| Ghi nhận lịch sử | Sự kiện hợp lệ nhưng cũ hơn, không tạo thay đổi trạng thái hiện tại. | Bổ sung hành trình, không tự làm lùi trạng thái. |
| Bản nhận lại | Cùng sự kiện nghiệp vụ đã tồn tại. | Không phát sinh tác động lần thứ hai. |
| Chờ xác minh | Thiếu bằng chứng, không rõ đồng hồ hoặc có mâu thuẫn chưa giải quyết. | Không công nhận kết quả đang tranh chấp chỉ vì dữ liệu vừa tới. |
| Không chấp nhận | Có kết luận không đủ điều kiện sử dụng cho nghiệp vụ. | Giữ dấu vết và lý do; không dùng để chuyển trạng thái. |

Các tên gọi là gợi ý cho việc đặc tả, không phải bộ trạng thái bắt buộc của mọi phần mềm. “Chờ xác minh” của bản ghi dữ liệu không nhất thiết đồng nghĩa kiện vật lý đang bị giữ tại kho.

### 5.4. Không biến mất kết nối thành lỗi nghiệp vụ tự động

Chưa nhận POD không đồng nghĩa giao thất bại. Chưa có bản quét nhận kho không đồng nghĩa hàng đã mất. Khi vượt ngưỡng thiếu cập nhật do đơn vị quy định, có thể tạo việc kiểm tra, liên hệ người phụ trách theo quy trình và hiển thị “chưa có cập nhật mới”. Không tự tạo kết quả giao hay kết luận trách nhiệm chỉ để hoàn thiện dòng trạng thái.

Ngưỡng cảnh báo cần được chủ quy trình phê duyệt theo tuyến, điểm vận hành và giờ làm việc. Bài này không đưa ra một số phút áp dụng cho mọi kho, mọi tuyến.

## 6. Ảnh hưởng đến giao một phần, bàn giao trách nhiệm và COD

### Giao một phần và lần giao tiếp theo

Trong tình huống `VD-410`, hai kết quả đến khác thứ tự không làm thay đổi phạm vi của chúng. Kết quả E03 chỉ đóng `LG-1A` cho `K410-1`; E04 chỉ ghi nhận thất bại `LG-1B` cho `K410-2`.

Nếu `K410-2` được giao lại vào ngày sau, phải có lần giao mới. Một bản tin thất bại gửi muộn của `LG-1B` không được xóa kết quả thành công đã được xác minh của lần giao mới. Lịch sử vẫn cần giữ lần thất bại cũ để giải thích số lần giao và chi phí vận hành.

### Trách nhiệm qua bàn giao

Giờ bản quét tới nền tảng không đủ để xác định ai đang giữ hàng tại một thời điểm trong quá khứ. Cần đối chiếu biên bản hoặc bảng kê bàn giao, người giao, người nhận, phạm vi kiện và quy tắc công nhận bàn giao.

Ví dụ, bản quét “nhận tại kho B” tới muộn hơn bản ghi “xuất kho B” không tự chứng minh kho B xuất trước khi nhận. BA phải kiểm tra mốc sự kiện và chứng từ liên quan. Ngược lại, chỉ có giờ khai báo nhận sớm hơn cũng không thay thế được xác nhận bàn giao mà quy trình yêu cầu.

Nếu hai đơn vị cùng có khoảng trách nhiệm bị chồng lấn hoặc thiếu đoạn, ghi rõ khoảng cần xác minh. Không lấy thứ tự nhận dữ liệu làm phán quyết mặc định về trách nhiệm tổn thất.

### COD: phân biệt tiền phải thu, đã ghi nhận thu và đã nộp

Với giả định đã nêu, trạng thái cuối dữ liệu ví dụ là:

| Khoản theo dõi | Giá trị/kết luận |
|---|---|
| Tổng COD dự kiến ban đầu | 1.000.000 đồng. |
| Phân bổ cho kiện đã giao | 600.000 đồng của `K410-1`. |
| COD đã có biên nhận thu được chấp nhận | 600.000 đồng, sự kiện E06. |
| Phần phân bổ chưa được ghi nhận thu | 400.000 đồng của `K410-2`, còn phụ thuộc xử lý tiếp theo. |
| Tiền nhân viên đã nộp và đơn vị đã xác nhận nhận | Chưa có dữ kiện để kết luận. |
| Chênh lệch thu so với phân bổ cho kiện đã giao | 600.000 − 600.000 = 0 đồng. |

Không coi 400.000 đồng của kiện giao thất bại là tiền nhân viên thu thiếu. Cũng không suy “đã đối soát xong” từ việc số thu khớp phân bổ của kiện đã giao.

Nếu bản ghi thu về sau thời điểm chốt bảng kê COD, cần nêu rõ kỳ nào ghi nhận nghiệp vụ và cách bổ sung/điều chỉnh bảng kê đã chốt theo chính sách kế toán, vận hành được phê duyệt. Không âm thầm sửa bảng kê cũ hoặc đổi giờ thu thành giờ nhận dữ liệu. Dấu vết điều chỉnh phải cho biết khoản nào được bổ sung, nguồn chứng từ và ai chấp nhận.

## 7. Chuyển khác biệt thời gian thành yêu cầu và tiêu chí nghiệm thu

### 7.1. Những quyết định BA cần chốt với vận hành

| Nội dung cần thống nhất | Câu hỏi cụ thể |
|---|---|
| Định nghĩa mốc | “Giờ giao” trên mỗi màn hình là giờ POD xác nhận, giờ nhân viên thao tác hay giờ hệ thống nhận? |
| Nguồn bằng chứng | Loại sự kiện nào cần bản quét, POD, biên bản bàn giao hoặc biên nhận COD? |
| Ranh giới tiếp nhận | Giờ nhận do nền tảng nào ghi, có tách lần nhận đầu khỏi lần nhận lại không? |
| Quy tắc thời gian | Múi giờ, độ chính xác và cách xử lý thiếu giờ/đồng hồ không đáng tin là gì? |
| Dữ liệu muộn | Sự kiện nào chỉ bổ sung lịch sử, sự kiện nào cần kiểm tra lại kết quả đang hiển thị? |
| Ngoại lệ | Ai xử lý sự kiện thiếu quan hệ bàn giao hoặc có hai kết quả giao trái nhau? |
| Báo cáo | Báo cáo mô tả việc đã xảy ra trong kỳ hay thông tin nhận được trong kỳ? Có ghi thời điểm chốt không? |
| Truy vết | Có xem được giá trị nguồn, bằng chứng, lần nhận và lý do công nhận hoặc không công nhận không? |

BA không cần bắt đầu bằng lựa chọn công nghệ đồng bộ. Trước hết phải thống nhất những quyết định trên để việc truyền dữ liệu không làm sai vận hành.

### 7.2. Mẫu dữ liệu nghiệp vụ tối thiểu để tra soát

Tùy loại sự kiện, hồ sơ cần có: định danh sự kiện tại nguồn; loại sự kiện; mã kiện; liên kết vận đơn và đơn hàng; mã lần giao nếu có; người/điểm vận hành tạo bản ghi; thời điểm xảy ra kèm múi giờ và ý nghĩa; thời điểm nhận đầu tại nền tảng; các lần nhận lại; tham chiếu bằng chứng; kết quả kiểm tra và lý do.

Với khoản COD, cần thêm số tiền, loại tiền, nghĩa vụ thu được phân bổ, tham chiếu biên nhận và liên kết bảng kê khi đã có. “11:51, COD 600.000” nhưng không rõ đó là giờ thu hay giờ nhận bản ghi vẫn chưa đủ cho đối soát.

### 7.3. Các tiêu chí nghiệm thu minh họa

**TC1 — Xác nhận giao tới muộn:** Với E01 đã được chấp nhận và POD E03 hợp lệ, khi nhận E03 lúc 11:50, hệ thống ghi nhận thời điểm giao là 11:20, giờ nhận đầu là 11:50. Màn hình không thể hiện 11:50 là giờ khách nhận hàng.

**TC2 — Bản quét cũ tới sau kết quả giao:** Với `K410-1` đã được công nhận giao thành công, khi E05 tới lúc 12:10 và được xác nhận hợp lệ, hành trình bổ sung phân loại lúc 08:30. Trạng thái hiện tại vẫn là giao thành công; phải truy được giờ E05 thực sự tới nền tảng.

**TC3 — Không nhân đôi sự kiện:** Khi nhận lại cùng E03 lúc 12:15 với cùng định danh nguồn và cùng nội dung, hệ thống không thêm lần giao hoặc gửi lại tác động nghiệp vụ như một lần giao mới. Giờ nhận đầu 11:50 không bị thay thế bởi 12:15.

**TC4 — Giao một phần:** Khi E03 và E04 đều được chấp nhận, chỉ `K410-1` có kết quả thành công. `K410-2` vẫn có lần giao thất bại; `VD-410` không được đánh dấu hoàn tất toàn bộ.

**TC5 — COD độc lập với việc nhận lại POD:** Khi E06 được chấp nhận, số tiền ghi nhận thu là 600.000 đồng. Việc nhận lại E03 hoặc E06 không làm tăng số tiền. Không hiển thị đã nộp quỹ nếu chưa có chứng từ nộp và xác nhận tương ứng.

**TC6 — Đồng hồ hoặc giờ nguồn không đáng tin:** Khi giờ xảy ra nằm sau giờ nhận và chưa giải thích được bằng múi giờ hay định nghĩa trường, hồ sơ được đưa vào luồng kiểm tra theo quy tắc đã chốt. Không tự sửa giá trị gốc, không chốt chỉ số đúng hạn dựa trên mốc chưa đủ tin cậy.

**TC7 — Hai kết quả mâu thuẫn cùng lần giao:** Khi có cả thành công và thất bại cho cùng kiện, cùng lần giao mà chưa có bằng chứng xác định bản nào được công nhận, hệ thống ghi rõ xung đột và người chịu trách nhiệm xử lý. Không chọn kết quả chỉ vì nhận sau hoặc có giờ xảy ra lớn hơn.

**TC8 — Báo cáo đúng hạn và báo cáo nhận dữ liệu:** Giả sử cam kết giao trước 11:30 và chỉ số đúng hạn dùng giờ giao theo POD đã được xác minh. E03 được tính giao lúc 11:20; đồng thời chỉ số độ trễ dữ liệu ghi 30 phút. Báo cáo chốt dữ liệu lúc 11:30 không được giả định đã biết E03; nếu cập nhật lại sau 11:50 phải thể hiện đây là dữ liệu bổ sung sau chốt theo chính sách báo cáo.

Các tiêu chí này phải được kiểm tra cả trạng thái hàng, lịch sử sự kiện, màn hình thời gian và kết quả COD. Chỉ thấy nhãn “đã giao” đúng chưa chứng minh toàn bộ nghiệp vụ đúng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Gọi 11:50 là “giờ giao” của E03. | Dùng giờ nền tảng nhận thay giờ POD; kiện có thể bị tính trễ dù giao đúng hạn. | Sai: giờ giao = giờ nhận. Đúng: hiển thị giờ giao 11:20 và giờ nhận đầu 11:50 với nhãn riêng; kiểm tra nguồn của từng mốc. |
| E05 tới cuối nên đổi kiện đã giao về phân loại. | Đồng nhất bản tin mới nhận với hoạt động mới xảy ra; điều hành có thể phân công xử lý lại một kiện đã giao. | Kiểm tra loại sự kiện và quan hệ phân loại → bàn giao → giao; bổ sung E05 vào lịch sử lúc 08:30, giữ kết quả giao được công nhận. |
| Cứ sắp xếp giờ nguồn rồi chấp nhận mọi dòng. | Đồng hồ hoặc bằng chứng chưa tin cậy vẫn được coi là đúng, che mất hai kết quả trái nhau trong cùng lần giao. | Kiểm tra múi giờ, ý nghĩa trường và POD/bàn giao trước; mâu thuẫn chưa giải quyết phải vào danh sách xác minh, không tự chọn giờ lớn hơn. |
| Nhận lại E03/E06 thì thêm một lần giao hoặc thêm 600.000 đồng. | Không phân biệt sự kiện nghiệp vụ với lần truyền nhận; số lần giao và COD bị nhân đôi. | Đối chiếu định danh tại nguồn, phạm vi kiện/lần giao và chứng từ; cùng sự kiện chỉ bổ sung lần nhận, giữ nguyên giờ nhận đầu và tác động đã ghi. |
| Chưa thấy POD nên tự đánh dấu giao thất bại. | Lấy sự thiếu dữ liệu làm kết quả thực địa; có thể phát sinh giao lại hoặc khiếu nại không cần thiết. | Hiển thị chưa có cập nhật/chờ bằng chứng; mở việc kiểm tra theo ngưỡng đã phê duyệt, chỉ ghi thất bại khi có kết quả hợp lệ. |
| Lấy 1.000.000 trừ 600.000 rồi quy nhân viên thu thiếu 400.000 đồng. | Bỏ qua giao một phần và phân bổ theo kiện, đồng thời dễ nhầm tiền đã thu với tiền đã nộp. | So số thu của K410-1 với phân bổ 600.000; theo dõi riêng K410-2 chưa giao và nghĩa vụ nộp tiền chưa có chứng từ. |
| Sửa giờ nguồn cho nhỏ hơn giờ nhận để xóa độ trễ âm. | Làm mất bằng chứng gốc và tạo chỉ số có vẻ đúng nhưng không giải thích được. | Giữ giá trị gốc, kiểm tra múi giờ/đồng hồ/ý nghĩa trường; ghi kết luận xác minh và mốc công nhận riêng, chưa tính KPI từ mốc đang tranh chấp. |

## Bài thực hành

Bốn bài dưới đây là **bốn ca độc lập**, không cộng dồn kiện hoặc COD với nhau hay với DH-410. Toàn bộ thời điểm trong từng ca thuộc múi giờ UTC+07:00; tiền tệ là đồng Việt Nam. Chỉ dùng dữ kiện được cung cấp.

### Bài 1 — Hai dòng thời gian cơ bản

Ngày 20/08/2026, kiện K510 không thu COD, lần giao LG-510 có các bản ghi sau. Đồng hồ và bằng chứng đều hợp lệ, đúng chuỗi nghiệp vụ; đơn vị công nhận từng bản ghi ngay khi nhận.

| Sự kiện | Giờ xảy ra | Giờ nhận đầu |
|---|---|---|
| N510: nhận kho | 08:10 | 08:12 |
| H510: bàn giao cho nhân viên giao của LG-510 | 08:40 | 08:42 |
| P510: giao thành công, có POD hợp lệ | 10:05 | 10:29 |

**Đầu ra:** Lập bảng độ trễ tiếp nhận cho ba sự kiện; tính khoảng từ bàn giao đến giao theo giờ nghiệp vụ; viết hai dòng diễn giải trạng thái mà nền tảng có thể công bố lúc 10:15 và 10:30. Không suy thất bại chỉ từ việc thiếu cập nhật.

### Bài 2 — Bản quét lịch sử và bản nhận lại

Ngày 22/08/2026, K620 đã được bàn giao hợp lệ cho LG-620 lúc 09:00 và nền tảng đã biết việc bàn giao. Bản P620 xác nhận giao thành công lúc 11:00, nhận đầu và được công nhận lúc 11:40 với POD hợp lệ. Lúc 12:05, bản quét S620 về nền tảng, ghi phân loại lúc 08:15 với bằng chứng hợp lệ. Lúc 12:10, thiết bị gửi lại P620 với cùng định danh nguồn và cùng POD. Không có nghiệp vụ thu hồi/hoàn hoặc khoản COD.

**Đầu ra:** Viết bảng quyết định cho P620 ban đầu, S620 và P620 nhận lại. Mỗi dòng nêu tác động lên lịch sử, trạng thái hiện tại, số kết quả giao thành công và giờ nhận đầu của P620; ghi rõ bản nào không được phát sinh thông báo “giao thành công mới” lần thứ hai.

### Bài 3 — COD tới sau kỳ chốt

Ngày 26/08/2026, vận đơn VD-730 có K730-A được phân bổ thu 300.000 đồng và K730-B được phân bổ thu 500.000 đồng. Cả hai kiện đều có bàn giao và POD được công nhận; kết quả giao A và B lần lượt đã về nền tảng lúc 13:10 và 13:20. Dịch vụ tách kết quả giao đã được công nhận khỏi xử lý chênh lệch COD. Các biên nhận dưới đây xác thực số tiền thực thu và được chấp nhận khi nhận; B còn thiếu tiền so với nghĩa vụ được phân bổ.

| Biên nhận | Kiện | Tiền thực thu | Giờ thu | Giờ nhận đầu |
|---|---|---|---|---|
| C730-A | K730-A | 300.000 đồng | 13:12 | 13:40 |
| C730-B | K730-B | 450.000 đồng | 13:22 | 14:05 |

Bảng kê dữ liệu nhận trong ca đã chốt lúc 14:00. Chính sách cho phép bảng bổ sung sau chốt, phải liên kết bảng gốc và không xóa số liệu đã chốt. Chưa có chứng từ nộp tiền của cả A và B.

**Đầu ra:** Lập đối chiếu tại 14:10 gồm nghĩa vụ của các kiện đã giao, tổng thực thu có chứng từ, chênh lệch và tình trạng nộp tiền. Viết cách trình bày bảng gốc lúc 14:00 và bảng bổ sung để người đọc phân biệt dữ liệu chưa về với thiếu tiền thực sự; không lấy giờ nhận 14:05 làm giờ thu.

### Bài 4 — Lần giao cũ và xung đột trong lần giao mới

K840 có LG-840-1 thất bại với sự kiện F840 xảy ra ngày 28/08/2026 lúc 16:20, nhận đầu và được công nhận lúc 16:21. Ngày 29/08/2026, LG-840-2 có bàn giao hợp lệ và POD P840 xác nhận giao thành công lúc 09:40, nhận và được công nhận lúc 09:45. Lúc 10:15 ngày 29/08, nền tảng nhận lại F840 với cùng định danh và cùng nội dung. Lúc 10:20 nhận sự kiện mới X840 cho **LG-840-2**, ghi “người nhận từ chối” lúc 09:42 nhưng chưa có bằng chứng giải thích mâu thuẫn với P840. Ca này không có COD.

Chính sách vận hành của ca: không tự đảo kết quả đã được công nhận khi có kết quả mới mâu thuẫn; gắn cờ tranh chấp, giữ dấu vết và giao điều phối đối chiếu bằng chứng trước khi quyết định điều chỉnh.

**Đầu ra:** Lập hai dòng quyết định cho F840 nhận lại và X840; nêu phạm vi lần giao, trạng thái sự kiện, cách hiển thị kết quả kiện và dữ kiện điều phối cần kiểm tra. Viết hai tiêu chí Given–When–Then: một cho bản nhận lại của lần cũ, một cho xung đột của lần mới.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Độ trễ N510 = 2 phút, H510 = 2 phút, P510 = 24 phút. Khoảng bàn giao → giao = 10:05 − 08:40 = 1 giờ 25 phút, vì đây là hai mốc nghiệp vụ cùng cơ sở thời gian. Lúc 10:15, nền tảng đã biết kiện được bàn giao nhưng chưa có kết quả giao; không thể khẳng định giao thất bại hay giao thành công ngoài thực địa. Lúc 10:30, có thể công bố đã giao lúc 10:05, nhận đầu lúc 10:29. Dùng 10:29 làm giờ giao sẽ trộn độ trễ thông tin vào thời gian giao.

**Bài 2.** Bảng kết quả tham chiếu:

| Bản ghi | Lịch sử và trạng thái | Số kết quả giao thành công | Giờ nhận đầu P620 |
|---|---|---|---|
| P620 lúc 11:40 | Thêm kết quả giao lúc 11:00; K620 đã giao. | 1 | 11:40 |
| S620 lúc 12:05 | Thêm phân loại lúc 08:15; K620 vẫn đã giao. | 1 | 11:40 |
| P620 lúc 12:10 | Thêm dấu vết nhận lại; không thêm lần giao hay thông báo giao mới. | 1 | 11:40 |

S620 mô tả hoạt động trước bàn giao nên chỉ bổ sung hành trình. P620 nhận lại không phải hành động mới nên không được gây tác động lần hai hoặc ghi đè giờ nhận đầu.

**Bài 3.** Nghĩa vụ của hai kiện đã giao = 300.000 + 500.000 = 800.000 đồng. Thực thu có biên nhận tại 14:10 = 300.000 + 450.000 = 750.000 đồng; chênh lệch thực thu trừ nghĩa vụ = −50.000 đồng, cần xử lý thiếu 50.000 đồng ở K730-B. Chưa có chứng từ nộp tiền nên chưa kết luận đã nộp hoặc hoàn tất đối soát. Bảng gốc lúc 14:00 giữ 300.000 đồng đã có chứng từ thu và ghi K730-B chưa nhận biên nhận, không kết luận toàn bộ 500.000 đồng là thất thoát. Bảng bổ sung liên kết C730-B, giờ thu 13:22, nhận đầu 14:05, thêm 450.000 đồng và thể hiện tổng sau bổ sung 750.000 đồng cùng khoản thiếu 50.000 đồng. Không vừa cộng 450.000 vào bảng gốc vừa cộng lại trong tổng hợp; số liệu gốc vẫn truy được để giải thích điều đã biết tại thời điểm chốt.

**Bài 4.** F840 chỉ thuộc LG-840-1 và là bản nhận lại: giữ lần thất bại cũ, giữ giờ nhận đầu ngày 28/08 lúc 16:21, không làm lùi kết quả LG-840-2. X840 thuộc LG-840-2, là sự kiện mới nhưng chờ xác minh vì mâu thuẫn với POD đã công nhận. Hiển thị kết quả đã giao được công nhận kèm cờ tranh chấp và hồ sơ xử lý, không lặng lẽ đổi thành thất bại. Điều phối kiểm tra mã kiện/lần giao, nhân viên, POD, nguồn kết quả từ chối, ý nghĩa mốc giờ và chứng từ bàn giao để quyết định; chưa quy trách nhiệm chỉ theo bản tin tới sau.

- **Given** LG-840-2 đã được công nhận thành công và F840 của LG-840-1 đã tồn tại, **When** nhận lại F840 lúc 10:15, **Then** chỉ thêm dấu vết nhận lại, giữ kết quả lần mới và số lần giao bằng 2, vì không phát sinh hành động giao mới.
- **Given** P840 của LG-840-2 đã được công nhận, **When** nhận X840 mâu thuẫn nhưng chưa đủ bằng chứng xử lý, **Then** X840 chờ xác minh, kiện hiển thị cờ tranh chấp với kết quả đã công nhận và có việc đối chiếu cho điều phối, vì giờ 09:42 hoặc giờ nhận 10:20 không tự tạo quyền thay thế POD.

</details>

## Câu hỏi tự kiểm tra

Sử dụng đúng dữ liệu `DH-410` ở mục 4; không giả định thêm lần giao, khoản thu hay chứng từ nộp tiền.

1. Tại 11:30, vì sao chưa thể kết luận `K410-1` giao thất bại? Phân biệt điều người điều hành biết khi đó với điều biết sau khi nhận đủ dữ liệu.
2. Lập thứ tự sự kiện của riêng `K410-1` theo giờ xảy ra và theo giờ nhận đầu. Chỉ ra sự kiện nào khiến hai thứ tự khác nhau rõ nhất.
3. Tại 12:20, kết luận trạng thái hai kiện, vận đơn và khoản COD đến mức nào là có bằng chứng?
4. Nếu cam kết giao trước 11:30 như TC8, `K410-1` có đạt chỉ số đúng hạn theo chính sách giả định không? Vì sao không lấy 11:50 làm giờ giao?
5. Một đề xuất nói: “Cứ lấy bản tin nhận cuối cùng làm trạng thái hiện tại để màn hình luôn mới.” Dùng E05 và bản nhận lại E03 để phản biện.
6. Nếu bỏ giả định về độ tin cậy của POD và giờ thiết bị, còn đủ cơ sở khẳng định giao lúc 11:20 không? Nêu dữ liệu cần xác minh, không tự đặt lại thời gian.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tại 11:30, nền tảng chưa có xác nhận giao của `K410-1`. Thiếu thông tin không tương đương kết quả thất bại. Sau 11:50, có thể xác nhận hồi cứu rằng kiện đã giao lúc 11:20 theo POD được chấp nhận, đồng thời giữ sự thật rằng dữ liệu chỉ về lúc 11:50.
2. Theo giờ xảy ra: E05 → E01 → E03 → E06. Theo giờ nhận đầu: E01 → E03 → E06 → E05. Bản nhận lại E03 không phải một sự kiện nghiệp vụ mới. E05 là ví dụ rõ nhất của bước kho cũ tới muộn.
3. `K410-1` giao thành công; lần giao hiện có của `K410-2` thất bại; vận đơn giao một phần, chưa hoàn tất. COD có biên nhận thu được chấp nhận là 600.000 đồng, khớp phân bổ cho kiện đã giao. Chưa đủ dữ liệu kết luận đã nộp quỹ hay hoàn tất đối soát. Phần 400.000 đồng chưa thu không mặc nhiên là chênh lệch thất thoát.
4. Có, vì chính sách giả định dùng giờ giao đã được xác minh là 11:20, trước 11:30. Giờ 11:50 đo lúc thông tin về nền tảng. Nếu một hợp đồng có nghĩa vụ gửi xác nhận trong hạn riêng, phải đánh giá nghĩa vụ đó bằng chỉ số khác, không trộn với giờ giao thực địa.
5. E05 sẽ làm màn hình lùi sai về phân loại dù hàng đã giao. Nhận lại E03 có thể khiến hệ thống hiểu nhầm có lần giao mới nếu không nhận diện cùng sự kiện. “Mới nhận” không đồng nghĩa “mới xảy ra” hoặc “có hiệu lực thay thế”.
6. Chưa đủ cơ sở chốt chính xác mốc 11:20. Cần kiểm tra ý nghĩa trường giờ, múi giờ, tình trạng đồng hồ, thời điểm lập POD và bằng chứng giao liên quan. Giữ nguyên dữ liệu nguồn cùng trạng thái cần xác minh; không thay giờ nhận vào như giờ giao.

</details>

## Checklist nghiệm thu

- [ ] Mỗi loại sự kiện chỉ rõ đối tượng tác động: kiện, vận đơn, lần giao hoặc khoản COD; không đóng toàn bộ đơn từ một kiện.
- [ ] Từ điển dữ liệu định nghĩa giờ xảy ra, ranh giới nhận đầu và giờ công nhận; nhãn màn hình khớp ý nghĩa trường.
- [ ] Nhật ký lưu giá trị giờ nguồn, múi giờ, độ chính xác và tham chiếu bằng chứng để giải thích được phép so sánh thời gian.
- [ ] Ca POD tới muộn hiển thị đúng giờ giao theo bằng chứng và giờ nhận riêng, không tự suy giao thất bại trong khoảng mất cập nhật.
- [ ] Ca bản quét kho cũ tới sau POD chỉ bổ sung hành trình, không tự làm lùi kiện đã giao.
- [ ] Ca nhận lại cùng sự kiện giữ giờ nhận đầu, không tăng số lần giao, tiền thu hoặc thông báo nghiệp vụ mới.
- [ ] Ca hai kết quả trái nhau trong cùng lần giao có trạng thái xác minh, người xử lý và dấu vết quyết định; không chọn bản nhận sau làm kết luận mặc định.
- [ ] Vận đơn nhiều kiện có quy tắc tổng hợp rõ cho giao một phần, giao lại và điều kiện hoàn tất toàn bộ.
- [ ] Đối chiếu COD tách nghĩa vụ theo kiện đã giao, biên nhận thực thu, chứng từ nộp tiền và khoản chênh lệch; bản nhận lại không được tính tiền hai lần.
- [ ] Báo cáo sau chốt thể hiện dữ liệu bổ sung và mốc chốt, giữ khả năng tra lại điều hệ thống đã biết khi chốt; giờ chưa tin cậy không được dùng chốt KPI.

## Tổng kết

Điểm cốt lõi khi phân tích mất mạng và sai thứ tự là giữ được đồng thời hai sự thật: **hàng đã trải qua điều gì** và **hệ thống biết điều đó từ khi nào**. Khi kết hợp đúng hai trục thời gian với phạm vi kiện, lần giao, bằng chứng và nghĩa vụ COD, BA mới đặc tả được trạng thái, chỉ số và trách nhiệm mà không để độ trễ thông tin làm sai nghiệp vụ.

## Tài liệu tham khảo

1. [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu chuẩn sự kiện truy xuất hàng hóa, đặc biệt ý nghĩa eventTime và recordTime. Khi áp dụng, không đồng nhất recordTime tại kho dữ liệu EPCIS với mọi trường received_at của các ranh giới tiếp nhận trong doanh nghiệp; phải xác nhận định nghĩa của từng hệ thống.
2. [GS1 — Core Business Vocabulary (CBV), tra cứu trong danh mục tiêu chuẩn GS1](https://www.gs1.org/standards): Tra cứu các thuật ngữ bước nghiệp vụ và tình trạng hàng để phân biệt ý nghĩa sự kiện với thứ tự bản tin được nhận; dùng cùng EPCIS khi thống nhất từ điển hành trình kho và giao nhận.
3. [IETF — RFC 3339: Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): Tra cứu cách biểu diễn dấu thời gian và độ lệch múi giờ để đối chiếu nhật ký từ nhiều nguồn; định dạng chuẩn không tự bảo đảm đồng hồ hoặc bằng chứng nghiệp vụ đáng tin.
