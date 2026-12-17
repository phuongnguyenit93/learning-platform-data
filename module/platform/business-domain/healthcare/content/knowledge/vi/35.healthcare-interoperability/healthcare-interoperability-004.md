# Tham chiếu ServiceRequest và DiagnosticReport để tách yêu cầu với kết quả

> **Trọng tâm:** Yêu cầu và báo cáo có căn tính riêng, có thể liên hệ với nhau và cần được truy vết riêng. Quan hệ tham chiếu giúp giải thích sự liên quan, không tự chứng minh quyền truy cập, tính đúng đắn chuyên môn hay trách nhiệm chi trả.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại một chứng từ thuộc lớp yêu cầu hay lớp báo cáo bằng mục đích nghiệp vụ, thay vì tên màn hình.
- Giải thích vì sao tham chiếu không làm hai đối tượng trở thành một đối tượng.
- Phân biệt việc sửa liên hệ hành chính với thay đổi phiên bản chứng từ.
- Đọc một chuỗi thay đổi mà vẫn giữ được căn cứ ban đầu và phiên bản từng được sử dụng.
- Nêu những điều chưa thể kết luận về quyền truy cập và trách nhiệm tài chính chỉ từ quan hệ yêu cầu với báo cáo.

## Phạm vi bài học

Trong phân tích liên thông dữ liệu y tế, một câu hỏi dễ bị bỏ qua là: chứng từ bên nhận đang quản lý ghi nhận **điều đã được yêu cầu**, hay là **báo cáo gắn với yêu cầu ấy**? Nếu gộp hai lớp vào một bản ghi, hệ thống có thể làm mất căn cứ ban đầu, nhầm bản cũ với bản mới hoặc suy diễn sai nghĩa vụ thanh toán.

Bài này dùng **HL7 FHIR R4, phiên bản công bố 4.0.1**, chỉ để làm rõ ranh giới khái niệm giữa `ServiceRequest` và `DiagnosticReport`. Đây là mốc tham chiếu cố định cho bài học, không phải khẳng định R4 là bản mới nhất. Không trộn cách diễn giải từ các bản phát hành khác vào cùng một thỏa thuận. [Tài liệu quản lý phiên bản FHIR R4](https://hl7.org/fhir/R4/versions.html).

Ở đây, “quản lý báo cáo” chỉ là góc nhìn hành chính đối với chứng từ: nhận diện, liên hệ, phiên bản, quyền xem và dấu vết thay đổi. `DiagnosticReport` có phạm vi chuyên biệt trong chuẩn FHIR; không phải tài nguyên chung cho mọi báo cáo hành chính. Bài không trình bày nội dung bên trong báo cáo, dữ kiện chuyên môn, hướng dẫn chẩn đoán hoặc điều trị.

Mọi mã bên dưới đều là nhãn lớp học vô nghĩa, chẳng hạn `m7q@v1`. Chúng không chứa thông tin người thật, không phải mã FHIR, địa chỉ tài nguyên hay mẫu trao đổi có thể triển khai. Hậu tố phiên bản chỉ để đọc tình huống trên giấy. Các bảng và sơ đồ là mô hình phân tích nghiệp vụ, không phải cấu trúc dữ liệu hoặc đặc tả kỹ thuật.

## 1. Nghĩa khái niệm từ FHIR và lựa chọn của bài học

### 1.1. ServiceRequest: lớp yêu cầu

Theo phần Scope and Usage của FHIR R4, `ServiceRequest` thuộc nhóm tài nguyên yêu cầu. Ở mức khái niệm, nó ghi nhận một yêu cầu dịch vụ. Vì thế, sự hiện diện của yêu cầu không phải bằng chứng rằng đã có báo cáo tương ứng. [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html).

Khi BA đọc một chứng từ ở lớp này, câu hỏi trọng tâm là: **“Yêu cầu nào đang được nói tới?”** Không lấy tên người hiển thị, vị trí dòng trên màn hình hoặc một bản báo cáo đến sau làm căn tính của yêu cầu.

Trong phạm vi bài, ta chỉ phân tích căn cứ yêu cầu như một đối tượng độc lập. Không mô tả dịch vụ cụ thể, thao tác thực hiện hay điều kiện quyết định hoạt động chuyên môn.

### 1.2. DiagnosticReport: lớp báo cáo

FHIR R4 phân biệt `DiagnosticReport` với lớp yêu cầu; tài liệu mô tả nó thuộc nhóm tài nguyên sự kiện và cho phép liên hệ với yêu cầu liên quan. Bài chỉ sử dụng sự phân biệt này để học cách quản lý chứng từ báo cáo, không mở nội dung chuyên môn của báo cáo. [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html).

Câu hỏi của BA ở lớp này là: **“Đang nói tới báo cáo nào, bản nào và liên quan đến yêu cầu nào?”** Việc có một báo cáo không cho phép đổi căn tính của yêu cầu sang căn tính của báo cáo.

Trong tiêu đề bài, từ “kết quả” chỉ phía báo cáo đối lập với phía yêu cầu. Người học không được hiểu rằng bài mô hình hóa nội dung kết quả hoặc rằng mọi tài liệu trả về đều phù hợp với `DiagnosticReport`.

### 1.3. Tách phần chuẩn khỏi phần quy ước

| Điều đang nói | Căn cứ hoặc tính chất |
| --- | --- |
| ServiceRequest thuộc lớp yêu cầu | Khái niệm tham chiếu từ FHIR R4 |
| DiagnosticReport thuộc lớp báo cáo, có thể liên quan đến yêu cầu | Khái niệm tham chiếu từ FHIR R4 |
| Mã có dạng `m7q@v1` trong bài | Quy ước lớp học, không phải cú pháp FHIR |
| Bản cũ được giữ để đối chiếu, thay đổi liên hệ cần phê duyệt | Quy tắc quản trị giả lập do tình huống đặt ra |
| Người dùng nào được nhìn thấy từng lớp chứng từ | Quyết định phân quyền của tình huống, không do một tham chiếu tự cấp |
| Mỗi bên chịu khoản nào | Thỏa thuận hành chính độc lập, không suy ra từ tên tài nguyên |

Không được viện dẫn tài liệu FHIR để gán thẩm quyền cho quy tắc nội bộ chưa được cơ sở chấp thuận. Ngược lại, một quy ước lớp học cũng không được giới thiệu là ràng buộc sẵn có của chuẩn.

## 2. Giữ đúng ranh giới với hồ sơ, lịch hẹn và lượt khám

Nghiệp vụ y tế có nhiều lớp ngữ cảnh cùng xuất hiện trên màn hình. Để tránh nhầm, BA cần giữ riêng ý nghĩa của từng lớp ngay cả khi người dùng xem chúng ở cùng một nơi.

| Lớp khái niệm | Câu hỏi nghiệp vụ | Không được dùng thay cho |
| --- | --- | --- |
| Hồ sơ người bệnh | Chứng từ thuộc về hồ sơ nào trong phạm vi quản lý? | Lịch hẹn, lượt khám, yêu cầu hoặc báo cáo |
| Lịch hẹn | Cam kết sắp xếp lịch đang được quản lý là gì? | Bằng chứng đã có lượt khám hoặc đã có báo cáo |
| Lượt khám | Bối cảnh lượt tiếp nhận đang được đề cập là gì? | Căn tính của từng yêu cầu trong bối cảnh đó |
| Yêu cầu dịch vụ | Yêu cầu độc lập nào đang được viện dẫn? | Báo cáo liên quan |
| Báo cáo | Chứng từ báo cáo nào, phiên bản nào đang được quản lý? | Yêu cầu ban đầu hoặc nghĩa vụ tài chính |

Đây là cách phân ranh giới nghiệp vụ, không phải tuyên bố về ánh xạ tài nguyên FHIR cho toàn bộ các lớp trong bảng.

Ví dụ, hai lịch hẹn bị nghi trùng không đủ để kết luận hai yêu cầu là trùng. Việc một hồ sơ được hợp nhất theo quyết định quản trị cũng không tự cho phép hợp nhất các yêu cầu và báo cáo bên dưới. BA phải giữ lại căn cứ của từng quan hệ thay vì dùng một thao tác “gộp tất cả”.

## 3. Tham chiếu là quan hệ, không phải phép đồng nhất

Giả sử bảng giấy ghi nhận yêu cầu `m7q@v1` và báo cáo `p4x@v1`. Một ghi chú được duyệt xác nhận báo cáo liên quan đến yêu cầu đó. Ghi chú này trả lời được câu hỏi về mối liên hệ, nhưng không biến hai mã thành một mã.

```mermaid
flowchart LR
    A["Hồ sơ lớp học"] -. Ngữ cảnh quản lý .-> B["Yêu cầu"]
    A -. Ngữ cảnh quản lý .-> C["Báo cáo"]
    C -->|Liên hệ được xác nhận| B
    D["Dấu vết quản trị"] -. Ghi nhận căn cứ .-> B
    D -. Ghi nhận căn cứ .-> C
    E["Quyết định xác nhận liên hệ"] -->|Là căn cứ cho| D
    E -. Xác định yêu cầu liên quan .-> B
    E -. Xác định báo cáo liên quan .-> C
```

Sơ đồ chỉ diễn tả quan hệ trên giấy, không phải luồng thao tác chuyên môn hay giao thức trao đổi.

### Những suy luận cần tránh

- **Cùng hồ sơ nên cùng yêu cầu:** một hồ sơ có thể liên quan đến các chứng từ khác nhau; cần căn cứ nhận diện riêng.
- **Tên hiển thị giống nhau nên cùng báo cáo:** tên dễ thay đổi hoặc trùng; cần phân biệt căn tính và phiên bản.
- **Có quan hệ nên được xem toàn bộ:** quyền biết có một báo cáo không đồng nghĩa quyền xem nội dung báo cáo.
- **Có báo cáo nên yêu cầu không thể thay đổi về mặt quản trị:** vòng đời của hai đối tượng không được gộp chỉ vì có liên hệ.
- **Báo cáo mới nhất luôn là bản từng được người dùng xem:** phiên bản hiện được chọn và lịch sử phiên bản từng được dùng là hai câu hỏi khác nhau.

Tương tự, không mặc định quan hệ luôn có hình thức “một yêu cầu, một báo cáo” trong mọi hệ thống. Nếu tình huống lớp học giới hạn như vậy thì phải ghi rõ đó là giả định. Bài không đặc tả số lượng liên kết của tài nguyên FHIR.

## 4. Căn tính, phiên bản và liên hệ có lịch sử riêng

BA nên tách ba lớp câu hỏi sau trong biên bản phân tích:

**Căn tính đối tượng:** Chứng từ nào đang được nói tới? Nếu thay đổi tên hiển thị, đối tượng ấy có còn là đối tượng cũ không?

**Phiên bản đối tượng:** Bản nào của chứng từ đang được viện dẫn? Bản mới có thay thế vai trò hiển thị của bản cũ theo chính sách giả lập hay chỉ bổ sung một bản có quan hệ?

**Lịch sử liên hệ:** Ai đã xác nhận báo cáo này liên quan đến yêu cầu kia? Khi liên hệ được sửa, căn cứ trước đó còn truy lại được không?

Ví dụ, `p4x@v2` là phiên bản kế tiếp của báo cáo lớp học `p4x@v1` theo giả định đã công bố. Điều này khác với một báo cáo độc lập `t9n@v1`, dù tên hiển thị tình cờ giống nhau. Ký hiệu giống gốc mã chỉ có nghĩa vì tình huống đã định nghĩa; không dùng cách đọc này để suy đoán mã thật ở hệ thống ngoài.

Việc sửa một liên hệ hành chính cũng không tự tạo ra phiên bản mới của nội dung báo cáo. Tình huống cần nêu rõ thay đổi thuộc lớp nào, ai có quyền duyệt và dấu vết được lưu ở đâu trong hồ sơ quản trị. Bài không quy định cơ chế lưu trữ kỹ thuật.

### Thông tin quản trị cần giải thích được

Không cần mở nội dung chuyên môn, người rà soát vẫn phải trả lời được:

- Căn cứ nào xác lập liên hệ giữa hai chứng từ?
- Ai có trách nhiệm xác nhận hoặc bác bỏ liên hệ đó?
- Bản nào được dùng trong lần đối chiếu trước và bản nào đang được chọn hiện tại?
- Khi một liên hệ bị xác định là nhầm, lịch sử sửa đổi có giữ được lý do và phê duyệt không?
- Người dùng hạn chế quyền được thấy điều gì thay vì nhìn thấy toàn bộ tài liệu?

Các câu hỏi này tạo yêu cầu truy vết nghiệp vụ. Chúng không chỉ định trường dữ liệu, mẫu thông điệp hoặc giao diện triển khai.

## 5. Độc lập giữa tình trạng chứng từ và tình trạng trao đổi

Khi hệ thống nhận được thông báo về một báo cáo, có thể tồn tại nhiều nhận định khác nhau. BA cần viết chúng thành câu rõ nghĩa, thay vì một nhãn “xong” chung.

| Nhận định hành chính | Điều có thể biết trong bài | Điều chưa thể suy ra |
| --- | --- | --- |
| Đã ghi nhận một lần gửi | Có dấu vết trao đổi liên quan | Báo cáo đã được bên nhận nhìn thấy |
| Đã ghi nhận bên nhận nhận chứng từ | Có căn cứ nhận chứng từ theo thỏa thuận | Nội dung chuyên môn đúng hoặc đã được sử dụng |
| Chưa xác nhận được liên hệ với yêu cầu | Mối liên hệ cần người có thẩm quyền rà soát | Yêu cầu không tồn tại |
| Bản đang hiển thị đã đổi | Lựa chọn hiển thị được cập nhật | Bản trước được phép xóa khỏi lịch sử |
| Có phiên bản bổ sung | Cần phân biệt phiên bản khi đối chiếu | Mọi bên đều đã biết về thay đổi |

Các mô tả trong bảng là ngôn ngữ nghiệp vụ giả lập, không phải danh sách trạng thái chuẩn FHIR. Đặc biệt, không dùng việc “đã nhận” một chứng từ để kết luận về hoạt động chăm sóc hay ra quyết định chuyên môn. Bài chỉ bàn quản trị thông tin.

## 6. Sản phẩm mẫu: liên hệ nhầm và thay đổi phiên bản

### 6.1. Dữ kiện lớp học

Một cơ sở giả lập có sổ quản trị chứng từ liên thông. Không có người thật, nội dung chuyên môn, biểu giá hoặc khoản thanh toán thật trong sổ. Mục tiêu là đọc các quan hệ và quyết định hành chính.

| Đối tượng trên bảng giấy | Mã lớp học | Dữ kiện đã được cho |
| --- | --- | --- |
| Hồ sơ giả lập A | `z8k@v1` | Bối cảnh quản lý ban đầu |
| Hồ sơ giả lập B | `h3w@v1` | Đang được rà soát trùng với A; chưa có quyết định hợp nhất |
| Lịch hẹn giả lập | `f6c@v1` | Có ghi chú nghi trùng lịch; chưa có kết luận |
| Lượt khám giả lập | `n2r@v1` | Bối cảnh hành chính riêng, không thay mã yêu cầu |
| Yêu cầu thứ nhất | `m7q@v1` | Thuộc bối cảnh của hồ sơ A |
| Yêu cầu thứ hai | `b5j@v1` | Chưa có căn cứ cho rằng trùng yêu cầu thứ nhất |
| Báo cáo giả lập | `p4x@v1` | Chỉ xét vỏ quản lý chứng từ, không có nội dung chuyên môn |

Bộ phận quản trị phát hiện ghi chú cũ đang liên hệ `p4x@v1` với `b5j@v1`, trong khi hồ sơ phê duyệt của tình huống xác nhận liên hệ đúng là với `m7q@v1`. Sau đó, cơ quan phát hành giả lập cung cấp bản `p4x@v2` với thông báo thay thế phiên bản về mặt quản lý chứng từ. Không có dữ kiện về thay đổi nội dung bên trong.

Quy tắc giả lập: người quản trị được đề xuất sửa liên hệ; người phê duyệt độc lập xác nhận quyết định; bản cũ và căn cứ sửa được giữ cho đối chiếu. Nhân sự đối chiếu tài chính chỉ được xem thông tin liên hệ hành chính cần thiết, không có quyền đọc nội dung báo cáo.

### 6.2. Cách phân tích

**Giữ nguyên căn tính của các đối tượng.** Việc phát hiện liên hệ nhầm không làm `b5j@v1` trở thành `m7q@v1`. Báo cáo `p4x@v1` cũng không bị đổi thành yêu cầu. Ghi rõ đối tượng bị liên hệ nhầm và đối tượng được xác nhận đúng.

**Sửa quan hệ bằng quyết định có dấu vết.** Căn cứ của ghi chú cũ, đề xuất sửa và phê duyệt đều thuộc lịch sử quản trị. Không xóa ghi chú cũ để làm như chưa từng có liên hệ nhầm. Việc hiển thị quan hệ hiện hành cần tránh tạo ấn tượng rằng cả hai quan hệ đều đã được xác nhận đúng.

**Đọc phiên bản độc lập với sửa quan hệ.** `p4x@v2` được tình huống xác nhận là bản kế tiếp. Lần đối chiếu trước dùng `p4x@v1` vẫn phải được giải thích bằng chính bản ấy. Không thay toàn bộ lịch sử bằng `p4x@v2`, cũng không tự suy đoán nội dung thay đổi.

**Để riêng các nghi vấn khác.** Ghi chú trùng lịch và nghi vấn hồ sơ trùng không phải căn cứ để gộp yêu cầu hoặc bỏ qua bước phê duyệt sửa liên hệ. Chưa có quyết định hợp nhất thì vẫn giữ phân biệt hồ sơ A và B.

**Không diễn giải vượt dữ kiện.** Chưa có căn cứ về trách nhiệm chi trả hay hủy dịch vụ trong tình huống này. Báo cáo xuất hiện, liên hệ được sửa hoặc phiên bản được thay đều chưa đủ để kết luận người bệnh, bên bảo hiểm hay cơ sở phải chịu phần nào.

### 6.3. Điều kiện chấp nhận ở mức nghiệp vụ

Bản mô tả giải pháp được coi là đúng phạm vi khi người rà soát có thể chỉ ra quan hệ hiện hành đã được phê duyệt, giải thích liên hệ trước đó và phân biệt bản báo cáo đang được chọn với bản từng dùng để đối chiếu. Các yêu cầu vẫn có căn tính riêng; hồ sơ nghi trùng và lịch hẹn nghi trùng không bị gộp ngầm.

Nhân sự đối chiếu tài chính nhìn thấy đủ căn cứ hành chính được cấp quyền, nhưng không vì có liên hệ mà nhận thêm quyền đọc nội dung báo cáo. Nếu thiếu phê duyệt sửa quan hệ, mô tả phải thể hiện “chưa được xác nhận”, không tự chọn một quan hệ làm sự thật.

### 6.4. Biên bản phân tích mẫu đã hoàn chỉnh

Sản phẩm bàn giấy sau nối dữ kiện đầu vào với kết luận có căn cứ. Mỗi dòng là một nhận định để người rà soát kiểm chứng, không phải trường dữ liệu hay thông điệp trao đổi.

| Điểm đối chiếu | Kết luận trong biên bản mẫu | Căn cứ và giới hạn |
| --- | --- | --- |
| Lúc phát hiện liên hệ sai | Ghi chú cũ gắn `p4x@v1` với `b5j@v1`; ghi chú ấy được giữ trong lịch sử nhưng không còn được coi là liên hệ đúng sau quyết định sửa | Hồ sơ phê duyệt trong đề xác nhận liên hệ với `m7q@v1`; không xóa dấu vết nhầm |
| Sau phê duyệt sửa liên hệ | Liên hệ đã xác nhận của `p4x@v1` là với `m7q@v1`; `b5j@v1` vẫn là yêu cầu riêng | Người quản trị đề xuất, người phê duyệt độc lập xác nhận; sửa quan hệ không đổi căn tính chứng từ |
| Sau thông báo thay phiên bản | Bản đang được chọn là `p4x@v2`; lần đối chiếu trước vẫn chỉ rõ đã dùng `p4x@v1` | Thông báo chỉ xác nhận quan hệ phiên bản, không có dữ kiện về nội dung bên trong; liên hệ của bản mới cần căn cứ riêng nếu thông báo chưa nêu |
| Nghi vấn ở lớp ngữ cảnh | `z8k@v1`, `h3w@v1` vẫn phân biệt; ghi chú về `f6c@v1` không làm mất yêu cầu nào; `n2r@v1` vẫn là bối cảnh riêng | Chưa có quyết định hợp nhất hồ sơ hay kết luận về trùng lịch; không gộp ngầm |
| Phạm vi người đối chiếu | Chỉ xem căn cứ liên hệ hành chính đã được cấp cho nhiệm vụ, không đọc nội dung báo cáo | Quan hệ đúng không làm phát sinh quyền mới |
| Phần chi trả | Phần người bệnh, bảo hiểm và cơ sở chịu đều chưa xác định trong bài | Không có chính sách chi trả, quyết định hủy hoặc dữ kiện tiền để suy ra trách nhiệm |

**Ba lựa chọn thiết kế và lý do:**

1. **Tách căn tính khỏi liên hệ:** giữ hai yêu cầu `m7q@v1` và `b5j@v1` riêng để việc sửa nhầm không biến thành quyết định xóa hoặc gộp chứng từ.
2. **Tách lựa chọn hiện tại khỏi lịch sử:** ghi riêng bản đang chọn và bản từng viện dẫn để người rà soát giải thích được quyết định cũ mà không suy đoán nội dung báo cáo.
3. **Tách căn cứ liên hệ khỏi quyền và chi trả:** chỉ kết luận điều đã được phê duyệt; quyền xem và phần các bên chịu phải có căn cứ độc lập, tránh biến một quan hệ thành sự chấp thuận cho mọi mục đích.

Các tiêu chí chấp nhận dưới đây là câu kiểm tra nghiệp vụ cho biên bản mẫu, không phải ca kiểm thử hệ thống thật:

| Mã | Cho trước (Given) | Khi đối chiếu (When) | Kết luận phải thấy (Then) |
| --- | --- | --- | --- |
| AC1 | Ghi chú nhầm và phê duyệt sửa như đề đã cho | Người được phép rà soát liên hệ của `p4x@v1` | Nhận diện `m7q@v1` là liên hệ đúng sau phê duyệt, đồng thời giải thích được liên hệ cũ với `b5j@v1` |
| AC2 | Thông báo hợp lệ xác nhận `p4x@v2` là bản đang chọn | Rà soát một lần đối chiếu trước dùng `p4x@v1` | Không thay bản đã viện dẫn bằng bản mới; không tự sao kết luận về liên hệ sang bản mới nếu thiếu căn cứ |
| AC3 | Nhân sự đối chiếu chỉ có quyền xem căn cứ hành chính | Rà soát biên bản sau khi sửa liên hệ | Phạm vi quyền không được mở rộng; phần các bên chịu vẫn chưa xác định |
| AC4 | Nhánh độc lập: mới có đề xuất sửa, chưa có phê duyệt | Người rà soát hỏi liên hệ nào đã được xác nhận đúng | Ghi rõ đề xuất chưa được xác nhận; không nâng đề xuất thành quan hệ đúng và không xóa ghi chú trước |

**Nhánh ngoại lệ khi chưa đủ căn cứ:** AC4 không diễn ra đồng thời với kết luận sau phê duyệt ở AC1. Nó kiểm tra biên của quy tắc: nếu bỏ dữ kiện phê duyệt khỏi đầu vào, biên bản phải dừng ở mức nghi vấn và giữ các đối tượng tách biệt. Tương tự, thông báo có bản mới không tự xác nhận mọi quan hệ của bản đó.

## 7. Các nhánh ngoại lệ cần giữ riêng

### Đặt trùng lịch

Phát hiện trùng lịch thuộc lớp quản lý lịch hẹn. Nó có thể làm phát sinh yêu cầu rà soát các chứng từ liên quan, nhưng không tự chứng minh một yêu cầu dịch vụ hoặc báo cáo là thừa. Câu hỏi của bài vẫn là: chứng từ nào, bản nào và quan hệ nào đã được xác nhận?

### Hồ sơ người bệnh bị nghi trùng

Trong mô hình giả lập, chỉ quyết định hợp nhất được người có thẩm quyền phê duyệt mới thay đổi quan hệ quản trị hồ sơ. Quyết định ấy cần bảo toàn khả năng truy nguyên các chứng từ gắn với từng hồ sơ cũ. Không đổi mã yêu cầu và mã báo cáo thành mã hồ sơ chung; không xóa các phiên bản trước để đơn giản hóa màn hình.

### Hủy dịch vụ sau khi đã thu tiền

Nếu một tình huống độc lập bổ sung sự kiện hành chính “hủy dịch vụ đã thu tiền”, cần tách quyết định hủy, căn cứ hoàn tiền và trách nhiệm của các bên khỏi việc quản lý báo cáo. Việc còn lưu chứng từ báo cáo không tự quyết định có hoàn tiền hay không. Việc được hoàn tiền cũng không phải lý do xóa chứng từ khỏi lịch sử.

Phần người bệnh chịu, phần bên bảo hiểm chịu và phần cơ sở chịu phải được đối chiếu theo chính sách giả lập đã được phê duyệt. Nếu chưa có căn cứ thì ghi “chưa xác định”; không tự chia khoản, tính quyền lợi hay đưa ra tư vấn tài chính. Bài này không có dữ kiện để tính tiền.

### Có phiên bản điều chỉnh của báo cáo

Chỉ xét căn tính, thứ tự phiên bản theo thông báo hợp lệ và dấu vết quản trị. Phân biệt “bản đang hiển thị” với “bản từng được viện dẫn”. Không suy đoán thay đổi bên trong, không dùng sự thay phiên bản để đưa ra nhận định chuyên môn.

## 8. Quyền truy cập theo mục đích quản lý

Có quan hệ với một đối tượng không đồng nghĩa được đọc toàn bộ đối tượng ấy. Trong mô hình lớp học, cần phân biệt quyền biết chứng từ tồn tại, quyền xem căn cứ hành chính, quyền đọc nội dung và quyền phê duyệt thay đổi quan hệ.

| Vai trò giả lập | Phạm vi được giả định | Giới hạn cần giữ |
| --- | --- | --- |
| Nhân sự quản lý lịch | Thông tin lịch trong nhiệm vụ được giao | Không suy từ lịch để sửa liên hệ báo cáo |
| Nhân sự quản trị hồ sơ | Căn cứ hành chính của hồ sơ và đề xuất điều chỉnh | Không tự phê duyệt đề xuất của mình |
| Người phê duyệt quản trị | Căn cứ cần thiết để quyết định thay đổi liên hệ | Không mặc định có quyền sửa nội dung báo cáo |
| Nhân sự đối chiếu tài chính | Căn cứ hành chính đã được cấp cho việc đối chiếu | Không mở rộng sang nội dung báo cáo |
| Người rà soát dấu vết | Lịch sử thay đổi trong phạm vi được phân công | Không dùng quyền rà soát để sửa lịch sử |

Đây là giả định phân quyền phục vụ bài học, không phải chính sách pháp lý hoặc phân quyền mặc định do FHIR quy định. Khi trình bày yêu cầu cho cơ sở, BA phải xin xác nhận từng phạm vi, không dùng bảng này thay cho chính sách đã ban hành.

Nếu quyền xem bị thu hồi, mô tả cần tách việc không còn được truy cập khỏi việc xóa dấu vết từng được cấp quyền. Một quan hệ vẫn có thể cần được bảo toàn cho rà soát được phép, dù người dùng thông thường không còn xem được chứng từ liên quan.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả quản trị | Cách sửa cụ thể ở mức khái niệm |
| --- | --- | --- |
| Dùng một mã chung cho yêu cầu và báo cáo | Không biết đang sửa lớp nào; một quan hệ bị diễn giải thành đồng nhất đối tượng | Sai: đổi `m7q@v1` thành `p4x@v1`. Đúng: giữ cả hai và mô tả quan hệ đã xác nhận giữa chúng |
| Gọi mọi chứng từ trả về là DiagnosticReport | Mở rộng sai phạm vi tài nguyên do phân loại theo chiều gửi nhận | Xác nhận mục đích và loại tài liệu; chỉ dùng tên DiagnosticReport trong phạm vi chuyên biệt đã nêu, không gán tên này cho mọi tài liệu hành chính |
| Lấy tên hiển thị để nhận diện | Dễ nhầm hai chứng từ độc lập có tên giống nhau | Hỏi căn cứ căn tính đã xác nhận; phân biệt `p4x@v1` và `t9n@v1` dù tên hiển thị trùng |
| Thay bản cũ trong mọi lần đối chiếu | Mất bối cảnh của quyết định trước, không còn biết bản nào thực sự được dùng | Giữ chỉ dẫn đến `p4x@v1` ở lần đối chiếu cũ, ghi riêng `p4x@v2` là bản hiện đang chọn theo thông báo |
| Sửa quan hệ mà không giữ căn cứ | Không giải thích được ai đề xuất, ai duyệt và vì sao thay đổi | Giữ ghi chú cũ với dấu hiệu đã được sửa, kèm lý do và phê duyệt độc lập; nếu thiếu phê duyệt thì ghi đề xuất chưa được xác nhận |
| Gộp hồ sơ kéo theo gộp mọi chứng từ | Mất ranh giới yêu cầu và báo cáo vì coi ngữ cảnh là căn tính | Đánh giá riêng từng loại quan hệ; nghi vấn giữa `z8k@v1` và `h3w@v1` không làm `b5j@v1` biến mất |
| Có liên hệ là được đọc toàn bộ | Mở rộng quyền ngoài nhiệm vụ do nhầm quyền biết quan hệ với quyền đọc nội dung | Ghi rõ nhân sự đối chiếu chỉ thấy căn cứ hành chính đã cấp; không bổ sung quyền đọc báo cáo từ quan hệ ấy |
| Có báo cáo là mặc định bên nào đó phải trả tiền | Không có căn cứ trách nhiệm tài chính, dễ biến dấu vết chứng từ thành quyết định chi trả | Tách phần người bệnh, bảo hiểm và cơ sở chịu; khi chưa có chính sách của tình huống thì ghi cả ba là chưa xác định, không tự chia khoản |
| Trộn tài liệu các bản FHIR | Người đọc tưởng các cách diễn giải thuộc cùng một mốc chuẩn | Ghi rõ R4 4.0.1 ở phạm vi và tài liệu tham khảo; đánh dấu quy tắc phê duyệt, giữ lịch sử là giả định của bài, không gán cho FHIR |

## Bài thực hành

Không sử dụng hệ thống thật hoặc bổ sung nội dung chuyên môn vào các bài tập sau. Bốn bài độc lập, không cộng dồn dữ kiện giữa các bài; mọi mã đều là nhãn bàn giấy vô nghĩa.

### Bài 1: nhận diện sai suy luận

Một nhóm đề xuất đổi mã yêu cầu `s8d@v1` thành mã báo cáo `q2h@v1` vì hai chứng từ đã được xác nhận liên quan. Hãy giải thích phần nào là quan hệ hợp lệ và phần nào làm mất ranh giới đối tượng. Viết lại quyết định bằng ngôn ngữ quản trị, không đưa ra cấu trúc dữ liệu.

**Đầu ra:** một câu bác bỏ phép đồng nhất và một câu quyết định giữ đúng hai căn tính.

### Bài 2: phiên bản và lịch sử

Báo cáo `r6y@v1` từng được viện dẫn trong một lần đối chiếu hành chính. Sau đó, thông báo giả lập được phê duyệt xác nhận `r6y@v2` là bản kế tiếp đang được chọn để hiển thị. Có người đề nghị thay mọi dấu vết cũ bằng bản mới. Hãy nêu điều cần giữ và điều chưa thể kết luận về nội dung báo cáo.

**Đầu ra:** ba nhận định tách bản đã dùng, bản hiện đang chọn và giới hạn của dữ kiện được cho.

### Bài 3: quyền và tài chính

Nhân sự đối chiếu được biết báo cáo `u4b@v1` liên quan đến yêu cầu `k9e@v1`. Không có chính sách chi trả hoặc quyền đọc nội dung trong đề. Hãy chỉ ra những kết luận không được đưa ra và thông tin hành chính cần xin xác nhận thêm.

**Đầu ra:** bảng hai cột “chưa thể kết luận” và “căn cứ cần xác nhận”, có ít nhất một dòng về quyền và một dòng về phần các bên chịu; không tính tiền hoặc mở nội dung báo cáo.

### Bài 4: thiết kế biên bản khi căn cứ chưa đủ

Hai hồ sơ giả lập `a6t@v1` và `c8n@v1` bị nghi trùng; lịch hẹn `e5g@v1` cũng có ghi chú nghi trùng. Yêu cầu `w3p@v1` và `j7c@v1` vẫn là hai đối tượng riêng. Ghi chú cũ liên hệ báo cáo `d2f@v1` với `j7c@v1`; một đề xuất muốn chuyển liên hệ sang `w3p@v1` nhưng chưa có phê duyệt. Thông báo bàn giấy chỉ xác nhận `d2f@v2` là phiên bản kế tiếp, không nói bản nào đang được chọn và không xác nhận liên hệ của bản mới. Người rà soát được đọc lịch sử quản trị nhưng không được sửa lịch sử.

**Đầu ra:** viết bốn tiêu chí chấp nhận dạng Cho trước–Khi–Thì, lần lượt kiểm tra: liên hệ chưa được phê duyệt; bảo toàn các đối tượng nghi trùng; điều chưa biết về bản mới; giới hạn quyền của người rà soát. Không bổ sung quyết định chuyên môn hoặc chính sách chi trả.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

1. **Bài 1:** Không đổi `s8d@v1` thành `q2h@v1`, vì quan hệ không làm hai chứng từ có chung căn tính. Quyết định đúng là: “Xác nhận báo cáo `q2h@v1` liên quan đến yêu cầu `s8d@v1`; tiếp tục nhận diện chúng như hai đối tượng riêng.”
2. **Bài 2:** Lần đối chiếu trước tiếp tục ghi đã viện dẫn `r6y@v1`. Bản hiện đang chọn là `r6y@v2` theo thông báo được duyệt, không phải lý do thay mọi dấu vết cũ. Chưa có dữ kiện để nhận định nội dung bên trong thay đổi thế nào; quan hệ phiên bản không cung cấp nội dung ấy.
3. **Bài 3:** Hai dòng đối chiếu tối thiểu như sau. Quan hệ giữa `u4b@v1` và `k9e@v1` chỉ hỗ trợ nhận diện sự liên quan, không xác lập quyền hay nghĩa vụ chi trả.

   | Chưa thể kết luận | Căn cứ cần xác nhận |
   | --- | --- |
   | Nhân sự đối chiếu được đọc nội dung báo cáo | Phạm vi quyền và mục đích đối chiếu đã được cấp, chỉ hỏi về căn cứ hành chính cần thiết |
   | Người bệnh, bảo hiểm hoặc cơ sở chịu khoản nào | Chính sách chi trả được phê duyệt cho tình huống; khi chưa có thì ghi phần từng bên chưa xác định |

4. **Bài 4:** Bốn tiêu chí mẫu:
   - Cho trước đề xuất chuyển từ `j7c@v1` sang `w3p@v1` chưa được duyệt, khi đọc biên bản, thì thấy đề xuất chưa được xác nhận và truy lại được ghi chú cũ; không trình bày một liên hệ mới đã được xác nhận đúng. Lý do: đề xuất chưa có giá trị như quyết định.
   - Cho trước các nghi vấn trùng hồ sơ và lịch hẹn, khi rà soát đối tượng liên quan, thì hai hồ sơ, lịch hẹn, hai yêu cầu và các bản báo cáo vẫn phân biệt. Lý do: nghi vấn không thay cho quyết định hợp nhất hoặc hủy bỏ.
   - Cho trước thông báo chỉ xác nhận `d2f@v2` kế tiếp `d2f@v1`, khi hỏi về bản đang chọn và liên hệ của bản mới, thì ghi chưa xác định ở cả hai điểm. Lý do: không thể bổ sung ý nghĩa mà thông báo chưa nêu; cũng không suy đoán nội dung bên trong.
   - Cho trước người rà soát chỉ được đọc lịch sử quản trị, khi kiểm tra dấu vết, thì họ xem trong phạm vi ấy và không sửa lịch sử. Lý do: quyền rà soát không phải quyền thay đổi hay phê duyệt.

</details>

## Câu hỏi tự kiểm tra

1. Sự hiện diện của một ServiceRequest có đủ chứng minh đã có báo cáo tương ứng không? Vì sao?
2. Vì sao không phân loại mọi chứng từ gửi về là DiagnosticReport?
3. Thay đổi tên hiển thị có đủ chứng minh hai chứng từ đã có chung căn tính không?
4. Tại sao cần tách tình trạng trao đổi chứng từ khỏi tình trạng quản trị của chính chứng từ?
5. Sửa một liên hệ hành chính có luôn đồng nghĩa với tạo phiên bản mới của nội dung báo cáo không?
6. Phiên bản R4 4.0.1 được dẫn trong bài và hậu tố `@v2` trên nhãn lớp học trả lời hai câu hỏi khác nhau như thế nào?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. **Không đủ.** ServiceRequest được dùng ở đây để phân biệt lớp yêu cầu; biết có yêu cầu chưa cung cấp căn cứ rằng đã có một báo cáo liên quan. Cần nhận diện và xác nhận quan hệ riêng khi có dữ kiện.
2. **Vì chiều gửi nhận không quyết định loại chứng từ.** DiagnosticReport có phạm vi chuyên biệt theo FHIR R4, không phải tên chung cho mọi tài liệu hành chính trả về. Cần xác nhận mục đích của chứng từ trước khi gọi tên tài nguyên.
3. **Không đủ.** Tên có thể đổi hoặc trùng; căn tính phải dựa trên căn cứ đã được tình huống xác nhận. Đổi nhãn không thay cho quyết định về căn tính hay quan hệ.
4. **Vì chúng diễn tả các sự việc khác nhau.** Ghi nhận lần gửi không chứng minh bên nhận đã thấy chứng từ; xác nhận nhận cũng không tự xác nhận liên hệ đúng, quyền đọc hoặc bản từng được dùng. Gộp thành một nhãn “xong” làm mất ranh giới cần đối chiếu.
5. **Không luôn đồng nghĩa.** Liên hệ và phiên bản đối tượng là hai lớp thay đổi riêng; tình huống phải nêu rõ thay đổi nào được xác nhận. Chỉ sửa ghi chú liên hệ không cho phép suy đoán có thay đổi nội dung báo cáo.
6. **R4 4.0.1 xác định bản phát hành của chuẩn được tra cứu; `@v2` chỉ là quy ước phiên bản chứng từ giả lập.** Một bên giúp thống nhất mốc diễn giải tài liệu, bên kia giúp đọc lịch sử trên giấy. Không dùng quy tắc quản lý bản chuẩn thay cho chính sách phiên bản của tình huống.

</details>

## Checklist trước khi xuất bản

- [ ] Giữ đúng mốc tham chiếu HL7 FHIR R4 4.0.1 và phân biệt phần chuẩn với quy tắc quản trị giả lập.
- [ ] Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, yêu cầu và báo cáo bằng ý nghĩa nghiệp vụ riêng.
- [ ] Mọi nhãn minh họa đều là nhãn vô nghĩa, không phải địa chỉ, cú pháp tham chiếu FHIR hoặc dữ liệu thật.
- [ ] Không có nội dung báo cáo, dữ kiện chuyên môn, hướng dẫn chẩn đoán hay điều trị; không có cấu trúc trao đổi triển khai.
- [ ] Sửa liên hệ vẫn giữ căn tính riêng của yêu cầu và báo cáo, không đổi mã bên này thành bên kia.
- [ ] Biên bản chỉ ra được căn cứ, người đề xuất, người phê duyệt và liên hệ trước khi sửa; thiếu phê duyệt phải ghi chưa xác nhận.
- [ ] Phân biệt bản đang được chọn với bản từng viện dẫn; không tự sao kết luận sang phiên bản chưa đủ căn cứ.
- [ ] Nghi vấn trùng lịch hoặc trùng hồ sơ không kéo theo gộp yêu cầu, báo cáo hay xóa lịch sử.
- [ ] Quyền biết quan hệ, quyền xem căn cứ hành chính và quyền sửa hoặc phê duyệt được xem xét riêng, không tự mở quyền đọc nội dung.
- [ ] Phần người bệnh, bảo hiểm và cơ sở chịu được ghi chưa xác định khi thiếu chính sách; không suy ra từ sự tồn tại của báo cáo.
- [ ] Bài thực hành và câu hỏi có đáp án khớp từng số, được ẩn trong thẻ chi tiết; sơ đồ diễn tả quan hệ, không phải thao tác chuyên môn.

## 9. Tóm tắt

`ServiceRequest` giúp định vị lớp yêu cầu; `DiagnosticReport` thuộc lớp báo cáo trong phạm vi chuyên biệt của FHIR. Ở góc nhìn quản trị chứng từ, BA cần giữ riêng căn tính, phiên bản và lịch sử quan hệ. Hồ sơ người bệnh, lịch hẹn và lượt khám cung cấp các lớp ngữ cảnh khác nhau, không thay thế căn tính của yêu cầu hay báo cáo.

Một quan hệ đã được xác nhận chỉ giải thích sự liên quan. Quyền xem, quyết định sửa liên hệ, việc hợp nhất hồ sơ và trách nhiệm tài chính đều cần căn cứ độc lập. Khi dữ kiện chưa đủ, thể hiện rõ điều chưa được xác nhận thay vì lấp chỗ trống bằng suy đoán.

## Tài liệu tham khảo

Các trang dưới đây được mở để đối chiếu cho bản học liệu này. Chỉ sử dụng phần khái niệm phù hợp với phạm vi bài; không sao chép cấu trúc tài nguyên hoặc ví dụ triển khai.

- [HL7 FHIR R4 4.0.1: ServiceRequest, Scope and Usage](https://hl7.org/fhir/R4/servicerequest.html): căn cứ phân biệt lớp yêu cầu.
- [HL7 FHIR R4 4.0.1: DiagnosticReport, Scope and Usage và Boundaries and Relationships](https://hl7.org/fhir/R4/diagnosticreport.html): căn cứ phân biệt lớp báo cáo và quan hệ với yêu cầu.
- [HL7 FHIR R4 4.0.1: Version Management Policy](https://hl7.org/fhir/R4/versions.html): căn cứ ghi rõ bản phát hành tham chiếu; không đồng nhất với phiên bản chứng từ lớp học.
