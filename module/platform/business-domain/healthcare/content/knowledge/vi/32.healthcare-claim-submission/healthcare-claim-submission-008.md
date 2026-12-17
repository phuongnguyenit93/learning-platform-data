# Gửi lại hồ sơ lỗi mà không tạo đề nghị thanh toán trùng

> **Trọng tâm bài học:** Kiểm soát một mục rà soát giả lập qua các bản sửa bằng mã mục ổn định, dòng nguồn gốc và phiên bản cụ thể, thay vì đếm số tệp hay số lần xuất hiện. **Nguyên tắc cốt lõi:** Chỉ bản được kiểm tra độc lập mới làm căn cứ nhận xét tiếp; bản cũ và sự kiện lặp vẫn được lưu để giải thích lịch sử, không sinh thêm mục.

## Mục tiêu học tập

- Phân biệt một mục rà soát, một phiên bản của mục và một lần ghi nhận sự kiện trong lịch sử qua kết quả kiểm đếm riêng từng loại.
- Giải thích vì sao chỉ đổi tên tệp không làm thay đổi bản chất của cùng một phạm vi rà soát.
- Phân loại bốn trường hợp: trùng phiên bản, phiên bản cũ, bản sửa hợp lệ và xung đột chưa rõ nguồn gốc.
- Lập bảng quyền của người soạn, người kiểm tra độc lập và người quản lý chứng cứ trong bài tập.
- Dùng các mã chứng cứ đã kiểm chứng để lập tiêu chí giữ chờ hoặc tiếp tục, không tự suy đoán nội dung y tế hay phần chi phí từng bên chịu.

> **Phạm vi bài học:** “Gửi lại” trong bài này chỉ có nghĩa là đưa **phiên bản mới của cùng một mục rà soát giả lập** trở lại danh sách nhận xét trong lớp học. Không có hồ sơ thật, bên bảo hiểm thật, kết nối hệ thống thật hay hành động nộp lại đề nghị thanh toán. Mọi chứng cứ là mã tham chiếu đóng, đã được giảng viên kiểm chứng trước; người học không mở, sửa hoặc tạo lại nội dung chứng cứ. Bài học chỉ phân tích kiểm soát trùng, quan hệ phiên bản, trách nhiệm và lịch sử xử lý nội bộ; không hướng dẫn chẩn đoán, điều trị, thực hiện thanh toán hoặc quyết định quyền lợi thực tế.

## 1. Vấn đề nghiệp vụ cần giải quyết

Trong chuỗi vận hành cơ sở y tế, hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả là những đối tượng khác nhau. Một nhận xét về hồ sơ thiếu nhất quán không chứng minh rằng đã xuất hiện một lượt khám mới hoặc một nghĩa vụ tài chính mới. Nếu người soạn sao chép mục bị yêu cầu bổ sung thành một mục độc lập, người rà soát có thể thấy hai việc tưởng như khác nhau, trong khi cả hai cùng bắt nguồn từ một phạm vi nghiệp vụ.

Ở chương Đề nghị thanh toán, điều cần phân tích ở bài này là: **sửa bản trình bày sai nhưng không nhân đôi đối tượng đang được theo dõi**. Ta thực hành bằng sổ mục rà soát lớp học, không bằng quy trình gửi hồ sơ đến một đơn vị bên ngoài.

Ví dụ, mục `MOCK-RV-008/v1` bị nhận xét vì sử dụng nhầm mã gói chứng cứ. Sau khi có xác nhận sửa lỗi nội bộ, bản `v2` phải giữ được quan hệ với `v1`. Một người khác nhìn thấy lại bản `v2` không có nghĩa là cần tạo mục thứ hai. Ngược lại, bản `v1` xuất hiện muộn cũng không được làm mất hiệu lực kết luận đang gắn với `v2`.

## 2. Bộ khái niệm phải tách riêng

### 2.1. Các đối tượng nguồn không đồng nghĩa với nhau

| Đối tượng giả lập | Ý nghĩa trong vận hành y tế | Không được suy diễn thành |
|---|---|---|
| Hồ sơ người bệnh `MOCK-P-A` | Danh tính hồ sơ trong tình huống đào tạo | Một lịch hẹn hoặc một quyền lợi được chấp nhận |
| Lịch hẹn `MOCK-A-A` | Dự kiến tiếp nhận tại một thời điểm của tình huống | Bằng chứng đã có lượt khám |
| Lượt khám `MOCK-E-A` | Đối tượng theo dõi một lần tiếp nhận thực tế trong kịch bản | Tất cả các lịch hẹn của người đó |
| Chỉ định `MOCK-O-A` | Đối tượng công việc dịch vụ của kịch bản | Kết quả hoặc xác nhận hoàn tất dịch vụ |
| Kết quả `MOCK-R-A` | Đối tượng có lịch sử phiên bản riêng | Bằng chứng tự động xác lập phần chi phí |
| Mục rà soát `MOCK-RV-008` | Đối tượng nội bộ dùng để học cách rà soát quan hệ và dấu vết | Đề nghị thanh toán thật hoặc quyết định của bên bảo hiểm |

Các mã chỉ là nhãn giả lập. Nội dung của hồ sơ, kết quả và chứng từ không nằm trong bài tập. Quan hệ giữa các đối tượng được giảng viên cung cấp dưới dạng chứng cứ đã kiểm chứng, không do người học suy đoán từ tên, tuổi hoặc nội dung chuyên môn.

### 2.2. Một mục, nhiều phiên bản, nhiều sự kiện

- **Mã mục**: danh tính ổn định của việc đang được rà soát, ví dụ `MOCK-RV-008`.
- **Dòng nguồn gốc (lineage)**: liên kết cho biết các phiên bản cùng thuộc một việc, ví dụ `MOCK-L-008`.
- **Phiên bản**: bản nội dung cụ thể đã được lưu để đối chiếu, ví dụ `v1` và `v2`. Phiên bản cũ được giữ lại, không bị viết lại thành bản mới.
- **Phiên bản trước**: bản mà một phiên bản sửa được tạo tiếp từ đó, được ghi rõ trong lịch sử của bài tập.
- **Phiên bản hiện hành**: bản đã được người có thẩm quyền của lớp xác nhận làm căn cứ cho lượt rà soát đang mở. Không mặc định là tệp được nhìn thấy sau cùng.
- **Sự kiện lịch sử**: một ghi nhận như phát hiện lỗi, hoàn tất bản sửa, kiểm tra trùng hoặc nhận xét phiên bản. Nhiều sự kiện có thể liên quan đến cùng một phiên bản.
- **Gói chứng cứ đóng**: một mã có chủ quản, phiên bản và nhãn hiệu lực đã được giảng viên xác nhận; không cung cấp nội dung chi tiết cho người học.

Việc phân biệt danh tính ổn định và phiên bản có cơ sở tham khảo từ mô hình tài nguyên của HL7 FHIR R4. Tuy nhiên, các mã và quy tắc của sổ lớp học ở đây là thiết kế minh họa, không phải quy định nộp hồ sơ của một cơ quan. Xem [HL7 FHIR R4: Resource](https://hl7.org/fhir/R4/resource.html).

## 3. Ranh giới của “không trùng”

### 3.1. Không trùng mục không có nghĩa là xóa dấu vết lặp

Có thể tồn tại đồng thời:

- Một mục nghiệp vụ giả lập duy nhất `MOCK-RV-008`.
- Hai phiên bản `v1`, `v2` thuộc dòng `MOCK-L-008`.
- Nhiều sự kiện nhận xét hoặc phát hiện một bản xuất hiện lặp.
- Một phiên bản hiện hành, hoặc không có phiên bản đủ điều kiện tiếp tục khi đang có xung đột.

Không nên ép tất cả thành một hàng rồi mất lịch sử. Cũng không nên biến mỗi lần thấy lại một bản thành một mục mới.

### 3.2. Những dấu hiệu không đủ để kết luận

| Dấu hiệu thấy trên màn hình lớp học | Vì sao chưa đủ | Căn cứ được dùng trong bài tập |
|---|---|---|
| Hai tệp có tên khác nhau | Đổi tên không làm đổi phạm vi nghiệp vụ | Mã mục, dòng nguồn gốc, phiên bản đã xác nhận |
| Hai bản có cùng hồ sơ người bệnh | Một người có thể có nhiều lượt khám độc lập | Quan hệ nguồn đã được kiểm chứng cho từng mục |
| Hai bản có cùng lịch hẹn | Lịch hẹn không tự chứng minh lượt khám hoặc dịch vụ | Mã chứng cứ quan hệ đã được chủ quản xác nhận |
| Một bản có nhãn phiên bản “mới hơn” | Nhãn tự đặt không chứng minh đó là bản sửa được phép | Liên kết bản trước và xác nhận độc lập |
| Có nhiều dòng lịch sử | Một bản có thể được xem hoặc nhận xét nhiều lần | Đếm mục và phiên bản riêng với đếm sự kiện |
| Chưa thấy nhận xét | Chưa biết trạng thái không đồng nghĩa với bị từ chối | Giữ chờ người phụ trách lớp xác minh |

Trong mô hình lớp học, phạm vi được cung cấp bằng mã `MOCK-SCOPE-A`. Người học chỉ biết mã này đã được kiểm chứng cho đúng quan hệ nguồn; không được tự thay mã hoặc lấy một vài thuộc tính gần giống để kết luận hai việc là một. Khi thông tin không đủ, kết quả đúng là **giữ chờ**, không phải tự tạo thêm mục hoặc tự hợp nhất hai mục.

## 4. Sổ kiểm soát tối thiểu

Đây là các thông tin nghiệp vụ cần xuất hiện trên phiếu theo dõi lớp học, không phải thiết kế giao thức hay mẫu dữ liệu để gửi ra ngoài.

| Thông tin | Ví dụ giả lập | Mục đích kiểm soát |
|---|---|---|
| Mã mục ổn định | `MOCK-RV-008` | Theo dõi một việc xuyên suốt các bản sửa |
| Dòng nguồn gốc | `MOCK-L-008` | Không mất liên kết khi có bản sửa |
| Phạm vi đã kiểm chứng | `MOCK-SCOPE-A` | Không lẫn việc khác có người bệnh hoặc lịch hẹn gần giống |
| Phiên bản cụ thể | `v2` | Chỉ rõ bản nội dung đang được nhận xét |
| Phiên bản trước | `v1` | Cho biết bản sửa nối tiếp từ đâu |
| Mã gói chứng cứ đóng | `MOCK-EV-B/v1` | Cố định căn cứ của bản sửa mà không lộ nội dung |
| Mã nhận xét cần xử lý | `MOCK-CMT-01` | Liên kết bản sửa với vấn đề đã nêu |
| Lý do thay đổi | Sửa tham chiếu gói chứng cứ | Phân biệt chỉnh sửa thật với chỉ đổi tên tệp |
| Chủ thể và vai trò | Người soạn A, người kiểm tra B | Tách trách nhiệm tạo bản và chấp thuận bản |
| Trạng thái nội bộ | Chờ kiểm tra độc lập | Tránh hiểu nhầm là đã được bên ngoài chấp thuận |
| Quyết định và căn cứ | Được rà soát trong lớp, mã xác nhận `MOCK-OK-02` | Giải thích ai cho phép và cho phép điều gì |
| Lịch sử liên quan | Các sự kiện của `v1`, `v2` | Không mất dấu vết bản cũ và lần phát hiện lặp |

Dòng nguồn gốc trả lời “bản này hình thành từ đâu, do ai và vì sao thay đổi”. Nhật ký trả lời “ai đã thực hiện hoặc xem xét việc gì”. Hai loại thông tin bổ sung cho nhau, không thay thế nhau. Tham khảo phần phân biệt trong [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html) và [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Đây là tham khảo khái niệm; bài học không triển khai tài nguyên hay giao tiếp FHIR.

## 5. Quy tắc phòng ngừa trùng theo dòng nguồn gốc và phiên bản

Các quy tắc dưới đây chỉ áp dụng cho sổ rà soát giả lập của lớp.

### 5.1. Các bất biến cần bảo vệ

1. **Một phạm vi đã xác nhận không bị nhân thành nhiều mục chỉ vì sửa lỗi trình bày.** Mã mục và dòng nguồn gốc giữ nguyên khi bản sửa vẫn thuộc đúng việc cũ.
2. **Một cặp dòng nguồn gốc và phiên bản chỉ có một bản nội dung được công nhận.** Nếu có hai bản khác nhau cùng mang cặp đó, phải giữ chờ xử lý xung đột; không chọn bản thuận tiện hơn.
3. **Mỗi dòng nguồn gốc chỉ có tối đa một phiên bản hiện hành cho lượt rà soát đang mở.** Khi chưa giải quyết được mâu thuẫn, có thể không có bản đủ điều kiện tiếp tục.
4. **Được thấy lại cùng phiên bản không làm phát sinh phiên bản mới.** Ghi nhận hiện tượng lặp vào lịch sử khi cần; mục và số phiên bản không tăng.
5. **Bản cũ không được tự động khôi phục làm bản hiện hành.** Sự xuất hiện muộn của `v1` không hủy quyết định đang gắn với `v2`.
6. **Bản sửa chỉ được xem là tiếp nối khi quan hệ bản trước, lý do sửa và chứng cứ đã được người kiểm tra độc lập xác nhận.** Một số phiên bản lớn hơn không đủ thay cho điều kiện này.
7. **Không ghi đè bản cũ và không xóa lịch sử để làm sạch danh sách.** Sự kiện kiểm tra có thể nhiều hơn số mục; điều này không tự chứng minh có mục trùng.
8. **Không biết rõ thì dừng ở trạng thái giữ chờ.** Không đổi mã mục, đổi dòng nguồn gốc hoặc lập việc khác để vượt qua tình trạng chưa rõ.

### 5.2. Bảng quyết định cho người rà soát

| Tình huống trong lớp | Kết luận nghiệp vụ | Cách phản ánh trong sổ |
|---|---|---|
| Cùng dòng, cùng phiên bản, cùng bản đã xác nhận | Bản xuất hiện lặp | Dẫn về bản đang có; không thêm mục, không thêm phiên bản |
| Cùng dòng, cùng phiên bản nhưng nội dung khai báo khác | Xung đột danh tính phiên bản | Giữ chờ; người quản lý lớp xác minh nguồn gốc |
| Cùng dòng, bản sửa có quan hệ bản trước và xác nhận đầy đủ | Có thể là phiên bản tiếp nối | Chỉ người kiểm tra có quyền xác nhận bản hiện hành |
| Cùng dòng, bản mới tự xưng nhưng thiếu chứng cứ hoặc thiếu bản trước | Chưa đủ căn cứ | Giữ chờ, không đưa vào danh sách tiếp tục rà soát |
| Bản cũ xuất hiện sau khi bản mới đã được xác nhận | Bản lịch sử | Giữ nguyên bản hiện hành; nhận xét phải ghi đúng phiên bản |
| Mã mục khác nhưng phạm vi được xác nhận là cùng một việc | Nghi vấn nhân đôi mục | Giữ chờ cả quyết định liên quan, yêu cầu người có thẩm quyền phân xử; không tự gộp |
| Cùng người bệnh nhưng phạm vi nguồn chưa được xác nhận | Chưa xác định được quan hệ | Không suy ra trùng, cũng không suy ra độc lập |
| Hai người soạn đưa ra hai bản sửa từ cùng một bản trước | Có hai nhánh cạnh tranh | Không công nhận cả hai là hiện hành; chuyển kiểm tra độc lập |

“Dẫn về bản đang có” chỉ là điều chỉnh cách hiển thị hoặc tham chiếu trong sổ lớp học. Nó không có nghĩa là xóa hồ sơ nguồn, gộp hồ sơ người bệnh hoặc điều chỉnh chứng từ tài chính.

## 6. Vòng đời rà soát nội bộ

```mermaid
flowchart TD
    A["Mục giả lập cần bổ sung"] --> B["Người soạn lập bản sửa cùng dòng nguồn gốc"]
    B --> C["Đối chiếu mã chứng cứ đã kiểm chứng"]
    C --> D{"Quan hệ phiên bản rõ và không xung đột?"}
    D -->|Không| H["Giữ chờ người quản lý lớp xác minh"]
    D -->|Có| E["Người kiểm tra độc lập xem xét"]
    E --> F{"Cho phép rà soát bản mới trong lớp?"}
    F -->|Không| H
    F -->|Có| G["Xác nhận một bản hiện hành"]
    G --> I["Nhận xét gắn đúng phiên bản"]
    G --> J["Bản cũ chỉ để đối chiếu lịch sử"]
```

Sơ đồ không chứa bước nộp hồ sơ, gửi lại giao dịch hoặc tạo yêu cầu thanh toán. Điểm kết thúc chỉ là xác định được bản nào dùng cho hoạt động nhận xét trong lớp.

Các trạng thái nên được đặt tên sao cho không gây hiểu nhầm:

- **Cần bổ sung nội bộ**: có nhận xét chưa được giải quyết; không biểu thị kết luận của bên bảo hiểm.
- **Bản sửa đang soạn**: chưa đủ điều kiện làm căn cứ nhận xét tiếp.
- **Chờ kiểm tra độc lập**: đã có bản sửa và mã chứng cứ, nhưng chưa có quyết định tiếp tục.
- **Đang rà soát trong lớp**: đúng phiên bản đã được xác nhận cho lượt nhận xét hiện tại.
- **Giữ chờ xác minh**: thiếu, mâu thuẫn hoặc chưa biết rõ thông tin.
- **Lịch sử**: phiên bản không còn là căn cứ cho lượt hiện tại; nội dung và dấu vết vẫn được giữ.
- **Kết thúc nhận xét lớp học**: hoàn tất mục tiêu đào tạo, không phải chấp nhận thanh toán.

Khi một bản sửa đã vào vòng nhận xét, người soạn không tiếp tục thay nội dung dưới cùng số phiên bản. Nếu nhận xét đòi hỏi thay đổi tiếp, cần một bản kế tiếp được theo dõi riêng trong cùng dòng, với kiểm tra độc lập như trước.

## 7. Vai trò, quyền truy cập và chứng cứ đóng

| Vai trò trong tình huống | Được phép | Không được phép |
|---|---|---|
| Người soạn A | Xem metadata được phân công; viết lý do sửa; đề xuất bản tiếp nối | Tự xác nhận bản mình là hiện hành; sửa chứng cứ đóng |
| Người kiểm tra B | Đối chiếu mã, phiên bản, quan hệ bản trước và nhãn hiệu lực; xác nhận phạm vi tiếp tục trong lớp | Suy đoán nội dung không được cung cấp; chấp thuận hồ sơ thật |
| Chủ quản chứng cứ C | Cung cấp nhãn xác nhận do giảng viên chuẩn bị; báo tình trạng chứng cứ | Dùng thay đổi chứng cứ để âm thầm viết lại bản lịch sử |
| Người quản lý lớp D | Giải quyết xung đột bằng quyết định có dấu vết; phân công lại việc khi cần | Xóa bản cũ để che việc tạo trùng |
| Người học khác | Xem bản mẫu đã được phân quyền | Xem dữ liệu nguồn hoặc nhận xét ngoài phạm vi được giao |

Mã chứng cứ đóng chỉ cần đủ để biết: chứng cứ nào, phiên bản nào, chủ quản nào và được xác nhận còn hiệu lực hay không. Người học không yêu cầu số định danh thật, nội dung kết quả, tài khoản, thẻ bảo hiểm hoặc bản chụp chứng từ thật để hoàn thành bài.

### Trách nhiệm chi phí không được suy ra từ trạng thái rà soát

Bài tập có thể dẫn tới mã phân bổ giả lập `MOCK-ALLOC-A/v1`, trong đó giảng viên đã kiểm chứng riêng các phần mang nhãn **người bệnh**, **bên bảo hiểm giả lập** và **cơ sở giả lập**. Ở bài này, các phần đó là chứng cứ đóng: không có số tiền, tỷ lệ hay điều kiện quyền lợi để người học tính hoặc sửa.

- Người soạn chịu trách nhiệm trỏ đúng phiên bản mã phân bổ, không tự quyết định phần bên nào chịu.
- Người kiểm tra xác nhận mã được phép dùng cho phạm vi của mục, không tính lại nghĩa vụ của bất kỳ bên nào.
- Nếu có nhãn thay đổi phân bổ, mục ở trạng thái giữ chờ tới khi chủ quản cung cấp xác nhận mới.
- Việc bản `v2` được rà soát không tự thay phần người bệnh chịu, phần bảo hiểm giả lập chịu hoặc phần cơ sở giả lập chịu.

Như vậy, trách nhiệm quản lý hồ sơ được tách khỏi trách nhiệm chi phí đã được xác nhận ở nguồn. Không có hoạt động thu, hoàn, chuyển tiền hoặc tư vấn quyền lợi trong bài này.

## 8. Sản phẩm mẫu: sửa tham chiếu mà không nhân đôi mục

### 8.1. Dữ kiện ban đầu

Tất cả mã dưới đây do lớp học tạo ra. Các gói chứng cứ đã được kiểm chứng trước, chỉ sử dụng metadata; không cần và không được mở nội dung.

| Dữ kiện | Giá trị được cung cấp |
|---|---|
| Mục duy nhất | `MOCK-RV-008` |
| Dòng nguồn gốc | `MOCK-L-008` |
| Phạm vi được xác nhận | `MOCK-SCOPE-A` |
| Bản ban đầu | `v1` |
| Gói chứng cứ bản đầu tham chiếu | `MOCK-EV-A/v1` |
| Nhận xét nội bộ | `MOCK-CMT-01`: tham chiếu gói chứng cứ không đúng bản được phân công |
| Gói chứng cứ thay thế đã kiểm chứng | `MOCK-EV-B/v1` |
| Xác nhận cho phép sửa tham chiếu | `MOCK-AUTH-A` |
| Người soạn / người kiểm tra | A / B, hai vai trò khác nhau |
| Mã phân bổ giả lập liên quan | `MOCK-ALLOC-A/v1`, được xác nhận không thay đổi trong tình huống |

Lỗi ở đây là lỗi tham chiếu trong mục rà soát. Không có kết luận rằng người bệnh có dịch vụ mới, có thêm quyền lợi hoặc có khoản phải thu mới.

### 8.2. Diễn biến được chấp nhận

1. A ghi nhận `MOCK-CMT-01` gắn với đúng bản `v1`, giữ nguyên `v1` để đối chiếu.
2. A chuẩn bị bản `v2` của chính `MOCK-RV-008`, cùng dòng `MOCK-L-008`, nêu bản trước là `v1` và lý do sửa là đổi tham chiếu chứng cứ theo `MOCK-AUTH-A`.
3. B xác nhận `v2` vẫn thuộc `MOCK-SCOPE-A`; mã chứng cứ mới được phép dùng, quan hệ bản trước đầy đủ và không có bản khác cạnh tranh cùng danh tính phiên bản.
4. B ghi xác nhận `MOCK-OK-02`, cho phép dùng `v2` cho lượt nhận xét trong lớp. `v1` được nhìn rõ là bản lịch sử, không bị xóa.
5. Một bản sao hiển thị lại của `v2` được nhận diện là cùng bản đã xác nhận. Sổ không xuất hiện mục mới và không tăng số phiên bản.
6. Sau đó `v1` được nhìn thấy lại trong tài liệu cũ. Nhận xét liên quan được gắn vào lịch sử của `v1`, không đưa `v1` trở lại làm bản hiện hành.

**Kết quả kiểm đếm:** 1 mục, 1 dòng nguồn gốc, 2 phiên bản, 1 bản hiện hành là `v2`. Số sự kiện lịch sử không bắt buộc bằng 2 vì có cả sự kiện phát hiện lặp và đối chiếu bản cũ. Mã phân bổ giả lập vẫn là `MOCK-ALLOC-A/v1`; không có kết luận mới về nghĩa vụ chi phí.

### 8.3. Điểm thiết kế và tiêu chí chấp nhận

| Điểm thiết kế | Tiêu chí quan sát được trong lớp |
|---|---|
| Giữ danh tính khi sửa | Cả `v1`, `v2` cùng mã mục và dòng nguồn gốc đã xác nhận |
| Không sửa lịch sử | Bản `v1` còn nguyên và hiển thị được lý do có `v2` |
| Chống trùng phiên bản | Thấy lại `v2` không làm tăng số mục hoặc số phiên bản |
| Không nhận xét nhầm bản | Mỗi nhận xét chỉ rõ `v1` hoặc `v2`, không chỉ ghi mỗi mã mục |
| Phê duyệt độc lập | Xác nhận `MOCK-OK-02` thuộc vai trò B, không phải A tự cấp |
| Không suy đoán chứng cứ | Chỉ dùng nhãn kiểm chứng của `MOCK-EV-B/v1`, không dựng nội dung bên trong |
| Không đổi nghĩa vụ chi phí | Không phát sinh quyết định về phần chi phí từng bên chịu từ việc thay bản |

Ba lựa chọn thiết kế cần giải thích khi bàn giao:

1. **Giữ mã mục và dòng nguồn gốc:** lỗi nằm ở tham chiếu, còn phạm vi đã được xác nhận không đổi. Vì vậy, tạo mục mới sẽ làm sai số lượng việc cần rà soát.
2. **Gắn chứng cứ và nhận xét với phiên bản cụ thể:** người đọc phải xác định được nhận xét nào nói về nội dung nào. Chỉ ghi mã mục chung sẽ khiến lỗi của `v1` bị áp nhầm cho `v2` hoặc mất căn cứ khi đối chiếu.
3. **Tách người soạn và người kiểm tra:** A giải trình thay đổi, B đối chiếu điều kiện tiếp tục. Việc tạo được `v2` không tự chứng minh phiên bản ấy đủ điều kiện; quyết định `MOCK-OK-02` phải có trước khi nhận xét tiếp.

### 8.4. Các nhánh ngoại lệ

- **Thiếu xác nhận sửa:** nếu không có `MOCK-AUTH-A`, bản đề xuất `v2` ở trạng thái giữ chờ. Không tự lấy số phiên bản lớn hơn làm căn cứ.
- **Xung đột cùng phiên bản:** nếu có hai bản khác nhau đều ghi `MOCK-L-008/v2`, không công nhận cả hai và không chọn theo thời điểm xuất hiện. Người quản lý lớp xác minh rồi ghi quyết định.
- **Nhận xét đến nhầm phiên bản:** nếu nhận xét ghi `v1` trong khi lớp đang rà soát `v2`, giữ nguyên liên kết với `v1`; B xác minh xem nhận xét có cần được đánh giá riêng với `v2` hay không. Không tự áp kết luận bản cũ lên bản mới.
- **Chứng cứ bị báo hết hiệu lực:** nếu nhãn của `MOCK-EV-B/v1` không còn cho phép dùng, giữ chờ mục liên quan và bảo toàn các quyết định trước đó trong lịch sử. Không lặng lẽ thay mã chứng cứ dưới bản `v2` đã xác nhận.
- **Có thêm mục khác cùng phạm vi:** nếu xuất hiện `MOCK-RV-X` nhưng chứng cứ cho biết vẫn là `MOCK-SCOPE-A`, người học chỉ đánh dấu nghi vấn nhân đôi để D phân xử. Không tự gộp hồ sơ người bệnh hoặc xóa mục.

### 8.5. Phiếu bàn giao đã điền và tiêu chí nghiệm thu

Đây là sản phẩm giấy của lớp sau bước 6, không phải định dạng nộp hồ sơ. Cả hai dòng đều thuộc **một mục** `MOCK-RV-008`, dòng nguồn gốc `MOCK-L-008`, phạm vi `MOCK-SCOPE-A`.

| Phiên bản | Bản trước | Chứng cứ đóng được ghi trên bản | Căn cứ và trạng thái sau cùng |
|---|---|---|---|
| `v1` | Bản đầu của tình huống | `MOCK-EV-A/v1` | Giữ nguyên bản có lỗi tham chiếu; `MOCK-CMT-01` gắn với `v1`; lịch sử, không dùng cho lượt hiện tại |
| `v2` | `v1` | `MOCK-EV-B/v1` | Sửa theo `MOCK-AUTH-A`; A soạn, B xác nhận `MOCK-OK-02`; dùng cho lượt nhận xét hiện tại |

**Đối chiếu cuối phiếu:** 1 mã mục, 1 dòng nguồn gốc, 2 phiên bản, 1 bản hiện hành (`v2`); mã phân bổ giả lập vẫn là `MOCK-ALLOC-A/v1`. Ghi nhận nhìn thấy lại `v2` và nhìn thấy bản cũ `v1` trong lịch sử riêng; không thêm dòng phiên bản vì hai sự kiện này. Không điền số tiền, nội dung kết quả hay dữ liệu định danh thật.

| Tiêu chí | Given — Dữ kiện | When — Tình huống kiểm tra trên giấy | Then — Kết quả cần quan sát |
|---|---|---|---|
| AC1: bản sửa đủ căn cứ | `v2` cùng phạm vi, bản trước `v1`, mã chứng cứ đúng; B có `MOCK-OK-02` | Người học đối chiếu phiếu bàn giao | Chỉ `v2` được dùng tiếp; `v1` còn nguyên để đối chiếu |
| AC2: bản xuất hiện lặp | `v2` đã được xác nhận, cùng bản được hiển thị lại | Người học kiểm đếm sau sự kiện lặp | Vẫn 1 mục và 2 phiên bản; lịch sử có thể thêm sự kiện, không thêm việc |
| AC3: bản cũ xuất hiện muộn | `v2` là căn cứ hiện tại; nhận xét chỉ rõ `v1` | Người học xác định nơi gắn nhận xét | Nhận xét thuộc lịch sử `v1`; không tự khôi phục `v1` hoặc áp kết luận lên `v2` |
| AC4: thiếu hoặc mâu thuẫn căn cứ | Bản đề xuất thiếu xác nhận sửa, hoặc hai bản khác nhau cùng ghi `v2` | Người học kiểm tra điều kiện tiếp tục | Giữ chờ quyết định liên quan, ghi điều thiếu/mâu thuẫn và vai trò cần xác minh; không tạo mục khác |

## 9. Khi nguồn giả lập có sự kiện nhạy cảm

Bốn tình huống sau dùng mã chứng cứ đóng để luyện nhận diện tác động đến nguồn gốc. Chúng không hướng dẫn thực hiện các nghiệp vụ nguồn.

| Nhãn sự kiện do giảng viên cung cấp | Chứng cứ đóng | Điều cần kiểm tra trong mục rà soát | Điều không được tự làm |
|---|---|---|---|
| Hai lịch hẹn bị xác định trùng trong kịch bản | `MOCK-APPT-CHECK/v1` | Mục vẫn tham chiếu đúng phạm vi đã kiểm chứng; không đếm hai lịch hẹn thành hai việc | Tự kết luận đã có hai lượt khám hoặc tự hủy lịch |
| Hai hồ sơ người bệnh được quyết định hợp nhất trong kịch bản | `MOCK-MERGE-OK/v1`, đã có phê duyệt con người và lưu vết | Giữ quan hệ với mã nguồn cũ và mã đã xác nhận; không mất lịch sử mục | Tự gộp hồ sơ, đổi danh tính hoặc suy đoán từ thông tin gần giống |
| Dịch vụ được gắn nhãn hủy sau ghi nhận thu giả lập | `MOCK-CANCEL-CHECK/v1` và `MOCK-ALLOC-CHECK/v1` | Nhận biết rằng căn cứ cũ có thể cần chủ quản xác nhận lại; giữ chờ nếu thiếu xác nhận | Tính tiền, hoàn tiền, chuyển phần phải chịu sang bên khác hoặc sửa chứng từ |
| Kết quả được gắn nhãn có phiên bản điều chỉnh | `MOCK-RESULT-LINEAGE/v1` | Xác định mục đang tham chiếu phiên bản nguồn nào qua nhãn đã kiểm chứng | Đọc, diễn giải nội dung chuyên môn hoặc ghi đè kết quả cũ |

Một thay đổi ở nguồn không đồng nghĩa tự động có mục mới. Cũng không thể khẳng định luôn chỉ cần một bản sửa: nếu phạm vi không còn rõ, phải giữ chờ để người có thẩm quyền của lớp quyết định. Bài này chỉ dạy phát hiện quan hệ và tránh nhân đôi, không quyết định tính hợp lệ của đề nghị thực tế.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả trong lớp | Cách sửa cách phân tích |
|---|---|---|
| Đổi mã mục mỗi khi sửa lỗi | Một việc bị đếm thành nhiều mục | Theo dõi cùng dòng nguồn gốc nếu phạm vi đã xác nhận không đổi |
| Đếm số tệp như số mục | Hai phiên bản bị hiểu là hai việc | Tách ba số: mục, phiên bản, sự kiện |
| Cho rằng số phiên bản lớn nhất luôn đúng | Bản chưa được kiểm tra có thể che bản hợp lệ | Chỉ công nhận bản có quyết định độc lập và quan hệ nguồn rõ |
| Xóa bản cũ sau khi có bản mới | Không giải thích được lỗi và quá trình sửa | Giữ bản cũ ở trạng thái lịch sử |
| Thấy lại bản cũ rồi nhận xét như bản hiện hành | Kết luận bị gắn sai nội dung | Ghi phiên bản cụ thể trong mọi nhận xét |
| Tự suy phần chi phí từ trạng thái nhận xét | Lẫn kiểm soát hồ sơ với quyết định tài chính | Chỉ tham chiếu mã phân bổ đã kiểm chứng; thiếu thì giữ chờ |
| Cho người soạn tự chấp thuận bản sửa | Không có đối chiếu độc lập | Tách vai trò soạn và vai trò kiểm tra |
| Cố tìm nội dung bên trong chứng cứ đóng | Vượt phạm vi và có nguy cơ tiếp cận dữ liệu không cần thiết | Chỉ dùng metadata giảng viên đã cung cấp |

## Bài thực hành

Các bài dưới đây độc lập, không cộng dồn dữ kiện giữa các mã mục. Thực hiện trên giấy hoặc tài liệu lớp, chỉ dùng metadata đã cho; không kết nối hệ thống hay tạo hồ sơ gửi đi.

### Bài 1. Chọn thông tin còn thiếu

Mục `MOCK-RV-022/v2` có mã mục, dòng nguồn gốc, bản trước `v1`, lý do sửa và gói chứng cứ đóng đã kiểm chứng. Người soạn A tự ghi “đã được rà soát lại”. Không có quyết định của người kiểm tra B.

Hãy nêu điều kiện còn thiếu và giải thích vì sao không thể lấy dòng chữ do A ghi làm căn cứ tiếp tục. Không mở hay tạo nội dung chứng cứ.

### Bài 2. Phân loại mà không tạo thêm mục

Giảng viên đã xác nhận `MOCK-RV-021`, dòng `MOCK-L-021`, có hai phiên bản `v1` và `v2`. `v2` là bản hiện hành. Xét riêng từng tình huống độc lập sau:

1. Một bản hiển thị lại có cùng dòng, cùng phiên bản và cùng bản đã xác nhận với `v2`.
2. Một bản `v1` xuất hiện trong tài liệu cũ của lớp.
3. Một bản tự ghi `v3`, khai báo bản trước là `v2`, nhưng không có xác nhận chứng cứ hoặc người kiểm tra.
4. Một bản khác cùng ghi `v2` nhưng có nội dung khai báo không khớp với bản `v2` đã được xác nhận.

Với mỗi tình huống, xác định: có tạo mục mới không; có công nhận phiên bản hiện hành mới không; cần giữ chờ hay chỉ ghi nhận lịch sử?

### Bài 3. Tách quan hệ nguồn khỏi quyết định chi phí

Mục `MOCK-RV-023/v1` nhận hai nhãn từ giảng viên: có kết quả nguồn được điều chỉnh và có sự kiện hủy dịch vụ sau ghi nhận thu giả lập. Mã xác nhận nguồn mới đã có; mã xác nhận phân bổ chi phí chưa được cung cấp.

Hãy nêu trạng thái phù hợp của mục, vai trò cần cung cấp xác nhận còn thiếu và ba việc người soạn không được tự thực hiện.

### Bài 4. Thiết kế bảng xử lý ngoại lệ và quyền xem

Giảng viên cung cấp mục `MOCK-RV-024`, dòng `MOCK-L-024`, có hai phiên bản được ghi nhận: `v1` là lịch sử, `v2` là bản đã được B xác nhận cho lượt hiện tại. `v2` dẫn tới mã chứng cứ đóng `MOCK-EV-024/v1`. Chủ quản C chỉ cấp metadata tình trạng chứng cứ; học viên E chỉ có quyền xem bản mẫu, không được xem nội dung chứng cứ. Trong một lượt kiểm tra, xuất hiện lần lượt:

| Nhãn sự kiện | Dữ kiện được cung cấp |
|---|---|
| S1 | Một nhận xét chỉ ghi mã mục, bỏ trống phiên bản |
| S2 | E đề nghị xem nội dung bên trong gói chứng cứ |
| S3 | Bản `v1` xuất hiện trong tài liệu lưu cũ |
| S4 | C báo nhãn hiệu lực của `MOCK-EV-024/v1` đã hết hạn dùng cho lượt hiện tại; chưa có nhãn thay thế |

Đầu ra cần có: (a) bảng bốn dòng, mỗi dòng ghi quyết định, người cần xử lý và dấu vết phải giữ; (b) kết luận cuối lượt về số mục, số phiên bản, bản được xác nhận gần nhất và quyền tiếp tục nhận xét; (c) hai tiêu chí Given–When–Then để kiểm tra riêng việc giữ đúng phiên bản và giới hạn truy cập. Không tự tạo bản chứng cứ thay thế hoặc quyết định nội dung chuyên môn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** Thiếu xác nhận độc lập của B cho đúng phiên bản và phạm vi. A chịu trách nhiệm soạn bản sửa, không có quyền tự xác nhận bản mình. Mục phải chờ kiểm tra độc lập; dòng chữ A ghi không thay quyết định đó.

**Bài 2:** (1) Là bản xuất hiện lặp; không tạo mục, không tăng phiên bản, giữ `v2` hiện hành. (2) Giữ `v1` là lịch sử, không đổi bản hiện hành. (3) Giữ chờ bản đề xuất, chưa công nhận `v3`; không lập một mục khác để thay thế điều kiện còn thiếu. (4) Ghi nhận xung đột, giữ chờ quyết định liên quan để người quản lý lớp xác minh; không lựa chọn bản bằng tên tệp hoặc thời điểm xuất hiện. Cả bốn tình huống đều không đủ căn cứ tạo mục nghiệp vụ mới.

**Bài 3:** Giữ chờ vì chưa có xác nhận phân bổ phù hợp với tình huống thay đổi. Chủ quản chứng cứ phân bổ cần cung cấp nhãn xác nhận đã được giảng viên chuẩn bị; người kiểm tra chỉ quyết định tiếp tục sau khi đủ căn cứ. Người soạn không tính hoặc xử lý khoản hoàn, không chuyển phần chi phí sang bên khác, không sửa chứng cứ nguồn hay kết quả. Không suy diễn nội dung chuyên môn từ nhãn điều chỉnh kết quả.

**Bài 4:** Bảng xử lý có thể như sau:

| Sự kiện | Quyết định trên phiếu lớp | Vai trò cần xử lý | Dấu vết cần giữ và lý do |
|---|---|---|---|
| S1 | Chưa áp nhận xét vào `v1` hay `v2` khi chưa rõ phiên bản | B xác minh với người ghi nhận xét | Giữ nguyên nhận xét thiếu phiên bản và kết quả xác minh; tránh gắn nhầm nội dung |
| S2 | Không cung cấp nội dung chứng cứ cho E; chỉ hiển thị metadata đã được phép | Người quản lý lớp D xác nhận phạm vi quyền xem | Ghi yêu cầu và quyết định không cho xem nội dung; tên mã chứng cứ không cấp thêm quyền |
| S3 | Giữ `v1` là lịch sử, không đổi quyết định đang gắn `v2` | B đối chiếu phiên bản | Ghi nhận sự xuất hiện bản cũ; không xóa bản hoặc tạo thêm mục |
| S4 | Giữ chờ mục cho lượt nhận xét, không tự thay tham chiếu dưới `v2` | C cung cấp xác nhận hợp lệ; B xem xét lại khi đủ căn cứ | Giữ nhãn hết hiệu lực và quyết định trước đó để giải thích vì sao dừng dùng |

Kết luận: vẫn **1 mục, 2 phiên bản**; `v2` là bản được xác nhận gần nhất trong lịch sử nhưng **không đủ điều kiện tiếp tục nhận xét ở cuối lượt**, vì nhãn chứng cứ hiện tại không còn cho phép dùng. Không có phiên bản nào được tự đưa lên thay thế. Phân biệt quyết định đã có với quyền tiếp tục hiện tại giúp tránh xóa lịch sử hoặc dùng lại chứng cứ hết hiệu lực.

- **GWT về phiên bản:** Given một nhận xét thiếu phiên bản và cả `v1`, `v2` cùng tồn tại; When B đối chiếu nhận xét; Then nhận xét giữ chờ xác minh, chưa tự gắn cho bản hiện tại, vì mã mục không xác định được nội dung bị nhận xét.
- **GWT về quyền xem:** Given E chỉ được xem bản mẫu; When E hỏi nội dung `MOCK-EV-024/v1`; Then nội dung không được cung cấp và quyết định được ghi lại, vì quyền xem bản mẫu không bao gồm quyền mở chứng cứ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai phiên bản của một mục không được đếm là hai đề nghị độc lập trong bài tập?
2. Điều gì khác nhau giữa nguồn gốc phiên bản và nhật ký sự kiện?
3. Một bản có số phiên bản lớn hơn nhưng thiếu xác nhận độc lập phải được xử lý ra sao?
4. Vì sao cùng mã hồ sơ người bệnh chưa đủ để xác định trùng phạm vi?
5. Nếu nhận xét cũ xuất hiện sau khi bản mới được xác nhận, cần bảo vệ điều gì?
6. Việc hoàn tất nhận xét lớp học có chứng minh bên bảo hiểm đã chấp nhận hay phần chi phí từng bên đã đổi không?

<details>
<summary>Trả lời gợi ý</summary>

1. Hai bản có thể cùng một mã mục, dòng nguồn gốc và phạm vi đã được xác nhận; bản sửa thay cách trình bày chứ không sinh việc độc lập.
2. Nguồn gốc giải thích bản hình thành từ đâu, do ai, vì sao; nhật ký ghi các sự kiện liên quan. Một phiên bản có thể có nhiều sự kiện.
3. Giữ chờ, chưa công nhận là bản hiện hành và không tạo mục khác để tiếp tục.
4. Một người có thể có nhiều lịch hẹn, lượt khám và dịch vụ khác nhau. Quan hệ phạm vi phải dựa vào chứng cứ đã kiểm chứng, không dựa vào một mã duy nhất hoặc độ giống nhau.
5. Giữ đúng liên kết nhận xét với phiên bản được nhắc đến, bảo toàn lịch sử và không tự thay bản hiện hành.
6. Không. Đây chỉ là kết quả hoạt động đào tạo; không có kết luận về hồ sơ thật, quyền lợi hay nghĩa vụ tài chính thực tế.

</details>

## Checklist nghiệm thu

Áp dụng trước khi kết thúc lượt rà soát lớp học:

- [ ] Đã phân biệt mục, phiên bản và sự kiện; không đếm tệp thành số việc.
- [ ] Mã mục, dòng nguồn gốc, phạm vi và quan hệ bản trước đã rõ.
- [ ] Không có hai bản khác nhau cùng danh tính phiên bản mà chưa được xử lý xung đột.
- [ ] Chỉ một bản được xác nhận làm căn cứ cho lượt hiện tại, hoặc mục đang giữ chờ.
- [ ] Bản cũ còn nguyên và mọi nhận xét gắn đúng phiên bản.
- [ ] Chứng cứ chỉ được dùng dưới dạng mã đóng đã kiểm chứng và đúng phiên bản.
- [ ] Người soạn không tự xác nhận bản mình; quyết định độc lập có dấu vết.
- [ ] Nhãn thay đổi hồ sơ, lịch hẹn, hủy dịch vụ hoặc điều chỉnh kết quả không bị dùng để tự tạo thêm mục.
- [ ] Không suy ra phần chi phí từng bên chịu từ trạng thái rà soát.
- [ ] Không có dữ liệu thật, hành động nộp hồ sơ, gửi lại giao dịch hoặc thực hiện thanh toán.

## Tài liệu tham khảo

Các trang dưới đây đã được mở để đối chiếu các khái niệm danh tính, phiên bản, nguồn gốc và nhật ký. Chọn bản FHIR R4 cố định để tham khảo học thuật; không tuyên bố đây là phiên bản mới nhất hay quy định triển khai bắt buộc.

1. [HL7 FHIR R4 — Resource](https://hl7.org/fhir/R4/resource.html): tham khảo phân biệt danh tính tài nguyên và phiên bản. Bài không sử dụng quy tắc giao tiếp hay mẫu hồ sơ của tài liệu này.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo việc ghi nhận hoạt động tạo hoặc sửa và chủ thể liên quan đến một phiên bản.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo vai trò của nhật ký sự kiện, tách khỏi chính đối tượng đang được theo dõi. Sự tồn tại nhiều bản ghi nhật ký không tự đồng nghĩa có nhiều mục nghiệp vụ.

Các trạng thái, mã, ma trận vai trò và tiêu chí trong bài là quy ước của lớp học. Chúng không phải hướng dẫn nộp lại hồ sơ, quy trình xử lý thanh toán, chính sách quyền lợi, tư vấn pháp lý, tài chính hoặc y tế.
