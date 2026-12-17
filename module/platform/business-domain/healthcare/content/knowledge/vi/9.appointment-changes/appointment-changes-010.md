# Lưu bằng chứng thông báo và xác nhận lại sau thay đổi lịch

> **Trọng tâm bài học:** Thiết kế bằng chứng thông báo và phản hồi gắn đúng người, quyền, nội dung và phiên bản của một yêu cầu đổi lịch. **Nguyên tắc cốt lõi:** Tách bằng chứng đã gửi, đã chuyển phát, chấp thuận hợp lệ và áp dụng thành công; chỉ đổi lịch khi đủ điều kiện, rồi đối chiếu riêng tài nguyên, nghĩa vụ tiền và dòng tiền.

## Mục tiêu học tập

- Phân biệt bằng chứng gửi, bằng chứng chuyển phát và quyết định chấp thuận một phương án lịch qua ba nhóm sự kiện độc lập.
- Mô hình hóa phản hồi gắn với đúng người có quyền, đúng lịch hẹn và đúng phiên bản nội dung.
- Xử lý thông báo cũ, phản hồi đến muộn, sai người nhận và thay đổi liên tiếp mà không xóa lịch sử.
- Đối chiếu lịch nguồn lực, số tiền các bên chịu, khoản thực thu và khoản cần hoàn trước khi đóng hồ sơ thay đổi.
- Viết tiêu chí nghiệm thu cho phản hồi lặp, quyền bị thu hồi và hoàn tiền thất bại bằng bộ mô phỏng, không gửi tin thật.

## 1. Bài toán vận hành

Khi cơ sở y tế đổi giờ, địa điểm hoặc nguồn lực phục vụ của một lịch hẹn, ba việc thường diễn ra ở các thời điểm khác nhau: nhân viên đề xuất thay đổi, hệ thống thông báo và người có quyền phản hồi. Nếu gộp chúng thành một ô “đã xác nhận”, quầy tiếp nhận có thể đón người bệnh theo lịch cũ, bộ phận điều phối giữ hai chỗ, còn thu ngân thu thêm hoặc hoàn tiền theo một phương án chưa được chấp thuận.

Bài này tập trung vào đặc tả nghiệp vụ cho bằng chứng thông báo và xác nhận lại: ai nhận, nội dung thuộc phiên bản nào, đã xảy ra sự kiện gì và sự kiện đó đủ điều kiện tạo ra hệ quả nào. Các cấu trúc trạng thái và chính sách bên dưới là thiết kế tham khảo cho **dữ liệu giả lập**, không phải quy định pháp luật, quy tắc bảo hiểm hay cam kết của một cơ sở thực tế. Không có hoạt động gửi tin, gọi điện hoặc thực hiện thanh toán thật trong bài.

## 2. Xác định đúng đối tượng đang thay đổi

| Đối tượng | Vai trò trong nghiệp vụ | Không được suy diễn khi có thông báo đổi lịch |
|---|---|---|
| Hồ sơ người bệnh | Nhận diện chủ thể được phục vụ, liên kết thông tin trong phạm vi quyền | Đổi lịch không cho phép gộp hai hồ sơ chỉ vì trùng số điện thoại |
| Lịch hẹn | Cam kết hoặc đề xuất về thời gian, địa điểm, nguồn lực phục vụ | Một tin nhắn thành công không chứng minh lịch đã được chấp thuận |
| Lượt khám | Lần tiếp nhận thực tế, có trạng thái vận hành riêng | Chấp thuận giờ mới không tự tạo bằng chứng người bệnh đã đến |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ cụ thể trong luồng nghiệp vụ | Dời lịch không tự hủy mọi chỉ định hoặc tự tạo chỉ định mới |
| Kết quả dịch vụ | Đầu ra có mã và phiên bản riêng | Phản hồi lịch không phải xác nhận đã nhận một phiên bản kết quả |
| Khoản phải thu, thanh toán, hoàn tiền | Theo dõi nghĩa vụ và dòng tiền từng bên | Chấp thuận lịch không đồng nghĩa đã thu đủ hoặc hoàn xong |
| Thông báo và phản hồi | Bằng chứng truyền đạt, phản hồi có ngữ cảnh | Không thay thế trạng thái của các đối tượng trên |

BA cần xác định liên kết nào chỉ để truy vết và liên kết nào được phép phát sinh thao tác. Ví dụ, `appointment_id` trên bản ghi thông báo giúp tìm lịch; nó không trao quyền cho kênh thông báo sửa lịch hoặc xem toàn bộ hồ sơ người bệnh.

Một yêu cầu đổi lịch nên có `change_request_id` riêng. Một lịch hẹn có thể trải qua nhiều yêu cầu đổi lịch; một yêu cầu lại có nhiều phiên bản đề xuất. Dùng một trường `last_message` trên lịch hẹn sẽ không đủ tái dựng toàn bộ diễn biến.

## 3. “Đã gửi” khác “đã chấp thuận” như thế nào?

### 3.1. Tách các trục trạng thái

Không thiết kế một chuỗi trạng thái duy nhất kiểu `Đã gửi → Đã đọc → Đã xác nhận → Đã thanh toán`. Những sự kiện này độc lập và có thể xuất hiện không đầy đủ.

| Trục theo dõi | Ví dụ trạng thái | Ý nghĩa giới hạn |
|---|---|---|
| Phương án đổi lịch | Nháp, đang chờ phản hồi, hết hạn, bị thay thế, đã chấp thuận, đã từ chối | Phản ánh vòng đời của **một phiên bản** đề xuất |
| Lần gửi thông báo | Chờ gửi, đã bàn giao kênh, chuyển phát thành công, thất bại, không rõ | Phản ánh điều quan sát được từ kênh, không khẳng định người có quyền đã đọc |
| Phản hồi | Chưa có, ghi nhận chấp thuận, ghi nhận từ chối, cần làm rõ, không hợp lệ | Phải có phiên bản, người phản hồi và kết quả kiểm tra quyền |
| Lịch chính thức | Đang giữ lịch cũ, đã chuyển lịch mới, đã hủy theo quyết định hợp lệ | Phản ánh tài nguyên và cam kết lịch đang có hiệu lực |
| Tài chính | Không đổi, chờ duyệt điều chỉnh, còn phải thu, chờ hoàn, đã hoàn | Độc lập với việc gửi thông báo và chấp thuận lịch |

Các tên trạng thái trên chỉ là gợi ý. Khi đặc tả hệ thống thực tế, BA phải chốt ý nghĩa, sự kiện chuyển trạng thái và vai trò được phép thực hiện với chủ quy trình.

### 3.2. Mỗi bằng chứng trả lời một câu hỏi khác nhau

- **Đã tạo thông báo:** đã có nội dung dự định gửi, chưa chắc đã bàn giao cho kênh.
- **Kênh đã nhận yêu cầu gửi:** nhà cung cấp hoặc bộ phận phụ trách đã nhận việc; chưa chắc đã chuyển phát.
- **Kênh báo chuyển phát thành công:** đã chuyển đến điểm nhận theo tín hiệu mà kênh cung cấp; chưa chứng minh người có quyền đã đọc hoặc đồng ý.
- **Có tín hiệu đã mở/đã xem:** chỉ lưu nếu kênh thực sự cung cấp; không dùng để suy đoán người đọc là người bệnh.
- **Có phản hồi:** đã nhận một hành động hoặc lời nói; còn phải kiểm tra người phản hồi, quyền, nội dung và phiên bản.
- **Chấp thuận hợp lệ:** phản hồi đáp ứng các điều kiện nghiệp vụ đã định nghĩa cho phiên bản còn hiệu lực.
- **Đã áp dụng thay đổi:** hệ thống đã cập nhật lịch chính thức thành công, không chỉ nhận được nút bấm chấp thuận.

Ví dụ: phản hồi chuyển phát `DELIVERED` từ kênh giả lập không được tự đổi thành `ACCEPTED`. Một cuộc gọi không nghe máy cũng không phải “người bệnh từ chối”. Nếu nhân viên chỉ nghe câu “tôi đã nhận thông tin”, phải lưu đúng ý đó, không chuyển thành “tôi đồng ý lịch mới”.

Không phản hồi trước hạn được xử lý theo chính sách cụ thể, chẳng hạn chuyển sang hàng chờ xử lý thủ công. **Im lặng không mặc nhiên là chấp thuận** trong chính sách minh họa của bài này. Hết hạn đề xuất cũng không tự hủy lịch chính thức đang tồn tại.

## 4. Gắn bằng chứng với phiên bản, không gắn mơ hồ với lịch hẹn

### 4.1. Nội dung nào tạo phiên bản mới?

Một phiên bản đề xuất cần là ảnh chụp nội dung có thể kiểm chứng. Những thay đổi có khả năng ảnh hưởng quyết định của người nhận phải tạo phiên bản mới, ví dụ:

- Ngày giờ bắt đầu, kết thúc, múi giờ hoặc địa điểm cần đến.
- Phạm vi dịch vụ được đặt, nguồn lực mà cơ sở đã cam kết công khai, hoặc điều kiện phục vụ cần truyền đạt.
- Hạn phản hồi, điều kiện giữ chỗ, cách xử lý khi hết hạn.
- Giá dự kiến, phần từng bên chịu, khoản cần thu thêm hoặc chính sách hoàn áp dụng cho đề xuất.
- Người được phép xác nhận trong trường hợp cụ thể, khi phạm vi đại diện đã thay đổi.

Gửi lại đúng cùng một nội dung do lỗi kênh là **lần gửi mới**, không nhất thiết là phiên bản lịch mới. Thay số liên hệ sau kiểm tra hợp lệ là thay thông tin đích gửi; nếu không đổi điều kiện đề xuất thì vẫn có thể gửi lại cùng phiên bản, nhưng phải lưu ảnh chụp người nhận của từng lần gửi. Không sửa ngược số điện thoại trên bản ghi đã gửi.

Nếu một bản dịch hoặc cách diễn đạt làm đổi điều kiện người nhận cần chấp thuận, phải sửa nội dung và yêu cầu xác nhận lại theo chính sách phiên bản. Không coi thay đổi có ý nghĩa là “chỉ sửa câu chữ”.

### 4.2. Ví dụ liên kết

```text
APPT-SIM-010                         Lịch hẹn
  CR-SIM-010                        Yêu cầu đổi lịch
    v1                              Lịch cũ đang có hiệu lực
    v2                              Đề xuất đã bị thay thế
      NT-02 / attempt-01            Lần gửi v2 qua cổng thử nghiệm
      RESP-02                       Phản hồi đến muộn cho v2
    v3                              Đề xuất hiện hành
      NT-03 / attempt-01            Lần gửi v3
      RESP-03                       Phản hồi hợp lệ cho v3
      APPLY-03                      Bằng chứng áp dụng lịch v3
```

Trong ví dụ này, `v1` là ảnh chụp phiên bản lịch đã có hiệu lực trước yêu cầu thay đổi. `v2` và `v3` là các đề xuất kế tiếp. Trên triển khai thực tế có thể tách số phiên bản lịch và số phiên bản đề xuất; điều quan trọng là mỗi phản hồi phải trỏ tới nội dung chính xác, không dựa vào nhãn “mới nhất” có thể thay đổi theo thời gian.

Khi v3 thay thế v2, chấp thuận v2 đến sau không được tự “nâng cấp” thành chấp thuận v3. Hệ thống cần lưu phản hồi đó với kết quả `STALE_VERSION`, giải thích không áp dụng và đưa người có quyền về đúng nội dung hiện hành nếu được phép liên hệ tiếp.

## 5. Bộ dữ liệu bằng chứng tối thiểu

Không phải mọi trường đều được hiển thị cho mọi vai trò. Bảng dưới là nhu cầu truy vết nghiệp vụ, không phải yêu cầu gom tất cả dữ liệu nhạy cảm vào một nhật ký dùng chung.

| Nhóm dữ liệu | Trường gợi ý | Câu hỏi nghiệp vụ cần trả lời |
|---|---|---|
| Định danh | Mã lịch, mã yêu cầu đổi, mã phiên bản, mã thông báo, mã lần gửi | Bằng chứng này thuộc việc gì? |
| Nội dung tại thời điểm gửi | Phiên bản mẫu, ngôn ngữ, nội dung/ảnh chụp được bảo vệ, nội dung lịch và điều kiện tiền được tham chiếu | Người nhận đã được đề nghị điều gì? |
| Đích nhận tại thời điểm gửi | Định danh người nhận, vai trò, mã liên hệ, giá trị liên hệ được bảo vệ, phiên bản thông tin liên hệ | Tin đã hướng tới ai, qua điểm nhận nào? |
| Căn cứ liên hệ và đại diện | Phạm vi được liên hệ, phương thức được phép, căn cứ ủy quyền/đại diện và thời hạn áp dụng | Người này được nhận và được quyết định phần nào? |
| Chủ thể thực hiện | Nhân viên/hệ thống, vai trò, đơn vị, lý do thao tác | Ai khởi tạo, gửi lại hoặc ghi nhận thay mặt? |
| Sự kiện kênh | Loại sự kiện, mã từ kênh, thông báo lỗi, nguồn bằng chứng | Kênh thực sự báo gì? |
| Thời gian | Thời điểm sự kiện xảy ra, thời điểm hệ thống nhận, múi giờ | Sự kiện đến muộn hay thực sự xảy ra sau khi hết hạn? |
| Phản hồi | Người phản hồi, cách kiểm tra danh tính/quyền, quyết định, phiên bản, thời điểm, nguồn | Có đủ căn cứ coi là chấp thuận không? |
| Áp dụng | Phiên bản lịch trước/sau, kết quả kiểm tra tài nguyên, mã thao tác áp dụng | Phản hồi đã dẫn tới lịch chính thức nào? |
| Liên kết tài chính | Phiên bản báo giá/phân bổ, mã điều chỉnh, yêu cầu hoàn, giao dịch hoàn | Điều kiện tiền nào đã được thông báo, duyệt và thực hiện? |
| Ngoại lệ | Mã sự cố sai đích, phản hồi cũ, tranh chấp, người xử lý, kết quả | Điều gì chưa thể kết luận và ai đang chịu trách nhiệm? |

### 5.1. Nội dung và tính toàn vẹn

Chỉ lưu tên mẫu `DOI_LICH_01` là chưa đủ nếu mẫu có thể bị sửa sau này. Cần biết phiên bản mẫu và các giá trị đã điền ở thời điểm gửi. Có thể lưu bản nội dung trong vùng truy cập hạn chế và mã tham chiếu trong nhật ký vận hành.

Mã băm nội dung có thể hỗ trợ phát hiện thay đổi nếu hệ thống được thiết kế phù hợp, nhưng không tự chứng minh người nhận đã đọc, danh tính người phản hồi hoặc quyền đại diện. BA không nên ghi yêu cầu “có mã băm là bằng chứng chấp thuận tuyệt đối”.

Sai sót trong nhật ký cần được sửa bằng bản ghi đính chính có liên kết bản gốc, lý do, người sửa và thời điểm. Không ghi đè một sự kiện “gửi nhầm” thành “gửi đúng” để làm báo cáo đẹp hơn.

### 5.2. Ghi nhận bằng điện thoại hoặc tại quầy

Trong tình huống giả lập, nhân viên ghi nhận xác nhận qua điện thoại cần lưu:

1. Mã lịch và phiên bản đề xuất đang được đọc lại.
2. Vai trò của người trả lời và kết quả kiểm tra quyền theo quy trình được phê duyệt.
3. Những điều kiện đã truyền đạt: giờ, địa điểm, hạn áp dụng và phần tiền liên quan trong phạm vi được biết.
4. Lời quyết định theo cách biểu đạt chính xác, không diễn giải “đã nghe” thành “đồng ý”.
5. Mã nhân viên ghi nhận, thời gian và nguồn chứng cứ bổ sung nếu cơ sở được phép lưu.

Không mặc định được ghi âm cuộc gọi hoặc thu bản sao giấy tờ tùy thân. Nếu có dùng chứng cứ này, quyền thu thập, cách thông báo, thời hạn lưu và người được nghe/xem phải được xác định riêng theo chính sách áp dụng. Nhật ký chỉ nên thể hiện kết quả kiểm tra cần thiết, không chép dữ liệu xác thực bí mật vào ô ghi chú.

## 6. Luồng nghiệp vụ từ đề xuất đến áp dụng

Chính sách giả lập của bài dùng mô hình **giữ lịch chính thức cũ cho đến khi đề xuất mới được chấp thuận và áp dụng thành công**. Chỗ mới được giữ tạm có hạn. Mô hình này chỉ phù hợp khi lịch cũ còn khả thi; trường hợp cơ sở không thể tiếp tục phục vụ theo lịch cũ phải đi nhánh điều phối ngoại lệ, không được hiển thị lịch cũ là một cam kết vẫn thực hiện được.

```mermaid
flowchart TD
    A["Nhân viên lập đề xuất theo phiên bản"] --> B{"Đủ quyền và dữ kiện?"}
    B -- Không --> X["Chặn thao tác và giao người xử lý"]
    B -- Có --> C["Kiểm tra trùng lịch, giữ chỗ và lập phân bổ tiền"]
    C --> D["Kiểm tra đích nhận, phạm vi liên hệ và nội dung"]
    D --> E["Ghi yêu cầu gửi trong môi trường giả lập"]
    E --> F["Lưu các sự kiện kênh theo từng lần gửi"]
    F --> G{"Có phản hồi?"}
    G -- Chưa --> H["Chờ hoặc xử lý khi hết hạn theo chính sách"]
    G -- Có --> I{"Đúng người, đúng quyền, đúng phiên bản còn hiệu lực?"}
    I -- Không --> J["Lưu phản hồi không hợp lệ, không áp dụng"]
    I -- Có --> K{"Chấp thuận?"}
    K -- Không --> L["Lưu từ chối hoặc yêu cầu làm rõ"]
    K -- Có --> M["Kiểm tra lại tài nguyên và điều kiện tiền"]
    M --> N{"Còn áp dụng được?"}
    N -- Không --> O["Thông báo chưa áp dụng, mở ngoại lệ hoặc đề xuất mới"]
    N -- Có --> P["Áp dụng lịch có kiểm soát, ghi sự kiện và đối chiếu"]
```

### Bước 1. Chốt tác động trước khi xin xác nhận

Phân biệt thay đổi giờ thuần túy với thay đổi kèm dịch vụ, địa điểm hoặc tiền. Đối chiếu người bệnh, các lịch đang có, tài nguyên, thời lượng và trạng thái lượt khám liên quan. Nếu một lịch đã tiếp nhận hoặc dịch vụ đã bắt đầu, cần quy trình xử lý tương ứng; không chỉ sửa giờ trong thông báo.

### Bước 2. Đóng phiên bản đề xuất

Ghi dữ kiện cũ, dữ kiện đề xuất, lý do, hạn phản hồi và các điều kiện. Đánh dấu rõ cái gì là lịch chính thức và cái gì là đề xuất. Nội dung thử nghiệm nên có dạng “đề nghị chuyển sang…” thay vì khẳng định “lịch đã chuyển” khi chưa áp dụng.

### Bước 3. Kiểm tra người nhận và phạm vi quyền

Đối chiếu liên hệ đang có hiệu lực tại thời điểm chuẩn bị gửi và ngay trước khi bàn giao. Người được nhận nhắc lịch chưa chắc có quyền xác nhận đổi lịch hoặc đồng ý phát sinh chi phí. Nếu người nhận chỉ là đầu mối vận chuyển, thông báo cho họ không tạo căn cứ thay người bệnh quyết định.

Nội dung gửi chỉ gồm dữ kiện cần thiết. Không cần đưa chẩn đoán, toàn bộ hồ sơ, chi tiết kết quả hay định danh đầy đủ vào thông báo đổi giờ. Đường dẫn truy cập phải tuân theo cơ chế kiểm tra quyền; chỉ biết mã lịch không đủ quyền mở thông tin.

### Bước 4. Lưu từng lần gửi

Mỗi lần gửi có mã riêng. Lần thất bại không bị xóa khi thử lại thành công. Gửi lại không tự kéo dài hạn giữ chỗ nếu chưa có quyết định nghiệp vụ. Ngay trước khi gửi lại phải kiểm tra đề xuất còn hiệu lực và người nhận chưa bị thu hồi quyền.

### Bước 5. Nhận và phân loại phản hồi

Cần xác định được người phản hồi đang nói về phiên bản nào. Một câu “OK” đứng riêng trong hội thoại có nhiều lần đổi lịch có thể cần làm rõ. Không tự lấy phiên bản mới nhất để gắn vào phản hồi thiếu ngữ cảnh.

Đối với phản hồi đến muộn hoặc thời gian nguồn không đáng tin, không dùng thời điểm ghi trên thiết bị người gửi để tự vượt hạn. Chính sách giả lập xét thời điểm tiếp nhận đáng tin tại hệ thống; trường hợp có bằng chứng sự cố kênh được đưa sang xử lý thủ công, không ghi lùi thời gian sự kiện.

### Bước 6. Kiểm tra lại trước khi áp dụng

Ngay cả chấp thuận hợp lệ cũng chưa đảm bảo áp dụng thành công. Chỗ giữ tạm có thể đã hết hạn, tài nguyên bị khóa hoặc điều kiện tiền không còn đúng. Phải kiểm tra lại phiên bản hiện hành, hạn giữ chỗ, xung đột lịch và phân bổ tiền. Nếu có thay đổi trọng yếu, lập phiên bản mới thay vì dùng chấp thuận cũ.

Thiết kế thao tác áp dụng cần tránh trạng thái chỉ cập nhật một phần. Nếu lịch đã chuyển nhưng bước ghi nhận tài chính chưa hoàn thành, hồ sơ phải thể hiện rõ “lịch đã áp dụng, tài chính chờ xử lý”, có chủ sở hữu và cơ chế đối soát. Không báo toàn bộ yêu cầu đã hoàn tất khi còn sai lệch chưa giải quyết.

### Bước 7. Đóng yêu cầu bằng đối chiếu

Đối chiếu tối thiểu bốn phần: phiên bản chấp thuận hợp lệ, lịch chính thức và tài nguyên, điều chỉnh nghĩa vụ tiền, dòng tiền thực tế. Việc đóng hồ sơ thông báo không được che việc yêu cầu hoàn tiền vẫn đang mở. Có thể hoàn tất phần điều phối và tiếp tục theo dõi một nhiệm vụ tài chính riêng có liên kết.

## 7. Quy tắc xác nhận lại

Một phản hồi được chấp nhận trong mô hình minh họa khi đồng thời thỏa mãn:

```text
Đúng lịch và yêu cầu đổi
+ Đúng phiên bản nội dung đã trình bày
+ Phiên bản còn hiệu lực, chưa bị thay thế hoặc thu hồi
+ Người phản hồi được nhận diện đủ và còn quyền trong phạm vi quyết định
+ Quyết định thể hiện rõ, không chỉ là xác nhận đã nhận tin
+ Còn trong hạn và điều kiện giữ chỗ còn đáp ứng khi áp dụng
= Có thể xét áp dụng, không đồng nghĩa đã áp dụng xong
```

| Tình huống | Cách xử lý nghiệp vụ |
|---|---|
| Chỉ gửi lại cùng nội dung v3 do lỗi kênh | Tạo lần gửi mới; không đòi xác nhận một phiên bản khác nếu nội dung không đổi |
| Giờ v3 thay đổi thêm 30 phút sau khi người bệnh đồng ý | Tạo v4; không áp dụng chấp thuận v3 cho giờ mới |
| Chỉ thay trạng thái chuyển phát từ chờ thành công | Cập nhật bằng sự kiện kênh; không phát sinh chấp thuận |
| Có người nhấn đồng ý v2 sau khi đã phát hành v3 | Lưu phản hồi cũ, không sửa lịch và không thu tiền theo v2 |
| Người đại diện chỉ được nhận thông báo, không được đổi lịch | Lưu phản hồi nhưng không xem là chấp thuận hợp lệ; tìm đúng chủ thể có quyền |
| Hết hạn v3 nhưng lịch cũ còn khả thi | Đóng đề xuất v3 theo chính sách, giải phóng chỗ tạm; lịch cũ không tự bị hủy |
| Lịch cũ không còn khả thi | Mở ngoại lệ điều phối và thể hiện rõ gián đoạn; không để nhãn “đã xác nhận” cũ che rủi ro |
| Có hai phản hồi trái nhau cho cùng phiên bản | Lưu cả hai, kiểm tra thứ tự, quyền và trạng thái áp dụng; không dùng quy tắc “tin cuối luôn thắng” nếu chưa được đặc tả |

Nếu người bệnh từ chối v3 sau khi v3 đã áp dụng, đó có thể là yêu cầu đổi/hủy mới. Không sửa sự kiện chấp thuận trước đó thành từ chối để bỏ qua lịch sử và các nghĩa vụ tài chính đã phát sinh.

## 8. Ngoại lệ thông báo cũ và sai người nhận

### 8.1. Thông báo hoặc sự kiện cũ đến muộn

Một hệ thống kênh có thể báo v2 chuyển phát thành công sau khi v3 đã được chấp thuận. Sự kiện đó vẫn thuộc lần gửi v2. Nó không được đổi v2 thành hiện hành, ghi đè trạng thái v3 hoặc phát sinh thêm lịch hẹn.

BA nên tách `occurred_at` và `received_at`. Với sự kiện thiếu thông tin đáng tin, lưu nguồn và mức độ xác định thay vì bịa thời gian. Màn hình cần cho phép xem dòng thời gian theo hai cách để giải thích “sự kiện cũ vừa mới được nhận”.

Thông báo cũ đã ra khỏi hệ thống có thể không thu hồi được. Cần vô hiệu hóa hành động trên phiên bản đã bị thay thế khi người nhận mở lại; màn hình không để họ chấp thuận một giờ cũ như thể còn hiệu lực. Nếu cần thông báo đính chính, phải qua kiểm tra quyền và đích nhận lại, không tự gửi hàng loạt theo liên hệ cũ.

### 8.2. Phát hiện gửi nhầm hoặc liên hệ không còn hợp lệ

Trong bài tập chỉ tạo **bản ghi mô phỏng sự cố**, tuyệt đối không gửi nội dung đến số điện thoại hay tài khoản thật. Quy trình đặc tả cần bao gồm:

1. Dừng những lần gửi tiếp đang chờ tới đích có vấn đề.
2. Đánh dấu đích nhận không hợp lệ hoặc cần xác minh; không tự thay đổi hồ sơ người bệnh chỉ từ một lời báo chưa kiểm chứng.
3. Hạn chế hoặc vô hiệu hóa quyền truy cập từ liên kết liên quan theo khả năng hệ thống; không ghi “đã thu hồi tin” nếu chỉ chặn được liên kết.
4. Lưu mã sự cố, phạm vi dữ liệu đã lộ trong tình huống mô phỏng và người chịu trách nhiệm xử lý theo quy trình bảo vệ dữ liệu.
5. Kiểm tra lại liên hệ và quyền đại diện bằng kênh được phê duyệt trước lần gửi mới.
6. Đánh dấu phản hồi từ đích sai là không đủ căn cứ chấp thuận; không xóa nhật ký gửi nhầm.

Không nhờ người nhận nhầm chuyển tiếp tin cho người bệnh. Không gửi thêm thông tin sức khỏe để “xác minh xem có đúng người không”. Việc cần thông báo cho các bên hoặc xử lý sự cố theo quy định áp dụng phải do vai trò có thẩm quyền quyết định, không suy ra tự động từ bài học này.

## 9. Phân quyền và trách nhiệm

| Vai trò giả lập | Có thể làm trong phạm vi được giao | Không mặc định được làm |
|---|---|---|
| Nhân viên điều phối | Lập đề xuất, xem lịch cần thiết, gửi qua kênh được phép, ghi nhận phản hồi có bằng chứng | Duyệt thay người bệnh, sửa kết quả, ghi giảm tiền tùy ý |
| Người bệnh | Xem, phản hồi lịch của mình theo cơ chế xác minh | Xem lịch của hồ sơ trùng chưa được xử lý hợp lệ |
| Người đại diện | Nhận hoặc quyết định đúng phạm vi và thời hạn được xác lập | Dùng quyền nhận thông báo để chấp thuận mọi chi phí |
| Nhân viên tiếp nhận | Xem lịch đang hiệu lực, trạng thái chờ xác nhận và ngoại lệ liên quan | Dùng lịch cũ trên tin nhắn làm căn cứ ghi đè lịch chính thức |
| Thu ngân/kế toán | Xem dữ kiện tiền, điều chỉnh và thực hiện hoàn theo quyền | Tự diễn giải “đã gửi” thành đồng ý trả thêm |
| Quản trị kênh | Kiểm tra mã gửi, lỗi chuyển phát, cấu hình theo quyền | Xem toàn bộ hồ sơ hoặc sửa quyết định của người bệnh |
| Người rà soát | Đọc bằng chứng cần thiết và lập kết luận có lưu vết | Xóa sự cố hoặc xuất dữ liệu vượt phạm vi xử lý |

Quyền phải được kiểm tra tại thời điểm thực hiện hành động, không chỉ tại lúc đăng nhập. Khi quyền đại diện bị thu hồi, cần xử lý những lần gửi đang chờ và hành động phản hồi mới. Với phản hồi đã tiếp nhận trước đó, phải đánh giá theo căn cứ và thời điểm thích hợp; không mặc nhiên xóa lịch sử hay hợp thức hóa mọi phản hồi cũ.

BA cần làm rõ thời hạn lưu, quy trình hết hạn, quyền xuất bằng chứng, cách che dữ liệu và cách ghi nhận truy cập. Không tự quy định “lưu vĩnh viễn”, cũng không tự xóa bằng chứng đang được giữ theo quy trình giải quyết tranh chấp. Lưu bằng chứng đủ dùng không đồng nghĩa sao chép hồ sơ sức khỏe vào mọi thông báo.

## 10. Sản phẩm mẫu: ba phiên bản, một lịch chính thức

### 10.1. Dữ kiện giả lập

Tất cả mã, ngày giờ, người và số tiền trong tình huống là giả lập. Múi giờ vận hành được ghi rõ là UTC+07:00. Kênh dùng bộ mô phỏng, không có đích liên hệ thật.

- Hồ sơ `PAT-SIM-010` có lịch `APPT-SIM-010`, chưa tạo lượt khám và chưa có chỉ định hoặc kết quả dịch vụ.
- Người bệnh có tài khoản thử nghiệm `ACT-P10` với quyền quyết định lịch và phần chi phí của mình. Người hỗ trợ `ACT-H10` chỉ có quyền nhận nhắc lịch, không có quyền chấp thuận đổi lịch hoặc phát sinh tiền.
- `v1`: ngày 14/05/2030, 09:00–09:30, cơ sở A. Đây là lịch chính thức đang giữ và còn khả thi trong suốt tình huống.
- `v2`: đề xuất cùng ngày, 10:00–10:30, cơ sở A. Hạn phản hồi 12/05/2030 lúc 16:00.
- `v3`: thay thế v2, đề xuất ngày 15/05/2030, 08:30–09:00, cơ sở B. Chỗ được giữ tạm đến 12/05/2030 lúc 17:00; giới hạn giữ chỗ này được giải thích trong đề xuất. Hạn phản hồi v3 cùng mốc này; mô phỏng chỉ xét tự động phản hồi được hệ thống tiếp nhận trước 17:00 và còn đủ điều kiện khi áp dụng.
- Giả định riêng của bài: các phân bổ dưới đây đã được bộ phận tài chính có quyền phê duyệt cho từng đề xuất theo thỏa thuận mô phỏng. Trong vận hành thật, chấp thuận lịch không tự xác lập quyền lợi bảo hiểm.

| Phiên bản | Tổng phí giả lập | Người bệnh chịu | Bên bảo hiểm giả lập chịu | Trạng thái |
|---|---:|---:|---:|---|
| v1 | 600.000 đồng | 200.000 đồng | 400.000 đồng | Đã ghi nhận nghĩa vụ theo lịch hiện hành |
| v2 | 650.000 đồng | 250.000 đồng | 400.000 đồng | Chỉ là phương án, chưa ghi thu thêm |
| v3 | 550.000 đồng | 150.000 đồng | 400.000 đồng | Chỉ áp dụng điều chỉnh khi lịch v3 được áp dụng hợp lệ |

Đã thu người bệnh 200.000 đồng; chưa nhận khoản nào từ bên bảo hiểm. Nếu áp dụng v3, cơ sở phải điều chỉnh giảm phần người bệnh 50.000 đồng và hoàn 50.000 đồng theo phương thức được phê duyệt. Không có thêm khoản thu hay hoàn nào ngoài các dữ kiện này.

### 10.2. Dòng thời gian bằng chứng

| Thời điểm giả lập ngày 12/05/2030 | Sự kiện | Kết luận được phép |
|---|---|---|
| 08:00 | Lập v2, kiểm tra không trùng lịch và giữ chỗ tạm | Có đề xuất v2, lịch chính thức vẫn v1 |
| 08:05 | Bộ mô phỏng ghi bàn giao thông báo v2 tới `ACT-H10` theo quyền nhận nhắc lịch | Đã gửi thông tin cho người hỗ trợ; chưa có chấp thuận |
| 08:10 | `ACT-H10` phản hồi “đồng ý” | Lưu phản hồi, kết quả `INSUFFICIENT_AUTHORITY`; không đổi lịch, không thu thêm 50.000 đồng |
| 09:00 | Cơ sở rút v2 và lập v3; giải phóng chỗ tạm v2, giữ chỗ v3 | v2 bị thay thế; v1 còn hiệu lực |
| 09:05 | Kiểm tra `ACT-P10`, mô phỏng gửi v3 với đúng giờ, cơ sở, giá và hạn phản hồi | Có bằng chứng gửi v3; chưa áp dụng |
| 09:20 | Nhận sự kiện kênh về v2, sự kiện thực tế xảy ra lúc 08:06 | Gắn với lần gửi v2, giữ cả hai mốc thời gian; không đổi v3 |
| 09:30 | `ACT-P10` mở nội dung v2 đã lưu và chấp thuận v2 | Ghi nhận `STALE_VERSION`; không chuyển sang v2 hoặc xem là đồng ý v3 |
| 10:00 | `ACT-P10` xem và chấp thuận rõ ràng nội dung v3 | Đủ căn cứ xét áp dụng v3, cần kiểm tra tài nguyên lần cuối |
| 10:01 | Kiểm tra chỗ v3 còn giữ, không xung đột; áp dụng chuyển từ v1 sang v3 | Lịch chính thức thành v3; giải phóng chỗ v1 và chuyển chỗ tạm v3 thành chỗ đã đặt |
| 10:03 | Ghi điều chỉnh giảm nghĩa vụ người bệnh 50.000 đồng, tạo yêu cầu hoàn | Người bệnh chịu ròng 150.000 đồng; hoàn tiền vẫn đang chờ |
| 11:00 | Bộ mô phỏng ghi giao dịch hoàn 50.000 đồng thành công, liên kết yêu cầu hoàn | Có bằng chứng hoàn; có thể đối chiếu dòng tiền |

Việc “đã gửi” lúc 09:05, “đã chấp thuận” lúc 10:00 và “đã áp dụng” lúc 10:01 phải hiển thị khác nhau. Không dùng thời điểm gửi để viết lịch sử như thể người bệnh đã đồng ý từ 09:05.

### 10.3. Đối chiếu cuối ca

**Lịch và tài nguyên:** chỉ có một lịch chính thức cho `APPT-SIM-010`: 15/05/2030 lúc 08:30 tại cơ sở B. Chỗ v1 đã giải phóng, chỗ tạm v2 không còn, chỗ v3 chuyển thành đã đặt. Kiểm tra cả xung đột nguồn lực và lịch của cùng người bệnh, không chỉ đếm số dòng lịch của mã hẹn này.

**Bằng chứng:** phản hồi hợp lệ thuộc `ACT-P10` và v3. Các phản hồi không đủ quyền hoặc cũ vẫn được giữ với kết luận rõ ràng. Có sự kiện áp dụng liên kết từ lịch v1 sang v3, không chỉ có phản hồi đồng ý.

**Nghĩa vụ cuối cùng:**

```text
Tổng phí sau điều chỉnh = 600.000 - 50.000 = 550.000 đồng
Phần người bệnh        = 200.000 - 50.000 = 150.000 đồng
Phần bảo hiểm giả lập  = 400.000 đồng
Kiểm tra phân bổ       = 150.000 + 400.000 = 550.000 đồng
```

**Dòng tiền và công nợ:**

```text
Tiền đã nhận từ người bệnh = 200.000 đồng
Tiền đã hoàn              =  50.000 đồng
Tiền nhận ròng            = 150.000 đồng
Tiền nhận từ bảo hiểm     =       0 đồng
Còn phải thu bảo hiểm     = 400.000 đồng
Đối chiếu                 = 150.000 + 400.000 = 550.000 đồng
```

Không cộng phí v2 vào phí v3. Không coi khoản phải thu bảo hiểm 400.000 đồng là tiền đã nhận. Không coi yêu cầu hoàn lúc 10:03 là hoàn thành dòng tiền; chỉ khi có sự kiện giao dịch hoàn thành công lúc 11:00 mới kết luận đã hoàn trong mô phỏng.

Nếu giao dịch hoàn thất bại, lịch v3 không tự bị quay về v1. Phải giữ trạng thái lịch đã áp dụng và mở công việc tài chính còn tồn, có người phụ trách và hạn xử lý theo quy trình giả lập.

### 10.4. Bộ tiêu chí nghiệm thu đầu-cuối

Bảng này là sản phẩm bàn giao BA của ca trên, sử dụng hoàn toàn sự kiện giả lập. Mỗi dòng phải kiểm tra bản ghi bằng chứng cùng trạng thái lịch/tài chính liên quan, không chỉ đọc nhãn thành công trên màn hình.

| Mã | Given — điều kiện | When — sự kiện | Then — kết quả phải kiểm chứng |
|---|---|---|---|
| AC-01 | v1 còn hiệu lực; `ACT-H10` chỉ được nhận nhắc lịch | Nhận phản hồi đồng ý v2 lúc 08:10 | Lưu chủ thể, nội dung v2 và `INSUFFICIENT_AUTHORITY`; v1 không đổi, không thu thêm 50.000 đồng |
| AC-02 | v2 bị thay thế bởi v3 lúc 09:00 | Nhận sự kiện chuyển phát v2 lúc 09:20 và phản hồi v2 lúc 09:30 | Sự kiện kênh giữ giờ xảy ra 08:06 và giờ nhận 09:20; phản hồi lưu `STALE_VERSION`; không phục hồi v2, không suy ra đồng ý v3 |
| AC-03 | v3 còn hạn, đúng nội dung và `ACT-P10` đủ quyền | Ghi chấp thuận lúc 10:00 | Lưu phản hồi hợp lệ; lịch vẫn v1 cho tới khi thao tác áp dụng thành công |
| AC-04 | Kiểm tra cuối còn chỗ v3, không xung đột và điều kiện tiền không đổi | Áp dụng lúc 10:01, rồi nhận lại cùng yêu cầu áp dụng | Chỉ một lần chuyển v1 sang v3; v1/v2 không còn chiếm chỗ, v3 chiếm một chỗ; không sinh điều chỉnh tiền lặp |
| AC-05 | v3 đã áp dụng; trước đó đã thu người bệnh 200.000 đồng | Ghi giảm nghĩa vụ 50.000 đồng lúc 10:03 và hoàn thành công lúc 11:00 | Lưu liên kết điều chỉnh → yêu cầu hoàn → giao dịch; người bệnh chịu 150.000 đồng, nhận ròng 150.000 đồng; bảo hiểm còn phải thu 400.000 đồng; tổng 550.000 đồng |
| AC-06 | Cùng điều kiện AC-05 nhưng giao dịch hoàn thất bại | Chạy nhánh lỗi hoàn thay cho nhánh thành công, không cộng dồn hai nhánh | v3 vẫn hiệu lực; đang giữ 200.000 đồng, còn phải hoàn 50.000 đồng; công việc tài chính mở có chủ sở hữu; không báo đã hoàn |

### 10.5. Vì sao chọn thiết kế này?

1. **Tách đề xuất với lịch có hiệu lực:** giữ v1 khi còn khả thi, giữ v3 tạm có hạn và chỉ chuyển khi kiểm tra cuối thành công. Cách này giúp quầy tiếp nhận biết lịch có thể phục vụ thực sự, đồng thời tránh giữ đồng thời hai chỗ chính thức.
2. **Gắn phản hồi với ảnh chụp nội dung và quyền:** v2/v3 có giờ, cơ sở và phân bổ khác nhau. Không tự chuyển chấp thuận v2 sang v3; cũng không biến quyền nhắc lịch của `ACT-H10` thành quyền quyết định, nên có thể giải thích vì sao một phản hồi đã lưu nhưng không được áp dụng.
3. **Giữ hai mốc thời gian và xử lý lặp:** sự kiện kênh đến muộn cần đúng lần gửi; yêu cầu áp dụng lặp cần tham chiếu lần xử lý trước. Hai kiểm soát này ngăn tin cũ đảo lịch mới và ngăn một chấp thuận tạo hai hệ quả tài chính.
4. **Tách nghĩa vụ tiền với giao dịch:** giảm phần người bệnh không chứng minh đã trả tiền. Khi hoàn lỗi, vẫn giải thích được `200.000 + 400.000 - 50.000 = 550.000 đồng` và giao việc còn tồn mà không giả vờ lịch chưa đổi.

## 11. Liên hệ với những tình huống vận hành dễ gây nhầm

### 11.1. Trùng lịch sau nhiều lần gửi hoặc phản hồi

Bấm chấp thuận hai lần cùng một phiên bản không được tạo hai lịch hoặc hai khoản điều chỉnh. BA cần đặc tả nhận diện phản hồi/sự kiện lặp và kết quả trả lại khi yêu cầu đã được xử lý. Gửi lại thông báo không phải tạo lịch hẹn mới.

Khi hai nhân viên xử lý gần đồng thời, hệ thống phải kiểm tra lại phiên bản hiện hành trước khi áp dụng. Phản hồi v3 không được ghi đè một yêu cầu hủy đã được xử lý hợp lệ trước đó. Những xung đột này phải tạo ngoại lệ có thể kiểm tra, không im lặng ghi đè dữ liệu.

### 11.2. Hồ sơ người bệnh trùng

Hai hồ sơ có cùng số liên hệ không đủ căn cứ gộp. Trước khi có quyết định gộp được người có quyền phê duyệt, mỗi thông báo vẫn phải gắn đúng hồ sơ và lịch nguồn. Nếu sau đó gộp hợp lệ, cần giữ liên kết từ mã nguồn đến hồ sơ đích và nhật ký phê duyệt, đồng thời rà soát các lần gửi đang chờ và lịch có thể trùng.

Không sửa lịch sử người nhận để làm như thông báo trước đây đã gửi cho hồ sơ đích. Cũng không mở quyền xem thông báo cũ cho mọi người đang có quyền trên một hồ sơ chỉ vì hệ thống vừa liên kết hồ sơ trùng; phạm vi truy cập phải được đánh giá lại theo chính sách.

### 11.3. Hủy dịch vụ đã thu tiền

Thông báo “đã nhận yêu cầu hủy” không phải bằng chứng dịch vụ đã hủy hoặc tiền đã hoàn. Nếu hủy sau khi thu 200.000 đồng trong một ca **độc lập** và quy tắc giả lập cho hoàn toàn bộ, cần tách: quyết định hủy hợp lệ, điều chỉnh nghĩa vụ, yêu cầu hoàn 200.000 đồng và giao dịch hoàn thành công. Không cộng ca độc lập này vào các số liệu của mục 10.

Người được xác nhận đổi giờ chưa chắc có quyền đồng ý phí hủy. Phải xác định đúng điều kiện hủy và người có quyền quyết định phần tiền, thay vì tái sử dụng mơ hồ một phản hồi “OK” từ thông báo đổi lịch.

### 11.4. Điều chỉnh kết quả có lưu vết

Nếu cơ sở phát hành phiên bản kết quả mới, đó là luồng quản lý kết quả riêng, cần mã đối tượng, phiên bản, người phê duyệt và quyền nhận tương ứng. Không dùng bằng chứng xác nhận lịch v3 để kết luận người bệnh đã nhận hoặc chấp thuận nội dung kết quả phiên bản mới.

Bằng chứng thông báo kết quả đính chính có thể dùng nguyên tắc liên kết phiên bản tương tự, nhưng không được sửa nội dung chuyên môn, xóa phiên bản cũ hoặc mở rộng người nhận theo quyền nhắc lịch. Bài học chỉ xét kiểm soát luồng thông tin và truy vết, không hướng dẫn chẩn đoán hay điều trị.

## 12. Yêu cầu mẫu và tiêu chí kiểm tra nghiệp vụ

| Mã | Yêu cầu | Tình huống kiểm tra và kết quả mong đợi |
|---|---|---|
| TB-01 | Mỗi lần gửi lưu phiên bản và đích nhận tại thời điểm gửi | Đổi liên hệ sau đó: nhật ký lần gửi cũ không đổi |
| TB-02 | Tách chuyển phát với chấp thuận | Kênh báo thành công: trạng thái phản hồi vẫn chưa có nếu chưa nhận quyết định |
| TB-03 | Phản hồi phải liên kết nội dung cụ thể | “OK” không rõ phiên bản: đưa sang cần làm rõ, không tự áp dụng |
| TB-04 | Chặn áp dụng phiên bản đã bị thay thế | Chấp thuận v2 khi v3 hiện hành: lưu `STALE_VERSION`, lịch không đổi |
| TB-05 | Kiểm tra phạm vi đại diện | Người chỉ được nhận nhắc lịch đồng ý: lưu bằng chứng nhưng không áp dụng |
| TB-06 | Kiểm tra lại trước khi chuyển lịch | Chấp thuận hợp lệ nhưng chỗ đã hết hạn: không ghi “đã chuyển thành công” |
| TB-07 | Không xử lý lặp tạo thêm hệ quả | Nhận cùng sự kiện hai lần: chỉ một chuyển lịch và một điều chỉnh tiền |
| TB-08 | Xử lý sai đích nhận có lưu vết | Bản ghi mô phỏng gửi nhầm: dừng lần gửi chờ, lưu sự cố, không xóa lịch sử |
| TB-09 | Đối chiếu tài chính độc lập | Lịch v3 áp dụng nhưng hoàn thất bại: hiển thị tài chính còn mở, không báo đã hoàn |
| TB-10 | Ghi thời gian sự kiện và thời gian tiếp nhận | Sự kiện v2 đến sau v3: xuất hiện đúng nguồn, không ghi đè v3 |
| TB-11 | Tách lịch hẹn với lượt khám/chỉ định/kết quả | Chấp thuận lịch: không tự đánh dấu đã đến, đã làm dịch vụ hoặc đã nhận kết quả |
| TB-12 | Kiểm soát xuất bằng chứng | Nhân viên tiếp nhận không có quyền tài chính: không xuất toàn bộ chứng từ thu/hoàn |

Khi nghiệm thu, phải kiểm tra cả các đối tượng liên quan chứ không chỉ thông báo thành công trên giao diện. Ví dụ TB-07 cần so số chỗ đang giữ và số bút toán điều chỉnh, không chỉ thấy màn hình trả về “yêu cầu đã xử lý”.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa đặc tả |
|---|---|---|
| Dùng một cờ `notified=true` | Không biết đã nói gì, gửi ai, phiên bản nào | Tách mã thông báo, lần gửi, sự kiện kênh và phản hồi; lần gửi v2 phải truy được ảnh chụp v2 và đích nhận lúc gửi |
| Cho “đã đọc” tự thành “đồng ý” | Thay lịch hoặc phát sinh tiền khi chưa đủ quyền | Chỉ xét quyết định rõ ràng sau kiểm tra người/quyền/phiên bản/hạn; sự kiện `DELIVERED` chỉ cập nhật trục chuyển phát |
| Chỉ lưu nội dung mới nhất | Không giải thích được vì sao người bệnh đến theo lịch cũ | Giữ ảnh chụp nội dung v2 và v3 trong vùng bảo vệ, gắn từng phản hồi tới ảnh chụp tương ứng thay vì nhãn “mới nhất” |
| Tin cuối cùng luôn thắng | Sự kiện cũ đến muộn có thể lật trạng thái mới | Gắn sự kiện đến 09:20 với lần gửi v2 và giờ xảy ra 08:06; phản hồi v2 sau khi có v3 lưu `STALE_VERSION`, không sửa lịch |
| Ghi “đã thu hồi thông báo” khi chỉ khóa đường dẫn | Tạo cảm giác dữ liệu đã biến mất khỏi người nhận | Ghi “đã vô hiệu hóa hành động trên liên kết”; đánh dấu không thể thu hồi bản tin đã giao nếu kênh không hỗ trợ |
| Gửi lại ngay khi có số mới | Có thể tiếp tục sai người hoặc sai phạm vi đại diện | Dừng lần gửi chờ đến đích bị nghi sai; kiểm tra lại căn cứ liên hệ, quyền và nội dung trước khi tạo lần gửi mô phỏng mới |
| Áp dụng tiền v2 dù lịch chốt v3 | Thu thừa hoặc hoàn sai bên | Liên kết điều chỉnh với v3: giảm phần người bệnh 50.000 đồng, không thu thêm 50.000 đồng theo v2; tài chính có quyền mới thực hiện |
| Đóng yêu cầu khi mới tạo lệnh hoàn | Che khoản tiền chưa trả lại | Lưu yêu cầu hoàn ở trạng thái chờ; chỉ đánh dấu đã hoàn khi có giao dịch thành công khớp mã và số tiền 50.000 đồng |
| Sửa nhật ký để khớp lời giải thích sau sự cố | Mất khả năng kiểm chứng diễn biến | Giữ bản ghi gửi nhầm; thêm bản đính chính có mã nguồn, người sửa, lý do và thời điểm, giới hạn quyền xem thay vì xóa dấu vết |

## Bài thực hành

Các bài A–D là bốn ca mô phỏng độc lập; không cộng dồn lịch, tiền hoặc sự kiện giữa các ca. Chỉ tạo bảng và bản ghi giả lập, không nhập đích liên hệ thật hoặc gửi tin thử.

### Bài A. Xác nhận hay chỉ nhận tin? — cơ bản

Lịch `APPT-EX-A` đang ở v1; đề xuất v3 còn hạn, có chỗ và nội dung không đổi. Bộ mô phỏng có ba sự kiện: kênh báo chuyển phát v3 thành công; người hỗ trợ chỉ được nhận nhắc lịch trả lời “đồng ý v3”; người bệnh đủ quyền trả lời “tôi đã nhận tin” nhưng không nêu quyết định. **Đầu ra:** bảng ba dòng, mỗi dòng ghi điều đã chứng minh, điều chưa chứng minh và có được áp dụng lịch hay không; chốt phiên bản lịch hiệu lực.

### Bài B. Sự kiện đến muộn và chỗ hết hạn — xử lý biên

Lịch `APPT-EX-B` có v1 còn khả thi, v2 đã bị thay thế bởi v3. Hạn phản hồi và giữ chỗ v3 cùng là 17:00 ngày 02/06/2030, UTC+07:00; mô phỏng xét thời điểm tiếp nhận đáng tin tại hệ thống và yêu cầu còn chỗ khi áp dụng. Phản hồi chấp thuận v3 của người đủ quyền được nhận lúc 17:03; thiết bị người phản hồi ghi 16:59 nhưng nguồn giờ không đủ tin cậy. Sự kiện chuyển phát v2 có giờ xảy ra không xác định, nhận lúc 17:04. **Đầu ra:** hai dòng quyết định xử lý, các trường bằng chứng phải giữ và trạng thái lịch/chỗ tạm sau xử lý hết hạn. Không ghi lùi thời gian hoặc tự đổi hạn đề xuất.

### Bài C. Kiểm tra lịch và tiền — đối soát

Lịch `APPT-EX-C` đã áp dụng v3 hợp lệ, đã giải phóng chỗ cũ. Tổng phí giảm từ 600.000 xuống 550.000 đồng; phần người bệnh giảm từ 200.000 xuống 150.000 đồng; bảo hiểm giả lập chịu 400.000 đồng đã được duyệt theo thỏa thuận của ca. Đã nhận người bệnh 200.000 đồng, chưa nhận tiền bảo hiểm; yêu cầu hoàn 50.000 đồng được tạo nhưng giao dịch hoàn thất bại, không có dòng tiền khác. **Đầu ra:** bảng lịch hiệu lực, nghĩa vụ từng bên, tiền thực nhận ròng, khoản phải hoàn, khoản phải thu bảo hiểm; viết phép đối chiếu và việc phải mở tiếp. Chỉ rõ vì sao không thể ghi “đã hoàn tất toàn bộ”.

### Bài D. Thu hồi quyền và sai đích — thiết kế tổng hợp

Lịch `APPT-EX-D` vẫn ở v1, đề xuất v3 còn hạn và chưa được áp dụng; ca này không thay đổi tiền. Trong ngày 03/06/2030, UTC+07:00: `ACT-H-D` có quyền nhận và quyết định thay cho người bệnh đến khi quyền bị thu hồi lúc 10:00; một lần gửi v3 đang chờ tới họ lúc 10:01; phản hồi “đồng ý v3” từ họ tới lúc 10:02. Một bản ghi mô phỏng khác cho biết lần gửi `ATT-WRONG-D` đã giao nhầm tới tài khoản thử nghiệm không liên quan lúc 09:55. Có thể khóa liên kết trong hệ thống nhưng không thu hồi nội dung đã giao. **Đầu ra:** thiết kế ít nhất bốn tiêu chí Given–When–Then phủ lần gửi chờ, phản hồi sau thu hồi quyền, sự cố sai đích và xuất bằng chứng; nêu người xử lý, dữ liệu tối thiểu được xem và điều kiện liên hệ lại. Không sửa lịch sử gửi, không nhờ tài khoản nhận nhầm chuyển tiếp và không phát sinh bất kỳ tin thật nào.

<details>
<summary>Đáp án gợi ý bài thực hành A–D</summary>

**A.** Bảng phân loại cần có đủ ba dòng:

| Sự kiện | Đã chứng minh | Chưa chứng minh | Áp dụng? |
|---|---|---|---|
| Kênh báo giao thành công | Kết quả chuyển phát theo tín hiệu kênh cho v3 | Danh tính người đọc, quyền và quyết định | Không |
| Người hỗ trợ nói “đồng ý v3” | Có phản hồi rõ phiên bản từ tài khoản hỗ trợ | Quyền quyết định; người này chỉ được nhận nhắc lịch | Không; lưu không đủ quyền |
| Người bệnh nói “đã nhận tin” | Phản hồi xác nhận nhận thông tin của người đủ quyền | Quyết định chấp thuận v3 | Không; cần làm rõ quyết định |

Lịch vẫn v1 vì chưa có chấp thuận hợp lệ; còn chỗ và còn hạn không thay thế điều kiện quyết định.

**B.** Phản hồi v3 lưu giờ nguồn 16:59 cùng nhận xét không đủ tin cậy, giờ hệ thống nhận 17:03, người/quyền/phiên bản và kết quả hết hạn, chuyển xử lý thủ công nếu cần. Không tự áp dụng v3 vì thời điểm tiếp nhận đã quá hạn; không ghi lùi thành 16:59. Sự kiện v2 lưu mã lần gửi, loại sự kiện, giờ nhận 17:04 và giờ xảy ra là không xác định; không khôi phục v2. Xử lý hết hạn giải phóng chỗ tạm v3, v1 vẫn hiệu lực vì còn khả thi. Muốn lập đề xuất mới phải kiểm tra lại tài nguyên, nội dung và quyền liên hệ.

**C.** Lịch v3 vẫn có hiệu lực; người bệnh chịu 150.000 đồng, bảo hiểm chịu 400.000 đồng. Tiền thực nhận ròng hiện là 200.000 đồng vì hoàn thất bại, còn phải hoàn 50.000 đồng và phải thu bảo hiểm 400.000 đồng. Đối chiếu mở: `200.000 + 400.000 - 50.000 = 550.000 đồng`. Mở/giữ nhiệm vụ hoàn có người tài chính chịu trách nhiệm và bằng chứng xử lý lỗi; không coi khoản bảo hiểm phải thu là tiền đã nhận. Lịch đã hoàn tất chuyển nhưng dòng tiền chưa hoàn tất, nên không quay v3 về v1 hoặc đóng toàn bộ việc tài chính.

**D.** Một bộ bốn tiêu chí đáp ứng yêu cầu:

1. **Given** quyền `ACT-H-D` hết hiệu lực lúc 10:00, **When** chuẩn bị bàn giao lần gửi lúc 10:01, **Then** kiểm tra lại quyền, dừng lần gửi chờ, lưu lý do và giao điều phối kiểm tra đúng người có quyền. Điều phối chỉ xem định danh/liên hệ được phép và điều kiện lịch cần truyền đạt.
2. **Given** quyền đã thu hồi và v3 chưa áp dụng, **When** nhận đồng ý lúc 10:02, **Then** giữ phản hồi với kết quả không đủ quyền, không áp dụng; v1 vẫn hiệu lực. Không xóa lịch sử quyền trước 10:00 hoặc coi mọi phản hồi cũ tự vô hiệu.
3. **Given** `ATT-WRONG-D` giao nhầm lúc 09:55, **When** ghi nhận sự cố, **Then** dừng gửi tiếp tới đích đó, khóa liên kết theo khả năng, lưu mã lần gửi/phạm vi thông tin đã gửi và người phụ trách bảo vệ dữ liệu. Ghi đúng “đã khóa liên kết, nội dung đã giao không thu hồi được”; không nhờ người nhận nhầm chuyển tiếp, không gửi thêm dữ liệu để xác minh.
4. **Given** nhân viên tiếp nhận cần biết lịch hiện hành nhưng không có quyền điều tra sự cố, **When** họ yêu cầu xuất toàn bộ bằng chứng, **Then** chỉ cho xem v1 và trạng thái điều phối cần thiết, không xuất đích sai hoặc nhật ký chi tiết; ghi sự kiện truy cập/xuất theo quyền. Người rà soát được giao vụ việc mới xem bằng chứng tối thiểu cần điều tra. Chỉ liên hệ lại trong mô phỏng sau khi vai trò có thẩm quyền xác minh đích nhận, quyền còn hiệu lực và nội dung cần gửi.

Không có khoản thu/hoàn ở ca D; không cộng tiền từ ca C vào đây.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nội dung có mã băm vẫn chưa đủ chứng minh người có quyền đã chấp thuận?
2. Khi nào gửi lại là một lần gửi mới nhưng không cần tạo phiên bản đề xuất mới?
3. Điểm khác nhau giữa chấp thuận hợp lệ và áp dụng thành công là gì?
4. Sau khi phát hiện sai người nhận, khóa đường dẫn có cho phép báo “đã thu hồi toàn bộ thông báo” không? Vì sao?
5. Vì sao gộp hồ sơ trùng đã được phê duyệt vẫn không cho phép sửa ngược người nhận trên bằng chứng cũ?
6. Một người được quyền quyết định lịch có mặc nhiên được xem toàn bộ chứng từ bảo hiểm, chấp thuận phí mới và nhận kết quả dịch vụ không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Mã băm có thể hỗ trợ phát hiện nội dung bị đổi nếu được quản lý phù hợp, nhưng không xác định người đã đọc, quyền đại diện hoặc ý chí quyết định. Vẫn cần bằng chứng chủ thể, quyền, phiên bản, quyết định và thời điểm hợp lệ.
2. Khi nội dung và điều kiện giữ nguyên, chẳng hạn gửi lại v3 sau lỗi kênh. Phải tạo mã lần gửi riêng, giữ lần thất bại và kiểm tra lại quyền/đích/hạn; gửi lại không tự gia hạn hoặc chứng minh đồng ý.
3. Chấp thuận hợp lệ là đầu vào để xét áp dụng; áp dụng thành công cần kiểm tra lại tài nguyên và cập nhật lịch chính thức có bằng chứng. Chỗ có thể hết hạn giữa hai bước, nên không thể gộp hai trạng thái.
4. Không. Khóa đường dẫn chỉ hạn chế truy cập/hành động trong phạm vi hệ thống; bản tin đã giao hoặc bản sao ngoài hệ thống có thể vẫn còn. Phải báo chính xác hành động đã làm và tiếp tục quy trình xử lý sự cố.
5. Bằng chứng cũ phản ánh đích nhận tại thời điểm gửi. Gộp hợp lệ bổ sung liên kết nguồn–đích và phê duyệt, không thay đổi việc đã xảy ra; sửa ngược sẽ mất khả năng giải thích sai đích và có thể mở quyền xem lịch sử sai phạm vi.
6. Không. Quyền nhận thông tin, quyết định lịch, quyết định phần tiền và nhận kết quả là các phạm vi riêng. Phải kiểm tra từng phạm vi ở thời điểm hành động, không suy rộng từ một quyền hoặc một câu “OK”.

</details>

## Checklist nghiệm thu

- [ ] Biết lịch chính thức đang hiệu lực và đề xuất nào đã bị thay thế.
- [ ] Mỗi thông báo có nội dung, phiên bản và đích nhận tại thời điểm gửi có thể truy vết trong phạm vi quyền.
- [ ] Không dùng chuyển phát, đã xem, im lặng hoặc lời xác nhận nhận tin làm chấp thuận.
- [ ] Phản hồi hợp lệ có đúng người, phạm vi quyền, phiên bản và thời hạn; có bằng chứng kiểm tra điều kiện áp dụng.
- [ ] Lần gửi cũ, phản hồi cũ, thao tác lặp và sự cố sai đích được giữ với kết quả xử lý rõ ràng.
- [ ] Chỉ còn các chỗ đặt/giữ tạm đúng với trạng thái nghiệp vụ, đã kiểm tra trùng lịch.
- [ ] Phần từng bên chịu, khoản đã thu, khoản phải thu và khoản phải hoàn khớp phiên bản đã áp dụng.
- [ ] Không đánh dấu đã hoàn tiền nếu mới lập yêu cầu hoặc giao dịch còn lỗi.
- [ ] Lượt khám, chỉ định, kết quả và hồ sơ người bệnh không bị thay đổi vượt thẩm quyền của luồng đổi lịch.
- [ ] Các việc chưa xong có người chịu trách nhiệm, trạng thái và bằng chứng tiếp tục theo dõi; báo cáo không che các tồn đọng.

Điểm chốt của bài: bằng chứng có giá trị khi giữ đúng **chủ thể, phiên bản, nội dung, thời điểm và hệ quả được phép**. Hồ sơ thông báo tốt giúp giải thích điều đã xảy ra, nhưng chỉ một quyết định hợp lệ và thao tác áp dụng thành công mới tạo ra lịch mới; tiền và các đối tượng nghiệp vụ khác vẫn phải được đối chiếu riêng.

## Tài liệu tham khảo

Các nguồn dưới đây là đặc tả HL7 FHIR R4 (v4.0.1) được dùng để tra cứu cấu trúc trao đổi và truy vết, không phải căn cứ tự động quyết định hiệu lực pháp lý của phản hồi, quyền đại diện hay quyền lợi bảo hiểm. Các mã `STALE_VERSION`, `INSUFFICIENT_AUTHORITY`, hạn giữ chỗ và phép đối soát trong bài là thiết kế mô phỏng, không phải bộ mã hoặc quy trình bắt buộc của FHIR.

1. [HL7 FHIR R4 — Communication](https://hl7.org/fhir/R4/communication.html): Tra cứu bản ghi truyền đạt thông tin, người gửi/nhận, nội dung và thời điểm; dùng để phân biệt ghi nhận truyền đạt với quyết định đổi lịch.
2. [HL7 FHIR R4 — CommunicationRequest](https://hl7.org/fhir/R4/communicationrequest.html): Tra cứu yêu cầu thực hiện truyền đạt; phân biệt yêu cầu gửi với việc truyền đạt đã diễn ra, phục vụ thiết kế hàng chờ và lần gửi.
3. [HL7 FHIR R4 — AppointmentResponse](https://hl7.org/fhir/R4/appointmentresponse.html): Tra cứu phản hồi gắn với lịch, chủ thể tham gia và trạng thái tham gia; quy tắc kiểm tra quyền, phiên bản và áp dụng của cơ sở vẫn phải đặc tả riêng.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu nhật ký sự kiện phục vụ an toàn và kiểm tra sử dụng dữ liệu; tham khảo khi thiết kế bằng chứng truy cập, xuất thông tin và xử lý sự cố sai đích.
5. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu hoạt động, chủ thể và đối tượng tạo/sửa một phiên bản dữ liệu; hỗ trợ xác định nguồn gốc bản ghi, không thay thế bằng chứng người nhận đã đồng ý.
