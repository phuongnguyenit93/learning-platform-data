# Đổi nơi thực hiện sau khi chỉ định đã được xác nhận

> **Trọng tâm bài học:** Biến việc đổi nơi thành một quy trình bàn giao có thẩm quyền, có kiểm kê phần đã làm và có điểm chuyển trách nhiệm rõ ràng. **Nguyên tắc cốt lõi:** Chỉ kích hoạt bên mới khi phản hồi hai bên, phiên bản và điều kiện tài nguyên còn hợp lệ; giữ nguyên bằng chứng lịch sử và đối soát riêng nghĩa vụ chi trả với tiền đã thu/hoàn thực tế.

## Mục tiêu học tập

- Phân biệt tác động đổi nơi lên hồ sơ, lịch, lượt, chỉ định, giao việc, kết quả và sổ thanh toán.
- Lập điều kiện chuyển có hiệu lực với quyền phê duyệt, xác nhận bên giao/bên nhận và thời hạn giữ tài nguyên kiểm chứng được.
- Thiết kế xử lý phản hồi cũ, gửi lại, thực hiện một phần và đầu vào bị đính chính mà không tạo quyền bắt đầu trùng.
- Tính riêng nghĩa vụ người bệnh/bảo hiểm, thu ròng, khoản phải hoàn và công nợ trong một ca đổi nơi giả lập.
- Viết tiêu chí nghiệm thu quan sát được cho phiên bản, quyền truy cập, bằng chứng bàn giao và trách nhiệm còn lại của mỗi bên.

## 1. Phạm vi và vấn đề nghiệp vụ

Trong vận hành cơ sở y tế, một chỉ định dịch vụ có thể đã được người có thẩm quyền xác nhận nhưng nơi dự kiến thực hiện không còn tiếp nhận được việc: phòng ngừng hoạt động, nguồn lực đã được điều phối sang việc khác, lịch bị xung đột hoặc đơn vị nhận việc từ chối một yêu cầu chưa bắt đầu. Nhu cầu đổi nơi thực hiện xuất hiện trong chuỗi lịch → tiếp nhận → lượt → chỉ định → thực hiện → kết quả → viện phí/bảo hiểm.

Nếu chỉ sửa trường “nơi thực hiện”, hệ thống có thể để cả bên cũ và bên mới cùng nhận việc; lịch cũ vẫn chiếm tài nguyên; kết quả cũ bị gán nhầm cho nơi mới; khoản đã thu bị tính lại. Bài học xem việc đổi nơi thực hiện là **một thay đổi có phê duyệt, bàn giao và điểm có hiệu lực**, không phải thao tác thay tên phòng.

Phạm vi bài thuộc nghiệp vụ `BUSINESS_DOMAIN_HEALTHCARE`: xác định ai được đề xuất, ai được chấp thuận, phần việc nào được chuyển, bên nào chịu trách nhiệm tại từng thời điểm và tiền được đối soát ra sao. Các khái niệm BA cơ bản đã có trong BUSINESS_ANALYSIS nên ở đây tập trung vào ràng buộc đặc thù của luồng dịch vụ y tế.

Tất cả mã, tên cơ sở, mốc thời gian và số tiền dưới đây đều giả lập. Không dùng ví dụ để chọn nơi phục vụ theo bệnh, đánh giá khả năng chuyên môn, chẩn đoán hay hướng dẫn điều trị. Khi việc chuyển liên quan đến điều kiện chuyên môn, nhân viên điều phối phải chuyển quyết định đó cho vai trò có thẩm quyền theo quy chế thực tế; phần mềm không tự suy luận thay.

## 2. Tách đúng các đối tượng bị ảnh hưởng

| Đối tượng | Vai trò trong việc đổi nơi | Điều không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Xác định đúng người, liên kết các chứng từ và quyền truy cập | Đổi nơi không tạo một người mới, không phải hợp nhất hồ sơ trùng |
| Lịch hẹn | Giữ khung giờ và tài nguyên dự kiến | Có lịch mới chưa chứng minh bên mới đã nhận chỉ định |
| Lượt tiếp nhận/thực hiện | Ghi nhận lần đến, ngữ cảnh phục vụ và việc có mặt | Không đóng lượt cũ hoặc mở lượt mới chỉ bằng một lệnh sửa nơi |
| Chỉ định dịch vụ | Ghi yêu cầu đã được người có thẩm quyền xác nhận | Đổi nơi không mặc nhiên đổi dịch vụ, số lượng hay người xác nhận gốc |
| Giao việc | Gắn phần việc cụ thể cho đơn vị/nhân sự, theo dõi nhận và thực hiện | “Đã giao” khác “đã nhận”, “đã nhận” khác “đã bắt đầu” |
| Bằng chứng thực hiện/kết quả | Cho biết ai đã làm gì, tại đâu, trên phiên bản nào | Không thay địa điểm lịch sử trên kết quả khi chuyển phần việc còn lại |
| Khoản tính phí, thanh toán, bảo lãnh/đề nghị bảo hiểm | Phân định khoản giữ, khoản điều chỉnh và trách nhiệm từng bên | Đổi nơi không tự sinh khoản thu mới, không chứng minh bên bảo hiểm đã chấp thuận |
| Yêu cầu đổi nơi | Theo dõi lý do, phạm vi, phê duyệt, các xác nhận và kết luận bàn giao | Không dùng một ghi chú tự do thay toàn bộ vòng đời thay đổi |

Cũng cần tách bốn câu hỏi thường bị gộp thành “nơi”:

- **Đơn vị chịu trách nhiệm:** đơn vị nào đang được giao phần việc chưa hoàn tất?
- **Địa điểm vật lý:** khu, phòng hay vị trí nào được dùng?
- **Nguồn lực:** nhân sự, chỗ, thiết bị hoặc nhóm tài nguyên nào được giữ?
- **Pháp nhân và đơn vị thanh toán:** bên nào xuất chứng từ, thu tiền, ghi doanh thu, đề nghị thanh toán bảo hiểm?

Chuyển phòng trong cùng đơn vị có thể không đổi pháp nhân. Chuyển sang một tổ chức khác có thể tác động cả định danh, thỏa thuận chia sẻ dữ liệu, lượt, hợp đồng giá và bên thu tiền. BA cần ghi rõ loại thay đổi thay vì áp một luồng duy nhất cho cả hai.

## 3. “Đã xác nhận” có nhiều lớp

Một chỉ định đã được xác nhận ở lớp yêu cầu chưa có nghĩa là mọi quyết định downstream đều đã xong.

| Lớp xác nhận | Nội dung được xác nhận | Chủ thể chịu trách nhiệm theo quy chế giả lập |
|---|---|---|
| Yêu cầu gốc | Người có thẩm quyền cho phép yêu cầu dịch vụ với nội dung xác định | Người xác nhận chỉ định |
| Thay đổi nơi | Phạm vi chuyển không vượt quá thẩm quyền và các điều kiện liên quan đã được xử lý | Vai trò phê duyệt đổi nơi |
| Bên giao | Phần việc đã làm, phần còn lại, tình trạng dừng nhận việc mới và tài nguyên có thể nhả | Đại diện được phân quyền của bên cũ |
| Bên nhận | Nhận đúng phần việc, phiên bản, điều kiện và tài nguyên đã thống nhất | Đại diện được phân quyền của bên mới |
| Lịch/điều phối | Khung giờ, tài nguyên và thông tin hướng dẫn đã được cập nhật | Điều phối viên |
| Tài chính | Giá, phân bổ, khoản thu/hoàn và trạng thái xác nhận bên chi trả | Tài chính/bảo hiểm theo từng quyền |

**Một chấp thuận không thay thế các chấp thuận khác.** Nhân viên điều phối không được sửa nội dung chỉ định vì có quyền đổi lịch. Bên mới bấm nhận việc không được hiểu là người xác nhận gốc đã ký lại. Người bệnh xác nhận đã đọc địa điểm mới cũng không phải là bằng chứng một đơn vị nhận việc.

Quy chế có thể cho phép một người giữ nhiều vai trò, nhưng hồ sơ vẫn phải lưu vai trò được dùng cho từng quyết định. Với thay đổi có rủi ro cao hoặc ảnh hưởng tiền vượt ngưỡng nội bộ, có thể yêu cầu tách người đề xuất và người duyệt. Ngưỡng và quy tắc tách nhiệm vụ phải được cấu hình theo chính sách được phê duyệt, không tự lấy con số trong bài làm quy định.

## 4. Bất biến cần giữ trong toàn bộ quá trình

1. **Đúng người, đúng yêu cầu, đúng phạm vi:** mọi bàn giao gắn mã hồ sơ, mã lượt, mã chỉ định và các phần việc được phép chuyển. Đổi nơi của một dòng không làm chuyển mọi dòng cùng phiếu.
2. **Không thực hiện trùng phần việc:** tại một thời điểm chỉ có tối đa một bên được quyền bắt đầu cùng một đơn vị công việc còn lại. Có thể có nhiều bên phụ trách các phần việc khác nhau nếu mô hình đã tách rõ.
3. **Không có khoảng trống trách nhiệm điều phối:** khi chờ nhận, phải biết ai theo dõi hồ sơ và xử lý quá hạn, kể cả lúc không bên nào được phép bắt đầu thực hiện.
4. **Lịch sử không bị viết lại:** giữ phiên bản chỉ định đã xác nhận, giao việc, nơi thực tế và kết quả đã có. Phiên bản mới thể hiện thay đổi kể từ điểm có hiệu lực.
5. **Đã làm phải được kiểm kê:** không đặt lại toàn bộ tiến độ về chưa làm và không coi mọi việc bên cũ đã ghi là đủ điều kiện chuyển tiếp. Người có thẩm quyền đánh giá, xác nhận phạm vi được bàn giao.
6. **Tiền có nguồn gốc:** mỗi khoản điều chỉnh phải chỉ tới dòng phí, khoản thu, bên chịu phí và lý do. Không thu hai lần cùng phần việc, không hoàn hai lần cùng nghĩa vụ.
7. **Quyền truy cập theo nhiệm vụ và căn cứ hợp lệ:** bên mới chỉ được xem dữ liệu cần thiết trong phạm vi được phép; quyền cũ không tiếp tục vô hạn chỉ vì từng nhận việc.
8. **Thông điệp đến muộn không đảo ngược hiện tại:** xác nhận cho phiên bản cũ không được áp vào phiên bản mới. Gửi lại cùng thông điệp không tạo giao việc, lịch hoặc khoản tiền thứ hai.

Các bất biến trên là quy tắc thiết kế của bài. Khi triển khai, cần chuyển thành điều kiện kiểm soát, màn hình xử lý ngoại lệ và tiêu chí nghiệm thu có bằng chứng.

## 5. Xác định khả năng chuyển theo tiến độ

| Tình trạng quan sát được | Hướng xử lý nghiệp vụ | Bằng chứng tối thiểu |
|---|---|---|
| Chưa giao bên cũ | Đổi nơi dự kiến theo thẩm quyền rồi giao việc mới | Phiên bản trước/sau và quyết định hợp lệ |
| Đã giao, bên cũ chưa nhận | Thu hồi giao việc chưa nhận; xác nhận thu hồi trước khi cho bên mới bắt đầu | Trạng thái giao cũ, phản hồi thu hồi hoặc cơ chế chặn bắt đầu có thẩm quyền |
| Bên cũ đã nhận, chưa bắt đầu | Bên cũ xác nhận nhả việc; bên mới chấp nhận phần việc và lịch tương ứng | Phản hồi hai bên, tình trạng tài nguyên, điểm có hiệu lực |
| Đã bắt đầu nhưng chưa hoàn tất | Dừng luồng đổi nơi đơn giản; kiểm kê phần đã làm và chờ quyết định phạm vi còn lại | Danh mục phần việc, bằng chứng thực tế, quyết định của vai trò có thẩm quyền |
| Đã hoàn tất, đang chờ phát hành kết quả | Không chuyển hồi tố việc đã hoàn tất. Nếu cần chuyển một bước hành chính còn lại, tạo giao việc riêng cho bước đó | Nơi thực tế, tác giả, trạng thái kết quả và người được phát hành |
| Đã hoàn tất và đã phát hành | Không dùng đổi nơi để sửa lịch sử. Dùng quy trình đính chính nếu bản ghi sai; dịch vụ mới cần yêu cầu phù hợp riêng | Liên kết bản trước, bản đính chính hoặc yêu cầu mới |
| Trạng thái hệ thống mâu thuẫn với thực tế | Tạm dừng quyết định tự động, đối chiếu trực tiếp với chủ việc có thẩm quyền | Biên bản đối chiếu, người giải quyết và kết luận |

“Đã làm một phần” phải gắn với các đơn vị công việc được quản lý, không chỉ một thanh tiến độ 40%. Ví dụ “gói A đã có bằng chứng, gói B chưa bắt đầu” có thể đối chiếu; “40% xong” chưa cho biết phải giao gì và tính phí cho ai.

Việc tách phần là khả năng nghiệp vụ đã được phê duyệt của một dịch vụ cụ thể, không phải giả định mọi dịch vụ đều có thể chia. Nếu không được phép tách hoặc không xác nhận được phần đã hoàn tất, đưa vào hàng đợi xem xét. Không tự yêu cầu làm lại hay tự quyết định tiếp tục tại một nơi khác.

## 6. Quyền quyết định và trách nhiệm của các bên

| Vai trò | Có thể làm trong phạm vi được cấp | Không được mặc nhiên làm |
|---|---|---|
| Người đề xuất/điều phối | Tạo yêu cầu đổi nơi, ghi lý do vận hành, chuẩn bị lịch và theo dõi phản hồi | Tự phê duyệt thay đổi ngoài quyền, đổi nội dung chỉ định hoặc đánh dấu đã nhận thay bên mới |
| Người phê duyệt đổi nơi | Chấp thuận hoặc từ chối phạm vi thay đổi, yêu cầu xác nhận lại nếu cần | Xóa lịch sử xác nhận gốc hoặc bỏ qua trạng thái đã thực hiện |
| Bên cũ | Kiểm kê việc, xác nhận dừng/nhả phần chưa làm, bàn giao bằng chứng được phép | Xóa kết quả cũ, giao phần đã hoàn tất như việc chưa làm hoặc tự quyết định giá bên mới |
| Bên mới | Xem gói bàn giao tối thiểu hợp lệ; chấp nhận/từ chối; xác nhận tài nguyên | Nhận toàn bộ hồ sơ khi không cần, tự suy rằng mọi tài nguyên đã sẵn sàng, nhận phiên bản cũ |
| Người quản lý tài nguyên/lịch | Giữ chỗ, xác nhận xung đột và nhả tài nguyên theo quy tắc | Xác nhận chuyên môn hoặc bảo lãnh thanh toán |
| Tài chính/bảo hiểm | Đối soát phần phí, thay đổi bên chi trả, duyệt thu/hoàn trong quyền | Tự đổi nơi, sửa kết quả hoặc coi dự toán bảo hiểm là tiền đã nhận |
| Vai trò kiểm soát truy cập | Áp phạm vi truy cập và xử lý ngoại lệ đúng căn cứ | Cho truy cập không giới hạn vì “đang bàn giao” |
| Người theo dõi ngoại lệ | Tiếp nhận hồ sơ thiếu phản hồi, mất kết nối, mâu thuẫn thực tế | Ép trạng thái hoàn tất khi chưa đủ bằng chứng |

Nếu người bệnh hoặc người đại diện đề nghị đổi nơi, hệ thống ghi nhận đề nghị và xác minh người gửi theo quy trình. Đề nghị đó không tự tạo quyền thay đổi yêu cầu đã được xác nhận. Trường hợp cần sự đồng ý hoặc căn cứ chia sẻ dữ liệu, lưu phạm vi, người quyết định và hiệu lực theo chính sách áp dụng; bài không giả định mọi lần chuyển đều cần cùng một loại văn bản.

## 7. Luồng đổi nơi có điểm có hiệu lực rõ ràng

### 7.1. Trạng thái riêng của yêu cầu đổi nơi

Có thể dùng các trạng thái nghiệp vụ nội bộ sau:

- `PROPOSED`: đã đề xuất, chưa được phép áp dụng.
- `REVIEWING`: đang xem xét thẩm quyền, tiến độ, quyền và tài chính.
- `PREPARING_HANDOFF`: đã được duyệt phạm vi, đang chuẩn bị phản hồi bên giao, bên nhận và tài nguyên.
- `READY_TO_SWITCH`: đủ các bằng chứng bắt buộc cho cùng một phạm vi/phiên bản; chưa chuyển hiệu lực.
- `EFFECTIVE`: đã chốt chuyển quyền bắt đầu phần việc còn lại.
- `RECONCILING`: chuyển đã có hiệu lực nhưng còn đối soát phụ thuộc được chính sách cho phép xử lý sau.
- `CLOSED`: mọi việc bắt buộc của yêu cầu thay đổi đã kết thúc.
- `REJECTED`, `CANCELLED`, `EXPIRED`: các kết thúc không chuyển có hiệu lực, với lý do và xử lý giữ chỗ tương ứng.
- `EXCEPTION`: cần người có thẩm quyền xử lý một bất nhất, không tự cho phép bên mới bắt đầu.

Đây không phải bộ mã trạng thái chuẩn FHIR. Trạng thái yêu cầu đổi nơi phải được tách với trạng thái chỉ định, giao việc, lịch, kết quả và thanh toán. Một yêu cầu đổi nơi bị từ chối không làm chỉ định gốc bị hủy.

### 7.2. Các bước và điều kiện ra khỏi bước

1. **Tiếp nhận đề xuất:** ghi mã chỉ định, phiên bản đang xem, bên cũ/mới, phần việc, lý do và người gửi. Kiểm tra có yêu cầu đổi nơi khác đang mở cho cùng phạm vi hay không.
2. **Đánh giá tác động:** kiểm tra thẩm quyền; trạng thái thực tế; phần đã làm; dữ liệu được chia sẻ; lịch; tài nguyên; bên phát hành kết quả; giá và bên chịu tiền. Nếu làm thay đổi nội dung yêu cầu hoặc vượt quyền, chuyển sang luồng xem xét/xác nhận lại phù hợp, không sửa ngầm.
3. **Phê duyệt phạm vi:** quyết định nêu rõ những phần nào được chuyển, điều kiện nào phải hoàn tất trước hiệu lực và thời hạn xác nhận. Chấp thuận tài chính cần có trước hiệu lực khi chính sách yêu cầu; phần còn chờ phải được ghi rõ, không giả là đã duyệt.
4. **Chuẩn bị bàn giao:** yêu cầu bên cũ kiểm kê và xác nhận không bắt đầu thêm phần chuyển; bên mới kiểm tra gói bàn giao, nhận đúng phạm vi và giữ tài nguyên. Bên mới lúc này chỉ sẵn sàng nhận, chưa được bắt đầu.
5. **Kiểm tra lần cuối:** đối chiếu phiên bản chỉ định, phiên bản gói bàn giao, phản hồi hai bên, hạn giữ chỗ, quyết định phê duyệt và các điều kiện còn hiệu lực. Nếu tiến độ bên cũ thay đổi từ lần kiểm tra trước, quay về xem xét phạm vi.
6. **Chốt chuyển:** ghi một quyết định có hiệu lực duy nhất. Đóng quyền bắt đầu phần việc còn lại của bên cũ, kích hoạt giao việc tương ứng cho bên mới, xác lập chủ trách nhiệm mới và liên kết lịch mới. Lịch sử phần đã làm ở bên cũ vẫn giữ nguyên.
7. **Thông báo và hoàn tất phụ thuộc:** gửi cập nhật cho các bên được phép, giải phóng lịch/tài nguyên cũ theo bằng chứng, xử lý khoản điều chỉnh và thu/hoàn theo quyền. Theo dõi cả thông báo chưa đến và khoản tiền chưa thực hiện.
8. **Đóng yêu cầu thay đổi:** chỉ khi có đủ bằng chứng bàn giao và các mục bắt buộc đã kết thúc. Không chờ đến khi dịch vụ hoàn thành mới được đóng yêu cầu đổi nơi nếu phạm vi yêu cầu chỉ là bàn giao; ngược lại, không đánh dấu dịch vụ hoàn tất vì yêu cầu đổi nơi đã đóng.

```mermaid
flowchart TD
    A[Đề xuất đổi nơi cho một phạm vi] --> B[Kiểm tra quyền, phiên bản và thực tế]
    B --> C{Được phép chuyển phạm vi này?}
    C -->|Không| D[Từ chối hoặc đưa vào xem xét]
    C -->|Có| E[Phê duyệt và chuẩn bị bàn giao]
    E --> F[Bên cũ kiểm kê, xác nhận nhả phần còn lại]
    E --> G[Bên mới chấp nhận và giữ tài nguyên]
    F --> H{Đủ điều kiện cùng phiên bản?}
    G --> H
    H -->|Chưa đủ hoặc hết hạn| I[Chờ có chủ theo dõi hoặc xử lý ngoại lệ]
    I --> E
    H -->|Đủ| J[Chốt điểm có hiệu lực duy nhất]
    J --> K[Bên mới được bắt đầu, bên cũ không được bắt đầu phần đã chuyển]
    K --> L[Đối soát lịch, quyền, tiền và thông báo]
    L --> M[Đóng yêu cầu đổi nơi]
```

Trong giai đoạn chờ, người theo dõi điều phối vẫn phải chịu trách nhiệm xử lý hồ sơ. Nếu bên cũ đã nhả nhưng bên mới chưa được kích hoạt, hệ thống thể hiện “đang chờ bàn giao, chưa được bắt đầu”, không hiển thị sai rằng cả hai đều đang thực hiện.

## 8. Quản lý lịch và tài nguyên mà không tạo phục vụ trùng

Giữ chỗ mới và nhận việc là hai việc khác nhau. Bên mới có thể đã chấp nhận phạm vi nhưng giữ chỗ đã hết hạn. Hệ thống cần kiểm tra cả phòng, khung giờ, nhân sự/nhóm tài nguyên và xung đột lịch người bệnh theo chính sách địa phương trước khi chốt.

Các quy tắc vận hành cần xác định:

- Giữ chỗ có mã, hạn hiệu lực, người giữ, phạm vi sử dụng và liên kết yêu cầu đổi nơi; chưa là xác nhận đã phục vụ.
- Nếu tạm giữ cả chỗ cũ và mới để chuẩn bị chuyển, phải hiển thị là giữ chỗ chuyển tiếp có thời hạn, không có hai quyền bắt đầu cùng phần việc.
- Bên cũ xác nhận tài nguyên nào chưa sử dụng có thể nhả; tài nguyên đã tiêu dùng hoặc đang cần cho công việc khác không được “hoàn nguyên” bằng đổi trạng thái lịch.
- Sau điểm chuyển có hiệu lực, lịch cũ phải được ghi lý do thay thế, lịch mới liên kết lịch cũ. Không đánh dấu lịch cũ là “người bệnh không đến” nếu thực tế đơn vị chủ động đổi nơi.
- Lịch hẹn liên quan khác không tự dịch chuyển. Nếu thay đổi gây xung đột, đưa ra việc điều phối riêng trong phạm vi được phép.
- Nếu hệ thống lịch khác không phản hồi, giữ trạng thái đồng bộ chưa xác nhận, có người xử lý; không coi việc đã gửi yêu cầu hủy là tài nguyên đã nhả.

Nếu nơi mới thuộc một pháp nhân khác, cần làm rõ việc mở lượt tiếp nhận tương ứng và liên kết lượt cũ/mới. Không chuyển mã lượt bằng cách thay đơn vị sở hữu của bản ghi lịch sử. Khi chưa giải quyết được định danh hoặc căn cứ chia sẻ, chỉ chuẩn bị thông tin được phép, không gửi toàn bộ hồ sơ để “làm trước”.

## 9. Phiên bản, xác nhận và thông điệp đến muộn

### 9.1. Xác nhận phải có đối tượng cụ thể

Một phản hồi bàn giao tối thiểu cần cho biết:

| Nhóm dữ liệu | Ví dụ giả lập | Mục đích |
|---|---|---|
| Định danh thay đổi | `MOVE-008-01` | Tách với những lần đổi nơi khác |
| Yêu cầu nguồn | `ORD-008`, phiên bản `v3` | Không áp xác nhận lên một yêu cầu đã đổi |
| Phạm vi | Gói `B`, chưa bắt đầu | Không nhận lại gói `A` đã hoàn tất |
| Gói bàn giao | `HANDOVER-008`, phiên bản `h2` | Biết bên mới đã kiểm tra thông tin nào |
| Bên giao/nhận | Đơn vị `DV-A` / `DV-B` | Không nhầm địa điểm với tổ chức chịu trách nhiệm |
| Người phản hồi và vai trò | `NV-B02`, đại diện nhận việc | Chứng minh đúng người được phân quyền |
| Kết luận | Chấp nhận, từ chối hoặc yêu cầu bổ sung | “Đã nhận thông điệp” chưa phải “nhận thực hiện” |
| Thời hạn/điều kiện | Giữ chỗ `HOLD-B01`, còn hiệu lực | Không dùng một lời nhận vô thời hạn |
| Liên kết xử lý | Mã tương quan, mã thông điệp duy nhất | Đối soát và xử lý gửi lại không nhân đôi |

Nếu chỉ định sang `v4` do có thay đổi nội dung, cần xác định thay đổi có làm mất hiệu lực các xác nhận đang chờ hay không. Trong mô hình thận trọng của bài, mọi thay đổi tác động phạm vi bàn giao đều làm phản hồi cũ không đủ điều kiện chốt; phải tạo gói mới và lấy lại những xác nhận bị ảnh hưởng.

### 9.2. Phân biệt ba loại xác nhận

- **Xác nhận vận chuyển thông điệp:** hệ thống đích đã nhận dữ liệu.
- **Xác nhận nghiệp vụ:** bên đích chấp nhận đúng phạm vi/phiên bản trong điều kiện đã nêu.
- **Xác nhận có hiệu lực:** hệ thống điều phối đã ghi quyết định chuyển và quyền bắt đầu của hai bên đã được kiểm soát.

Không dùng loại thứ nhất thay hai loại còn lại. Màn hình “đã gửi thành công” chỉ được phản ánh việc gửi, không được đổi thành “đã chuyển thành công”.

### 9.3. Hai người cùng sửa hoặc hệ thống mất kết nối

Khi điều phối viên X đổi từ A sang B trong khi Y đang đổi từ A sang C, chỉ một yêu cầu được phép chốt cùng một phạm vi/phiên bản nguồn. Y phải tải trạng thái mới để đánh giá lại, không ghi đè lựa chọn của X.

Khi điểm có hiệu lực đã được ghi nhưng một hệ thống chưa nhận thông báo, không tự chuyển ngược về A. Phải kiểm tra B đã bắt đầu hay chưa, kiểm soát quyền của A và đồng bộ lại theo quyết định đang có hiệu lực. Nếu trạng thái bắt đầu ở bất kỳ bên nào chưa rõ, đặt vào ngoại lệ và liên hệ chủ việc theo quy trình, không thử kích hoạt đồng thời để “chắc có người làm”.

Các hệ thống có thể không cập nhật cùng lúc. Yêu cầu nghiệp vụ là có một nguồn quyết định chuyển hiệu lực, chặn nhận việc trên dữ liệu cũ, hàng đợi đối soát và người chịu trách nhiệm xử lý. Cách lưu hay giao tiếp kỹ thuật không được làm mất các ràng buộc này.

## 10. Xử lý phần đã làm, kết quả và trách nhiệm phát hành

Gói bàn giao phần đã thực hiện cần mô tả được:

1. Các phần việc đã hoàn tất, đang làm và chưa bắt đầu, kèm bằng chứng tương ứng.
2. Đơn vị, người ghi, thời điểm, địa điểm thực tế và phiên bản yêu cầu nguồn.
3. Đầu ra nào là bản nháp, đã xác nhận nội bộ hay đã phát hành; bên nào có quyền truy cập mỗi loại.
4. Phần còn lại được giao bên mới và các điều kiện để nhận đầu vào từ bên cũ.
5. Bên chịu trách nhiệm tổng hợp hoặc phát hành kết quả cuối, nếu quy trình cho phép nhiều bên tham gia.
6. Cách phản hồi khi đầu vào bị đính chính sau bàn giao; không xóa bản gốc để thay bằng bản mới không có dấu vết.

Bên mới không được ký nhận một phần việc đã thực hiện ở bên cũ như do mình thực hiện. Nếu có đầu ra tổng hợp, bản tổng hợp phải giữ liên kết đến các đầu vào và tác giả của từng phần. Địa điểm mới chỉ áp dụng cho phần việc tại nơi mới; các đầu ra lịch sử không bị sửa đồng loạt.

Ví dụ: gói A đã có biên bản hoàn tất vận hành, gói B chưa bắt đầu. Nếu người có thẩm quyền cho phép nhận đầu vào A, bên B chỉ được nhận gói B. Nếu đầu vào A không đủ điều kiện tiếp nhận, đưa ra quyết định riêng về phạm vi yêu cầu tiếp theo; bài không suy ra phải thực hiện lại và cũng không tự tính lại toàn bộ phí.

Sửa lỗi ghi nhầm nơi là nhánh khác với đổi nơi sau xác nhận. Nếu thực tế làm ở A nhưng nhân viên nhập B, cần đính chính có lý do, người duyệt và bản trước/sau. Không dùng một lần “chuyển từ B về A” để làm mất bản ghi sai ban đầu.

## 11. Quyền truy cập và lưu vết

### 11.1. Quyền trước, trong và sau bàn giao

Trước khi bên mới chấp nhận, chỉ cung cấp gói thông tin tối thiểu cần để xem xét trong phạm vi được phép. Khi việc chuyển có hiệu lực, cấp quyền thực hiện theo nhiệm vụ, đơn vị và phần việc đã nhận; không cấp quyền xem toàn bộ lịch sử chỉ vì có một chỉ định chuyển đến.

Sau chuyển, bên cũ có thể vẫn cần quyền giới hạn để hoàn thiện bằng chứng đã tạo, trả lời đối soát hoặc xử lý đính chính thuộc trách nhiệm của mình. Quyền đó phải được phân biệt với quyền bắt đầu phần đã chuyển hoặc sửa dữ liệu của bên mới. Không “thu hồi sạch” đến mức bên cũ không thể xử lý trách nhiệm còn tồn tại, cũng không giữ quyền thực hiện rộng vô thời hạn.

Quyền sửa chỉ định, quyền nhận việc, quyền phát hành kết quả và quyền duyệt hoàn tiền là những quyền khác nhau. Tài khoản quản trị kỹ thuật không được xem là người phê duyệt nghiệp vụ chỉ vì có thể sửa dữ liệu.

### 11.2. Bản ghi kiểm toán cần trả lời được gì?

| Câu hỏi | Dữ kiện cần có |
|---|---|
| Ai yêu cầu và vì sao? | Người gửi, vai trò, đơn vị, mã lý do và giải thích cần thiết |
| Ai cho phép và cho phép điều gì? | Người phê duyệt, căn cứ quyền, phạm vi, điều kiện, thời điểm |
| Hai bên xác nhận phiên bản nào? | Mã thay đổi, mã chỉ định/phiên bản, gói bàn giao/phiên bản, phản hồi |
| Khi nào trách nhiệm đổi bên? | Điểm có hiệu lực, phạm vi cũ/mới, người hoặc tiến trình thực hiện quyết định |
| Điều gì đã thực sự được làm? | Bằng chứng, người làm, nơi thực tế, thời điểm thực tế và thời điểm hệ thống nhận dữ liệu |
| Dữ liệu đã được chia sẻ cho ai? | Bên nhận, phạm vi dữ liệu, mục đích/căn cứ, thành công hay bị từ chối |
| Tiền thay đổi thế nào? | Dòng gốc, dòng điều chỉnh, phê duyệt, khoản thu/hoàn và trạng thái thực tế |
| Sự cố đã xử lý ra sao? | Phản hồi đến muộn, gửi lại, xung đột phiên bản, quyết định khắc phục |

Giữ dấu vết các lần bị từ chối hoặc thất bại cần thiết cho kiểm soát, không chỉ ghi sự kiện thành công. Nhật ký và bằng chứng phải được bảo vệ khỏi sửa trái phép, có phân quyền đọc và thời hạn lưu theo quy chế áp dụng. Không nhét toàn bộ nội dung nhạy cảm vào nhật ký nếu chỉ cần mã tham chiếu và phạm vi truy cập.

## 12. Tài chính: phân biệt nghĩa vụ, dự kiến và tiền thực nhận

Đổi nơi có thể không đổi tổng phí nhưng vẫn đổi đơn vị ghi nhận hoặc phạm vi bảo lãnh. Cũng có trường hợp tổng phí thay đổi. BA cần hỏi riêng:

- Phần đã làm ở bên cũ được giữ theo điều kiện nào? Có bằng chứng và thỏa thuận giá cho phần đó không?
- Phần chưa làm có phải đảo khoản đã ghi, hủy dự toán hay điều chỉnh chứng từ? Các thao tác này không đồng nghĩa nhau.
- Giá bên mới được chốt tại thời điểm nào, phiên bản bảng giá nào, ai được chấp thuận thay đổi?
- Người bệnh, bảo hiểm và bên tài trợ khác chịu bao nhiêu? Xác nhận cũ có còn áp dụng khi đổi nơi không?
- Tiền đã thu thực tế ở đâu, còn bao nhiêu, hoàn bằng cách nào, ai duyệt và khi nào thực trả?
- Hồ sơ đề nghị thanh toán đã gửi chưa? Nếu đã gửi, luồng rút/điều chỉnh phải có bằng chứng riêng, không gửi hai hồ sơ độc lập cho cùng phần việc.

Trong cùng pháp nhân, có thể phân bổ lại khoản đã thu theo chính sách được phép mà không thu thêm ở quầy mới. Nếu là hai pháp nhân, không tự coi biên lai của A là tiền B đã nhận. Cần xử lý theo thỏa thuận thực tế: hoàn cho người trả, thu tại B, chuyển tiền hoặc đối soát công nợ nếu có cơ sở cho phép; lưu trạng thái từng việc. Không báo “đã hoàn” khi mới tạo đề nghị hoàn.

Với mỗi bên chi trả, luôn tách: **nghĩa vụ cuối được xác nhận**, **số tiền đã nhận**, **khoản phải hoàn đã duyệt**, **số tiền đã hoàn**, **công nợ còn lại**. Việc chuyển đơn vị không chuyển nghĩa vụ bảo hiểm thành tiền mặt và không làm hồ sơ dự kiến thành hồ sơ đã được thanh toán.

Nếu đã xuất hóa đơn/chứng từ hoặc đã gửi yêu cầu bảo hiểm, phải đi theo quy trình điều chỉnh phù hợp với tổ chức và quy định đang áp dụng. Ví dụ sau dùng sổ phí mô phỏng, không mô tả cách xử lý hóa đơn thuế hay quy tắc của một chương trình bảo hiểm thật.

## 13. Sản phẩm mẫu: giữ gói đã làm, chuyển phần còn lại

### 13.1. Dữ kiện ban đầu

Ngày giả lập `D1`, hồ sơ `HS-SIM-008` có lịch `LH-A-008`, lượt `LT-008` và chỉ định `ORD-008 v3`. Dịch vụ mô phỏng `SVC-SIM-08` đã được người có thẩm quyền xác nhận. Đơn vị A và B thuộc cùng một pháp nhân có sổ thanh toán nội bộ thống nhất.

Theo quy chế giả lập đã phê duyệt cho riêng dịch vụ này, yêu cầu gồm hai gói công việc quản lý được:

- Gói A: đã hoàn tất ở đơn vị A, có bằng chứng `EV-A-008 v1`. Giá và trách nhiệm được giữ là 200.000 đồng, gồm người bệnh 100.000 đồng và bảo hiểm mô phỏng 100.000 đồng.
- Gói B: chưa bắt đầu. Tại A, giá là 1.000.000 đồng, gồm người bệnh 300.000 đồng và bảo hiểm mô phỏng 700.000 đồng.

Tổng sổ phí ban đầu là 1.200.000 đồng. Người bệnh đã nộp 400.000 đồng, bảo hiểm chưa trả tiền. Chưa có hóa đơn thuế hoặc hồ sơ đề nghị thanh toán bảo hiểm gửi ra ngoài trong mô phỏng.

Đơn vị A thông báo tài nguyên đã giữ cho gói B không còn sẵn sàng. Yêu cầu đổi nơi `MOVE-008-01` đề nghị chuyển **chỉ gói B** sang B. Nơi B được đưa vào đề xuất theo danh mục/phạm vi vận hành đã được phê duyệt cho ca giả lập, không phải do hệ thống đánh giá bệnh hay chọn nơi theo chuyên môn.

Giá gói B tại B theo thỏa thuận mô phỏng là 900.000 đồng, gồm người bệnh 250.000 đồng và bảo hiểm 650.000 đồng. Điều kiện bắt buộc trước chuyển: người có thẩm quyền chấp thuận phạm vi và đầu vào A; bên bảo hiểm mô phỏng xác nhận lại tổng trách nhiệm 750.000 đồng; người bệnh được thông tin phần trách nhiệm mới; B xác nhận tài nguyên và nhận đúng gói B. Đây là các điều kiện riêng của bài, không khái quát thành quy định áp dụng mọi nơi.

### 13.2. Diễn tiến và trách nhiệm

| Mốc giả lập | Quyết định/sự kiện | Trạng thái cần quan sát |
|---|---|---|
| D1 09:00 | Điều phối tạo `MOVE-008-01` dựa trên `ORD-008 v3` | A vẫn là chủ việc còn lại; B chưa có quyền bắt đầu |
| D1 09:05 | A kiểm kê: gói A hoàn tất, gói B chưa bắt đầu; giữ nguyên `EV-A-008 v1` | Không đưa gói A vào giao việc mới |
| D1 09:10 | Vai trò được cấp quyền duyệt chuyển gói B và việc tiếp nhận đầu vào; không đổi dịch vụ/số lượng | Quyết định nêu điều kiện trước hiệu lực |
| D1 09:15 | Tài chính xác nhận phân bổ mới; bảo hiểm mô phỏng xác nhận tổng 750.000 đồng; ghi việc đã thông tin người bệnh | Không ghi nhận 750.000 đồng là tiền đã thu |
| D1 09:20 | B nhận gói bàn giao `h2`, chấp nhận gói B và giữ chỗ `HOLD-B01` đến 09:40 | B ở trạng thái sẵn sàng nhận, chưa được thực hiện |
| D1 09:23 | A xác nhận nhả gói B và chặn bắt đầu phần này; điều phối tiếp tục theo dõi hồ sơ | Không giao lại gói A; không có hai chủ thực hiện gói B |
| D1 09:25 | Kiểm tra phiên bản, chỗ giữ và phản hồi vẫn hợp lệ; ghi chuyển có hiệu lực | `ORD-008 v4` giữ lịch sử `v3`; giao việc B được kích hoạt; giao việc còn lại tại A được kết thúc theo lý do bàn giao |
| D1 09:27 | Lịch mới `LH-B-008` thay thế phạm vi liên quan của lịch cũ; gửi thông báo đúng người nhận | Không ghi lịch cũ là bỏ hẹn; theo dõi phản hồi hệ thống lịch |
| D1 09:30 | Tạo và duyệt hoàn 50.000 đồng theo quy chế giả lập | Trạng thái là chờ trả hoàn nếu chưa trả tiền |
| D1 10:00 | Sổ thanh toán xác nhận đã trả hoàn 50.000 đồng, có mã giao dịch | Tiền thu ròng người bệnh còn 350.000 đồng |
| D1 10:05 | Kiểm tra đủ bàn giao, lịch, quyền, tiền và thông báo bắt buộc rồi đóng `MOVE-008-01` | Đóng yêu cầu đổi nơi, không đánh dấu dịch vụ hoàn tất |

Trong ca này, `v4` là phiên bản thay đổi thông tin phân công/nơi của cùng chỉ định, giữ nội dung yêu cầu không đổi và liên kết quyết định phê duyệt. Đây là lựa chọn mô hình của ca; nếu quy chế thực tế yêu cầu chỉ định thay thế, cần tạo bản thay thế có liên kết rõ và kiểm soát tránh hai yêu cầu cùng được thực hiện. Không dùng đồng thời hai cách mà không định nghĩa quan hệ.

### 13.3. Đối soát phí và tiền

Sổ phí giả lập giữ dòng gốc và ghi điều chỉnh, không xóa số ban đầu:

| Bút toán mô phỏng | Tổng phí | Người bệnh | Bảo hiểm |
|---|---:|---:|---:|
| Ghi ban đầu tại A | 1.200.000 | 400.000 | 800.000 |
| Đảo phần gói B chưa làm tại A | -1.000.000 | -300.000 | -700.000 |
| Ghi gói B sẽ thực hiện tại B | 900.000 | 250.000 | 650.000 |
| **Nghĩa vụ cuối toàn yêu cầu** | **1.100.000** | **350.000** | **750.000** |

Đơn vị A giữ phần phí 200.000 đồng, đơn vị B có phần phí 900.000 đồng. Cộng theo đơn vị bằng cộng theo bên chi trả: `200.000 + 900.000 = 350.000 + 750.000 = 1.100.000` đồng.

Tiền thực nhận không bằng tổng phí:

- Người bệnh đã nộp 400.000 đồng; nghĩa vụ mới 350.000 đồng nên khoản thừa cần hoàn là 50.000 đồng. Sau khi hoàn thực tế, thu ròng là `400.000 - 50.000 = 350.000` đồng, không còn công nợ của người bệnh trong ca.
- Phân bổ thu ròng: 100.000 đồng cho phần A và 250.000 đồng cho phần B. Không yêu cầu người bệnh nộp lại 250.000 đồng chỉ vì đổi quầy.
- Bảo hiểm mô phỏng chịu 750.000 đồng, đã trả 0 đồng, nên công nợ còn 750.000 đồng. Phân bổ công nợ: A 100.000 đồng, B 650.000 đồng.
- Tiền thu ròng toàn ca là 350.000 đồng, công nợ là 750.000 đồng; cộng lại bằng nghĩa vụ cuối 1.100.000 đồng. Trước lúc thực trả hoàn, còn khoản phải hoàn 50.000 đồng; không trình bày số dư tiền 400.000 đồng như toàn bộ là khoản đã thu đúng nghĩa vụ cuối.

Mức giảm 100.000 đồng của tổng phí gồm giảm nghĩa vụ người bệnh 50.000 đồng và giảm trách nhiệm bảo hiểm 50.000 đồng. Chỉ 50.000 đồng phần người bệnh được hoàn tiền vì đó là khoản đã nộp thừa. Không hoàn 100.000 đồng cho người bệnh và không “hoàn tiền bảo hiểm” khi bên bảo hiểm chưa trả.

### 13.4. Dấu vết cần thấy khi xem lại ca

Từ `MOVE-008-01`, người kiểm tra được phép phải lần được tới `ORD-008 v3/v4`, bằng chứng `EV-A-008 v1`, gói bàn giao `h2`, các phản hồi A/B, giữ chỗ B, lịch cũ/mới, quyết định phê duyệt, dòng đảo phí và giao dịch hoàn. Từ kết quả phát hành sau này vẫn phải xác định phần nào do A, phần nào do B thực hiện theo trách nhiệm được phê duyệt; không gán mọi phần cho B vì B là nơi cuối cùng.

### 13.5. Bộ tiêu chí nghiệm thu của sản phẩm mẫu

Bảng dưới cùng sổ phí, diễn tiến và chuỗi bằng chứng ở trên tạo thành đầu ra đặc tả nghiệp vụ cho ca `MOVE-008-01`. “Cho trước” là trạng thái phải chứng minh được, không chỉ là dữ liệu người dùng tự nhập.

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| AC-01 | Điều phối có quyền đề xuất nhưng không có quyền duyệt; nguồn là `ORD-008 v3` | Người đó yêu cầu chốt đổi nơi | Từ chối chốt, giữ yêu cầu ở bước xem xét phù hợp; lưu người, vai trò và lý do bị chặn; không kích hoạt B |
| AC-02 | Gói A hoàn tất có `EV-A-008 v1`; gói B chưa bắt đầu; quyết định chỉ cho phép chuyển gói B | Tạo bàn giao `h2` | Đầu ra giao việc mới chỉ chứa gói B; gói A giữ nơi thực tế A, người tạo và phiên bản bằng chứng; B chỉ được xem đầu vào thuộc phạm vi cho phép |
| AC-03 | B nhận đúng `h2`, giữ chỗ đến 09:40; A đã nhả; các phê duyệt và xác nhận trách nhiệm 750.000 đồng còn hiệu lực | Chốt lúc 09:25 trên nguồn `v3` chưa bị thay đổi | Có một quyết định chuyển hiệu lực, phiên bản `v4` liên kết `v3`; chỉ B có quyền bắt đầu gói B; không tự đánh dấu dịch vụ hoàn tất |
| AC-04 | Một yêu cầu khác đã chốt cùng phạm vi hoặc B chỉ chấp nhận `h1` | Thử chốt bằng hiện trạng/phiên bản cũ | Không ghi đè quyết định hiện tại; phản hồi cũ được lưu nhưng không đủ điều kiện; người phụ trách phải xem xét lại phạm vi và lấy xác nhận hiện hành |
| AC-05 | Trước chốt xuất hiện tin gói B đã bắt đầu ở A, hoặc chỗ giữ B đã hết hạn | Kiểm tra điều kiện lần cuối | Chặn chốt tự động và quyền bắt đầu mới của B; đưa vào ngoại lệ có chủ theo dõi, xác minh thực tế và thẩm quyền trước khi lập phương án tiếp theo |
| AC-06 | Nghĩa vụ mới là 1.100.000 đồng: người bệnh 350.000 đồng, bảo hiểm 750.000 đồng; đã thu người bệnh 400.000 đồng | Duyệt hoàn rồi thực trả hoàn 50.000 đồng | Trước trả: tiền đang giữ 400.000 đồng, phải hoàn 50.000 đồng, chưa ghi đã hoàn; sau trả: thu ròng 350.000 đồng, công nợ bảo hiểm 750.000 đồng, liên kết một giao dịch hoàn với dòng điều chỉnh |
| AC-07 | Chuyển có hiệu lực, các phụ thuộc bắt buộc đã xác nhận, khoản hoàn đã trả và quyền hai bên đã đối soát | Đóng yêu cầu đổi nơi; sau đó nhận lại cùng thông điệp xác nhận | `MOVE-008-01` đóng nhưng dịch vụ vẫn theo tiến độ riêng; gửi lại không tạo giao việc, lịch hay hoàn tiền thứ hai; truy ngược được toàn bộ bằng chứng |

Bốn điểm phân tích thiết kế cần bảo vệ khi bàn giao đặc tả:

1. **Tách yêu cầu đổi nơi khỏi chỉ định:** cho phép theo dõi chờ nhận, hết hạn và đối soát mà không làm mất ý nghĩa xác nhận yêu cầu gốc. Vì vậy đóng yêu cầu đổi nơi không đồng nghĩa hoàn tất dịch vụ.
2. **Chốt theo phạm vi và phiên bản, không chỉ mã chỉ định:** cùng `ORD-008` có phần đã làm và phần chưa làm. Khóa điều kiện vào `v3/h2/gói B` giúp phản hồi cũ không vô tình cấp quyền làm lại gói A hoặc nhận một nội dung chưa xem.
3. **Tách sẵn sàng nhận khỏi quyền bắt đầu:** giữ chỗ B trước khi A nhả giúp chuẩn bị bàn giao, nhưng chỉ điểm hiệu lực mới cấp quyền thực hiện. Nếu hết hạn giữ chỗ hoặc có tin đã bắt đầu ở A, nhánh ngoại lệ phải chặn thay vì cố hoàn tất luồng thuận.
4. **Tách điều chỉnh phí khỏi giao dịch tiền:** giảm tổng phí 100.000 đồng không có nghĩa hoàn người bệnh 100.000 đồng. Hai nghĩa vụ giảm mỗi bên 50.000 đồng, nhưng chỉ phần người bệnh đã nộp thừa mới tạo khoản hoàn thực tế trong ca này.

## 14. Các nhánh ngoại lệ phải thiết kế trước

### 14.1. Bên mới từ chối hoặc không còn tài nguyên

Nếu B từ chối trước điểm hiệu lực, yêu cầu đổi nơi không được đánh dấu thành công. Hủy giữ chỗ B nếu có. Xem A còn khả năng tiếp tục và còn thẩm quyền nhận việc hay không; việc khôi phục phải có xác nhận phù hợp, không tự mở lại chỉ vì B từ chối. Nếu A đã nhả, hồ sơ vẫn có chủ theo dõi điều phối nhưng chưa bên nào được bắt đầu gói B. Đề xuất nơi khác cần một phạm vi/quyết định được kiểm tra lại, không tái dùng nguyên phản hồi của B.

### 14.2. Bên cũ báo đã bắt đầu sau lần kiểm kê

Thông báo đến lúc 09:24 cho biết gói B đã bắt đầu ở A lúc 09:22, dù gói bàn giao trước đó nói chưa bắt đầu. Chưa chốt mốc 09:25. Đưa vào ngoại lệ, đối chiếu thời điểm thực tế với thời điểm ghi nhận, kiểm tra hiệu lực chặn việc và yêu cầu người có thẩm quyền xác định lại phần còn chuyển. Không sửa thời gian bắt đầu thành sau 09:25 để khớp luồng, không cho B làm tiếp theo gói cũ.

Nếu phát hiện sau khi B đã được kích hoạt, chặn việc bắt đầu mới trong phạm vi liên quan theo quy trình, xác minh thực tế với các chủ việc và giải quyết thủ công. Không xóa một bên để làm báo cáo hết trùng.

### 14.3. Xác nhận cho gói bàn giao cũ

B gửi chấp nhận `h1` nhưng gói hiện hành là `h2` sau khi thay đổi phần đã làm. Lưu phản hồi đến muộn như bằng chứng, không dùng nó để đạt `READY_TO_SWITCH`. B phải xem xét phiên bản hiện hành. Nếu chỉ là gửi lại cùng xác nhận `h2`, không tạo giao việc hoặc giữ chỗ mới.

### 14.4. Có hiệu lực nhưng thông báo chưa tới người bệnh

Ghi chuyển có hiệu lực và việc người bệnh đã nhận hướng dẫn là hai sự kiện khác nhau. Theo dõi thông báo lỗi, xác định vai trò liên hệ lại qua kênh được phép, cung cấp địa điểm/lịch đang có hiệu lực. Nếu chính sách yêu cầu người bệnh xác nhận trước hiệu lực thì thiếu xác nhận là điều kiện chặn từ trước; không lùi quy tắc sau khi chốt. Nội dung thông báo không đưa thêm dữ liệu nhạy cảm không cần thiết.

### 14.5. Bảo hiểm chưa xác nhận phạm vi nơi mới

Trong ca xuyên suốt, đây là điều kiện trước hiệu lực nên yêu cầu vẫn chờ, chưa cho B bắt đầu. Không tự chuyển 750.000 đồng sang người bệnh hoặc coi trách nhiệm cũ là còn nguyên. Nếu chính sách khác cho phép một ngoại lệ, phải có người có thẩm quyền quyết định rõ rủi ro tài chính và thông tin cho bên chịu tiền theo quy định thực tế; bài không coi im lặng là đồng ý.

### 14.6. Kết quả đầu vào bị đính chính sau bàn giao

Nếu `EV-A-008 v1` có bản đính chính `v2`, giữ cả hai và gửi sự kiện cập nhật đúng đối tượng được phép. Bên nhận xác nhận đã nhận bản nào và người có thẩm quyền đánh giá ảnh hưởng đến phần việc đang thực hiện/phát hành. Không thay tệp âm thầm trong gói `h2`, không đổi tác giả hay địa điểm của bản cũ.

## 15. Cách kiểm tra yêu cầu trước khi đưa vào vận hành

Các tình huống nghiệm thu sau tập trung vào kết quả có thể quan sát, không chỉ kiểm tra nút đổi nơi:

| Tình huống | Kết quả cần thấy |
|---|---|
| Đổi nơi khi chỉ định đã xác nhận, bên cũ chưa bắt đầu | Có quyết định hợp lệ, thu hồi quyền bắt đầu cũ và xác nhận bên mới đúng phiên bản trước khi kích hoạt |
| Điều phối viên không có quyền phê duyệt | Chỉ tạo được đề xuất; không thể tự chốt; lần bị chặn được ghi nhận phù hợp |
| Cùng chỉ định có nhiều dòng dịch vụ | Chỉ dòng/phần được duyệt chuyển; các dòng còn lại không bị đổi lịch, phí hoặc chủ việc |
| Có một phần đã hoàn tất | Lưu bằng chứng và nơi thực tế của phần cũ; giao phần còn lại, không nhân đôi phần đã làm |
| Có hai yêu cầu đổi nơi đồng thời | Chỉ một yêu cầu chốt cùng phạm vi; yêu cầu kia phải được xem xét lại trên hiện trạng mới |
| Giữ chỗ B hết hạn trước chốt | Không chốt theo giữ chỗ hết hạn; có người xử lý và đánh giá lịch lại |
| Chấp nhận cũ đến muộn hoặc gửi lại | Không áp cho phạm vi mới, không tạo giao việc/lịch/tiền trùng |
| Ghi chuyển thành công nhưng hệ thống lịch chưa phản hồi | Có trạng thái cần đối soát; không coi lịch cũ đã nhả chỉ vì đã gửi yêu cầu |
| Hoàn tiền mới được duyệt, chưa trả | Hiển thị khoản phải hoàn, không hiển thị đã hoàn; báo cáo thu ròng chỉ phản ánh tiền thực tế |
| Chuyển sang pháp nhân khác | Không coi khoản A đã thu là B đã nhận; xác định lượt, quyền dữ liệu và luồng thanh toán riêng |
| Bên cũ còn trách nhiệm đính chính | Có quyền giới hạn cho trách nhiệm đó; không có quyền bắt đầu phần đã chuyển hoặc sửa đầu ra bên mới |
| Chỉ định đã hoàn tất/phát hành | Không cho đổi nơi hồi tố; hướng tới luồng đính chính hoặc yêu cầu mới phù hợp |

Khi rà soát, yêu cầu người trình diễn mở được cả phiên bản trước và sau, phản hồi hai bên và bằng chứng tiền. Một màn hình chỉ hiện “nơi hiện tại: B” không đủ chứng minh quy trình bàn giao đúng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Sửa mỗi trường nơi thực hiện từ A sang B | Gộp thông tin hiện tại với lịch sử; A vẫn có giao việc mở, B tưởng đã được phép bắt đầu | Tạo yêu cầu đổi nơi có phạm vi và phê duyệt; kiểm tra nhả/nhận và chốt hiệu lực; giữ nơi thực tế của phần đã làm |
| Coi “đã gửi thông điệp” là “B đã nhận thực hiện” | Nhầm xác nhận kỹ thuật với chấp nhận nghiệp vụ; không bên nào chịu trách nhiệm nhận rõ ràng | Tách trạng thái gửi, chấp nhận đúng phiên bản và chuyển hiệu lực; chỉ cấp quyền bắt đầu sau điều kiện chốt |
| Dùng phản hồi `h1` hoặc giữ chỗ đã hết hạn để chốt `h2` | Không kiểm tra phiên bản và thời hạn ngay trước chốt; nhận sai phạm vi hoặc không còn tài nguyên | Đối chiếu đồng thời chỉ định, gói bàn giao và giữ chỗ hiện hành; chặn chốt, xin xác nhận lại những điều kiện bị ảnh hưởng |
| Chuyển cả gói A đã hoàn tất sang B như việc mới | Chỉ theo dõi phần trăm tiến độ, không kiểm kê từng đơn vị công việc; có thể làm trùng và ghi phí trùng | Lập bảng đã làm/đang làm/chưa bắt đầu có bằng chứng; chỉ giao phần được duyệt còn lại, giữ nguồn gốc gói A |
| B có quyền xem toàn bộ hồ sơ, A bị xóa hết quyền | Phân quyền theo tên đơn vị thay vì nhiệm vụ; chia sẻ quá mức nhưng lại chặn trách nhiệm đính chính của A | Cấp B phạm vi dữ liệu cần thiết; giữ quyền giới hạn của A với bằng chứng do A chịu trách nhiệm, không cho A bắt đầu phần đã chuyển |
| Hoàn người bệnh 100.000 đồng vì tổng phí giảm 100.000 đồng | Trộn giảm nghĩa vụ người bệnh với giảm trách nhiệm bảo hiểm; hoàn vượt tiền nộp thừa | Đối soát theo từng bên: trong ca mẫu hoàn 50.000 đồng cho người bệnh; bảo hiểm giảm nghĩa vụ 50.000 đồng nhưng chưa có tiền để hoàn |
| Hiển thị “đã hoàn” ngay khi duyệt, hoặc gửi lại tạo hoàn lần hai | Không tách quyết định hoàn với giao dịch thực trả và khóa đối soát; sai báo cáo tiền hoặc chi trùng | Giữ trạng thái phải hoàn/chờ trả đến khi có bằng chứng trả; nhận lại cùng mã giao dịch chỉ đối soát, không tạo khoản trả mới |

## Bài thực hành

Các bài dưới độc lập với ca `MOVE-008-01` và độc lập với nhau. Toàn bộ dữ liệu đều giả lập; không dùng kết quả bài này làm đầu vào bài khác.

### Bài 1. Tách đối tượng và quyền tối thiểu

Đầu vào: hồ sơ `HS-X1`, lịch `LH-X1`, lượt `LT-X1`, chỉ định `ORD-X1 v2` còn hiệu lực, giao việc `TASK-A-X1` đã được A nhận nhưng chưa bắt đầu. Điều phối viên Lan chỉ có quyền đề xuất và đổi lịch sau quyết định hợp lệ; đại diện A được nhả việc; đại diện B được nhận; vai trò Q có quyền duyệt đổi nơi. B chưa chấp nhận, không có bằng chứng thực hiện và chưa phát sinh khoản thu. Tài nguyên tại A không còn sẵn sàng.

Yêu cầu đầu ra: lập bảng ít nhất sáu đối tượng cần kiểm tra, hành động được phép và điều không được tự động đổi; nêu ai được duyệt, ai theo dõi hồ sơ và B hiện có được bắt đầu hay không. Không tự tạo kết quả hoặc khoản thu chỉ vì có đề nghị đổi nơi.

### Bài 2. Phản hồi cũ, hết hạn và gửi lại

Đầu vào: `MOVE-X2` đang chuẩn bị bàn giao gói K của `ORD-X2 v5`. Gói hiện hành là `h3`; phản hồi nhả của A đã xác nhận `h3` và cơ chế chặn bắt đầu tại A vẫn hiệu lực. Các phê duyệt, quyền và xác nhận tài chính bắt buộc khác còn hiệu lực; không có tin bắt đầu thực tế. Xử lý lần lượt các sự kiện trong cùng bài:

- 15:02, B gửi chấp nhận `h2`, giữ chỗ đến 15:20.
- 15:10, B gửi chấp nhận `h3` nhưng giữ chỗ tương ứng đã hết hạn 15:09.
- 15:15, B xác nhận lại `h3`, có giữ chỗ mới `H-X2` đến 15:30; hệ thống chốt ngay sau khi kiểm tra hiện trạng vẫn hợp lệ.
- 15:16, hệ thống nhận lại đúng thông điệp chấp nhận lúc 15:15 với cùng mã `ACK-X2-03`.

Yêu cầu đầu ra: lập bốn dòng quyết định “được chốt/không chốt/không chốt lại”, quyền bắt đầu của B sau mỗi sự kiện và bằng chứng phải lưu. Nêu hành vi với giữ chỗ cũ để không giữ tài nguyên thừa và với thông điệp lặp để không tạo giao việc thứ hai.

### Bài 3. Tính phí và tiền ở hai thời điểm

Đầu vào: A và B cùng pháp nhân, dùng sổ thanh toán thống nhất. Gói M đã làm tại A có phí 300.000 đồng, gồm người bệnh 100.000 đồng và bảo hiểm 200.000 đồng. Gói N chưa làm tại A có phí 1.300.000 đồng, gồm người bệnh 500.000 đồng và bảo hiểm 800.000 đồng. Chỉ gói N được duyệt chuyển sang B với phí 1.100.000 đồng, gồm người bệnh 400.000 đồng và bảo hiểm 700.000 đồng. Phần M giữ nguyên; bên chi trả đã xác nhận nghĩa vụ mới. Người bệnh đã nộp 600.000 đồng, bảo hiểm chưa trả. Chưa gửi chứng từ ra ngoài. Khoản hoàn được duyệt tại T1, thực trả đủ tại T2, không có dòng tiền khác.

Yêu cầu đầu ra: lập ba dòng ghi ban đầu/đảo N tại A/ghi N tại B và dòng tổng cuối theo từng bên; tính tại T1 và T2 tiền đang giữ, phải hoàn còn lại, thu ròng thực tế và công nợ bảo hiểm. Giải thích vì sao không hoàn toàn bộ mức giảm tổng phí cho người bệnh.

### Bài 4. Đầu vào đính chính sau chuyển có hiệu lực

Đầu vào: `MOVE-X4` đã có hiệu lực, B nhận phần Q chưa bắt đầu trên gói `h4`. Phần P đã hoàn tất tại A, bằng chứng `EV-X4 v1` được chấp nhận làm đầu vào; B chỉ được xem phần bằng chứng cần cho nhiệm vụ Q. Nay A phát hành bản đính chính `EV-X4 v2` theo đúng quyền và giữ `v1`. Chính sách giả lập yêu cầu tạm chặn bắt đầu Q cho đến khi vai trò QD đánh giá tác động và B xác nhận đầu vào hiện hành; không cho phần mềm tự quyết định ảnh hưởng chuyên môn. Không thay đổi giá hoặc dòng tiền trong bài. A còn trách nhiệm giải trình P; điều phối viên chịu trách nhiệm theo dõi ngoại lệ.

Yêu cầu đầu ra: viết ít nhất bốn tiêu chí Given–When–Then bao quát việc nhận bản đính chính, trạng thái chặn, quyết định QD, xác nhận B và gửi lại; lập ma trận quyền tối thiểu A/B/điều phối/QD. Nêu các bằng chứng cần có trước khi gỡ chặn, không tự hoàn tác chuyển về A hoặc coi `v2` là do B tạo.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Một bảng tối thiểu có thể gồm:

| Đối tượng | Hành động cần kiểm tra | Điều không được tự động đổi |
|---|---|---|
| Hồ sơ `HS-X1` | Liên kết đúng người và phạm vi truy cập | Không tạo người mới hoặc cấp toàn bộ hồ sơ cho B |
| Lịch `LH-X1` | Kiểm tra xung đột, chuẩn bị lịch thay thế đúng quyền | Không hủy như bỏ hẹn trước quyết định bàn giao |
| Lượt `LT-X1` | Xác định ngữ cảnh phục vụ và liên kết | Không đổi chủ sở hữu bản lịch sử chỉ bằng sửa nơi |
| Chỉ định `ORD-X1 v2` | Giữ nội dung, phiên bản và xác nhận gốc | Lan không tự đổi dịch vụ hoặc duyệt chuyển |
| `TASK-A-X1` và giao việc B dự kiến | A nhả, B nhận đúng phạm vi; chốt một quyền bắt đầu | Không đánh dấu B đang thực hiện khi chưa chấp nhận |
| Yêu cầu đổi nơi mới | Ghi lý do, người đề xuất, quyết định Q và phản hồi | Không coi đề xuất của Lan là quyết định phê duyệt |
| Bằng chứng/kết quả và sổ phí | Xác nhận chưa có thực hiện/thu; đánh giá tác động cần thiết | Không tạo kết quả hay khoản thu giả để đủ luồng |

Q duyệt trong phạm vi được cấp; Lan theo dõi việc chờ và quá hạn. B chưa được bắt đầu vì chưa có chấp nhận đúng phạm vi và điểm chuyển hiệu lực. A cũng không được tùy ý tiếp tục khi tài nguyên không sẵn sàng; phải xử lý theo kiểm soát vận hành, không suy từ quyền đang giữ rằng thực tế có thể thực hiện.

**Bài 2.**

| Sự kiện | Quyết định và quyền B | Bằng chứng / xử lý |
|---|---|---|
| 15:02 | Không chốt; B chưa được bắt đầu | Lưu chấp nhận `h2` là không đủ cho `h3`, yêu cầu xem lại bản hiện hành |
| 15:10 | Không chốt; B chưa được bắt đầu | Lưu `h3` và thời hạn 15:09; yêu cầu giữ tài nguyên mới hợp lệ, không kéo dài hạn bằng sửa lùi giờ |
| 15:15 | Được chốt sau kiểm tra; B được bắt đầu đúng gói K | Ghi `h3`, `H-X2`, phản hồi nhả A, phiên bản nguồn và một quyết định hiệu lực; đóng/nhả các giữ chỗ cũ không còn dùng theo phản hồi hệ thống tài nguyên |
| 15:16 | Không chốt lại; B giữ quyền theo quyết định 15:15 | Nhận diện `ACK-X2-03` đã xử lý, liên kết quyết định đã có; không sinh thêm giao việc, lịch hay giữ chỗ |

Lưu phản hồi cũ phục vụ đối soát không làm nó trở thành điều kiện hợp lệ. Sau chốt, bản gửi lại cũng không phải một lệnh chuyển mới.

**Bài 3.** Sổ phí, đơn vị đồng:

| Dòng | Tổng | Người bệnh | Bảo hiểm |
|---|---:|---:|---:|
| Ghi ban đầu tại A | 1.600.000 | 600.000 | 1.000.000 |
| Đảo N chưa làm tại A | -1.300.000 | -500.000 | -800.000 |
| Ghi N tại B | 1.100.000 | 400.000 | 700.000 |
| **Nghĩa vụ cuối** | **1.400.000** | **500.000** | **900.000** |

T1: đã thu 600.000 đồng, thực hoàn 0 đồng nên đang giữ/thu ròng thực tế 600.000 đồng; trong đó 100.000 đồng là khoản phải hoàn đã duyệt, không phải nghĩa vụ người bệnh còn phải thu. Công nợ bảo hiểm 900.000 đồng; người bệnh không còn phải nộp thêm. T2: đã thực hoàn 100.000 đồng, đang giữ/thu ròng 500.000 đồng, phải hoàn còn 0 đồng; công nợ bảo hiểm vẫn 900.000 đồng vì chưa nhận tiền. Đối soát tại T1: `600.000 + 900.000 - 100.000 = 1.400.000`; tại T2: `500.000 + 900.000 = 1.400.000`. Mức giảm tổng 200.000 đồng gồm giảm người bệnh 100.000 đồng và giảm bảo hiểm 100.000 đồng; chỉ phần người bệnh đã nộp thừa tạo tiền hoàn trong dữ kiện này.

**Bài 4.** Một bộ tiêu chí và ma trận phù hợp:

| Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|
| B đang tham chiếu `EV-X4 v1` trong `h4` | Nhận sự kiện có `v2` hợp lệ từ A | Giữ nguyên `v1/h4`, liên kết `v2` là bản đính chính của A; mở ngoại lệ có điều phối theo dõi và chặn bắt đầu Q |
| Q đang bị chặn, chưa có quyết định QD | B thử bắt đầu hoặc chỉ xác nhận đã nhận thông điệp | Không cho bắt đầu; nhận dữ liệu chưa thay thế quyết định tác động và chấp nhận nghiệp vụ |
| QD đánh giá và ghi quyết định có phạm vi cụ thể | Chuẩn bị tiếp tục bàn giao theo quyết định | Cập nhật gói đầu vào thành phiên bản mới, giữ liên kết `h4`; lấy lại chấp nhận nghiệp vụ bị ảnh hưởng của B, không sửa ngầm nội dung gói cũ |
| Quyết định QD cho phép tiếp tục Q, B đã nhận đúng bản mới, quyền và tài nguyên còn hợp lệ | Vai trò được phép kiểm tra gỡ chặn | Ghi lý do, người gỡ và bằng chứng; chỉ B được bắt đầu Q theo phạm vi hiện hành; nếu QD chưa cho phép thì giữ chặn và theo dõi phương án được duyệt |
| Sự kiện `v2` đã xử lý | Nhận lại cùng sự kiện | Liên kết xử lý cũ, không mở thêm giao việc, không tạo thêm bản đính chính hoặc thay đổi tiền |

| Vai trò | Quyền tối thiểu cần có | Giới hạn |
|---|---|---|
| A | Đính chính và giải trình phần P theo quyền; cung cấp bằng chứng | Không bắt đầu Q đã chuyển, không sửa đầu ra của B |
| B | Xem đúng đầu vào cần cho Q; xác nhận phiên bản; thực hiện khi được gỡ chặn | Không xem toàn bộ hồ sơ hoặc sửa tác giả của P |
| Điều phối | Theo dõi phản hồi, thời hạn và gói bàn giao; yêu cầu kiểm tra gỡ chặn | Không thay QD quyết định ảnh hưởng, không tự sửa bằng chứng P |
| QD | Đánh giá tác động và ghi quyết định đúng thẩm quyền | Không mặc nhiên có quyền sửa lịch sử bằng chứng hay duyệt tiền |

Trước gỡ chặn cần có bản đính chính có nguồn gốc, quyết định QD cho phép phạm vi tiếp tục, gói hiện hành và chấp nhận B đúng phiên bản, kiểm tra quyền/tài nguyên còn hiệu lực cùng nhật ký người thực hiện. Không có dữ kiện cho phép tự đổi nghĩa vụ chi trả, làm lại phần P hoặc tự chọn nơi thực hiện khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “chỉ định đã xác nhận” chưa đủ để B được bắt đầu ngay sau khi điều phối sửa nơi?
2. Quyền bắt đầu phần việc của A và trách nhiệm điều phối khác nhau thế nào khi A đã nhả nhưng B chưa được kích hoạt?
3. Vì sao phải lưu cả thời điểm sự việc thực tế xảy ra và thời điểm hệ thống nhận được tin?
4. Đã chuyển hiệu lực nhưng hệ thống lịch chưa xác nhận nhả lịch cũ thì có được coi tài nguyên đã trống không? Vì sao?
5. Bảo hiểm xác nhận trách nhiệm 750.000 đồng trong ca mẫu có làm tăng tiền thực nhận lên 750.000 đồng không? Khoản hoàn người bệnh cần bằng chứng gì để được ghi là đã hoàn?
6. `Provenance` và `AuditEvent` hỗ trợ hai câu hỏi khác nhau nào khi kiểm tra một lần bàn giao? Có tài nguyên nào tự quyết định thẩm quyền đổi nơi không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Xác nhận gốc cho phép một nội dung yêu cầu, chưa chứng minh A đã nhả, B đã nhận đúng phạm vi, tài nguyên còn sẵn sàng hay quyết định đổi nơi hợp lệ. B chỉ được bắt đầu sau các điều kiện bắt buộc và điểm chuyển hiệu lực.
2. A không còn quyền bắt đầu phần đã nhả, còn điều phối vẫn phải theo dõi hồ sơ, đôn đốc và xử lý quá hạn. Có thể chưa bên nào được bắt đầu trong khoảng chờ, nhưng không được thiếu người theo dõi trách nhiệm bàn giao.
3. Tin đến muộn có thể cho biết phần việc thực tế đã bắt đầu trước khi chốt. Hai mốc giúp phát hiện bất nhất và xác minh đúng hiện trạng thay vì coi thứ tự nhận tin là thứ tự xảy ra hoặc sửa lùi giờ cho hợp luồng.
4. Chưa được coi đã trống chỉ vì gửi lệnh nhả. Cần phản hồi/bằng chứng tài nguyên theo cơ chế quản lý lịch; nếu chưa có thì giữ trạng thái cần đối soát và người xử lý, tránh cấp trùng chỗ.
5. Không. Đây là nghĩa vụ được xác nhận, bảo hiểm vẫn đã trả 0 đồng và còn nợ 750.000 đồng trong ca. Khoản hoàn 50.000 đồng chỉ được ghi đã hoàn khi có giao dịch thực trả được xác nhận, liên kết khoản duyệt và khoản thu gốc; phê duyệt không phải tiền đã ra.
6. `Provenance` giúp truy nguồn bản ghi/phiên bản: hoạt động, đầu vào và tác nhân tạo hoặc sửa. `AuditEvent` hỗ trợ kiểm tra sự kiện truy cập và kiểm soát bảo mật, gồm kết quả thành công/thất bại phù hợp. Không tài nguyên nào tự cấp thẩm quyền đổi nơi; quy tắc đó phải đến từ chính sách và quyết định nghiệp vụ áp dụng. [Provenance](https://www.hl7.org/fhir/R4/provenance.html), [AuditEvent](https://www.hl7.org/fhir/R4/auditevent.html).

</details>

## Checklist trước khi xuất bản

- [ ] Xác định riêng mã hồ sơ, lịch, lượt, chỉ định/phiên bản, giao việc và yêu cầu đổi nơi; không dùng một trạng thái cho tất cả.
- [ ] Nêu rõ quyền đề xuất, phê duyệt, nhả việc, nhận việc, phát hành và duyệt hoàn; người ngoài quyền bị chặn và có dấu vết.
- [ ] Kiểm kê phần đã làm/đang làm/chưa bắt đầu bằng bằng chứng; chỉ chuyển phạm vi được người có thẩm quyền chấp thuận.
- [ ] Có phản hồi hai bên cho cùng phạm vi và phiên bản; chấp nhận vận chuyển thông điệp không thay chấp nhận nghiệp vụ.
- [ ] Kiểm tra lại thời hạn giữ chỗ, tài nguyên và các điều kiện bắt buộc ngay trước chốt; có chủ theo dõi khi chờ/hết hạn.
- [ ] Chỉ có tối đa một bên được bắt đầu mỗi phần việc; yêu cầu đồng thời và thông điệp gửi lại không tạo giao việc trùng.
- [ ] Giữ nơi thực tế, tác giả và phiên bản bằng chứng cũ; bản đính chính tạo liên kết và quy trình thông báo, không thay tệp âm thầm.
- [ ] Lịch mới liên kết lịch cũ; lý do thay thế đúng thực tế và có bằng chứng nhả tài nguyên, không tự ghi bỏ hẹn.
- [ ] Quyền B giới hạn theo nhiệm vụ; quyền còn lại của A phục vụ đúng trách nhiệm cũ, không cho làm phần đã chuyển.
- [ ] Đối soát được phí theo đơn vị và từng bên chi trả; phân biệt tiền nhận, khoản phải hoàn, thực hoàn và công nợ bằng mã giao dịch.
- [ ] Kiểm tra được nhánh phản hồi cũ, hết hạn, đã bắt đầu thực tế và đầu vào đính chính; không đóng yêu cầu khi thiếu việc bắt buộc.
- [ ] Ví dụ dùng dữ liệu giả lập và ràng buộc vận hành đã nêu; không đưa lựa chọn nơi theo bệnh hay lời khuyên chẩn đoán/điều trị.

## 16. Tổng kết

Đổi nơi sau khi chỉ định đã được xác nhận cần giữ ba đường liên tục: **thẩm quyền và phiên bản của yêu cầu**, **trách nhiệm đối với từng phần việc**, **dòng tiền và bằng chứng lịch sử**. Chỉ chốt khi biết bên cũ đã nhả phần nào, bên mới đã nhận phiên bản nào và tài nguyên/điều kiện bắt buộc nào còn hiệu lực. Phần đã làm không biến mất, khoản đã thu không tự thành khoản phải thu mới, và việc đổi nơi đã đóng không có nghĩa dịch vụ đã hoàn tất.

## Tài liệu tham khảo

Các quy tắc phê duyệt, điểm hiệu lực, giữ chỗ và phân bổ phí trong bài là mô hình nghiệp vụ minh họa. Chúng không phải quy tắc bắt buộc do HL7 ban hành và không thay thế quy chế cơ sở hay quy định pháp lý hiện hành. Các trang chính thức dưới đây đã được mở kiểm chứng trong Phase 2; bài dùng phiên bản FHIR R4 (4.0.1), không mặc định đây là phiên bản mới nhất.

1. [HL7 FHIR R4 ServiceRequest, phần Boundaries and Relationships](https://www.hl7.org/fhir/R4/servicerequest.html#bnr). Tra cứu cách biểu diễn yêu cầu dịch vụ và ranh giới với `Task`; sự tách này giúp tránh dùng trạng thái chỉ định để biểu diễn mọi bước bàn giao.
2. [HL7 FHIR R4 Task](https://www.hl7.org/fhir/R4/task.html). Tra cứu hoạt động, chủ trách nhiệm, trạng thái và đầu vào/đầu ra trong theo dõi thực hiện. Một bản ghi Task đơn lẻ không tự bảo đảm quy trình phê duyệt hoặc chống thực hiện trùng; các điều kiện đó vẫn phải được thiết kế.
3. [HL7 FHIR R4 Provenance](https://www.hl7.org/fhir/R4/provenance.html). Tra cứu nguồn gốc bản ghi/phiên bản, hoạt động tạo hoặc sửa và các tác nhân liên quan. Liên kết tới đúng phiên bản giúp giải thích bằng chứng nào được sử dụng lúc bàn giao.
4. [HL7 FHIR R4 AuditEvent](https://www.hl7.org/fhir/R4/auditevent.html). Tra cứu sự kiện kiểm toán, đặc biệt sự kiện liên quan bảo mật và quyền truy cập. Đây là lớp khác với hồ sơ giải thích nguồn gốc nội dung; cần xác định quyền đọc và bảo vệ nhật ký.

Không suy từ những tài nguyên này rằng FHIR tự quyết định ai có quyền duyệt đổi nơi, người bệnh phải trả bao nhiêu hoặc bảo hiểm có chấp thuận nơi mới hay không. Các quyết định đó cần quy tắc nghiệp vụ và thỏa thuận áp dụng cụ thể.
