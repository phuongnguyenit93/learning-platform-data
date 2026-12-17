# Xử lý điểm lấy vắng mặt, địa chỉ khó tìm và không thể liên hệ

> Điểm lấy chưa bàn giao được hàng không phải lúc nào cũng là “người gửi vắng mặt”: có thể nhân viên đang ở sai cổng, chưa đến đúng khung giờ hoặc chưa đủ căn cứ xác định địa điểm. Mỗi kết quả phải tách điều đã quan sát, nguyên nhân còn cần xác minh và phần hàng thực tế đã nhận; một cuộc gọi không được bắt máy không tự hủy yêu cầu hoặc chuyển trách nhiệm giữ kiện.

## Mục tiêu học tập

- Phân biệt vắng người bàn giao, chưa xác minh điểm tiếp cận và không liên hệ được bằng dữ kiện có thể kiểm lại.
- Lập quyết định chờ, rời, hẹn lại hoặc nhận tách với đúng thẩm quyền, giới hạn thời gian và công việc tiếp nối.
- Đối chiếu lần đến, tập kiện thực nhận và hiệu lực chỉ dẫn khi dữ liệu được gửi lại hoặc đồng bộ muộn.
- Thiết kế hồ sơ ngoại lệ và tiêu chí nghiệm thu ngăn hủy sai phạm vi, nhận kép hoặc tính lượt sai.
- Tính kết quả hàng và COD theo cùng phạm vi, tách tiền chưa thu khỏi khoản thực thu thiếu nộp.


Bài học tập trung vào cách phân tích ngoại lệ ở công đoạn lấy hàng: nhận diện tình huống, giới hạn thời gian xử lý, chọn người quyết định, lập công việc tiếp theo và giữ chuỗi bằng chứng. Không hướng dẫn xây dựng phần mềm bản đồ hoặc tổng đài. Các mã, khoảng thời gian chờ, số lần liên hệ, quyền duyệt và số tiền dưới đây là dữ liệu của dịch vụ giả định để học; doanh nghiệp phải chốt quy tắc riêng trước khi vận hành.

## 1. Chốt đúng đối tượng trước khi kết luận một lần lấy thất bại

Một nhân viên ghé cùng địa chỉ hai lần không nhất thiết là hai yêu cầu vận chuyển. Một yêu cầu có nhiều kiện cũng có thể đã được nhận một phần, trong khi phần còn lại chưa được người gửi chuẩn bị. Nếu hệ thống chỉ có một nút “lấy thất bại”, người điều phối không biết phải tìm địa chỉ, gọi người có quyền bàn giao, chờ hàng sẵn sàng hay thu hồi nhiệm vụ.

| Đối tượng | Ý nghĩa trong công đoạn lấy hàng | Không được suy ra chỉ từ đối tượng này |
| --- | --- | --- |
| Đơn hàng | Nhu cầu thương mại, có thể có nhiều dòng hàng và nhiều đợt thực hiện | Mọi hàng của đơn đều nằm ở điểm lấy này |
| Yêu cầu lấy | Công việc đề nghị nhận một phạm vi hàng tại điểm và thời gian xác định | Hãng đã cầm giữ hàng hoặc đã cam kết mọi khung giờ khách nhập |
| Nhiệm vụ/lần đến lấy | Một lượt được giao cho nhân viên, có điểm, phạm vi và phiên bản chỉ dẫn | Nhân viên đã đến đúng chỗ hoặc đã thực hiện đủ điều kiện tính lượt |
| Kiện hàng | Đơn vị vật lý cần được nhận diện, kiểm và bàn giao | Có mã trên danh sách nghĩa là đã nhận thực tế |
| Vận đơn | Phạm vi dịch vụ vận chuyển được liên kết với hàng | Có nhãn vận đơn là đã nhận đủ mọi kiện |
| Lần giao người nhận | Lượt thực hiện giao ở công đoạn sau, có kết quả theo từng kiện | Lấy hàng thất bại làm tăng số lần giao người nhận |

Cần định nghĩa riêng **lượt đến điểm lấy** và **lần giao người nhận**. Chúng có thể dùng cùng cách đánh số trong phần mềm nhưng không có cùng ý nghĩa nghiệp vụ. Mã lần đến `LL-A-01` không được trở thành lần giao đầu tiên của vận đơn chỉ vì nhân viên đã quét nhãn tại cửa hàng.

Một kết luận tốt có dạng: “`LL-A-01` kết thúc chưa nhận kiện nào; đã xác minh đúng cổng và trong cửa sổ lấy, chưa có người được phép bàn giao; `K-A1` vẫn thuộc phía người gửi theo xác nhận cuối; điều phối phụ trách hẹn lại trước 11:00”. Kết luận này hữu ích hơn “đơn lỗi” vì chỉ ra phạm vi, căn cứ và người phải hành động.

## 2. Phân loại ngoại lệ theo sự việc có bằng chứng

Ba nhóm trong tiêu đề có thể đồng thời xuất hiện. Nhân viên có thể không tìm đúng cổng **và** không gọi được người liên hệ. Phải giữ nhiều dấu hiệu nếu cần, nhưng không vì vậy tạo nhiều lượt lấy hoặc nhân đôi khối lượng công việc.

| Nhóm tình huống | Dữ kiện có thể ghi nhận | Kết luận chưa đủ căn cứ | Hướng xác minh |
| --- | --- | --- | --- |
| Đến đúng điểm nhưng chưa gặp người bàn giao | Điểm đã đối chiếu, thời gian đến, cổng/quầy, người được hỏi và phạm vi câu trả lời | “Người gửi cố tình không giao” hoặc “không có hàng” | Kiểm khung giờ, người thay thế được phép bàn giao và tình trạng sẵn sàng |
| Địa chỉ chưa định vị được | Thành phần thiếu, số nhà/cổng không khớp, địa danh trùng, đường dẫn mâu thuẫn | “Đã đến lấy nhưng khách vắng” | Xin dữ kiện bổ sung và xác nhận điểm tiếp cận, không chọn bừa địa điểm gần nhất |
| Đúng cơ sở nhưng không tiếp cận được nơi nhận hàng | Cổng đóng, xe không vào được, quầy tiếp nhận yêu cầu đăng ký | Toàn bộ địa chỉ sai hoặc khách không sẵn sàng | Kiểm cổng hàng, giờ tiếp cận, phương án xe/điểm bàn giao được chấp thuận |
| Không liên hệ được | Đã gọi đúng số/đầu mối nào, khi nào, kết quả máy báo hoặc có người nghe nhưng không phụ trách | Không có người ở cơ sở hoặc người gửi từ chối dịch vụ | Kiểm phiên bản liên hệ và đầu mối dự phòng có quyền |
| Người liên hệ có mặt nhưng không có quyền giao | Vai trò của người nghe, giới hạn ủy quyền, chưa có xác nhận chủ hàng | Có thể nhận hàng từ bất kỳ ai mở cửa | Điều phối xác minh người giao hợp lệ và phạm vi được bàn giao |
| Hàng chưa sẵn sàng hoặc chỉ sẵn sàng một phần | Người gửi xác nhận kiện nào có/thiếu, dự kiến sẵn sàng mới | Điểm lấy vắng hoặc toàn yêu cầu thất bại | Quyết định nhận tách, chờ hoặc hẹn lại theo chính sách |
| Điều kiện tại điểm không an toàn | Dấu hiệu quan sát được và quyết định tránh tiếp cận theo quy trình | Nhân viên phải vào bằng mọi cách để đủ bằng chứng | Dừng thao tác không an toàn và chuyển người có thẩm quyền |

**Ghi nhận trung tính:** “Gọi số liên hệ phiên bản V1 lúc 09:15, máy báo không kết nối” là dữ kiện. “Khách không hợp tác” là nhận định về động cơ, không giúp kiểm tra lại tình huống và dễ tạo tranh chấp. Nếu thông tin mới cho thấy số V1 đã hết hiệu lực trước chuyến, phải giữ bản ghi cuộc gọi nhưng sửa phân loại nguyên nhân và chỉ dẫn cho lần sau bằng hồ sơ có dấu vết.

Không yêu cầu nhân viên chụp bên trong nhà riêng, ghi âm trái quy định hoặc công khai số điện thoại đầy đủ để chứng minh đã cố gắng. Quy trình phải nêu loại bằng chứng phù hợp, phạm vi sử dụng và người được xem. Vị trí thiết bị là một dữ kiện hỗ trợ; không tự chứng minh đã gặp đúng người hoặc đã nhận đúng kiện.

## 3. Dữ liệu điều phối phải đủ trước khi đến điểm

Ngoại lệ cần được xử lý tại hiện trường, nhưng nhiều nguyên nhân có thể giảm bằng cách kiểm yêu cầu trước khi phân công. Bộ dữ liệu phải giữ nguồn và phiên bản, không chỉ lưu một trường địa chỉ đang bị sửa đè.

| Nhóm dữ liệu | Nội dung cần chốt | Vì sao ảnh hưởng quyết định |
| --- | --- | --- |
| Điểm lấy | Địa chỉ đã xác minh, tên cơ sở, cổng nhận hàng, tầng/quầy nếu cần | Tránh coi điểm trên bản đồ là nơi có thể bàn giao |
| Tiếp cận | Loại xe phù hợp, giờ cổng mở, yêu cầu đăng ký vào cổng, nơi dừng được phép | Có hàng và có người vẫn chưa đủ nếu xe không thể tiếp cận |
| Thời gian | Giờ hàng sẵn sàng, cửa sổ lấy đã được chấp thuận, giới hạn tiếp cận | Đến sớm hơn lúc sẵn sàng không được mặc định tính khách vắng |
| Người liên hệ | Đầu mối chính/dự phòng, vai trò, phương thức liên hệ được chấp thuận | Người trả lời điện thoại chưa chắc có quyền đổi điểm hoặc giao hàng |
| Phạm vi hàng | Danh sách kiện hoặc cách nhận diện tại điểm, số dự kiến, mức kiểm | Cần biết ngoại lệ ảnh hưởng toàn bộ hay một phần yêu cầu |
| Chỉ dẫn có hiệu lực | Số phiên bản, thời điểm áp dụng, người xác nhận | Phân biệt lỗi do dữ kiện cũ với thay đổi vừa phát sinh |
| Quyền quyết định | Ai cho nhận tách, chờ thêm, đổi điểm hoặc đóng lần đến | Nhân viên không tự đánh đổi mọi cam kết của các điểm còn lại |
| Liên kết công việc | Mã yêu cầu, nhiệm vụ, người đang sở hữu, các lượt trước | Không tạo một lượt mới vô chủ hoặc điều hai người đến cùng lúc |

Ví dụ, khách ghi “lấy lúc 10 giờ” có thể là giờ hàng sẵn sàng, giờ mong muốn hoặc một lịch hẹn đã được xác nhận. Phải hỏi và lưu đúng nghĩa trước khi dùng làm căn cứ đánh giá nhân viên hay khách hàng. Tham khảo biểu mẫu thực tế có thể giúp nhận diện trường dữ liệu, nhưng không được lấy giờ chốt hoặc chính sách chờ của một hãng làm quy định chung cho mọi dịch vụ.

Nếu thiếu cổng nhưng địa chỉ cơ sở rõ, có thể mở công việc bổ sung chỉ dẫn. Nếu cả địa chỉ lẫn số liên hệ đều chưa đủ căn cứ, cần quyết định có phân công khảo sát hay chờ xác minh. Không được giao một nhiệm vụ mang tên “lấy chắc chắn” rồi chấm thất bại cho khách chỉ vì nhân viên không thể tìm một địa điểm chưa xác định.

## 4. Luồng xử lý tại hiện trường: xác minh, giới hạn và bàn giao công việc

Một luồng có thể dùng nhiều kênh nhưng cần cùng một hồ sơ ngoại lệ. Cuộc gọi của nhân viên và tin nhắn của chăm sóc khách hàng không nên tạo hai kết luận độc lập cho cùng một lần đến.

```mermaid
flowchart TD
    A["Nhận nhiệm vụ và phiên bản chỉ dẫn"] --> B["Đối chiếu điểm cùng cửa sổ lấy"]
    B --> C{"Đúng điểm và tiếp cận an toàn?"}
    C -->|Chưa| D["Ghi dấu hiệu, xin xác minh điểm hoặc tiếp cận"]
    C -->|Đúng| E["Tìm người có quyền bàn giao"]
    E --> F{"Có thể liên hệ và giao đúng phạm vi?"}
    F -->|Có| G["Kiểm và xác nhận kiện thực nhận"]
    F -->|Chưa| H["Lưu lần liên hệ và mở ngoại lệ"]
    D --> H
    H --> I["Điều phối chọn chờ, bổ sung hoặc hẹn lại"]
    I --> J{"Có phương án được chấp thuận còn khả thi?"}
    J -->|Có| K["Cập nhật chỉ dẫn và xác nhận người thực hiện"]
    K --> B
    J -->|Không| L["Kết thúc lần đến, giao việc tiếp theo"]
    G --> M["Đối chiếu phần còn lại và nhận giữ"]
    M --> L
    L --> N["Theo dõi đến khi phần hàng có kết quả"]
```

### 4.1. Xác minh điểm và khung giờ trước khi ghi “vắng mặt”

Nhân viên đối chiếu địa chỉ, cổng, biển hiệu hoặc đầu mối theo chỉ dẫn. Nếu đang ở cổng hành chính nhưng yêu cầu ghi cổng xuất hàng phía sau, việc cổng trước đóng không đủ để kết luận điểm lấy vắng. Nếu không có chỉ dẫn cổng, ghi thiếu dữ kiện và yêu cầu bổ sung, không đi vào nơi không được phép.

Thời điểm đến cần so với cửa sổ đã chấp thuận và giờ có thể bàn giao, cùng múi giờ nếu có. Nếu nhân viên đến lúc 08:50 cho cửa sổ 09:30–10:00, không gọi được người gửi lúc 08:55 không chứng minh đã có một lần lấy thất bại hợp lệ. Có thể ghi đã tới sớm và yêu cầu điều phối quyết định chờ hoặc sắp xếp lại; không sửa thời gian đến thành 09:30 cho phù hợp báo cáo.

### 4.2. Liên hệ theo đầu mối và lưu kết quả riêng từng hành động

Mỗi hành động liên hệ cần gắn nhiệm vụ, số phiên bản đầu mối, thời gian và kết quả: không kết nối, đổ chuông không nghe, người nghe không phụ trách hoặc đã thống nhất bước tiếp theo. Dữ kiện không nên được gom thành “đã gọi nhiều lần”.

Trong dịch vụ giả định của bài, nhân viên được thử đầu mối chính một lần; sau tối thiểu ba phút chưa có kết quả thì thử lại hoặc dùng đầu mối dự phòng đã được chấp thuận. Đây là **quy tắc tình huống**, không phải chuẩn ngành. Không được gọi liên tục để đủ số lượng hoặc tìm số cá nhân khác ngoài phạm vi cho phép. Liên hệ được chỉ giải quyết kênh trao đổi; vẫn cần kiểm người đó có quyền xác nhận điểm, thay đổi lịch và bàn giao đúng phần hàng hay không.

### 4.3. Thời gian chờ phải có điểm kết thúc và người duyệt

“Chờ thêm một lát” không đủ để điều phối nhiều điểm. Cần ghi chờ đến lúc nào, điều kiện chờ, ai chấp thuận và tác động đến các nhiệm vụ sau. Có thể dùng công thức nghiệp vụ:

**Thời điểm rời điểm tối đa = mốc muộn nhất còn giữ được ràng buộc đã chấp thuận của công việc tiếp theo, sau khi tính thời gian đi, thao tác và bàn giao cần thiết.**

Công thức không tự tạo quyền phá cam kết hiện tại. Nếu cả việc chờ lẫn rời đều gây xung đột, điều phối phải chọn phương án và ghi phạm vi điều chỉnh; nhân viên không tự hứa lại tất cả lịch với khách.

Ở ví dụ trong bài, một lần chờ ban đầu không vượt quá 10 phút từ lúc xác minh đúng điểm và bắt đầu liên hệ. Điều phối có thể cho chờ đến một mốc cụ thể nếu không làm mất cửa sổ đã chốt của điểm sau. Không áp mức này cho nơi không an toàn, nơi cấm dừng hoặc dịch vụ khác. Khi hết mốc, nhân viên cập nhật kết quả rồi rời theo chỉ dẫn, không để đồng hồ chờ chạy vô hạn.

### 4.4. Chỉ nhận tách khi nhận diện và trách nhiệm còn lại đủ rõ

Nếu điểm đã có người nhưng chỉ một phần hàng sẵn sàng, phải chuyển sang quyết định nhận tách thay vì tiếp tục dùng lý do vắng mặt. Chính sách cần chốt:

- Có được tách theo kiện hay phải lấy cùng một lần vì điều kiện dịch vụ?
- Những kiện nào được bên giao xuất trình và được bên nhận chấp nhận?
- Phần chưa nhận còn ở đâu, ai xác nhận giữ và được hẹn lại hay hủy?
- Nhãn, vận đơn và COD được phân bổ thế nào để không nhân đôi nghĩa vụ?
- Nhiệm vụ cũ kết thúc một phần hay còn mở; công việc tiếp theo liên kết ra sao?

Không được tăng số thực nhận chỉ để cân với kế hoạch. Nếu kê ba kiện nhưng chỉ nhận hai, biên bản nhận hai phải giữ đúng hai mã. Kiện thứ ba không có xác nhận nhận giữ không được tự xuất hiện ở kho đích khi nhân viên quét cả mã vận đơn.

### 4.5. Kết thúc lần đến khác với đóng yêu cầu

Lần đến kết thúc khi nhân viên đã ghi phạm vi thực nhận hoặc chưa nhận, lý do có căn cứ, thời gian rời và bàn giao công việc còn lại. Yêu cầu có thể vẫn mở để xác minh địa chỉ hoặc hẹn lại. Không cần giữ nhiệm vụ hiện trường ở trạng thái đang chạy chỉ vì chăm sóc khách hàng còn chờ phản hồi, nhưng phải có một công việc tiếp nối với chủ sở hữu và hạn xử lý.

Nếu quy tắc tính lượt không được đáp ứng, kết quả có thể là “không thực hiện được do dữ liệu/chỉ dẫn” thay vì một lượt thất bại được tính cho khách. Việc có tính lượt, phụ phí hoặc ảnh hưởng cam kết phải dựa trên chính sách và bằng chứng được duyệt, không dựa riêng mã lý do nhân viên chọn.

## 5. Bảng quyết định: từ dấu hiệu đến hành động được phép

| Điều kiện được xác minh | Quyết định có thể chọn theo cấu hình | Dữ kiện phải lưu | Điều bị chặn |
| --- | --- | --- | --- |
| Chưa xác định được đúng điểm lấy | Chờ bổ sung địa chỉ/cổng; điều phối xác nhận có tiếp tục tìm | Dữ liệu đang dùng, điểm không khớp, người nhận việc xác minh | Ghi khách vắng tại một địa điểm chưa xác định |
| Đúng điểm, trong cửa sổ, chưa gặp người bàn giao | Liên hệ và chờ có giới hạn; sau đó hẹn lại nếu được chấp thuận | Thời gian, cổng, đầu mối, kết quả liên hệ và thời điểm rời | Tự nhận hàng để ngoài cửa hoặc giao nhiệm vụ cho người không được phép |
| Người gửi xác nhận không thể bàn giao hôm nay | Đề xuất ngày khác hoặc hủy phần chưa nhận theo quyền | Nội dung, người xác nhận, phạm vi kiện, quyết định chấp thuận | Biến việc khách đề nghị thành lịch hẹn đã được hãng chấp thuận |
| Có hàng, có người nhưng xe không vào được cổng | Đổi phương tiện/điểm bàn giao nếu khả thi và được phép | Ràng buộc tiếp cận, phương án, người thực hiện, mốc hiệu lực | Để nhân viên tự vượt giới hạn tiếp cận hoặc bàn giao ở chỗ không kiểm soát |
| Chỉ một phần kiện sẵn sàng, dịch vụ cho nhận tách | Nhận đúng phần có căn cứ; giữ phần còn lại trong công việc riêng | Tập thực nhận, tập còn lại, bên giữ, COD theo phạm vi | Ghi nhận đủ trên toàn vận đơn hoặc mở thêm nghĩa vụ thu trùng |
| Nhân viên báo chưa nhận nhưng có bằng chứng nhận ngoại tuyến đang chờ | Chờ xác minh xung đột; có thể khóa phân công trùng | Nhiệm vụ, mã kiện, thời điểm phát sinh và nguồn chứng cứ | Hủy toàn bộ hoặc điều người thứ hai nhận lại mà không kiểm |
| Địa điểm/đầu mối thay đổi sau khi nhân viên đã nhận hàng | Xử lý thay chỉ dẫn hoặc công đoạn sau theo thẩm quyền | Bên đang giữ, phiên bản mới, việc đã và chưa thực hiện | Ghi hồi tố “chưa lấy” để làm yêu cầu mới dễ xử lý |
| Điểm không an toàn hoặc không được phép tiếp cận | Rời/dừng theo quy trình an toàn, chuyển người có thẩm quyền | Dấu hiệu và quyết định phù hợp, công việc tiếp theo | Ép đủ lượt liên hệ/chờ trước khi được rời một nơi không an toàn |

Bảng phải được cấu hình theo thực tế dịch vụ. Không nhất thiết có một mã lý do cho mỗi hàng, nhưng phải biểu đạt đủ sự khác nhau để quyết định và báo cáo không sai. Một danh mục lý do tốt giúp xử lý việc tiếp theo, không chỉ để thống kê ai “có lỗi”.

## 6. Hồ sơ ngoại lệ cần nối được lời báo với kết quả xử lý

Hồ sơ ngoại lệ không thay cho nhật ký sự kiện hay biên bản nhận hàng. Nó liên kết các bằng chứng và quyết định đang xử lý. Có thể dùng biểu mẫu nghiệp vụ sau:

| Phần của hồ sơ | Nội dung cần có |
| --- | --- |
| Danh tính | Mã hồ sơ, mã yêu cầu, lần đến, nhân viên và phiên bản nhiệm vụ |
| Phạm vi | Địa điểm, tập kiện hoặc phần hàng bị ảnh hưởng; điều chưa nhận diện đủ phải ghi rõ |
| Dấu hiệu ban đầu | Sự việc quan sát được, không trộn với kết luận về động cơ người gửi |
| Dòng thời gian | Lúc đến, xác minh điểm, liên hệ, nhận phản hồi, quyết định và rời điểm |
| Liên hệ | Vai trò/phiên bản đầu mối, cách liên hệ và kết quả; bảo vệ dữ liệu cá nhân theo quyền xem |
| Bằng chứng | Tham chiếu nhật ký, xác nhận người gửi, biên bản nhận, dữ kiện tiếp cận phù hợp |
| Trạng thái hàng | Tập đã nhận, chưa nhận, chưa rõ; bên giữ được xác nhận gần nhất |
| Quyết định | Chờ/hẹn lại/nhận tách/hủy phần chưa nhận; người duyệt, hiệu lực và điều kiện |
| Công việc tiếp theo | Chủ công việc, hạn, yêu cầu đầu ra, quan hệ với nhiệm vụ cũ |
| Kết thúc | Kết quả cuối, bằng chứng và phần việc vẫn còn mở ở hồ sơ khác |

Cần tách ba loại thời điểm: **sự việc xảy ra**, **hệ thống tiếp nhận dữ liệu** và **bộ phận có quyền chấp nhận kết luận**. Mô hình học tập này dùng phân biệt đó để đánh giá tại từng mốc chốt. Trong tham khảo GS1, `eventTime` và `recordTime` cũng tách thời điểm sự kiện với thời điểm ghi nhận theo ngữ nghĩa chuẩn; thời điểm duyệt kết luận của doanh nghiệp là lớp nghiệp vụ riêng, không được đồng nhất với một trong hai trường chỉ vì cùng có từ “ghi nhận”.

Một kết quả “đã liên hệ” có thể được ghi nhận ngay từ nguồn; kết luận “khách đồng ý hẹn lại 14:00–14:30” còn cần nội dung phản hồi và kiểm tính khả thi. Nếu quyết định sau này bị rút, giữ quyết định cũ cùng bản sửa có quan hệ, không xóa hồ sơ để báo cáo không còn ngoại lệ.

## 7. Ví dụ hoàn chỉnh: ba điểm chưa lấy được và một lần nhận tách ngoại tuyến

### 7.1. Dữ kiện và quy tắc của dịch vụ giả định

Mạng có ba yêu cầu độc lập dưới đây. Mỗi yêu cầu có một đơn thương mại và một vận đơn; các mã không dùng để suy rằng một vận đơn phải tương ứng một lần lấy hay một lần giao.

| Yêu cầu / đơn / vận đơn | Kiện dự kiến | Cửa sổ lấy đã chấp thuận | COD của phần hàng |
| --- | --- | --- | ---: |
| `YL-A` / `DH-A` / `VD-A` | `K-A1` | D0, 09:00–09:30 | 200.000 đồng |
| `YL-B` / `DH-B` / `VD-B` | `K-B1` | D0, 10:00–10:30 | 300.000 đồng |
| `YL-C` / `DH-C` / `VD-C` | `K-C1`, `K-C2` | D0, 10:30–11:00 | C1: 400.000; C2: 250.000 đồng |

Tổng kế hoạch là **4 kiện, COD 1.150.000 đồng**. Phí vận chuyển do người gửi trả riêng, không nằm trong COD. Người đến lấy không thu COD của người nhận cuối. Dịch vụ cho nhận tách theo từng kiện với xác nhận của người gửi và điều phối; mỗi kiện có nhận giữ riêng.

Cấu hình liên hệ/chờ theo mục 4 được áp dụng. Chỉ tính một lượt đến chưa nhận khi có đúng điểm, trong cửa sổ và các bước liên hệ bắt buộc, trừ trường hợp an toàn hoặc có quyết định dừng riêng. Lượt không có điểm xác minh được phải phân loại thiếu/chưa rõ dữ liệu, không tự tính người gửi vắng. Hẹn lại cần được cả người gửi và điều phối chấp thuận, sau đó nhân viên nhận chỉ dẫn mới. Không có quy tắc mặc định “đủ hai lần là hủy”.

Điểm A đã có cổng xác minh; điểm B dùng chỉ dẫn V1 thiếu cổng hàng và ghim gần cổng hành chính; C có đầu mối đủ quyền bàn giao. Các phương án lấy lại A và B có đủ nhân sự/năng lực sau khi điều phối kiểm tra; đây là giả định đã chốt, không suy từ việc khách có mặt.

### 7.2. Nhật ký sự việc và thời điểm biết dữ liệu

| Thời điểm phát sinh | Sự việc và bằng chứng | Quyết định đúng phạm vi |
| --- | --- | --- |
| D0 09:05 | `LL-A-01` đến đúng cổng A, trong cửa sổ; không gặp người bàn giao | Mở `EX-A`, chưa nhận `K-A1`, chưa kết luận lý do cuối |
| 09:06 và 09:10 | Liên hệ đầu mối A đúng V1; không được trả lời; đến 09:16 hết mốc chờ ban đầu | Điều phối cho rời, kết thúc `LL-A-01` chưa nhận; giao chăm sóc khách xác minh trước 11:00 |
| 10:00 | `LL-B-01` đến cổng hành chính theo ghim V1; không xác minh được nơi bàn giao; gọi đầu mối không kết nối | Mở `EX-B` vì điểm tiếp cận chưa đủ căn cứ; không ghi “khách vắng” |
| 10:12 | Điều phối yêu cầu rời B do chưa có hướng dẫn đúng và còn cửa sổ C | Kết thúc lần đến chưa nhận; công việc xác minh cổng có chủ riêng |
| 10:30 | Tại C, người gửi bàn giao C1 và xác nhận C2 chưa sẵn sàng; điều phối duyệt nhận tách bằng kênh đã thống nhất; biên bản `BG-C-01` chỉ có C1 | Nhân viên nhận giữ `K-C1`; `K-C2` vẫn ở người gửi. Thiết bị chưa tải biên bản lên máy chủ |
| 10:35 | Chủ hàng gửi yêu cầu hủy toàn `YL-C`; máy chủ mới thấy chưa có xác nhận nhận hàng | Tiếp nhận đề nghị, không tự chốt hủy vì nhiệm vụ hiện trường chưa đối chiếu |
| 10:42–10:50 | Điều phối liên hệ người gửi và nhân viên, đối chiếu `BG-C-01`; người gửi xác nhận lại C1 đã giao và chấp thuận chỉ hủy C2 | Chốt hủy phần **chưa nhận C2** lúc 10:50, giữ dịch vụ/nhận giữ C1 và lịch sử đề nghị toàn bộ |
| 11:00 và 11:02 | Máy chủ nhận bản `BG-C-01` rồi nhận lại cùng mã sự kiện và cùng nội dung | Chấp nhận một lần nhận C1 xảy ra 10:30; bản gửi lại không tăng kiện hoặc tạo khoản thu |
| 11:05 | A phản hồi: không bố trí người bàn giao buổi sáng, đề nghị 13:15–13:45; điều phối kiểm năng lực và chấp thuận | Lập `LL-A-02`, liên kết A-01; kết quả A-01 không bị xóa |
| 11:10–11:20 | B xác nhận cổng hàng và đầu mối mới, chỉ dẫn V2; thống nhất lấy 14:00–14:30 | Lập `LL-B-02` theo V2; lưu V1 và nguyên nhân thiếu cổng để tra soát |
| 13:30 | A bàn giao A1, nhân viên và bên giao xác nhận biên bản đúng mã | Nhận giữ A1, hoàn tất phạm vi lấy A |
| 14:10 | B bàn giao B1 tại cổng hàng V2, bằng chứng đầy đủ | Nhận giữ B1, hoàn tất phạm vi lấy B |
| Cuối D0 | Kho nhận xác nhận đúng ba mã A1, B1, C1 | Mạng đang quản lý 3 kiện thực nhận; không có C2 trong bàn giao kho |
| D1 | Từng kiện A1, B1, C1 được giao trong các lần giao riêng, có POD và thu đủ 200.000, 300.000, 400.000 | Tổng COD thực thu được chấp nhận 900.000; C2 chưa nhận và đã hủy không tạo khoản thu |
| Kỳ nộp D1 | Quỹ xác nhận nhận 890.000 cho ba khoản thu trên | Mở chênh nộp 10.000, không sửa kết quả giao hoặc ghi “lấy thất bại” để cân tiền |

Tại **10:40**, máy chủ chưa có đủ bằng chứng để kết luận C đã nhận hay chưa nhận. Đúng là phải chờ đối chiếu hiện trường, không đúng nếu khẳng định “C1 chưa hề được lấy”. Tại **11:05**, đã có căn cứ chấp nhận nhận C1 từ 10:30; bản báo cáo tại mốc cũ cần giữ dấu vết, còn báo cáo hồi cứu phải ghi rõ đã dùng bằng chứng đến sau.

Thông tin A phản hồi không tự làm lịch 13:15–13:45 thành cam kết trước khi điều phối chấp thuận. Thông tin cổng B V2 cũng không chứng minh B1 đã nhận; chỉ biên bản 14:10 mới chốt nhận giữ. Ba lớp **chỉ dẫn đúng**, **công việc được phân công** và **hàng đã bàn giao** phải được theo dõi riêng.

### 7.3. Sản phẩm đầu ra: bảng kết quả và hồ sơ còn mở

| Phạm vi | Kết quả cuối công đoạn lấy | Căn cứ | Việc không được tự đóng cùng |
| --- | --- | --- | --- |
| A1 | Đã nhận ở `LL-A-02` | Biên bản 13:30 | Lịch sử A-01 chưa nhận và nguyên nhân cần cải tiến |
| B1 | Đã nhận ở `LL-B-02`, chỉ dẫn V2 | Biên bản cổng hàng 14:10 | Hồ sơ sửa dữ liệu địa chỉ phải giữ quan hệ V1–V2 |
| C1 | Đã nhận 10:30 trong `LL-C-01` | `BG-C-01`, xác minh hiện trường và bản đồng bộ | Đề nghị hủy 10:35 không xóa lần nhận hoặc nghĩa vụ sau nhận |
| C2 | Chưa nhận; đã chấp thuận hủy phần này 10:50 | Xác nhận hai bên và quyết định theo quyền | Không đưa vào hàng thất lạc trong mạng hoặc COD thiếu nộp |
| Ba vận đơn | A, B nhận đủ phạm vi hiện hữu; C có kết quả một kiện nhận/một kiện hủy trước nhận | Tổng hợp theo từng kiện | Trạng thái vận chuyển, POD và tiền ở công đoạn sau |
| Tiền kỳ D1 | 900.000 thực thu, 890.000 nộp quỹ, chênh 10.000 | Ba khoản thu và bảng kê cùng kỳ | Không suy tiền đã được chuyển cho chủ hàng |

Phép đối chiếu hàng: **4 kiện dự kiến = 3 kiện đã nhận + 1 kiện hủy trước nhận**. Phép đối chiếu COD kế hoạch: **1.150.000 = 900.000 thuộc phần sau đó giao/thu + 250.000 của C2 đã hủy trước nhận**. Khoản 250.000 chưa từng thu không phải tiền nhân viên còn nợ; khoản thiếu nộp là **900.000 − 890.000 = 10.000 đồng**. Hai loại sai lệch không được cộng thành 260.000 đồng.

Những lựa chọn thiết kế quan trọng:

1. **Lý do ban đầu là dữ kiện có thể bổ sung:** A có đủ căn cứ chưa gặp người bàn giao; B chưa xác định đúng điểm tiếp cận. Dùng cùng một nhãn “khách vắng” sẽ che mất việc cần sửa chỉ dẫn V1 của B.
2. **Lần đến và yêu cầu có vòng đời khác nhau:** kết thúc A-01/B-01 giải phóng công việc của nhân viên, nhưng chăm sóc khách/điều phối vẫn sở hữu việc hẹn lại. A-02/B-02 là nhiệm vụ mới có liên kết, không phải bản gửi lại của lần trước.
3. **Chấp thuận hủy theo phạm vi đã biết:** C1 đã thực nhận; quyền hủy phần chưa nhận chỉ tác động C2. Đề nghị hủy toàn bộ được giữ như lịch sử đầu vào, không biến thành kết quả cuối sai phạm vi.
4. **Bằng chứng muộn không tạo thêm hàng:** `BG-C-01` được xử lý một lần; thời điểm đồng bộ không làm lần lấy xảy ra sau quyết định hủy hoặc tăng số kiện từ ba lên bốn.
5. **Giao và thu tiền nằm ở lớp sau:** POD D1 không chứng minh ai đã nhận C1 tại điểm lấy nếu thiếu liên kết bàn giao. Ngược lại, biên bản lấy hàng không chứng minh đã thu COD; cần đủ chuỗi đến lần giao và bảng kê.

**Nhánh độc lập để xem xét:** nếu sau khi B-02 đã nhận B1 mới có thông tin khách muốn đổi điểm giao, xử lý thành thay chỉ dẫn cho hàng đang nằm trong mạng. Không ghi lại B-02 là “không liên hệ được” hoặc tạo thêm B1 ở yêu cầu mới. Nếu chưa xác định được bên nào đang giữ B1 vì bằng chứng mâu thuẫn, mở xác minh nhận giữ và chặn phân công có thể gây nhận kép; không tự kết luận mất hàng chỉ do thiếu một lần quét.

## 8. Quét trùng, dữ liệu sai thứ tự và thay đổi khi mất kết nối

Một thao tác gửi lại không phải một lượt đến mới. Ngược lại, nhân viên thật sự trở lại vào buổi chiều là một lượt mới dù cùng mã kiện và địa chỉ. Để phân biệt, cần ba danh tính: **nhiệm vụ/lượt thực hiện**, **sự kiện nghiệp vụ** và **bản truyền dữ liệu**.

- Cùng nhiệm vụ, cùng sự kiện, cùng nội dung: giữ dấu vết truyền lại nhưng không tăng số lượt, số kiện hay tiền.
- Cùng mã sự kiện nhưng nội dung khác: tạo xung đột cần xác minh; không tự chọn bản tới sau là đúng.
- Nhiệm vụ mới đã được chấp thuận, thực sự quay lại: ghi một lượt mới và liên kết lượt trước; không coi là trùng chỉ vì cùng vận đơn.
- Quan sát mới về cùng địa điểm: có thể bổ sung dữ kiện hoặc thay phân loại nguyên nhân, nhưng không tự sửa việc đã nhận hàng.

Nếu thiết bị dùng chỉ dẫn V1 trong lúc V2 đã phát hành, cần biết V2 đã được chuyển và nhân viên đã nhận chưa, có quyết định thu hồi công việc cũ hay chưa. “Hệ thống có V2” không đồng nghĩa nhân viên đã thực hiện theo V2. Với quyết định nhạy cảm như hủy, đổi điểm hoặc thu hồi nhiệm vụ, thiếu xác nhận hiện trường cần tạo trạng thái chờ đối chiếu và có người xử lý, không âm thầm coi đã áp dụng.

Việc chờ đối chiếu không có nghĩa phải đóng băng mọi kiện. Có thể cho phần đã xác nhận đi tiếp nếu chính sách cho phép và không phá phạm vi bằng chứng; phần bị tranh chấp giữ công việc riêng. Không được dùng một hồ sơ địa chỉ còn mở của B để chặn vô hạn A1 đã nhận đúng, hoặc dùng A1 đã giao để che B1 chưa biết vị trí.

Khi sửa sai, lưu quan hệ với bản ghi cũ, người có quyền, lý do và kết quả tính lại. Nếu một lần đến trước đây bị gán sai lý do khách vắng, cần xem lại các báo cáo tính lượt/phụ phí có dùng kết luận đó. Việc sửa báo cáo không tự tạo quyền hoàn tiền hay áp một phí mới; xử lý tài chính theo quy trình riêng đã được chấp thuận.

## 9. Thông báo và chuyển cấp phải kết thúc bằng một việc cụ thể

Thông báo tốt tách dữ kiện với đề nghị. Có thể dùng mẫu học tập: “Lượt LL-B-01 chưa nhận hàng do chưa xác minh được cổng bàn giao. Xin xác nhận cổng hàng, người giao hợp lệ và khoảng có thể bàn giao; sau đó điều phối sẽ xác nhận lịch mới.” Không viết “đã hẹn lấy 14:00” khi mới hỏi khách có thể giao lúc đó không.

| Người nhận việc | Đầu ra cần có | Khi chuyển cấp hoặc đóng |
| --- | --- | --- |
| Nhân viên hiện trường | Dữ kiện điểm/liên hệ, tập thực nhận, thời gian rời và việc cần hỗ trợ | Sau khi đã bàn giao phần còn lại, không còn mệnh lệnh chưa rõ |
| Điều phối | Quyết định chờ/rời/đổi người/đổi xe/lịch mới cùng tác động tuyến | Khi người tiếp nhận nhiệm vụ xác nhận đủ chỉ dẫn |
| Chăm sóc khách hoặc quản lý đầu mối | Xác minh địa chỉ, quyền bàn giao, giờ sẵn sàng và phản hồi khách | Không chỉ đánh dấu “đã gọi”; phải có câu trả lời hoặc hạn chuyển cấp |
| Bộ phận nhận kho | Xác nhận đúng tập kiện được bàn giao, tách thiếu/thừa | Không tự nhận đủ theo kế hoạch khi chưa đối chiếu hàng |
| Quản lý nghiệp vụ | Xử lý xung đột bằng chứng, khiếu nại tính lượt, việc không có phương án khả thi | Có quyết định theo quyền và chủ thực hiện việc theo sau |

Mỗi hồ sơ phải có hạn phù hợp tình huống, không để quá cửa sổ lấy rồi mới nhắc nhân viên quay lại. Nếu chưa có phản hồi khách trước hạn, chuyển đúng đầu mối và giữ tình trạng chưa có lịch mới; không tự hủy im lặng. Chỉ đóng hồ sơ ngoại lệ khi quyết định đã có bằng chứng thực hiện hoặc phần việc theo sau đã chuyển sang một công việc theo dõi khác được người nhận chấp nhận.

## 10. Tiêu chí nghiệm thu nghiệp vụ

Các điều kiện sau minh họa cách chuyển yêu cầu thành kết quả kiểm được. Doanh nghiệp cần chọn cấu hình cụ thể cho dịch vụ thay vì sao chép số phút chờ của ví dụ.

| Mã | Tình huống kiểm | Kết quả cần thấy |
| --- | --- | --- |
| AC-01 | Nhân viên ở địa chỉ chưa xác minh, đầu mối không bắt máy | Lý do là điểm/chỉ dẫn chưa đủ căn cứ; không tự tính khách vắng |
| AC-02 | Nhân viên đến trước giờ sẵn sàng đã chấp thuận | Lưu giờ đến thật; không tính lượt khách vắng chỉ dựa lần gọi sớm |
| AC-03 | Đúng điểm, trong cửa sổ, hết mốc liên hệ/chờ theo cấu hình | Kết thúc lượt chưa nhận, có chủ/hạn cho công việc hẹn lại |
| AC-04 | Khách đề nghị lịch chiều nhưng chưa được điều phối chấp thuận | Lưu đề nghị chờ; không hiển thị lịch chiều là đã xác nhận |
| AC-05 | Một trong hai kiện sẵn sàng và có phê duyệt nhận tách | Nhận đúng một mã, giữ phần còn lại và người đang giữ; không đóng toàn yêu cầu |
| AC-06 | Gửi lại cùng biên bản nhận sau mất mạng | Một lần nhận, một tập kiện; số bản truyền không làm tăng kết quả |
| AC-07 | Hủy toàn yêu cầu đến trước biên bản nhận ngoại tuyến | Chờ đối chiếu, không xóa lần nhận đã xảy ra; quyết định cuối đúng phạm vi |
| AC-08 | Nhân viên quay lại theo nhiệm vụ mới đã duyệt | Có lượt mới liên kết lượt cũ; không gộp thành bản tin trùng |
| AC-09 | Có người nghe máy nhưng không có quyền bàn giao/đổi địa chỉ | Yêu cầu xác minh quyền; không tự nhận hoặc đổi điểm |
| AC-10 | Một kiện đã nhận, kiện khác chưa nhận bị hủy | Kho chỉ nhận tập thực nhận; COD kế hoạch được phân tách, không tạo thiếu nộp giả |
| AC-11 | Có dấu hiệu không an toàn ở điểm lấy | Có quyết định dừng/rời và chuyển người có quyền, không ép đủ mốc chờ |
| AC-12 | POD/thu tiền ở công đoạn sau đã có nhưng quỹ thiếu nộp | Giữ kết quả hàng hợp lệ, mở chênh tiền riêng; không sửa lịch sử lấy để làm khớp |

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Không bắt máy là ghi người gửi vắng | Sai nguyên nhân, không sửa được địa chỉ/đầu mối | Lưu kết quả liên hệ riêng; chỉ kết luận theo điểm, khung giờ và bằng chứng |
| Lấy ghim bản đồ làm bằng chứng đã đến đúng cổng | Nhân viên quay lại nhiều lần ở cổng không nhận hàng | Xác minh điểm tiếp cận và phiên bản chỉ dẫn; giữ vị trí là dữ kiện hỗ trợ |
| Chờ không có hạn hoặc tự hứa giờ mới | Mất cửa sổ các điểm sau, phát sinh cam kết không khả thi | Có mốc rời, người duyệt và xác nhận lịch mới sau kiểm năng lực |
| Đóng lượt chưa nhận đồng nghĩa hủy cả đơn | Mất công việc hẹn lại và bỏ sót nhu cầu còn mở | Tách vòng đời lượt đến, yêu cầu và từng kiện; gán người/hạn cho phần còn lại |
| Nhận một kiện rồi quét vận đơn để coi đủ | Mất dấu kiện chưa vào mạng và phát sinh tranh chấp giữ hàng | Đối chiếu danh sách mã thực nhận, biên bản theo phạm vi và số kế hoạch còn lại |
| Hủy theo trạng thái máy chủ mà không đối chiếu hiện trường | Xóa nhận giữ ngoại tuyến hoặc điều người nhận kép | Có trạng thái chờ xác minh; kiểm sự việc đã xảy ra và hiệu lực chỉ dẫn |
| Đếm bản gửi lại như một lần lấy/giao mới | Báo cáo lượt và phí sai, có thể nhân đôi nghĩa vụ tiền | Tách mã nhiệm vụ, sự kiện và bản truyền; kiểm trùng theo đúng danh tính |
| Gộp COD chưa thu với tiền đã thu thiếu nộp | Báo thiếu tiền quá mức và làm sai trách nhiệm | Nối phần hàng–lần giao–khoản thu–bảng kê; chỉ đối chiếu tiền thuộc cùng kỳ/phạm vi |

## Bài thực hành

### Bài 1 — Cổng đóng có phải người gửi vắng?

Yêu cầu `YL-71` có cửa sổ 09:30–10:00, hàng sẵn sàng từ 09:30. Nhân viên đến ghim V1 lúc 09:15, đứng tại cổng hành chính đóng cửa, gọi đầu mối chính 09:17 không được. Lúc 09:22, người bảo vệ nói cổng hàng ở đường bên nhưng không biết số cổng; chưa xác minh được người có quyền giao hàng.

Hãy lập kết quả tại 09:23: điều đã biết, điều chưa biết, lý do chưa nhận, có đủ căn cứ tính người gửi vắng không và ai cần làm việc gì tiếp theo. Nêu hai điều kiện trước khi một lượt mới được chấp thuận.

### Bài 2 — Nhận một phần rồi yêu cầu hủy đến trước dữ liệu

`YL-82` gồm `K-82A` COD 300.000 và `K-82B` COD 200.000 đồng, cho phép nhận tách. Lúc 10:10, A được bàn giao hợp lệ; B chưa sẵn sàng. Biên bản A chưa tải lên do mất mạng. 10:15 máy chủ nhận đề nghị hủy cả yêu cầu. 10:20 điều phối chưa liên hệ được nhân viên; 10:40 nhận biên bản cùng xác nhận của người gửi về việc A đã giao và B còn ở cửa hàng. Người gửi chấp thuận chỉ hủy B, được điều phối duyệt lúc 10:45.

Lập bảng kết quả tại 10:20 và 10:45. Phân biệt trạng thái biết dữ liệu với nhận giữ thực tế; xác định phần còn được vận chuyển và khoản COD chưa được coi là thiếu nộp. Đề xuất ba điều kiện nghiệm thu chống nhận kép.

### Bài 3 — Hẹn lại và chênh COD là hai hồ sơ khác nhau

`YL-93` có ba kiện, COD lần lượt A 150.000, B 250.000, C 400.000 đồng. Lượt đầu không nhận do chưa tìm được cổng, không tính khách vắng. Lượt thứ hai được duyệt theo cổng V2, nhận A và B; C chưa được nhận và sau đó hủy hợp lệ. A/B được giao có POD, thu đủ; bảng kê quỹ nhận 390.000 đồng. Bản xác nhận nhận B được gửi lại hai lần.

Hãy tính số kiện thực nhận, số lượt đến thực tế, COD kế hoạch ban đầu, COD thực thu, phần chưa thu do hủy và tiền thiếu nộp. Viết một bảng kết quả tổng hợp không che mất lỗi chỉ dẫn V1; nêu công việc nào còn mở.

### Bài 4 — Đổi cổng và điều người khác khi nhận ngoại tuyến chưa được biết

Yêu cầu `YL-104` gồm `K-P` (COD 100.000 đồng) và `K-Q` (COD 200.000 đồng), cửa sổ lấy D0 14:00–14:30. Dịch vụ cho nhận tách; điều chuyển phần chưa nhận cần người cũ xác nhận kết thúc đúng phạm vi, điều phối duyệt và người mới chấp nhận. Không có quy tắc tự chuyển quyền chỉ vì mất liên lạc.

| Mốc D0 | Dữ kiện được đề bài xác nhận |
| --- | --- |
| 13:55 | M đến cổng V1 chưa đúng nơi bàn giao, gọi không được; chưa nhận kiện nào |
| 14:05 | Người gửi có quyền xác nhận cổng V2; điều phối duyệt chỉ dẫn, M xác nhận đã nhận V2 |
| 14:08 | Tại V2, M nhận P bằng biên bản hợp lệ; Q chưa sẵn sàng. Thiết bị M mất mạng, biên bản chưa lên máy chủ |
| 14:10 | Điều phối chỉ thấy nhiệm vụ chưa có kết quả, đề xuất giao N lấy cả P/Q; chưa có xác nhận dừng của M và N chưa nhận nhiệm vụ |
| 14:18 | Người gửi xác nhận P đã bàn giao cho M, Q còn tại cửa hàng; điều phối có bằng chứng đủ để chấp nhận nhận P từ 14:08 |
| 14:20 | M xác nhận kết quả nhận P, kết thúc phạm vi lấy còn lại Q và tiếp tục giữ P; chưa có bàn giao P cho N |
| 14:22–14:25 | Người gửi và điều phối chấp thuận cửa sổ khắc phục riêng cho Q là 14:25–14:45; điều phối duyệt chuyển chỉ Q, N chấp nhận nhiệm vụ theo V2 lúc 14:25 |
| 14:35 | N nhận Q hợp lệ tại V2; bản truyền của cùng biên bản Q được gửi lại lần nữa |

D1, hai kiện được giao có POD riêng và thực thu đủ 300.000 đồng; quỹ xác nhận 295.000 đồng thuộc đúng hai khoản thu. Nhân viên lấy không thu COD tại D0. Đây là một tình huống độc lập, không cộng vào ví dụ mục 7 hoặc các bài khác.

Nộp (a) bảng quyết định tại 14:10, 14:18, 14:25 và 14:35 gồm phạm vi được nhận tiếp, bên giữ đã xác nhận và việc còn mở; (b) kết quả đánh giá cửa sổ gốc so với mục tiêu khắc phục, cùng phép đối chiếu COD; (c) ba tiêu chí nghiệm thu để không điều nhận lại P, không tính bản gửi lại thành lượt mới và không xóa nguyên nhân sai cổng V1.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Cổng đóng:** chưa có căn cứ người gửi vắng vì chưa đúng thời gian sẵn sàng và chưa xác minh đúng điểm tiếp cận. Giữ dữ kiện cổng V1, lần gọi và lời báo bảo vệ như nguồn cần kiểm; không tự đổi địa chỉ theo lời chưa có quyền. Điều phối/chăm sóc khách xác minh cổng cùng đầu mối và xem còn khả thi trong cửa sổ hiện tại hay không. Chỉ tạo lượt mới khi có điểm/chỉ dẫn được chấp thuận và năng lực/lịch được xác nhận; trước đó cần quyết định số phận nhiệm vụ đang mở để tránh trùng. Bảng kết quả tại 09:23 có thể ghi:

   | Nội dung | Kết quả đủ căn cứ |
   | --- | --- |
   | Đã biết | Mới đến ghim V1 trước giờ sẵn sàng; cổng hành chính đóng, cuộc gọi chưa thành công |
   | Chưa biết | Cổng hàng chính xác, người có quyền giao và khả năng bàn giao trong cửa sổ |
   | Phân loại | Chỉ dẫn/tiếp cận chưa đủ căn cứ; chưa được tính người gửi vắng |
   | Việc tiếp theo | Chăm sóc khách xác minh với đầu mối được phép; điều phối kiểm khả thi và quyết định nhiệm vụ hiện tại trước khi tạo lượt mới |

2. **Bài 2 — Hủy đến trước dữ liệu nhận:** 10:20 phải chờ đối chiếu hủy/nhận, không khẳng định A chưa lấy chỉ vì máy chủ chưa có biên bản. 10:45 giữ nhận A từ 10:10 và quyết định hủy B chưa nhận. A tiếp tục dịch vụ theo căn cứ; 300.000 chỉ là kế hoạch cho đến khi có thu hợp lệ, 200.000 của B không phải tiền đã thu. Ba điều kiện có thể kiểm: gửi lại biên bản A không tăng kiện; không cấp lại cùng A cho nhiệm vụ mới khi đã nhận; kho nhận đúng A, không tự thêm B theo vận đơn. Kết quả tại hai mốc:

   | Mốc | Kết luận hàng và quyết định | COD |
   | --- | --- | --- |
   | 10:20 | Đề nghị hủy đang chờ đối chiếu hiện trường; chưa đủ dữ liệu được chấp nhận để nói A chưa nhận hoặc hủy xong toàn yêu cầu | Chưa có căn cứ ghi thực thu, không ghi thiếu nộp |
   | 10:45 | A được nhận giữ từ 10:10; B còn ở người gửi và được hủy trước nhận theo quyết định 10:45 | A 300.000 là kế hoạch cho giao tiếp theo; B 200.000 chưa từng thu, không thuộc khoản thiếu nộp |

   Cần phân biệt thực tế đã được đề cho biết với kết luận mà bộ phận điều phối có thể chấp nhận tại mốc dữ liệu. Báo cáo hồi cứu bổ sung nhận A phải giữ được việc tại 10:20 còn thiếu bằng chứng.

3. **Bài 3 — Kết quả hàng và tiền:** thực nhận 2 kiện, thực tế 2 lượt đến nhưng lượt đầu không tự tính khách vắng theo dữ kiện đề. COD kế hoạch 800.000, thực thu 400.000, C bị hủy trước nhận 400.000 chưa từng thu; thiếu nộp là 400.000 − 390.000 = 10.000. Bản gửi lại không tạo kiện hoặc tiền mới. Công đoạn lấy A/B có thể kết thúc; giữ hồ sơ sửa cổng V1–V2 và hồ sơ chênh nộp có người/hạn riêng. Không báo thiếu nộp 410.000 và không gọi C thất lạc trong mạng khi chưa có bằng chứng đã nhận. Bảng đầu ra phải nối được các lớp sau:

   | Phạm vi | Kết quả | Việc cần theo dõi |
   | --- | --- | --- |
   | Lấy hàng | Hai lượt đến thực tế; A/B đã nhận ở lượt hai, C hủy trước nhận | Giữ lý do lượt đầu chưa rõ cổng; không sửa thành khách vắng |
   | Hàng giao | A/B có POD hợp lệ, tương ứng 2 kiện | Không đưa C vào hàng mất trong mạng |
   | Tiền | 800.000 kế hoạch = 400.000 thực thu + 400.000 của phần hủy chưa thu; 400.000 − 390.000 = 10.000 thiếu nộp | Đầu mối đối soát xử lý chênh với hạn; không suy đã chuyển đủ cho chủ hàng |

4. **Bài 4 — Điều chuyển đúng phần chưa nhận:** không được kích hoạt N nhận cả P/Q tại 14:10 chỉ vì thiếu cập nhật. Các kết luận sau có căn cứ riêng:

   | Mốc | Phạm vi được nhận tiếp / bên giữ được xác nhận | Công việc còn mở |
   | --- | --- | --- |
   | 14:10 | Đề xuất chuyển chưa hiệu lực; trạng thái máy chủ chưa đủ căn cứ kết luận P/Q chưa được nhận. Theo thực tế đề bài, M đã giữ P, nhưng điều phối chưa biết chắc | Xác minh kết quả của M và người gửi, chặn cấp trùng; không xóa nhiệm vụ để phân lại |
   | 14:18 | Chấp nhận P đã ở M từ 14:08; Q còn người gửi. N chưa được phép nhận Q | M phải chốt kết quả và kết thúc phần việc Q; điều phối tìm phương án khả thi |
   | 14:25 | N nhận nhiệm vụ chỉ Q theo V2 và cửa sổ khắc phục đã duyệt; P vẫn ở M | Q chưa được N nhận giữ chỉ vì đã nhận nhiệm vụ; M vẫn cần bàn giao P theo luồng riêng |
   | 14:35 | P vẫn ở M theo bằng chứng gần nhất; Q chuyển từ người gửi sang N bằng biên bản thực nhận | Tiếp tục bàn giao vào mạng theo từng kiện; giữ hồ sơ sai cổng/chuyển nhiệm vụ và đánh giá hạn |

   P nhận 14:08 nằm trong cửa sổ gốc; Q nhận 14:35 **trễ mốc gốc 14:30 năm phút**, nhưng đạt mục tiêu khắc phục 14:25–14:45. Không đổi hạn gốc để xóa kết quả trễ; việc có loại trừ hay nghĩa vụ bồi hoàn/phụ phí không được suy thêm khi đề chưa quy định. Về tiền, D0 chưa thu COD; D1 thực thu 100.000 + 200.000 = 300.000, quỹ nhận 295.000, chênh nộp **5.000 đồng**. Khoản chênh không thay đổi nhận giữ hoặc POD hợp lệ và không cộng với ví dụ khác.

   Ba tiêu chí nghiệm thu: (i) sau khi P được xác nhận ở M, phân công N chỉ có Q và không làm mất trách nhiệm bàn giao P của M; (ii) gửi lại cùng biên bản Q giữ một kết quả nhận Q lúc 14:35, không tạo lượt đến/kiện mới; (iii) mở hồ sơ V2 và nhiệm vụ N vẫn truy được quan sát sai cổng V1, thời điểm duyệt, xác nhận M kết thúc phần Q và người nhận việc khắc phục. Giữ kết quả hạn gốc cùng mục tiêu khắc phục vì chúng trả lời hai câu hỏi khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một cuộc gọi không được trả lời chưa đủ để ghi “người gửi vắng mặt”?
2. Lượt đến điểm lấy khác lần giao người nhận ở đối tượng và bằng chứng nào?
3. Đã đóng lượt đến chưa nhận hàng thì ai còn sở hữu công việc hẹn lại?
4. Chỉ dẫn V2 đã có trên máy chủ nhưng thiết bị chưa nhận được: có được coi công việc đã áp dụng V2 không?
5. Nếu một vận đơn có một kiện nhận và một kiện hủy trước nhận, tổng hợp thế nào để không che phần đã vào mạng?
6. Tại sao bằng chứng nhận ngoại tuyến đến muộn có thể sửa kết luận hồi cứu mà không được xóa báo cáo tại mốc dữ liệu cũ?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Cuộc gọi chỉ chứng minh kết quả liên hệ với một đầu mối/phiên bản tại một thời điểm. Cần kiểm đúng điểm, cửa sổ lấy, người có quyền và các bước theo cấu hình; nếu chưa đúng cổng hoặc tới sớm, kết luận khách vắng là vượt căn cứ.
2. Lượt đến xử lý phạm vi nhận hàng từ người gửi; lần giao xử lý giao cho người nhận ở công đoạn sau. Biên bản thực nhận chốt nhận giữ tại điểm lấy, còn POD chốt kết quả giao đúng phạm vi; quét nhãn tại lấy không tự tăng số lần giao.
3. Điều phối hoặc đầu mối được giao rõ ràng phải nhận công việc tiếp nối với hạn và đầu ra. Đóng lượt hiện trường giải phóng nhân viên, không tự hủy nhu cầu hoặc xóa trách nhiệm xác minh/hẹn lại.
4. Không. Phải kiểm hiệu lực, việc chuyển và xác nhận chỉ dẫn cùng quyết định dừng/phạm vi công việc cũ. Có V2 trên máy chủ không chứng minh người ngoài hiện trường đã thay hành động; thiếu căn cứ thì chờ đối chiếu và kiểm soát nhận kép.
5. Giữ riêng kết quả theo từng kiện: kiện nhận có bên giữ và luồng tiếp theo; kiện hủy trước nhận vẫn có lịch sử hủy nhưng không nằm trong hàng đã bàn giao kho. Không ghi toàn vận đơn chưa nhận hoặc hủy hết, và không coi COD chưa thu của phần hủy là thiếu nộp.
6. Mốc báo cáo cũ phản ánh điều hệ thống có thể chấp nhận lúc đó; hồi cứu dùng thêm bằng chứng đến sau để tái dựng sự việc. Cần giữ cả nguồn, thời điểm và quan hệ hiệu chỉnh để giải thích thay đổi, tránh biến đồng bộ muộn thành một lần nhận mới hoặc che quyết định trước đây.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết quả chưa nhận gắn đúng yêu cầu, lần đến, phiên bản chỉ dẫn và tập kiện bị ảnh hưởng.
- [ ] Lý do vắng, khó định vị, không tiếp cận hoặc không liên hệ được dựa trên dữ kiện riêng; không suy động cơ người gửi.
- [ ] Kiểm đúng cổng, giờ sẵn sàng/cửa sổ và vai trò người bàn giao trước khi tính lượt theo cấu hình.
- [ ] Mỗi quyết định chờ/rời có giới hạn, người duyệt và kiểm tác động tới công việc tiếp theo; điểm không an toàn có đường dừng riêng.
- [ ] Lịch hẹn mới chỉ hiện là đã xác nhận sau khi hai phía có thẩm quyền chấp thuận và người thực hiện nhận chỉ dẫn.
- [ ] Biên bản nhận tách giữ đúng tập thực nhận; phần chưa nhận có nơi giữ, chủ việc, hạn và quyết định tiếp nối.
- [ ] Đổi người hoặc hủy trong lúc mất liên lạc phải đối chiếu hiện trường; không cấp lại kiện đã có căn cứ nhận giữ.
- [ ] Bản gửi lại và sự kiện đến muộn không tăng lượt, kiện hay COD; xung đột cùng mã có hồ sơ xác minh.
- [ ] Tổng hợp hàng/tiền bảo toàn phạm vi và kỳ đối chiếu, tách phần hủy chưa thu khỏi thực thu thiếu nộp.
- [ ] Hiệu chỉnh giữ lịch sử điểm/liên hệ cũ, căn cứ mới và báo cáo bị ảnh hưởng; mỗi hồ sơ đóng có kết quả hoặc việc tiếp nối được chấp nhận.

## 11. Ghi nhớ khi mô tả ngoại lệ điểm lấy

Điều quan trọng không phải chọn nhanh một mã thất bại, mà là giữ được **đúng điểm, đúng thời gian, đúng người có quyền và đúng phạm vi hàng**. Hãy mô tả điều đã quan sát trước, xác minh nguyên nhân sau, rồi chọn chờ, hẹn lại, nhận tách hoặc kết thúc theo quyền.

Một lần đến kết thúc phải giải phóng được công việc hiện trường nhưng không làm mất nhu cầu còn mở. Khi có dữ liệu đến muộn, lời báo trùng hoặc chỉ dẫn thay đổi, quyết định phải nối được với sự việc và bên đang giữ kiện. Kết quả nhận hàng, kết quả giao và dòng COD luôn liên quan nhưng không được thay thế cho nhau.

## Tài liệu tham khảo

1. [UPS — Schedule a Parcel Collection, Vietnam](https://wwwapps.ups.com/apps/pickup/request?loc=en_VN): đối chiếu cách tách địa chỉ, đầu mối, thời điểm hàng sẵn sàng, giới hạn tiếp cận và chỉ dẫn lấy hàng. Điều kiện của biểu mẫu thuộc dịch vụ UPS, không phải mức chờ hay số lượt mặc định cho tình huống giả định trong bài.
2. [DHL Express — Hướng dẫn đặt yêu cầu nhận hàng trên MyDHL+](https://mydhl.express.dhl/content/dam/downloads/vn/vi/mydhl-guides/schedule_pickup_step_by_step_guide_vn_vi.pdf.coredownload.pdf): tham khảo các bước xác định địa chỉ/vị trí lấy, ngày giờ và xác nhận yêu cầu; không dùng xác nhận lịch để suy rằng kiện đã được bàn giao.
3. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tra cứu mô hình dữ liệu sự kiện và phân biệt `eventTime` với `recordTime` khi mô tả sự việc xảy ra trước lúc dữ liệu được ghi nhận. Chuẩn không thay thế quy tắc tính lượt lấy, thẩm quyền hủy hay cấu hình COD của doanh nghiệp.
