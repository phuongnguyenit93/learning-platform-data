# Phối hợp thiết kế, kỹ thuật và kiểm thử từ sớm

> **Trọng tâm bài học:** Đưa thiết kế, kỹ thuật và kiểm thử vào lúc vấn đề và phạm vi còn có thể thay đổi, để cùng phát hiện giả định rủi ro trước khi cam kết xây dựng. **Nguyên tắc cốt lõi:** Mỗi quyết định cần một câu hỏi rõ, bằng chứng phù hợp và người có thẩm quyền kết luận; phối hợp sớm không có nghĩa mọi người phải duyệt mọi chi tiết.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định người cần tham gia ở từng rủi ro khi vấn đề chưa có lời giải cố định.
- Phân biệt câu hỏi về giá trị, trải nghiệm, tính khả thi và khả năng kiểm chứng.
- Thiết kế một nhịp phối hợp nhẹ với người tham gia và đầu ra rõ ràng.
- Viết ví dụ hành vi và tiêu chí chấp nhận để các vai trò hiểu cùng một phạm vi.
- Xử lý bất đồng bằng bằng chứng, phép thử và quyết định có người chịu trách nhiệm.
- Thiết kế phép đo và điều kiện ra mắt gắn với trạng thái thật của sản phẩm.

Một tính năng có thể đúng với bản thiết kế nhưng vẫn không giải quyết được vấn đề của người dùng. Nó cũng có thể được người dùng yêu thích trong bản mẫu, nhưng quá đắt để vận hành hoặc không xử lý được các tình huống thất bại. Trong quản lý sản phẩm, phối hợp sớm giữa thiết kế, kỹ thuật và kiểm thử giúp nhóm phát hiện những khoảng trống này trước khi chúng trở thành mã nguồn, cam kết thời hạn hoặc sự cố sau ra mắt.

PM cần tạo điều kiện để các chuyên môn cùng xác định vấn đề, kiểm chứng giả thuyết, lựa chọn phạm vi và học từ kết quả. PM không cần thay nhà thiết kế quyết định mọi tương tác, thay kỹ sư chọn kiến trúc hoặc thay người kiểm thử viết toàn bộ bộ kiểm tra. Điều cần làm là giữ cho những quyết định đó cùng hướng đến một kết quả có giá trị cho người dùng và khả thi với nguồn lực hiện có.

## 1. “Từ sớm” bắt đầu ở đâu?

“Từ sớm” là khi nhóm còn có thể thay đổi cách giải quyết vấn đề với chi phí tương đối thấp. Nếu PM đã hứa ngày ra mắt, thiết kế đã hoàn tất và kỹ thuật chỉ còn nhiệm vụ ước lượng, khả năng cùng định hình giải pháp đã bị thu hẹp đáng kể.

Một cách làm dễ gây lãng phí là:

> PM chốt yêu cầu → thiết kế vẽ đủ màn hình → kỹ thuật xây → QA tìm lỗi → nhóm thương lượng cắt phạm vi sát ngày ra mắt.

Trong chuỗi này, mỗi vai trò nhận một gói công việc gần như đã chốt. Câu hỏi xuất hiện muộn thường bị coi là cản trở tiến độ, dù câu hỏi có thể rất quan trọng.

Cách phối hợp sớm đưa nhiều góc nhìn vào cùng một vòng học:

> Hiểu vấn đề → cùng nêu giả định → thử cách giải quyết → làm rõ hành vi → xây lát cắt nhỏ → quan sát kết quả → điều chỉnh.

Nhóm có thể quay lại bước trước khi có thông tin mới. Không cần đợi mọi thứ hoàn hảo mới phát triển; cũng không nên xây trong khi những điều chưa biết có rủi ro lớn vẫn bị che khuất.

```mermaid
flowchart TD
    A["Làm rõ vấn đề và dữ kiện"] --> B["PM, thiết kế, kỹ thuật và QA cùng nêu giả định"]
    B --> C["Chọn giả định rủi ro cao cần kiểm chứng"]
    C --> D["Nghiên cứu, thử bản mẫu hoặc thử kỹ thuật"]
    D --> E{"Đủ bằng chứng để chọn phạm vi?"}
    E -->|Chưa| C
    E -->|Có| F["Chốt ví dụ hành vi và người quyết định"]
    F --> G["Xây và kiểm thử lát cắt đầu cuối"]
    G --> H["Mở có kiểm soát và đo trạng thái thực"]
    H --> I["Xem kết quả và điều chỉnh"]
    I -->|Giả định bị bác bỏ| A
    I -->|Cần cải tiến| F
```

Mỗi lần chuyển bước cần có đầu ra để người khác kiểm tra: danh sách giả định ở C, kết quả phép thử ở D, ví dụ chấp nhận ở F và bằng chứng chạy đầu cuối ở G. Nhánh quay lại là cách giảm rủi ro bằng thông tin mới, không phải một vòng xin duyệt lại toàn bộ tài liệu.

### Bốn loại câu hỏi cần gặp nhau

| Góc nhìn | Câu hỏi điển hình | Bằng chứng có thể cần |
|---|---|---|
| Giá trị sản phẩm | Người dùng nào gặp vấn đề? Giải quyết có đáng ưu tiên hơn việc khác không? | Nghiên cứu, phản hồi hỗ trợ, dữ liệu hành vi, mục tiêu sản phẩm |
| Trải nghiệm và khả dụng | Người dùng có tìm thấy, hiểu và hoàn thành được việc không? | Sơ đồ hành trình, bản mẫu, quan sát thử tác vụ |
| Kỹ thuật và vận hành | Có thể cung cấp hành vi đó tin cậy trong hệ thống hiện có không? | Khảo sát hệ thống, thử nghiệm kỹ thuật, ràng buộc dữ liệu và tích hợp |
| Chất lượng và khả năng kiểm chứng | Đúng nghĩa là gì? Khi thất bại hoặc ở tình huống biên thì sao? | Ví dụ cụ thể, ma trận trạng thái, chiến lược kiểm thử và quan sát |

Những câu hỏi này không thuộc độc quyền của một chức danh. QA có thể phát hiện giả định về giá trị; kỹ sư có thể đề xuất một trải nghiệm đơn giản hơn; nhà thiết kế có thể chỉ ra rủi ro dữ liệu. Chuyên môn giúp nhóm hỏi sâu hơn, không tạo ranh giới cấm người khác đóng góp.

## 2. Vai trò và trách nhiệm trong một quyết định chung

Phối hợp tốt cần trách nhiệm rõ ràng. “Cùng chịu trách nhiệm” mà không có người kết luận sẽ khiến quyết định bị treo; “mỗi người lo phần mình” lại làm mất trách nhiệm đối với trải nghiệm đầu cuối.

| Vai trò | Đóng góp từ sớm | Không nên trở thành |
|---|---|---|
| PM | Làm rõ người dùng, kết quả mong muốn, ưu tiên, phạm vi và đánh đổi; đưa quyết định vượt thẩm quyền đến đúng người | Người chuyển tin giữa các bộ phận hoặc tự quyết mọi chi tiết chuyên môn |
| Thiết kế | Khám phá hành trình, mô hình thông tin, tương tác, nội dung và nhu cầu tiếp cận | Người chỉ trang trí giao diện sau khi hành vi đã chốt |
| Kỹ thuật | Nêu giới hạn, khả năng tái sử dụng, phụ thuộc, chi phí thay đổi, rủi ro vận hành và cách chia nhỏ | Đơn vị chỉ nhận yêu cầu rồi báo số ngày |
| Kiểm thử/QA | Đặt câu hỏi về hành vi, trạng thái, dữ liệu, điều kiện biên và bằng chứng chất lượng; thiết kế cách kiểm chứng | Cửa kiểm cuối cùng phải tự tìm mọi vấn đề trước ngày ra mắt |

Người lập trình vẫn chịu trách nhiệm về chất lượng mã và kiểm tra phù hợp ở mức mã nguồn. Có QA tham gia không chuyển toàn bộ trách nhiệm chất lượng sang QA. Tương tự, PM nghiệm thu hành vi nghiệp vụ không đồng nghĩa PM đã kiểm tra mọi rủi ro kỹ thuật.

Trong nhóm nhỏ không có QA chuyên trách, cần giao rõ ai thực hiện góc nhìn kiểm thử, ai kiểm tra chéo và ai quyết định chấp nhận rủi ro còn lại. Không nên bỏ hẳn hoạt động này vì thiếu một chức danh.

Mỗi quyết định quan trọng nên trả lời được:

1. Ai đề xuất và chuẩn bị bằng chứng?
2. Ai cần được tham vấn vì bị ảnh hưởng?
3. Ai có thẩm quyền kết luận?
4. Quyết định được ghi ở đâu và ai cần biết?
5. Khi nào hoặc khi có tín hiệu nào thì xem lại?

Ví dụ, PM có thể quyết định lùi một nhóm người dùng khỏi phạm vi đầu tiên sau khi tham vấn nhóm. Kỹ thuật quyết định phương án triển khai trong các ràng buộc đã thống nhất. Nếu một phương án tạo rủi ro vượt chính sách bảo mật hoặc thẩm quyền của nhóm, phải đưa đến người có thẩm quyền; không giải quyết bằng biểu quyết số đông trong buổi họp.

## 3. Sản phẩm mẫu: gói phối hợp cho luồng tự đổi lịch hẹn

Toàn bộ dữ kiện dưới đây là **tình huống giả định phục vụ học tập**, không phải quy tắc chung của mọi dịch vụ.

Một ứng dụng đặt lịch cho phép người dùng đặt hẹn nhưng muốn đổi lịch thì phải liên hệ hỗ trợ. Nhóm nhận thấy yêu cầu đổi lịch lặp lại trong các trao đổi hỗ trợ và muốn kiểm chứng liệu tự phục vụ có giảm công sức của người dùng hay không.

Đề xuất ban đầu của PM là: “Thêm nút Đổi lịch trong trang chi tiết lịch hẹn”. Đây mới là ý tưởng giải pháp. Trước khi triển khai, nhóm cần trả lời:

- Người dùng muốn đổi vì lý do gì, thường đổi trước giờ hẹn bao lâu?
- Họ cần đổi ngày, giờ, địa điểm hay cả người cung cấp dịch vụ?
- Hệ thống hiện có cho phép cập nhật lịch hay phải hủy rồi đặt lại?
- Một khung giờ có thể vừa bị người khác lấy trong lúc người dùng chọn không?
- Điều gì xảy ra nếu cập nhật thành công nhưng phản hồi về thiết bị bị mất?
- Người dùng đang dùng công nghệ hỗ trợ có hoàn thành được luồng không?
- Nhóm biết một lượt đổi lịch đã thực sự thành công bằng tín hiệu nào?

Sau trao đổi ban đầu, nhóm thống nhất **phạm vi đề xuất để thử nghiệm**, chưa coi đây là bằng chứng giải pháp đã có giá trị:

- Chỉ đổi giờ cho lịch hẹn thuộc tài khoản đang đăng nhập.
- Giữ nguyên dịch vụ, địa điểm và ngày hẹn; chưa xử lý đổi giá hoặc thanh toán.
- Chỉ cho phép đổi khi còn ít nhất 24 giờ trước thời điểm bắt đầu hiện tại.
- Mỗi lịch hẹn chỉ được đổi thành công một lần trong phạm vi thử nghiệm này.
- Nếu cập nhật thất bại, lịch cũ vẫn có hiệu lực.
- Thành công được xác nhận bằng trạng thái đã lưu trên hệ thống, không chỉ bằng việc người dùng bấm nút.

Những giới hạn này làm phạm vi nhỏ hơn, nhưng vẫn cần kiểm tra xem chúng có giải quyết được một nhóm nhu cầu đủ đáng kể hay không. Một luồng rất dễ xây nhưng hầu như không ai dùng được chưa chắc là lát cắt tốt.

### 3.1. Đầu vào và hành trình đầu cuối

Trong bản mẫu của ca học tập, tài khoản A sở hữu lịch H-01 lúc 10:00 ngày 16/03/2027, chưa đổi lần nào. Hệ thống nhận yêu cầu lúc 09:00 ngày 15/03/2027; mọi giờ trong ví dụ dùng cùng múi giờ UTC+07:00. Người dùng muốn chọn 14:00 ngày 16/03/2027 tại cùng dịch vụ và địa điểm, và khung giờ đó còn chỗ. Khoảng cách đến lịch hiện tại là 25 giờ nên thỏa điều kiện thời gian.

Hành trình cần bàn giao chung là: mở chi tiết lịch → xem điều kiện đổi → tải giờ trống → chọn 14:00 → xem lại giờ cũ và giờ mới → xác nhận → hệ thống kiểm tra lại điều kiện và lưu thay đổi → hiển thị 14:00 ở chi tiết và danh sách lịch. Chỉ sau xác nhận từ trạng thái đã lưu, hệ thống mới ghi nhận một lượt đổi thành công và dùng hết quyền đổi một lần của H-01. Đây là đặc tả đầu ra để phát triển và kiểm thử, không phải tuyên bố rằng sản phẩm đã được triển khai.

### 3.2. Sản phẩm đầu ra: bộ quy tắc và tiêu chí chấp nhận

PM, thiết kế, kỹ thuật và QA cùng rà soát bảng sau như một nguồn mô tả hành vi. Các điều kiện phải được hệ thống kiểm tra tại lúc nhận xác nhận, không chỉ lúc hiển thị nút. Trừ hàng nêu ngoại lệ, các điều kiện còn lại đều hợp lệ.

| Mã | Given: đầu vào hoặc trạng thái | When: hành động | Then: kết quả quan sát được |
|---|---|---|---|
| AC-01 | A sở hữu H-01, còn 25 giờ, chưa đổi, giờ mới cùng phạm vi và còn chỗ | A xác nhận chuyển sang 14:00 | Lưu lịch mới; chi tiết và danh sách hiển thị 14:00; ghi đúng một thành công và số lần đổi thành công bằng 1 |
| AC-02 | Tài khoản B không sở hữu H-01 | B yêu cầu xem hoặc đổi H-01 | Từ chối truy cập; không thay lịch và không trả chi tiết lịch riêng tư cho B |
| AC-03 | Còn đúng 24 giờ đến giờ hẹn hiện tại | Chủ lịch xác nhận giờ mới còn chỗ | Chấp nhận vì quy tắc là lớn hơn hoặc bằng 24 giờ |
| AC-04 | Còn 23 giờ 59 phút đến giờ hẹn hiện tại | Chủ lịch xác nhận | Từ chối; lịch cũ vẫn hiệu lực, không tiêu hao quyền đổi, giải thích điều kiện thời gian |
| AC-05 | H-01 đã có một lượt đổi thành công | Chủ lịch thử đổi lần nữa | Từ chối; giữ nguyên lịch đang có hiệu lực và giải thích giới hạn một lần |
| AC-06 | Khung giờ mới hết chỗ sau lúc chọn, trước lúc xác nhận | Chủ lịch xác nhận | Không đổi; lịch cũ còn hiệu lực; không tiêu hao quyền đổi; tải lại giờ trống để chọn lại |
| AC-07 | Giờ mới khác ngày, dịch vụ hoặc địa điểm | Chủ lịch gửi yêu cầu ngoài phạm vi | Từ chối thay đổi và giải thích phạm vi hỗ trợ; không chuyển âm thầm sang hủy rồi đặt mới |
| AC-08 | Đã gửi xác nhận nhưng thiết bị mất phản hồi; chưa biết hệ thống đã lưu hay chưa | Thiết bị kết nối lại | Hiển thị đang kiểm tra kết quả; đối soát mã nỗ lực với trạng thái đã lưu trước khi báo thành công hoặc thất bại; chưa mời gửi một yêu cầu đổi mới |
| AC-09 | Nỗ lực đổi đã có kết quả được lưu và cùng mã nỗ lực được gửi lại | Người dùng hoặc cơ chế thử lại gửi lặp | Trả kết quả tương ứng của nỗ lực đó; không tạo lần đổi thứ hai và không đếm thêm một thành công |

Với AC-08, nếu đối soát xác nhận đã đổi, giao diện hiển thị giờ mới và một lượt thành công. Nếu xác nhận chưa đổi và lần xử lý trước đã kết thúc thất bại, giao diện giữ lịch cũ và cho thử lại sau khi kiểm tra điều kiện hiện tại. Nếu vẫn chưa xác định được, giữ thông báo chưa rõ kết quả, cung cấp đường dẫn hỗ trợ có mã tra cứu và không tự tuyên bố lịch cũ vẫn còn. Kỹ thuật phải xác nhận cách nhận diện và đối soát nỗ lực trước khi nhóm mở luồng; một câu yêu cầu chung chung không tạo ra bảo đảm này.

### 3.3. Phân công bằng chứng và quyết định ra mắt

| Người dẫn dắt | Đầu ra phải có | Người cùng rà soát |
|---|---|---|
| PM | Vấn đề, phạm vi cùng ngày, câu hỏi về giảm công sức và quyết định mở/hoãn | Thiết kế, kỹ thuật, QA và hỗ trợ |
| Thiết kế | Bản mẫu gồm cả giờ hết chỗ, từ chối và chưa rõ kết quả; ghi nhận thử tác vụ | QA rà trạng thái, kỹ thuật rà khả thi, PM rà giá trị |
| Kỹ thuật | Bằng chứng kiểm tra quyền, bảo toàn lịch khi từ chối, đối soát khi mất phản hồi và xử lý gửi lặp | QA kiểm chứng, thiết kế rà thông báo, PM rà rủi ro |
| QA | Bộ dữ liệu và kết quả chạy AC-01 đến AC-09, kể cả biên đúng 24 giờ | Người xây và các vai trò liên quan đến từng sai lệch |

**Quyết định mẫu:** PM phụ trách phát hành chỉ mở cho nhóm dịch vụ thử nghiệm sau khi kỹ thuật xác nhận cơ chế đối soát, QA có bằng chứng các AC đạt và thiết kế xác nhận người dùng phân biệt được “đang kiểm tra” với “đã đổi”. Rủi ro vượt thẩm quyền của PM phải được đưa đến người phụ trách phù hợp, không tự chấp nhận để giữ ngày ra mắt. Nếu gặp trạng thái đã lưu không nhất quán hoặc báo thành công sai, người trực kỹ thuật chặn yêu cầu đổi mới qua cơ chế đã kiểm tra, PM dừng mở rộng và nhóm đối soát các lịch bị ảnh hưởng. Tắt đường vào không được hủy các lịch đã đổi hợp lệ.

Phép đo dùng số nỗ lực đủ điều kiện có xác nhận thành công chia tổng nỗ lực đủ điều kiện trong cửa sổ đã định nghĩa. QA đối chiếu sự kiện với trạng thái lịch; PM cùng hỗ trợ xem số nỗ lực dẫn đến liên hệ hỗ trợ. Nhóm không kết luận giảm công sức chỉ từ số lượt nhấn nút.

**Vì sao thiết kế như vậy?**

1. **Giữ nguyên ngày, dịch vụ và địa điểm** giúp kiểm tra giá trị của tự đổi giờ mà chưa trộn thêm thay đổi giá hoặc thanh toán. Nhu cầu đổi ngày vẫn cần được ghi nhận để đánh giá phạm vi có quá hẹp không.
2. **Chốt điều kiện tại hệ thống và mốc đúng 24 giờ** giúp thiết kế, kỹ thuật, QA dùng cùng một quy tắc, tránh máy khách còn nút nhưng máy chủ áp dụng một cách hiểu khác.
3. **Tách “thất bại xác nhận” khỏi “chưa rõ kết quả”** tránh hứa sai rằng lịch cũ còn hiệu lực khi thực tế hệ thống có thể đã lưu lịch mới. Mã nỗ lực nối hành vi thử lại với việc đối soát và đo lường.
4. **Dùng chung mã AC và bằng chứng chạy đầu cuối** để bản mẫu, triển khai, kiểm thử và quyết định ra mắt có thể đối chiếu; không cần mỗi vai trò viết lại một bộ yêu cầu độc lập.

## 4. Phối hợp khi còn đang khám phá vấn đề

### 4.1. Bắt đầu bằng bản mô tả vấn đề ngắn

Trước buổi làm việc đầu tiên, PM chuẩn bị một bản tóm tắt đủ để mọi người đặt câu hỏi:

```text
Người dùng mục tiêu:
Người đã có lịch hẹn và cần chọn giờ khác trong cùng ngày.

Vấn đề quan sát được:
Họ phải liên hệ hỗ trợ để thực hiện thay đổi; hiện chưa có luồng tự phục vụ.

Bằng chứng hiện có:
Các trao đổi hỗ trợ đã được phân loại sơ bộ theo lý do đổi lịch.
Chưa biết tỷ lệ yêu cầu nào có thể giải quyết bằng đổi giờ trong cùng ngày.

Kết quả mong muốn:
Người dùng tự hoàn thành việc đổi giờ hợp lệ với ít công sức hơn.

Giả thuyết:
Nếu cho phép đổi giờ trực tiếp, một phần người dùng sẽ hoàn thành
mà không cần liên hệ hỗ trợ.

Ràng buộc đã biết:
Chưa thay đổi thanh toán trong lần thử nghiệm đầu tiên.

Câu hỏi mở:
Hành vi cập nhật lịch của hệ thống hiện có; nhu cầu đổi ngày;
cách xử lý khi khung giờ vừa hết chỗ; cách đo lượt đổi thành công.
```

Bản tóm tắt phân biệt rõ **quan sát**, **giả thuyết** và **điều chưa biết**. Không viết “người dùng chắc chắn sẽ dùng” khi mới chỉ biết họ đang gặp khó khăn.

### 4.2. Chọn người tham gia theo rủi ro

Một nhóm nòng cốt gồm PM, thiết kế, kỹ thuật và người phụ trách kiểm thử có thể cùng xem vấn đề. Không nhất thiết kéo toàn bộ nhóm vào mọi buổi nghiên cứu.

Với ca đổi lịch, hỗ trợ khách hàng có thể giải thích cách xử lý thủ công và các ngoại lệ. Người quản lý vận hành lịch cần tham gia nếu thay đổi tác động đến nguồn lực ngoài ứng dụng. Mời đúng người cho một câu hỏi cụ thể thường hữu ích hơn mời thật đông nhưng không rõ cần quyết định gì.

Có thể luân phiên quan sát phỏng vấn hoặc thử tác vụ để giảm việc PM phải diễn giải lại toàn bộ lời người dùng. Khi chia sẻ ghi chép nghiên cứu, chỉ đưa dữ liệu cần thiết, xử lý theo quyền truy cập và quy định bảo vệ dữ liệu của tổ chức.

### 4.3. Lập danh sách giả định có thể làm hỏng phương án

| Giả định | Nếu sai thì sao? | Cách kiểm tra sớm | Người dẫn dắt |
|---|---|---|---|
| Đổi giờ cùng ngày đáp ứng một phần nhu cầu đáng kể | Phạm vi đầu tiên quá hẹp, khó tạo giá trị | Phân loại lý do liên hệ, hỏi lại người dùng phù hợp | PM và thiết kế |
| Người dùng hiểu điều kiện đủ 24 giờ | Họ kỳ vọng sai và phải liên hệ hỗ trợ | Thử tác vụ với bản mẫu có trường hợp được/không được đổi | Thiết kế, QA cùng quan sát |
| Có thể đổi lịch mà không làm mất lịch cũ khi lỗi | Người dùng có thể mất chỗ đã đặt | Khảo sát và thử kỹ thuật giới hạn trong môi trường an toàn | Kỹ thuật |
| Có thể nhận diện một lần đổi đã hoàn tất | Không đo được kết quả đáng tin cậy | Kiểm tra nguồn dữ liệu trạng thái và cách đối soát | Kỹ thuật, QA, PM |

Ưu tiên kiểm tra giả định vừa chưa chắc chắn vừa gây hậu quả lớn nếu sai. Không cần kiểm chứng mọi chi tiết giao diện trước khi biết hệ thống có thể giữ đúng lịch cũ hay không.

## 5. Đồng thiết kế giải pháp và cách kiểm chứng

### 5.1. So sánh phương án trước khi đầu tư sâu

Nhóm có thể cân nhắc:

- Tự chọn khung giờ và xác nhận trực tiếp.
- Gửi yêu cầu chọn giờ khác để nhân viên xử lý.
- Cải thiện thông tin và đường dẫn liên hệ trong khi giải quyết giới hạn hệ thống.

PM cùng nhóm so sánh mức giảm công sức của người dùng, độ chắc chắn, chi phí, rủi ro và tốc độ học của từng phương án. Phương án trung gian cần được gọi đúng tên. “Đã gửi yêu cầu” không được trình bày như “Đã đổi lịch”.

Một thử nghiệm kỹ thuật ngắn, có giới hạn thời gian và câu hỏi rõ ràng, có thể giúp xác định việc cập nhật lịch có an toàn hay không. Đầu ra cần là kết luận, bằng chứng và lựa chọn tiếp theo, không chỉ “đã thử”. Bản mẫu tương tác lại phù hợp hơn để xem người dùng có hiểu điều kiện và thông báo hay không. Hai phép thử trả lời hai nhóm câu hỏi khác nhau.

### 5.2. Thiết kế cả hành trình và trạng thái

Đừng dừng ở một màn hình thuận lợi. Với mỗi bước, hỏi: dữ liệu đang tải gì, người dùng chờ bao lâu, có thể quay lại không, thất bại sẽ để họ ở trạng thái nào?

| Tình huống | Trải nghiệm cần làm rõ | Câu hỏi kiểm chứng |
|---|---|---|
| Lịch đủ điều kiện | Có cách tìm và hiểu hành động đổi giờ | Người dùng có tự tìm thấy mà không được chỉ dẫn không? |
| Chưa tải được giờ trống | Có thông báo và cách thử lại phù hợp | Có tránh hiển thị dữ liệu cũ như dữ liệu hiện tại không? |
| Không còn giờ trống | Nói rõ tình trạng, giữ lịch hiện tại | Người dùng có hiểu rằng lịch cũ vẫn còn không? |
| Khung giờ vừa bị lấy | Thông báo xung đột và cho chọn lại | Có tránh báo thành công khi chưa được xác nhận không? |
| Mất phản hồi sau xác nhận | Kiểm tra lại trạng thái trước khi khuyến khích gửi lại | Có thể tránh tạo thay đổi lặp hoặc gây hiểu nhầm không? |
| Đổi thành công | Hiển thị giờ mới và cập nhật nơi liên quan | Chi tiết lịch, danh sách lịch và thông báo có nhất quán không? |
| Không đủ điều kiện | Giải thích giới hạn và hướng xử lý còn khả dụng | Nội dung có được hiểu bằng công nghệ hỗ trợ không? |

Không phải trạng thái nào cũng cần màn hình mới. Một số chỉ cần nội dung hoặc hành vi phù hợp, nhưng vẫn phải được quyết định.

### 5.3. Dùng ví dụ cụ thể để phát hiện cách hiểu khác nhau

Câu “được đổi trước 24 giờ” có thể bị hiểu là lớn hơn 24 giờ hoặc ít nhất 24 giờ. Nhóm phải chốt cách hiểu và nguồn thời gian trước khi xây.

Trong tình huống giả định này, quyết định là:

> Tại thời điểm hệ thống tiếp nhận thao tác xác nhận, chênh lệch giữa giờ bắt đầu hiện tại và thời gian của hệ thống phải lớn hơn hoặc bằng 24 giờ. Thiết bị chỉ hiển thị trạng thái hướng dẫn; hệ thống quyết định điều kiện cuối cùng.

Ví dụ:

| Thời gian còn lại khi hệ thống kiểm tra | Các điều kiện khác | Kết quả mong muốn |
|---|---|---|
| 24 giờ 01 phút | Hợp lệ | Có thể đổi |
| Đúng 24 giờ | Hợp lệ | Có thể đổi |
| 23 giờ 59 phút | Hợp lệ | Từ chối đổi, giữ lịch cũ |
| 30 giờ | Đã đổi thành công một lần | Từ chối đổi lần nữa |
| 30 giờ | Khung giờ mới vừa hết chỗ | Không đổi, cho chọn lại |

Nếu sản phẩm phục vụ nhiều múi giờ, nhóm phải thống nhất cách tính theo thời điểm thực và cách hiển thị giờ địa phương, thay vì ngầm coi mọi ngày lịch đều dài như nhau. Chỉ đưa mức phức tạp này vào phạm vi khi phù hợp thị trường và hệ thống; không để nó trở thành một giả định vô hình.

Một ví dụ hành vi có thể ghi như sau:

```gherkin
Tình huống: Khung giờ được chọn không còn khả dụng khi xác nhận
  Biết rằng lịch hiện tại thuộc tài khoản đang đăng nhập
  Và lịch hiện tại vẫn đủ điều kiện đổi
  Và người dùng đã chọn một khung giờ mới
  Khi hệ thống nhận yêu cầu xác nhận và khung giờ mới đã hết chỗ
  Thì hệ thống không thay đổi lịch hiện tại
  Và giải thích khung giờ đã hết chỗ
  Và cho phép người dùng xem lại các khung giờ còn khả dụng
```

Cách viết này có thể dùng như mô tả hành vi để cùng thảo luận. Nó không tự trở thành kiểm thử tự động chỉ vì được đặt trong khối Gherkin; việc tự động hóa cần công cụ, dữ liệu và công triển khai riêng.

## 6. Từ thỏa thuận sang công việc có thể phát triển và kiểm thử

### 6.1. Làm rõ tối thiểu, không biến thành cổng giấy tờ

Trước khi một phần việc được bắt đầu, nhóm nên biết:

- Người dùng và kết quả cần hỗ trợ.
- Phạm vi bao gồm và không bao gồm.
- Những hành vi chính, điều kiện biên quan trọng và trạng thái thất bại.
- Phụ thuộc nào đã sẵn sàng, phụ thuộc nào còn mở và ảnh hưởng của chúng.
- Cách tạo dữ liệu thử và cách quan sát kết quả.
- Ai quyết định các câu hỏi chưa chốt, vào thời điểm nào.

Đây là một cuộc kiểm tra sự hiểu chung, không phải yêu cầu hoàn tất mọi tài liệu. Nếu rủi ro chủ yếu nằm ở một phụ thuộc chưa rõ, có thể bắt đầu bằng phần việc khám phá phụ thuộc thay vì giả vờ rằng hạng mục đã sẵn sàng để giao trọn gói.

### 6.2. Phân biệt tiêu chí chấp nhận với thỏa thuận chất lượng chung

**Tiêu chí chấp nhận** mô tả hành vi riêng của tính năng. Ví dụ: lịch không đủ 24 giờ bị từ chối đổi và lịch cũ được giữ nguyên.

**Thỏa thuận hoàn thành chung** mô tả những kiểm tra chất lượng lặp lại ở nhiều tính năng, tùy bối cảnh của nhóm: thay đổi đã được rà soát mã, kiểm tra tự động liên quan đã chạy, hành vi truy cập bằng bàn phím được kiểm tra khi áp dụng, dữ liệu quan sát cần thiết đã sẵn sàng, tài liệu vận hành liên quan được cập nhật.

Hai loại này bổ sung cho nhau. Một tính năng có thể thỏa tiêu chí thuận lợi nhưng chưa đủ điều kiện ra mắt vì chưa xử lý lỗi nghiêm trọng hoặc thiếu khả năng theo dõi. Ngược lại, vượt qua bộ kiểm tra kỹ thuật chung không chứng minh tính năng giải quyết đúng vấn đề.

Khi nhóm dùng Scrum, có thể đối chiếu trách nhiệm chất lượng và Definition of Done trong [Scrum Guide](https://scrumguides.org/scrum-guide.html). Những nhịp phối hợp và cách phân công trong bài là gợi ý áp dụng theo bối cảnh, không phải các chức danh hay sự kiện bổ sung bắt buộc của Scrum.

### 6.3. Chia lát cắt theo giá trị và rủi ro

Chia việc thuần theo lớp thường tạo các hạng mục “xong giao diện”, “xong dịch vụ”, “đợi tích hợp”, nhưng chưa có luồng dùng được. Nhóm khó kiểm tra điều gì đã thực sự hoạt động.

Một lát cắt đầu cuối cho ví dụ đổi lịch có thể giới hạn ở một nhóm dịch vụ, hỗ trợ chọn giờ cùng ngày và hoàn tất thay đổi có xác nhận. Nó vẫn cần kiểm tra quyền, điều kiện hợp lệ và bảo toàn lịch cũ khi thất bại. Các mở rộng như đổi ngày hoặc xử lý chênh lệch giá có thể được tách sau.

Có thể chia các phần việc kỹ thuật bên trong lát cắt để làm song song. Tuy nhiên, nhóm cần tích hợp đủ sớm để QA và thiết kế xem được hành trình chạy thật, thay vì chỉ xem các phần riêng lẻ đến cuối chu kỳ.

“Nhỏ” không đồng nghĩa bỏ kiểm tra an toàn hoặc che giấu trạng thái lỗi. Phạm vi giảm bằng cách thu hẹp nhóm người dùng hay loại tác vụ, không bằng cách bỏ những bảo đảm thiết yếu cho người đã được phục vụ.

## 7. Nhịp phối hợp trong khi phát triển

Nhịp làm việc có thể điều chỉnh theo quy mô nhóm. Nguyên tắc là dùng thời gian đồng bộ cho câu hỏi cần thảo luận, còn cập nhật thông thường được ghi ở nơi mọi người tìm được.

| Điểm chạm | Người cần tham gia | Đầu ra mong muốn |
|---|---|---|
| Bắt đầu khám phá | PM, thiết kế, kỹ thuật, người phụ trách kiểm thử | Vấn đề, giả định rủi ro cao, cách kiểm tra và người phụ trách |
| Xem luồng/bản mẫu | Nhóm nòng cốt và người liên quan theo câu hỏi | Trạng thái còn thiếu, phản hồi khả thi, câu hỏi cần thử với người dùng |
| Làm rõ trước phát triển | Người xây và người kiểm chứng cùng PM/thiết kế khi cần | Ví dụ hành vi, ranh giới phạm vi, phụ thuộc và dữ liệu thử |
| Xem lát cắt chạy thật | Người xây, thiết kế, QA, PM | Sai lệch được phân loại, quyết định sửa hoặc điều chỉnh phạm vi |
| Trước mở cho người dùng | Chủ sở hữu phát hành cùng các bên cần thiết | Bằng chứng sẵn sàng, rủi ro còn lại, cách mở và cách dừng |
| Sau khi có dữ liệu | Nhóm nòng cốt | Điều đã học, việc cần sửa và quyết định tiếp tục/thu hẹp/dừng |

Không phải mỗi dòng cần một cuộc họp định kỳ riêng. Một nhóm có thể kết hợp nhiều điểm chạm trong cùng phiên, hoặc xử lý bất đồng bộ nếu câu hỏi và bằng chứng đủ rõ.

### Ghi quyết định đủ ngắn để thực sự được đọc

```text
Vấn đề: Khi người dùng mất kết nối sau xác nhận, có thể không biết lịch đã đổi.
Lựa chọn: Hiển thị thất bại ngay / kiểm tra lại trạng thái trước khi kết luận.
Quyết định: Kiểm tra trạng thái lịch; chỉ báo thành công khi có trạng thái đã lưu.
Lý do: Tránh khuyến khích thao tác lặp và thông báo sai cho người dùng.
Ảnh hưởng: Cần hành vi chờ và thông báo khi chưa xác định được kết quả.
Người chốt: Người có thẩm quyền kỹ thuật và sản phẩm theo phân công của nhóm.
Cần xem lại khi: Nguồn trạng thái không đáp ứng độ tin cậy cần thiết.
```

Trong dự án thật, thay vai trò chung bằng người cụ thể, liên kết đến thay đổi liên quan và ghi thời điểm quyết định. Tránh để quyết định quan trọng chỉ nằm trong một cuộc trò chuyện riêng.

## 8. Xử lý bất đồng và thay đổi mà không tạo vòng bàn giao mới

### 8.1. Đưa bất đồng về một câu hỏi có thể giải quyết

Nếu thiết kế muốn giữ trải nghiệm một bước còn kỹ thuật cảnh báo về giới hạn hệ thống, PM không nên yêu cầu hai bên “tự thống nhất” mà không nói rõ đánh đổi.

Có thể xử lý theo thứ tự:

1. **Nhắc lại kết quả cần giữ:** người dùng biết chắc lịch mới hay lịch cũ đang có hiệu lực.
2. **Tách điều đã biết khỏi điều đang đoán:** giới hạn đã được kiểm tra hay chỉ là ước đoán?
3. **Tạo lựa chọn:** giảm phạm vi, thay tương tác, thử kỹ thuật hoặc trì hoãn hạng mục.
4. **So sánh:** ảnh hưởng người dùng, rủi ro, chi phí, khả năng học và khả năng đảo ngược.
5. **Chốt theo thẩm quyền:** ghi quyết định, lý do, điều kiện xem lại.

Không dùng thâm niên, chức danh hoặc một số đông trong phòng làm bằng chứng rằng người dùng sẽ hiểu một tương tác. Khi câu hỏi thuộc về khả dụng, một phép thử tác vụ phù hợp có thể hữu ích hơn tranh luận kéo dài. Khi câu hỏi là giới hạn hệ thống, bản mẫu giao diện không thay thế được kiểm tra kỹ thuật.

### 8.2. Phân loại phát hiện mới

Một phát hiện trong lúc xây có thể là:

- **Lỗi so với hành vi đã thống nhất:** cần sửa hoặc có quyết định chấp nhận rủi ro rõ ràng.
- **Khoảng trống trong yêu cầu:** nhóm chưa quyết định một tình huống, cần làm rõ.
- **Đề xuất cải tiến:** có ích nhưng chưa thuộc phạm vi đã chọn, cần ưu tiên với việc khác.
- **Giả định nền tảng bị bác bỏ:** có thể phải đổi phương án hoặc dừng phần việc.

Phân loại giúp tránh hai cực đoan: gọi mọi phát hiện là “ngoài phạm vi” hoặc đưa mọi ý tưởng mới vào lần ra mắt hiện tại. Dù được xếp loại nào, một vấn đề gây hậu quả nghiêm trọng cho người dùng vẫn phải được xử lý theo mức rủi ro và thẩm quyền thích hợp.

Khi thay đổi ảnh hưởng trải nghiệm, kỹ thuật và kiểm thử cần cùng biết. Cập nhật nơi mô tả hành vi đang được dùng làm chuẩn, đánh giá phần việc đã làm và thay đổi các phép kiểm tra liên quan. Không chỉ sửa bản vẽ rồi hy vọng mọi người tự nhận ra.

## 9. Cùng chuẩn bị ra mắt và học từ số liệu

Phối hợp sớm tiếp tục đến sau khi có người dùng thật. Trước khi mở tính năng, nhóm cần trả lời được:

- Nhóm người dùng hoặc dịch vụ nào được mở đầu tiên?
- Có thể giới hạn mức tiếp cận và dừng mở thêm khi xuất hiện vấn đề không?
- Ai theo dõi trạng thái, nhận cảnh báo và quyết định ứng phó?
- Nếu tắt đường vào tính năng, các lịch đã đổi trước đó được bảo toàn thế nào?
- Hỗ trợ cần biết điều kiện nào và hướng dẫn người dùng ra sao?
- Dữ liệu nào chứng minh kết quả, dữ liệu nào cảnh báo tác dụng phụ?

Ẩn nút hoặc tắt tính năng không tự đảo ngược những thay đổi dữ liệu đã xảy ra. Kế hoạch phục hồi phải dựa trên hành vi hệ thống và tác động thực tế, không chỉ dựa vào một công tắc giao diện.

### Thiết kế phép đo cùng hành vi

Trong ví dụ giả định, có thể dùng các chỉ số sau:

| Loại | Chỉ số gợi ý | Điều cần định nghĩa rõ |
|---|---|---|
| Kết quả tác vụ | Tỷ lệ nỗ lực đổi lịch đủ điều kiện hoàn tất thành công | Nỗ lực bắt đầu ở đâu, tính trong khoảng thời gian nào, nguồn xác nhận thành công |
| Công sức người dùng | Tỷ lệ nỗ lực đổi lịch dẫn đến liên hệ hỗ trợ trong cửa sổ quan sát | Có nối được hai nguồn dữ liệu một cách phù hợp không; trường hợp không nối được |
| Chỉ số bảo vệ | Tỷ lệ lỗi cập nhật, báo thành công sai hoặc trạng thái lịch không nhất quán | Tín hiệu từ hệ thống nào; ai xử lý khi phát hiện |
| Chất lượng đo | Tỷ lệ bản ghi thành công có thể đối soát với trạng thái lịch | Cách loại gửi lặp, sự kiện trễ và dữ liệu thiếu |

Để minh họa, nhóm quy ước một “nỗ lực” có mã nhận diện riêng, và một lượt thử lại của cùng nỗ lực không được tính thành người dùng mới. Trong một cửa sổ quan sát giả định có 200 nỗ lực đủ điều kiện, trong đó 160 nỗ lực có trạng thái đổi thành công được xác nhận, tỷ lệ hoàn tất là:

```text
160 / 200 × 100% = 80%
```

Nếu chỉ đếm 185 lượt nhấn nút xác nhận, không được lấy 185 làm số thành công. Nếu 30 trong 160 trường hợp thành công là người quay lại thử nhiều lần, cũng không được diễn giải “160 người dùng duy nhất” khi đơn vị đo đang là nỗ lực.

Con số 80% chưa chứng minh tính năng giảm liên hệ hỗ trợ hoặc tốt hơn cách cũ. Cần quan sát chỉ số kết quả liên quan, chất lượng dữ liệu và sự khác biệt giữa các nhóm. Nếu muốn kết luận tác động nhân quả, cần thiết kế đánh giá phù hợp thay vì chỉ so sánh trước và sau rồi gán mọi thay đổi cho tính năng.

PM xác định câu hỏi cần trả lời; thiết kế làm rõ hành trình và các điểm bỏ dở; kỹ thuật xác định tín hiệu đáng tin; QA kiểm tra rằng sự kiện và trạng thái tương ứng đúng với kịch bản thực tế. Chỉ thu thập dữ liệu cần thiết, tránh đưa thông tin cá nhân vào nhật ký hoặc sự kiện khi không cần.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Vì sao có vấn đề | Cách điều chỉnh |
|---|---|---|
| Chỉ mời kỹ thuật sau khi thiết kế đã được duyệt toàn bộ | Khó thay phương án mà không phát sinh làm lại và tâm lý bảo vệ thiết kế | Mời xem hành trình và rủi ro trước khi hoàn thiện chi tiết |
| QA chỉ nhận bản dựng cuối | Các câu hỏi về điều kiện biên đến khi thời gian sửa đã rất ít | Cho người kiểm thử cùng viết ví dụ từ lúc làm rõ hành vi |
| PM ghi “xử lý lỗi hợp lý” | Mỗi người hiểu “hợp lý” khác nhau | Chọn lỗi quan trọng, viết rõ trạng thái dữ liệu và hành động tiếp theo |
| Mọi người đều duyệt mọi chi tiết | Quyết định chậm, khó biết ai chịu trách nhiệm | Phân quyền theo loại quyết định và mức rủi ro |
| Thử bản mẫu xong coi như đã xác nhận khả thi | Khả dụng và khả thi kỹ thuật là hai loại bằng chứng khác nhau | Ghi phép thử trả lời câu hỏi nào, còn điều gì chưa biết |
| Xong từng phần nhưng chưa chạy đầu cuối | Vấn đề tích hợp bị dồn đến cuối | Sớm có lát cắt nhỏ chạy được và dữ liệu kiểm thử phù hợp |
| Tăng số cuộc họp để chữa thiếu thông tin | Thời gian đồng bộ tăng nhưng nguồn quyết định vẫn rời rạc | Dùng một nơi cập nhật hành vi, câu hỏi mở và quyết định |
| Chỉ đo số tính năng đã giao hoặc số lỗi QA tìm được | Không phản ánh giá trị hay khuyến khích trách nhiệm chất lượng chung | Kết hợp kết quả người dùng, rủi ro lọt ra ngoài và tín hiệu quá trình |

Những số liệu như thời gian chờ làm rõ hoặc lượng việc phải làm lại có thể giúp tìm điểm nghẽn. Không nên dùng một chỉ số đơn lẻ để xếp hạng các chuyên môn, vì điều đó dễ khuyến khích che giấu câu hỏi hoặc đẩy việc qua ranh giới trách nhiệm.

## Bài thực hành

Mỗi bài dưới đây là một ca giả định độc lập; không cộng dữ kiện giữa các bài. Hãy tạo đầu ra trước khi mở đáp án. Độ khó tăng từ mô tả vấn đề đến xử lý biên và quyết định ra mắt.

### Bài 1. Đổi đề xuất tính năng thành câu hỏi sản phẩm

**Đầu vào:** Một ứng dụng chỉ cho đổi giờ hẹn bằng cách liên hệ hỗ trợ. Nhóm đã đọc các trao đổi cho thấy có nhu cầu đổi giờ trong cùng ngày, nhưng chưa biết nhu cầu đó chiếm bao nhiêu hay người dùng có tự thao tác được không. Đề xuất hiện tại là “thêm nút Đổi lịch”.

**Đầu ra:** Viết một câu mô tả vấn đề, một giả thuyết kết quả có thể kiểm chứng và hai điều chưa biết. Với mỗi điều chưa biết, chọn một loại bằng chứng cần tìm. Không đặt mức cải thiện như một kết quả đã có.

### Bài 2. Lập kế hoạch phối hợp kiểm chứng sớm

**Đầu vào:** Một nhóm dự định cho đổi giờ trong cùng ngày nếu còn ít nhất 24 giờ. Họ chưa biết phạm vi này có đáp ứng nhu cầu đáng kể không; bản mẫu chưa được thử với người dùng; kỹ thuật chưa xác nhận có giữ được lịch cũ khi cập nhật thất bại và đối soát được khi mất phản hồi hay không. PM, thiết kế, kỹ thuật, QA và hỗ trợ có thể tham gia.

**Đầu ra:** Lập bảng ba câu hỏi ưu tiên, mỗi hàng có người dẫn dắt, người cùng tham gia, bằng chứng cần thu thập và quyết định sẽ được hỗ trợ. Nêu một phần việc chưa nên cam kết xây trọn gói và lý do.

### Bài 3. Làm rõ biên và kết quả chưa xác định

**Đầu vào:** Chỉ được đổi khi còn ít nhất 24 giờ đến giờ hẹn hiện tại; hệ thống quyết định điều kiện tại lúc nhận xác nhận. Lịch phải thuộc tài khoản, chưa từng đổi và giờ mới còn chỗ trong cùng ngày. Bốn ca độc lập là: (A) còn đúng 24 giờ; (B) còn 23 giờ 59 phút; (C) còn 30 giờ nhưng giờ mới vừa hết chỗ; (D) đủ điều kiện lúc gửi nhưng mất phản hồi sau xác nhận, chưa biết hệ thống đã lưu hay chưa. Ngoài ngoại lệ đã nêu, các điều kiện khác của mỗi ca đều hợp lệ. Bản mẫu hiện chỉ có luồng chọn giờ và báo thành công.

**Đầu ra:** Viết bảng bốn hàng mô tả quyết định, trạng thái lịch có thể khẳng định và thông báo/hành động tiếp theo. Viết hai tiêu chí Given–When–Then cho A và C. Bổ sung thêm trạng thái không còn giờ trống vào bản mẫu và nêu vai trò cần cùng rà soát.

### Bài 4. Chọn lát cắt và ghi một quyết định

**Đầu vào:** Nhu cầu đã được xác nhận cho một nhóm dịch vụ: tự đổi giờ trong cùng ngày. Kỹ thuật đã chứng minh có thể cập nhật an toàn, kiểm tra quyền và đối soát kết quả. Danh sách mong muốn còn có đổi ngày, đổi địa điểm, xử lý chênh lệch giá và tất cả nhóm dịch vụ. Mục tiêu lần đầu là học từ một luồng tự phục vụ hoàn chỉnh, chưa thay đổi thanh toán.

**Đầu ra:** Mô tả một lát cắt đầu cuối, nêu ít nhất hai nội dung ngoài phạm vi và ba bảo đảm không được bỏ. Lập bảng phối hợp bốn vai trò PM, thiết kế, kỹ thuật, QA với đầu ra kiểm tra được. Ghi một quyết định ra mắt gồm người chốt, lý do và tín hiệu phải xem lại.

### Bài 5. Tổng hợp bằng chứng để quyết định mở rộng

**Đầu vào:** Trong một cửa sổ quan sát giả định có 120 nỗ lực đổi lịch đủ điều kiện đã được gán mã riêng: 90 được xác nhận thành công từ trạng thái đã lưu, 22 bị từ chối vì khung giờ vừa hết chỗ lúc xác nhận và 8 chưa xác định kết quả. “Đủ điều kiện” ở đây được xét khi bắt đầu nỗ lực theo quyền sở hữu, còn ít nhất 24 giờ và chưa đổi; khung giờ vẫn được kiểm tra lại lúc xác nhận. Có thêm 10 lượt nhấn gửi lại thuộc các mã nỗ lực đã có, không phải 10 nỗ lực mới. Nhóm chưa đo được công sức hay liên hệ hỗ trợ. Chưa có cơ chế vận hành đáng tin để đối soát 8 ca chưa rõ. Người đề xuất mở rộng viện dẫn tổng số lượt nhấn.

**Đầu ra:** Tính tỷ lệ hoàn tất đã xác nhận, nêu cách xử lý mẫu số và các ca chưa rõ; chỉ ra một kết luận chưa thể rút ra. Đề xuất chỉ số bảo vệ có nguồn dữ liệu, người phụ trách kiểm chứng và một quyết định mở rộng/giữ nguyên/thu hẹp kèm điều kiện xem lại. Không tự suy ra 8 ca chưa rõ là thất bại.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Vấn đề: người cần đổi giờ hẹn trong cùng ngày phải nhờ hỗ trợ thay vì tự hoàn thành. Giả thuyết: nếu cho tự đổi giờ hợp lệ, một phần người dùng sẽ hoàn tất mà không cần liên hệ hỗ trợ; kiểm tra bằng trạng thái đổi thành công và dữ liệu liên hệ phù hợp trong cửa sổ đã định nghĩa. Hai điều chưa biết: tỷ trọng nhu cầu phù hợp phạm vi, có thể xem phân loại trao đổi hỗ trợ; và khả năng tìm/hiểu luồng, có thể quan sát thử tác vụ với bản mẫu. Một nút là phương án giải pháp, chưa phải bằng chứng giải quyết vấn đề.

**Bài 2.** Có thể lập bảng như sau:

| Câu hỏi | Dẫn dắt và cùng tham gia | Bằng chứng | Quyết định hỗ trợ |
|---|---|---|---|
| Đổi giờ cùng ngày có đáp ứng nhóm nhu cầu đáng kể không? | PM cùng thiết kế và hỗ trợ | Phân loại lý do đổi và trao đổi lại với người phù hợp | Giữ, mở rộng hoặc đổi phạm vi thử nghiệm |
| Người dùng có hiểu và hoàn thành luồng có giới hạn 24 giờ không? | Thiết kế cùng PM và QA | Quan sát thử tác vụ cả ca được đổi và bị từ chối | Điều chỉnh tương tác, nội dung và trạng thái trước khi hoàn thiện |
| Khi cập nhật lỗi hoặc mất phản hồi, lịch nào có hiệu lực và xác nhận bằng cách nào? | Kỹ thuật cùng QA; PM tham gia đánh đổi | Thử kỹ thuật có giới hạn trong môi trường an toàn và kết quả đối soát | Cho xây luồng xác nhận, đổi phương án hoặc hoãn |

Chưa cam kết xây trọn luồng xác nhận và thông báo thành công khi chưa có bằng chứng về bảo toàn/đối soát trạng thái. Nhóm vẫn có thể làm nghiên cứu nhu cầu hoặc bản mẫu, vì các phép thử này không đòi hỏi hứa hẹn hành vi hệ thống chưa được chứng minh.

**Bài 3.** Bảng đối chiếu:

| Ca | Quyết định và trạng thái có thể khẳng định | Thông báo/hành động |
|---|---|---|
| A | Cho đổi nếu lưu thành công; đúng 24 giờ nằm trong điều kiện ít nhất 24 giờ | Chỉ báo giờ mới sau khi xác nhận đã lưu |
| B | Từ chối, lịch cũ giữ nguyên, không tính lần đổi thành công | Giải thích chưa đủ 24 giờ; đưa hướng xử lý còn khả dụng |
| C | Từ chối lần xác nhận, lịch cũ giữ nguyên | Báo giờ mới hết chỗ, tải lại các giờ còn trống |
| D | Chưa thể khẳng định giờ cũ hoặc mới đang hiệu lực | Báo đang kiểm tra; đối soát mã nỗ lực; nếu chưa rõ thì cung cấp hỗ trợ có mã tra cứu thay vì mời gửi yêu cầu mới |

Tiêu chí A: **Given** lịch thuộc tài khoản, chưa đổi, còn đúng 24 giờ và giờ mới còn chỗ cùng phạm vi; **When** hệ thống nhận xác nhận; **Then** chấp nhận cập nhật và chỉ báo thành công sau khi lưu, số lần thành công tăng một. Tiêu chí C: **Given** lịch còn 30 giờ, chưa đổi và giờ được chọn đã hết chỗ; **When** hệ thống nhận xác nhận; **Then** từ chối đổi, giữ lịch cũ, không tiêu hao quyền đổi và cho chọn lại. Không còn giờ trống cần một trạng thái riêng giải thích lịch hiện tại vẫn còn và cho quay về chi tiết. Thiết kế phụ trách thông báo, kỹ thuật xác nhận dữ kiện, QA kiểm tra ca biên, PM chốt hành vi nghiệp vụ. D khác một lỗi cập nhật đã được xác nhận, nên không được hứa giữ lịch cũ trong khi chưa đối soát.

**Bài 4.** Lát cắt: một nhóm dịch vụ cho chủ lịch đủ điều kiện chọn giờ cùng ngày, xác nhận, xem giờ đã lưu ở chi tiết/danh sách và được hướng dẫn khi không đổi được. Đổi ngày, đổi địa điểm, chênh lệch giá và mở mọi dịch vụ nằm ngoài lần đầu. Giữ tối thiểu kiểm tra quyền sở hữu, dữ liệu lịch nhất quán và xử lý thất bại/chưa rõ kết quả.

| Vai trò | Đầu ra kiểm tra được |
|---|---|
| PM | Phạm vi, kết quả cần đo và quyết định phát hành có điều kiện |
| Thiết kế | Hành trình đủ trạng thái và kết quả thử tác vụ |
| Kỹ thuật | Luồng chạy đầu cuối cùng bằng chứng bảo toàn, đối soát và quan sát trạng thái |
| QA | Bộ ví dụ hợp lệ, biên, lỗi, gửi lặp và kết quả thực thi đối chiếu tiêu chí |

Quyết định mẫu: PM phụ trách phát hành chốt mở giới hạn sau khi các vai trò xác nhận bằng chứng thuộc chuyên môn; lý do là học trên luồng hoàn chỉnh mà chưa kéo theo thanh toán. Nếu nguồn trạng thái không đáng tin hoặc xuất hiện báo thành công sai, dừng mở rộng và cùng kỹ thuật/QA xem lại. Phạm vi nhỏ vẫn phải bảo đảm an toàn cho nhóm được phục vụ; rủi ro vượt thẩm quyền cần được chuyển đúng người.

**Bài 5.** Tỷ lệ hoàn tất đã xác nhận là `90 / 120 × 100% = 75%`. Mười lượt nhấn gửi lại không làm tăng tử số hay mẫu số vì cùng mã nỗ lực. Tám ca chưa rõ vẫn nằm trong 120 nỗ lực, được báo riêng là `8 / 120 ≈ 6,67%`; không tính thành công và cũng chưa gắn nhãn thất bại. Khi đối soát được, cập nhật kết quả của chính cửa sổ này theo quy ước đã ghi, không tạo nỗ lực mới. Chưa thể kết luận giảm công sức, giảm hỗ trợ hoặc tác động nhân quả từ 75%.

Chỉ số bảo vệ có thể là tỷ lệ nỗ lực chưa xác định kết quả và số trường hợp báo thành công sai. Kỹ thuật phụ trách nguồn trạng thái/nhật ký tối thiểu; QA đối soát mã nỗ lực với sự kiện, PM rà điều kiện mở. Chưa mở rộng; trước hết thiết lập đối soát đáng tin, xử lý 8 ca và xác minh không có lịch mất nhất quán. Với người đã được mở, kỹ thuật và PM cần đánh giá chặn yêu cầu mới theo mức rủi ro, không tự hủy các lịch đã đổi. Xem lại quyết định khi có bằng chứng đối soát, kiểm tra trạng thái lỗi đạt và người phụ trách vận hành đã sẵn sàng. Tổng lượt nhấn không phải bằng chứng hoàn tất.

</details>

## Câu hỏi tự kiểm tra

1. Mời kỹ thuật ước lượng sau khi toàn bộ thiết kế đã được duyệt có luôn được coi là phối hợp từ sớm không? Vì sao?
2. QA tham gia từ giai đoạn khám phá có làm trách nhiệm chất lượng chuyển từ người xây sang QA không?
3. Một bản mẫu được người dùng thao tác dễ dàng đã trả lời được câu hỏi khả thi kỹ thuật chưa?
4. Tiêu chí chấp nhận của tính năng và Definition of Done khác nhau ở đâu, và vì sao cần cả hai?
5. Nếu thiết kế và kỹ thuật bất đồng, tại sao PM không nên chỉ cho biểu quyết rồi chọn phương án nhiều phiếu hơn?
6. Khi một tình huống mới xuất hiện trong lúc xây, vì sao không thể mặc định nó là ngoài phạm vi hoặc mặc định phải bổ sung ngay?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không luôn như vậy.** Nếu lời giải và thời hạn đã cố định, kỹ thuật ít còn khả năng giúp chọn phương án khác. Sớm được xét theo khả năng thay đổi quyết định với chi phí thấp, không chỉ theo việc đã viết mã hay chưa.
2. **Không.** QA làm rõ rủi ro và bằng chứng kiểm chứng; người xây vẫn chịu trách nhiệm chất lượng mã và kiểm tra liên quan. Cả nhóm cần phối hợp xử lý vấn đề đầu cuối, tránh coi QA là người gánh mọi lỗi.
3. **Chưa.** Bản mẫu giúp kiểm tra khả dụng nhưng không chứng minh hệ thống cập nhật dữ liệu tin cậy, đáp ứng phụ thuộc hay vận hành được. Cần bằng chứng kỹ thuật phù hợp với giả định rủi ro.
4. **Tiêu chí chấp nhận** mô tả hành vi riêng như từ chối đổi khi chưa đủ 24 giờ; **Definition of Done** xác định mức chất lượng để phần tăng trưởng được coi hoàn thành khi nhóm dùng Scrum. Một luồng đúng hành vi vẫn có thể thiếu kiểm tra chất lượng, còn đạt kiểm tra kỹ thuật chưa bảo đảm đúng nhu cầu.
5. **Số phiếu không thay thế bằng chứng hay thẩm quyền.** PM cần nêu kết quả cần giữ, tách điều đã biết khỏi giả định, so sánh lựa chọn và dùng phép thử phù hợp. Rủi ro bảo mật hoặc vận hành vượt thẩm quyền phải được chuyển đúng người, không được bỏ qua vì phe đa số thích phương án đó.
6. **Cần phân loại trước.** Đó có thể là lỗi so với thỏa thuận, khoảng trống yêu cầu, cải tiến mới hoặc giả định nền tảng bị bác bỏ. Loại phát hiện và mức rủi ro quyết định sửa ngay, làm rõ, ưu tiên sau hay đổi phương án; hai cách mặc định đều có thể gây hại hoặc làm phình phạm vi.

</details>

## Checklist nghiệm thu

- [ ] Bản mô tả chỉ rõ người dùng, vấn đề, kết quả và tách dữ kiện khỏi giả thuyết chưa kiểm chứng.
- [ ] PM, thiết kế, kỹ thuật và người phụ trách kiểm thử đã cùng xem vấn đề trước khi cố định phương án; thiếu vai trò nào có người đảm nhận góc nhìn đó.
- [ ] Mỗi giả định rủi ro cao có người dẫn dắt, loại bằng chứng cần có và quyết định xử lý nếu chưa đủ bằng chứng.
- [ ] Những quyết định phạm vi, trải nghiệm, kỹ thuật và chấp nhận rủi ro có người chốt cùng đường chuyển cấp khi vượt thẩm quyền.
- [ ] Mô tả hành trình có tải dữ liệu, hết chỗ, bị từ chối, thành công, thất bại đã xác nhận và chưa xác định kết quả, với lối đi tiếp rõ ràng.
- [ ] Quy tắc đổi lịch chỉ rõ nguồn thời gian, thời điểm kiểm tra, biên đúng 24 giờ, quyền sở hữu và giới hạn một lượt thành công.
- [ ] Lát cắt đầu cuối đã được kiểm chứng với dữ liệu thử cho ca hợp lệ, không có quyền, gửi lặp và mất phản hồi; thiết kế và QA không chỉ xem phần rời rạc.
- [ ] Phát hiện và thay đổi được phân loại; nguồn mô tả hành vi, bản mẫu và phép kiểm tra liên quan đã cập nhật cùng quyết định hiện hành.
- [ ] Chỉ số định nghĩa rõ nỗ lực, cửa sổ quan sát, loại lặp, xử lý ca chưa rõ và nguồn xác nhận thành công; không ghi dữ liệu cá nhân không cần thiết.
- [ ] Kế hoạch mở, dừng mở rộng và đối soát có người phụ trách cùng tín hiệu kích hoạt; dừng đường vào không làm mất các lịch đã đổi hợp lệ.

## Kết luận

Phối hợp từ sớm giúp những câu hỏi quan trọng xuất hiện khi nhóm còn nhiều lựa chọn. PM giữ rõ vấn đề, kết quả và đánh đổi; thiết kế làm rõ trải nghiệm; kỹ thuật làm rõ khả năng thực thi; kiểm thử làm rõ hành vi và bằng chứng chất lượng. Các vai trò cùng xây sự hiểu biết, nhưng vẫn có người chịu trách nhiệm cho từng quyết định.

Đầu ra quan trọng không phải là một bộ tài liệu dày hay lịch họp kín. Đó là một phạm vi có giá trị, những giả định rủi ro đã được xem xét, các hành vi có thể kiểm chứng và một cách học đáng tin từ lần ra mắt tiếp theo.

## Tài liệu tham khảo

Các nguồn dưới đây cung cấp nguyên tắc và phương pháp phối hợp. Quy tắc 24 giờ, giới hạn một lần đổi và các số liệu trong bài chỉ thuộc tình huống giả định, không phải yêu cầu từ các nguồn này.

1. [The Scrum Guide — Ken Schwaber và Jeff Sutherland](https://scrumguides.org/scrum-guide.html): Tra cứu Scrum Team đa kỹ năng, trách nhiệm chất lượng, Product Backlog refinement, kiểm tra/thích nghi và Definition of Done khi nhóm áp dụng Scrum.
2. [Example Mapping — Cucumber](https://cucumber.io/docs/bdd/example-mapping/): Tra cứu cách dùng câu chuyện, quy tắc, ví dụ cụ thể và câu hỏi chưa trả lời để làm rõ tiêu chí chấp nhận trước phát triển.
3. [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html): Tra cứu nguyên tắc hợp tác thường xuyên giữa phía nghiệp vụ và người phát triển, cung cấp giá trị sớm và phản tư để cải tiến cách làm việc.
