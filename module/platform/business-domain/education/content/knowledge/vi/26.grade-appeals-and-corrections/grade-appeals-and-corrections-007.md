# Phê duyệt quyết định thay đổi kết quả

> **Trọng tâm bài học:** Phê duyệt một thay đổi kết quả phải xác định đúng lần đăng ký, lần thi, bản đề nghị và phiên bản kết quả mà người có thẩm quyền đã xem xét. **Nguyên tắc cốt lõi:** Quyết định hợp lệ không đồng nghĩa điểm đã được thi hành; chỉ cập nhật đúng phạm vi theo chính sách của cơ sở đào tạo, rồi rà soát tác động theo chương trình áp dụng cho khóa.

## Mục tiêu học tập

- Phân biệt kết luận chấm lại, quyết định phê duyệt, việc cập nhật kết quả và việc công bố.
- Xác định phạm vi phê duyệt tới đúng sinh viên, lần đăng ký học phần, thành phần điểm và lần thi.
- Thiết kế điều kiện ra quyết định, phân quyền và luồng trả lại, từ chối, thu hồi hoặc tái phê duyệt.
- Kiểm chứng điều kiện thi hành bằng phiên bản kết quả nguồn, nội dung đã duyệt và chính sách có căn cứ áp dụng.
- Kiểm soát thay đổi tác động tới học lại, điều kiện tiên quyết, tín chỉ tích lũy và xét tốt nghiệp mà không tự động cấp thêm quyền lợi ngoài thẩm quyền.

## 1. Phạm vi

Một đề nghị sửa điểm có cơ sở chuyên môn chưa đủ để trở thành kết quả học tập chính thức. Cơ sở đào tạo còn phải xác định đúng người có thẩm quyền, đúng đối tượng kết quả, đúng phiên bản dữ liệu và đúng quy định học vụ trước khi cho phép thay đổi.

Bài học tập trung vào quyết định nghiệp vụ sau khi đã có hồ sơ phúc khảo hoặc bằng chứng sai sót.

Bài không trình bày lại kỹ thuật BA cơ bản, không hướng dẫn chấm lại bài thi và không đặt ra quy định học vụ chung cho mọi trường.

> Mọi mã trường, chức danh có quyền quyết định, mức điểm, thời hạn và công thức trong tình huống dưới đây đều là giả định đào tạo. Khi triển khai thực tế phải dùng quy định của cơ sở đào tạo, chương trình áp dụng cho khóa và phiên bản chính sách có hiệu lực đối với hồ sơ.

## 2. Đơn vị được phê duyệt là gì?

### 2.1. Không dùng “điểm môn học” làm khóa định danh duy nhất

Một sinh viên có thể học cùng một học phần nhiều lần, ở các lớp học phần khác nhau, và có nhiều lần thi trong một lần đăng ký. Quyết định ghi “sửa điểm Cơ sở dữ liệu của sinh viên A” không đủ chính xác để thi hành.

| Khái niệm | Ý nghĩa trong hồ sơ |
|---|---|
| Học phần | Đơn vị kiến thức có mã, số tín chỉ và quan hệ trong chương trình; không phải một lớp được mở cụ thể |
| Lớp học phần | Một đợt tổ chức giảng dạy học phần với mã lớp, kỳ học, giảng viên và danh sách học |
| Kỳ học | Khoảng tổ chức đào tạo và áp dụng lịch học vụ; không đồng nhất với đợt phúc khảo |
| Lần đăng ký | Quan hệ sinh viên đăng ký một lớp học phần; học lại tạo lần đăng ký khác |
| Lần thi | Một lượt dự thi gắn với lần đăng ký và thành phần đánh giá theo quy chế; thi lại không mặc nhiên là học lại |
| Kết quả thành phần | Điểm quá trình, thực hành hoặc điểm của một lần thi cụ thể |
| Kết quả học phần | Kết quả tổng hợp theo công thức và quy tắc chọn lần thi áp dụng |
| Kết quả được sử dụng trong chương trình | Bản ghi được chọn để xét tích lũy, tiên quyết hoặc tốt nghiệp theo chương trình của khóa |

Trong mô hình dữ liệu thực tế, không phải cơ sở nào cũng dùng đúng các tên trên. Điều bắt buộc là truy vết được từng quan hệ, thay vì suy luận đối tượng từ tên học phần hoặc kỳ hiện tại.

### 2.2. Bốn sự kiện khác nhau

1. **Có kết luận chuyên môn:** người hoặc hội đồng chấm lại xác nhận một kết quả đề xuất.
2. **Có quyết định hợp lệ:** người có thẩm quyền chấp thuận đúng nội dung đã xem xét.
3. **Đã thi hành:** hệ thống hoặc đơn vị quản lý điểm ghi nhận phiên bản kết quả mới.
4. **Đã công bố/thông báo:** kết quả và quyết định được cung cấp cho các đối tượng được phép xem.

Một quyết định được duyệt nhưng chưa thi hành không được hiển thị như thể điểm chính thức đã đổi. Ngược lại, thông báo gửi chậm không được làm mất dấu việc kết quả chính thức đã có hiệu lực. Cách xác định thời điểm hiệu lực phải được ghi trong chính sách và quyết định.

“Không thay đổi điểm” cũng có thể là một kết luận được phê duyệt để kết thúc hồ sơ phúc khảo. Không nên tạo một phiên bản điểm mới chỉ vì có quyết định giữ nguyên kết quả.

## 3. Neo quyết định vào cơ sở đào tạo và chính sách

### 3.1. Bộ dữ kiện giả định dùng xuyên suốt bài

| Thành phần | Giá trị giả định |
|---|---|
| Cơ sở đào tạo | Học viện Minh Hà, mã MH |
| Chính sách phúc khảo và sửa điểm | MH-PK-2026, phiên bản 3 |
| Phạm vi chính sách | Hồ sơ phúc khảo của kỳ HK1-2026; quy định chuyển tiếp ghi rõ dùng phiên bản 3 cho hồ sơ này |
| Chương trình áp dụng | CT-CNTT-K24, phiên bản 2, áp dụng khóa tuyển sinh 2024 |
| Học phần | CSDL201, 3 tín chỉ |
| Lớp học phần | CSDL201-HK1-2026-02 |
| Sinh viên | SV-24018 |
| Lần đăng ký | DK-24018-CSDL201-02 |
| Lần thi được xét | THI-01, thi kết thúc học phần thuộc lần đăng ký trên |
| Kết quả chính thức đang có | KQ-8801, phiên bản 12 |
| Đề nghị thay đổi | DN-207, bản sửa đổi 2 |
| Hồ sơ phúc khảo nguồn | PK-207 |

Quy tắc tính điểm giả định của trường hợp này:

- Điểm học phần bằng 40% điểm quá trình cộng 60% điểm thi được chọn.
- Làm tròn điểm học phần một lần đến một chữ số thập phân theo quy tắc đã cấu hình.
- Đạt học phần khi điểm tổng hợp từ 5,0 trở lên và điểm thi được chọn từ 3,0 trở lên.
- Quy định phúc khảo cho phép kết quả sau chấm lại tăng, giảm hoặc giữ nguyên; không có nguyên tắc mặc định “chỉ được tăng”.
- Sau khi kết quả đã khóa, đề nghị sửa điểm phải được một người có quyền thẩm định chuyên môn xác nhận và một người có quyền quyết định phê duyệt. Hai người này phải khác nhau và khác người lập đề nghị.
- Kết quả mới chỉ thay kết quả chính thức khi bước thi hành thành công.

Đây là các quy tắc của tình huống, không phải diễn giải quy định hiện hành của Việt Nam.

### 3.2. Hai nhóm chính sách không được trộn lẫn

**Chính sách xử lý hồ sơ** trả lời: có được tiếp nhận, ai được thẩm định, ai được phê duyệt, cần bao nhiêu ý kiến, thời điểm hiệu lực nào được phép?

**Chính sách xác định kết quả** trả lời: dùng công thức nào, chọn lần thi nào, quy đổi điểm nào và kết quả nào được dùng cho chương trình của sinh viên?

Một phiên bản phúc khảo mới không tự động thay công thức điểm của một lớp đã học. Ngược lại, việc chương trình khóa mới có điều kiện tiên quyết khác không phải căn cứ để đánh giá lại sinh viên khóa cũ.

Hồ sơ phải lưu tham chiếu từng chính sách và điều khoản có liên quan, cùng căn cứ áp dụng phiên bản. Nếu có điều khoản hồi tố hoặc chuyển tiếp, phải ghi rõ phạm vi và người có thẩm quyền xác nhận. Không chọn phiên bản chỉ bằng cách lấy bản mới nhất đang có trong hệ thống.

## 4. Nội dung tối thiểu của một hồ sơ trình duyệt

Một hồ sơ đủ để ra quyết định cần trả lời được: **đổi gì, cho ai, vì sao, dựa trên đâu, ai chịu trách nhiệm, tác động gì và thi hành thế nào**.

### 4.1. Định danh và phạm vi

- Cơ sở đào tạo, đơn vị quản lý, hồ sơ nguồn và đề nghị thay đổi.
- Sinh viên, học phần, lớp học phần, kỳ học, lần đăng ký và lần thi.
- Thành phần điểm cần thay đổi, kết quả tổng hợp liên quan và phiên bản chính thức đang dùng.
- Loại xử lý: sửa nhập liệu, thay điểm sau phúc khảo, giữ nguyên kết quả, hủy hiệu lực kết quả hoặc loại khác được chính sách cho phép.

Phải phân biệt **sửa điểm** với **công nhận tín chỉ**. Một quyết định công nhận tín chỉ từ trường khác có thể làm thay đổi mức hoàn thành chương trình nhưng không vì vậy được ghi đè điểm thi nội bộ. Nếu đính chính một quyết định công nhận, cần dẫn chiếu đúng bản ghi công nhận và thẩm quyền tương ứng, không giả lập một lần thi.

### 4.2. Bằng chứng và nội dung đề xuất

- Giá trị đang có và giá trị đề nghị cho từng trường thay đổi.
- Lý do nghiệp vụ, kết luận chấm lại hoặc biên bản xác nhận sai sót.
- Bằng chứng cần thiết như biên bản, phiếu điểm, đối chiếu mã bài; lưu tham chiếu có kiểm soát truy cập thay vì sao chép toàn bộ vào màn hình phê duyệt.
- Công thức tính lại, quy tắc chọn lần thi, điểm tổng hợp trước/sau và kết quả đạt/không đạt.
- Ý kiến thẩm định chuyên môn, người xác nhận và thời điểm xác nhận.
- Những kết quả giữ nguyên, để người duyệt không hiểu nhầm là đang phê duyệt lại cả hồ sơ học tập.

Tài liệu đính kèm cần có phiên bản hoặc dấu nhận diện đủ để biết người duyệt đã xem bản nào. Không cho phép thay bằng chứng sau khi duyệt mà vẫn giữ nguyên chữ ký quyết định.

### 4.3. Phân tích tác động

Ít nhất phải ghi nhận có hay không các tác động sau:

| Đối tượng | Điều cần xác minh |
|---|---|
| Tín chỉ tích lũy | Học phần đã được tính qua lần học khác hoặc công nhận tương đương chưa? |
| Học lại/thi lại | Có lần đăng ký hoặc lần thi sau đang tồn tại không? Chính sách chọn kết quả nào? |
| Học phần có tiên quyết | Kết quả mới có thay đổi điều kiện của sinh viên theo chương trình khóa đang áp dụng không? |
| Cảnh báo học tập, học bổng | Có đợt xét đã chốt cần rà soát lại không? |
| Học phí, khoản thu liên quan | Có quyết định tài chính riêng cần xem xét không? Không tự suy ra được hoàn phí |
| Xét tốt nghiệp | Đang xét, đã chốt danh sách hay đã cấp văn bằng? Thẩm quyền xử lý các trạng thái này có thể khác nhau |
| Bảng điểm đã phát hành | Cần thu hồi, đính chính hoặc phát hành lại theo quy trình nào? |

Tác động không nhất thiết được giải quyết hết trước khi duyệt điểm. Nhưng phải phân loại phần nào là điều kiện bắt buộc để phê duyệt, phần nào là việc tiếp theo có chủ sở hữu, và phần nào cần quyết định riêng.

## 5. Thẩm quyền: phê duyệt đúng nội dung, không chỉ đúng tài khoản

### 5.1. Ma trận thẩm quyền theo loại quyết định

Ví dụ phân quyền dưới đây chỉ áp dụng chính sách giả định MH-PK-2026 phiên bản 3:

| Trường hợp | Người lập | Người thẩm định | Người quyết định | Vai trò thi hành |
|---|---|---|---|---|
| Sửa lỗi nhập điểm đã khóa, không có tranh chấp chuyên môn | Cán bộ quản lý điểm | Người được giao đối chiếu chứng từ gốc | Trưởng đơn vị đào tạo được phân quyền trong phạm vi hồ sơ | Cán bộ quản lý điểm có quyền thi hành |
| Thay điểm do phúc khảo | Cán bộ xử lý phúc khảo | Người có thẩm quyền xác nhận kết luận chấm lại | Trưởng đơn vị đào tạo được phân quyền trong phạm vi hồ sơ | Cán bộ quản lý điểm có quyền thi hành |
| Đề nghị dẫn đến hủy kết quả hoặc liên quan quyết định tốt nghiệp đã ban hành | Cán bộ xử lý hồ sơ | Đơn vị chuyên môn và đơn vị học vụ liên quan | Chuyển tuyến thẩm quyền đặc biệt được trường quy định | Chỉ thi hành theo quyết định đủ thẩm quyền |
| Giữ nguyên kết quả sau phúc khảo | Cán bộ xử lý phúc khảo | Người xác nhận kết luận chấm lại | Người được phân quyền kết thúc hồ sơ loại này | Đóng hồ sơ, không sửa điểm |

Không suy ra thẩm quyền từ chức danh “giảng viên”, “trưởng khoa” hay “quản trị viên”. Cần biết quyền có hiệu lực tại thời điểm hành động, phạm vi cơ sở/khoa, loại quyết định, giới hạn được phép và văn bản ủy quyền nếu có.

### 5.2. Phân tách trách nhiệm

Trong tình huống MH:

- Người lập không tự thẩm định hoặc tự quyết định đề nghị của mình.
- Người thẩm định không đồng thời là người quyết định cuối.
- Vai trò kỹ thuật có quyền sửa dữ liệu không đồng nghĩa có quyền phê duyệt nghiệp vụ.
- Quyền thi hành không cho phép sửa giá trị đã duyệt.
- Người đang có xung đột lợi ích phải được thay thế theo chính sách; việc thay thế có bằng chứng và phạm vi rõ ràng.

Không phải mọi trường đều tổ chức giống MH. Điều BA cần đặc tả là các tổ hợp vai trò bị cấm và cách xử lý ngoại lệ hợp lệ, không chỉ một danh sách vai trò.

Nếu quyết định cần hội đồng, phải đặc tả riêng điều kiện đủ thành phần, tỷ lệ thông qua, cách xử lý vắng mặt, không biểu quyết và ý kiến bảo lưu. Không được coi ba lần nhấn “đồng ý” từ cùng một người là ba phiếu, hoặc mặc định im lặng là chấp thuận.

## 6. Các quy tắc nghiệp vụ cốt lõi

| Mã | Quy tắc |
|---|---|
| QD-01 | Mỗi quyết định gắn với một bản sửa đổi đề nghị và tập đối tượng thay đổi xác định; không phê duyệt một bộ lọc dữ liệu có thể biến đổi |
| QD-02 | Người duyệt phải nhìn thấy giá trị hiện hành, giá trị đề xuất, căn cứ và tác động trọng yếu |
| QD-03 | Tại thời điểm quyết định và thi hành, quyền và điều kiện hiệu lực tương ứng phải còn hợp lệ |
| QD-04 | Thay điểm thành phần phải tính lại kết quả phụ thuộc theo đúng công thức và chính sách chọn lần thi |
| QD-05 | Không cho phép sửa nội dung đã được duyệt; thay nội dung tạo bản sửa đổi mới và đánh giá lại các ý kiến cần thiết |
| QD-06 | Nếu kết quả hiện hành khác phiên bản được trình duyệt, phải dừng thi hành và đối soát; không dùng cách ghi đè sau cùng thắng |
| QD-07 | Giữ nguyên kết quả, trả lại bổ sung và từ chối đề nghị là ba kết quả xử lý khác nhau |
| QD-08 | Hồ sơ bị khóa kỳ vẫn phải có đường xử lý ngoại lệ được phê duyệt; không yêu cầu mở khóa toàn bộ điểm của kỳ nếu chỉ cần sửa một hồ sơ |
| QD-09 | Mỗi quyết định được thi hành tối đa một lần về mặt nghiệp vụ; gửi lại cùng yêu cầu không tạo thêm phiên bản điểm hoặc cộng thêm tín chỉ |
| QD-10 | Thay kết quả không tự động tạo đăng ký mới, cấp chỗ học, hoàn phí hay sửa một quyết định tốt nghiệp riêng biệt |
| QD-11 | Lịch sử phải giữ được giá trị trước/sau, người thực hiện, căn cứ, phiên bản chính sách và thời điểm của từng sự kiện |
| QD-12 | Thu hồi hoặc sửa một quyết định đã thi hành cần hồ sơ đính chính tiếp theo; không xóa lịch sử để giả định quyết định cũ chưa tồn tại |

“Duyệt hàng loạt” chỉ là thao tác giao diện. Mỗi hồ sơ vẫn phải đủ điều kiện và có dấu vết riêng. Nếu một lô có hồ sơ không hợp lệ, hệ thống phải thể hiện rõ hồ sơ nào chưa được duyệt; không báo toàn bộ lô thành công khi mới xử lý một phần.

## 7. Vòng đời quyết định và vòng đời thi hành

Nên quản lý hai chiều trạng thái độc lập. Một trường “đã xử lý” không phân biệt được quyết định bị từ chối với quyết định đã duyệt nhưng cập nhật điểm thất bại.

### 7.1. Trạng thái quyết định

| Trạng thái | Ý nghĩa và chuyển tiếp chính |
|---|---|
| Nháp | Được chỉnh sửa trong phạm vi cho phép; chưa có giá trị để thi hành |
| Chờ thẩm định | Đã chốt một bản đề nghị; kiểm tra chuyên môn và căn cứ |
| Chờ quyết định | Hồ sơ đủ điều kiện trình người có thẩm quyền |
| Trả lại bổ sung | Chưa kết luận chấp thuận/từ chối; người lập bổ sung rồi gửi lại bản sửa đổi phù hợp |
| Đã phê duyệt | Nội dung đã được quyết định hợp lệ; chờ hoặc đã đến điều kiện thi hành |
| Đã từ chối | Đề nghị không được chấp thuận, có lý do; không cập nhật điểm |
| Đã thu hồi | Quyết định được rút lại theo thẩm quyền; cách xử lý phụ thuộc đã thi hành hay chưa |
| Đã được thay thế | Có quyết định mới dẫn chiếu và thay thế phạm vi xác định của quyết định cũ |

Trạng thái trả lại không dùng để che việc từ chối. Trạng thái từ chối cũng không tự động kết luận sinh viên không còn quyền khiếu nại hoặc mở hồ sơ mới; quyền đó phụ thuộc chính sách áp dụng.

### 7.2. Trạng thái thi hành

- **Chưa đủ điều kiện:** chưa được phê duyệt hoặc chưa đến thời điểm được thi hành.
- **Sẵn sàng thi hành:** quyết định được duyệt, đủ điều kiện áp dụng.
- **Đang thi hành:** đã nhận xử lý, chưa xác nhận cập nhật hoàn tất.
- **Đã thi hành:** kết quả chính thức đã chuyển sang phiên bản mới.
- **Bị chặn:** có xung đột phiên bản, đối tượng không khớp hoặc điều kiện nghiệp vụ không còn đúng.
- **Lỗi cần xử lý:** có lỗi thao tác/hệ thống, phải kiểm tra kết quả thực tế trước khi thử lại.
- **Không cần thay đổi điểm:** quyết định giữ nguyên kết quả, không có thao tác cập nhật điểm.

Theo dõi công bố và thông báo riêng bằng thời điểm, người nhận, trạng thái gửi và lần thử. “Đã gửi email” không thay thế bằng chứng thi hành.

## 8. Luồng phê duyệt chuẩn

```mermaid
flowchart TD
    A["Chốt bản đề nghị và phiên bản kết quả nguồn"] --> B{"Hồ sơ đủ điều kiện và đúng phạm vi?"}
    B -->|Thiếu căn cứ| C["Trả bổ sung và lập bản sửa đổi phù hợp"]
    C --> A
    B -->|Có| D["Thẩm định chuyên môn và tác động"]
    D --> E{"Người có thẩm quyền quyết định"}
    E -->|Từ chối| F["Lưu lý do và thông báo kết luận"]
    E -->|Chấp thuận| G{"Quyết định và phiên bản nguồn còn hợp lệ?"}
    G -->|Không| H["Chặn thi hành và đối soát hoặc trình lại"]
    G -->|Có| I["Thi hành đúng phạm vi và tính lại kết quả"]
    I --> J["Xác nhận phiên bản đích và liên kết quyết định"]
    J --> K["Theo dõi thông báo và rà soát hạ nguồn riêng"]
```

Sơ đồ mô tả nhánh có thay đổi điểm; quyết định giữ nguyên kết quả đi theo nhánh kết thúc hồ sơ mà không chạy bước ghi điểm. Điểm chặn trước thi hành bảo vệ nội dung đã duyệt khi có hồ sơ khác làm thay đổi kết quả trong thời gian chờ.

### Bước 1: Chốt hồ sơ trình duyệt

Người lập kiểm tra định danh, bằng chứng và điểm đề xuất. Hệ thống ghi nhận bản sửa đổi đề nghị, phiên bản kết quả nguồn và các chính sách áp dụng.

Nếu điểm nguồn đang có là phiên bản 12, hồ sơ phải nói rõ đang yêu cầu thay từ phiên bản 12. Không để màn hình chỉ hiện giá trị mới mà bỏ mất điểm gốc.

### Bước 2: Kiểm tra đủ điều kiện

Xác minh:

- Hồ sơ thuộc đúng cơ sở đào tạo và phạm vi phân quyền.
- Đề nghị đúng loại thủ tục, còn điều kiện xử lý hoặc có ngoại lệ được chấp nhận.
- Lần thi thuộc đúng lần đăng ký và lớp học phần.
- Bằng chứng chuyên môn đáp ứng yêu cầu.
- Không có hồ sơ khác đã thay kết quả đích khiến đề nghị này trở nên lỗi thời.
- Các tác động đặc biệt, như kết quả đã dùng cho quyết định tốt nghiệp, đã được chuyển đúng tuyến.

Không chặn hồ sơ chỉ vì điểm đề xuất giảm nếu chính sách cho phép giảm điểm. Ngược lại, không chấp thuận giảm điểm nếu chính sách của trường hợp cụ thể không cho phép loại thay đổi đó.

### Bước 3: Thẩm định

Người thẩm định xác nhận kết luận chuyên môn và cách chuyển kết luận thành thay đổi dữ liệu. Người này không được thay điểm đề xuất âm thầm trong bước xác nhận.

Nếu phát hiện thiếu bằng chứng, trả lại để bổ sung. Nếu không đồng ý về chuyên môn, ghi ý kiến và xử lý theo luồng của trường; không ngụy tạo một lần thi mới để tránh kết quả cũ.

### Bước 4: Ra quyết định trên nội dung cố định

Người quyết định xem:

1. Kết quả trước/sau và lý do.
2. Chính sách cùng căn cứ áp dụng.
3. Ý kiến thẩm định và các điểm chưa thống nhất.
4. Danh sách tác động, đặc biệt tác động không tự động giải quyết.
5. Phạm vi, điều kiện và thời điểm hiệu lực của quyết định.

Các hành động hợp lệ là phê duyệt, từ chối hoặc trả lại theo quyền được cấp. Mỗi hành động có lý do, chủ thể và thời điểm. Nếu cần chữ ký hoặc văn bản ban hành, hệ thống phải kiểm tra đủ bằng chứng đó trước khi coi quyết định hoàn tất.

### Bước 5: Kiểm tra lại trước khi thi hành

Phê duyệt không bảo đảm mọi điều kiện vẫn đúng nhiều ngày sau. Trước khi cập nhật điểm, kiểm tra lại phiên bản nguồn, tình trạng quyết định, điều kiện hiệu lực và quyền thi hành.

Nếu có thay đổi chính sách giữa hai bước, áp dụng điều khoản chuyển tiếp đã xác định. Không tự động đổi căn cứ hoặc dùng chính sách mới để thi hành một quyết định khác nội dung đã duyệt.

### Bước 6: Thi hành đúng phạm vi và xác nhận

Ghi kết quả mới, liên kết quyết định, tính lại kết quả tổng hợp và lưu lịch sử nhất quán. Nếu thay đổi một điểm thi kéo theo điểm học phần và đạt/không đạt, không được để một phần thay đổi đã chính thức còn phần kia vẫn là dữ liệu cũ.

Sau đó lập các việc rà soát hạ nguồn, cập nhật hiển thị kết quả và gửi thông báo theo quy định. Mỗi việc chưa hoàn tất có trạng thái và người chịu trách nhiệm.

## 9. Sản phẩm mẫu: quyết định thay đổi kết quả từ 4,8 lên 5,4

### 9.1. Đề nghị trình duyệt

Với hồ sơ DN-207 bản sửa đổi 2:

| Nội dung | Hiện hành, KQ-8801 phiên bản 12 | Đề nghị |
|---|---:|---:|
| Điểm quá trình | 6,0 | 6,0, giữ nguyên |
| Điểm THI-01 | 4,0 | 5,0 |
| Điểm học phần | 0,4 × 6,0 + 0,6 × 4,0 = 4,8 | 0,4 × 6,0 + 0,6 × 5,0 = 5,4 |
| Điều kiện điểm thi từ 3,0 | Đạt | Đạt |
| Điều kiện điểm tổng hợp từ 5,0 | Không đạt | Đạt |
| Kết luận học phần | Không đạt | Đạt |

Biên bản chấm lại xác nhận điểm thi 5,0. Người thẩm định kiểm tra đúng THI-01, không phải điểm quá trình và không phải lần thi của một lần đăng ký trước.

Trong chương trình CT-CNTT-K24 phiên bản 2, CSDL201 là điều kiện tiên quyết theo tiêu chí “đã đạt” cho CSDL301. Đây là quy tắc giả định của chương trình này; không suy ra từ việc hai học phần có tên gần nhau.

### 9.2. Nội dung quyết định phải thể hiện

Quyết định QD-207 chấp thuận thay điểm THI-01 từ 4,0 thành 5,0 trong DK-24018-CSDL201-02, dẫn chiếu PK-207 và DN-207 bản sửa đổi 2. Điểm học phần được tính lại thành 5,4, kết quả đạt theo chính sách đã nêu. Điểm quá trình giữ nguyên.

Quyết định dẫn chiếu kết quả nguồn phiên bản 12, người thẩm định, người có thẩm quyền phê duyệt và điều kiện thi hành. Không ghi một câu chung “duyệt nâng điểm sinh viên” vì câu đó không xác định đủ phạm vi.

Khi thi hành thành công, KQ-8801 có phiên bản 13 và liên kết QD-207. Phiên bản 12 vẫn truy vết được.

### 9.3. Kết quả nào được phép suy ra?

- Có thể đánh giá lại điều kiện đạt CSDL201 theo kết quả chính thức mới.
- Có thể chuyển việc rà soát tín chỉ tích lũy theo CT-CNTT-K24 phiên bản 2. Nếu chưa từng tích lũy qua nguồn khác và đáp ứng các điều kiện còn lại, 3 tín chỉ mới được tính một lần.
- Có thể đánh giá lại điều kiện tiên quyết của CSDL301.
- Không thể suy ra sinh viên đã đăng ký thành công CSDL301.

Giả sử CSDL301 đang hết chỗ và sinh viên ở danh sách chờ. Việc CSDL201 chuyển sang đạt chỉ có thể làm thay đổi trạng thái đủ điều kiện. Nó không cho sinh viên quyền bỏ qua thứ tự danh sách chờ, tranh suất cuối ngoài quy tắc hoặc đăng ký vào lớp trùng lịch.

Nếu SV-24018 đã đăng ký học lại CSDL201, quyết định không tự hủy lần đăng ký học lại hay hoàn học phí. Cần kiểm tra thời điểm, chính sách hủy học phần và thẩm quyền xử lý tài chính riêng.

Nếu chương trình đã ghi nhận tín chỉ tương đương từ một quyết định công nhận trước đó, phải đối chiếu để không cộng trùng 3 tín chỉ hoặc dùng sai kết quả cho điều kiện tiên quyết.

### 9.4. Hồ sơ đầu ra hoàn chỉnh và xác nhận thi hành

Bảng sau là sản phẩm nghiệp vụ của ca thành công, dùng cùng dữ kiện ở mục 3. Giả định các cá nhân được phân công có quyền trong phạm vi MH-PK-2026 phiên bản 3 tại thời điểm tương ứng; kết quả nguồn vẫn là phiên bản 12 và chưa có quyết định khác sửa cùng kết quả.

| Thành phần đầu ra | Nội dung đã chốt |
|---|---|
| Căn cứ | PK-207 và biên bản chấm lại xác nhận THI-01 đạt 5,0; DN-207 bản sửa đổi 2 |
| Chủ thể thực hiện | CB-01 lập; TD-02 thẩm định; QD-03 quyết định; TH-04 thi hành. Bốn mã là các cá nhân khác nhau trong ca mẫu |
| Phạm vi quyết định QD-207 | SV-24018; CSDL201; lớp CSDL201-HK1-2026-02; kỳ HK1-2026; DK-24018-CSDL201-02; THI-01; KQ-8801 phiên bản nguồn 12 |
| Nội dung được phê duyệt | Điểm THI-01: 4,0 → 5,0; điểm quá trình giữ 6,0; điểm học phần 4,8 → 5,4; không đạt → đạt |
| Căn cứ xác định kết quả | Công thức 40% quá trình + 60% thi; ngưỡng thi 3,0 và tổng hợp 5,0 của tình huống MH; chương trình CT-CNTT-K24 phiên bản 2 |
| Điều kiện hiệu lực và thi hành | Quyết định đã ban hành hợp lệ, chưa bị thu hồi/thay thế; chỉ thay kết quả chính thức khi thi hành thành công; phải khớp phiên bản nguồn 12 |
| Xác nhận sau thi hành | KQ-8801 phiên bản 13 do QD-207 tạo; THI-01 = 5,0; tổng hợp = 5,4; đạt; giữ nguyên lịch sử phiên bản 12 và các lần đăng ký khác |
| Việc hạ nguồn | Đơn vị học vụ đối chiếu tích lũy và công nhận tín chỉ theo CT-CNTT-K24 phiên bản 2; bộ phận đăng ký chỉ đánh giá lại tiên quyết CSDL301; học lại, học phí và tốt nghiệp chuyển người phụ trách nếu có tác động |
| Công bố và đóng hồ sơ | Thông báo kết luận cho SV-24018 trong phạm vi được phép; lưu trạng thái gửi riêng. Chỉ đóng các việc hạ nguồn khi có xác nhận, không gọi tất cả là hoàn tất chỉ vì đã đổi điểm |
| Nhận lại cùng yêu cầu | Trả “đã thi hành QD-207, phiên bản đích 13”; không tạo phiên bản điểm mới hoặc cộng tín chỉ lần nữa |

**Nhánh ngoại lệ:** Nếu trước thi hành, KQ-8801 đã lên phiên bản 13 do QD-208, ca thành công trên không còn áp dụng. Hồ sơ chuyển “bị chặn”, điểm hiện hành không bị ghi đè; người phụ trách đối soát giá trị, bản đề nghị và tác động trước khi trình lại. Không nhận một phiên bản 13 bất kỳ như bằng chứng QD-207 đã thực hiện.

Ba lựa chọn thiết kế cần bảo vệ:

1. **Chốt cả bản đề nghị lẫn phiên bản điểm:** người duyệt chịu trách nhiệm cho nội dung cụ thể, không phải mọi giá trị tương lai trên cùng hồ sơ. Vì vậy một thay đổi nguồn cần được xem xét lại, không chỉ thay số phiên bản để vượt chặn.
2. **Tách quyết định, thi hành và thông báo:** phản ánh đúng việc nào đã xảy ra. Nếu thông báo thất bại sau khi cập nhật thành công thì chỉ thử lại thông báo, không tạo biến động điểm mới.
3. **Tách quyền lợi phát sinh khỏi quyết định điểm:** CT-CNTT-K24 phiên bản 2 quyết định điều kiện hoàn thành và tiên quyết, còn chỗ học, trùng lịch, danh sách chờ và học phí chịu quy trình riêng. Cách tách này tránh biến một quyết định sửa điểm thành quyền ưu tiên học hoặc hoàn phí không được duyệt.

## 10. Những ngoại lệ dễ làm quyết định mất tính hợp lệ

| Tình huống | Xử lý cần đặc tả |
|---|---|
| Hai hồ sơ cùng yêu cầu đổi THI-01 | Có thể tiếp nhận theo chính sách nhưng phải nhận diện xung đột; trước khi quyết định/thi hành, đối soát kết quả và phạm vi, không cho hai thay đổi ghi đè nhau |
| Người lập đổi đề xuất sau khi đã thẩm định | Tạo bản sửa đổi mới; vô hiệu hóa hoặc yêu cầu xác nhận lại các ý kiến bị ảnh hưởng theo chính sách |
| Người duyệt mất quyền trước khi ra quyết định | Không cho duyệt bằng quyền cũ; chuyển người có thẩm quyền hiện tại |
| Người đã duyệt thôi nhiệm vụ trước ngày thi hành | Không mặc nhiên hủy quyết định hợp lệ đã ban hành; kiểm tra quy định hiệu lực và thẩm quyền thi hành hiện tại |
| Điểm nguồn đã thành phiên bản 13 bởi hồ sơ khác | Chặn thi hành trên phiên bản 12; lập đối chiếu và trình lại khi nội dung hoặc căn cứ đã thay đổi |
| Bằng chứng thay đổi sau khi duyệt | Không thay tài liệu ngầm; bảo toàn bản đã duyệt và xử lý hồ sơ bổ sung/đính chính |
| Kết quả sau phúc khảo thấp hơn ban đầu | Áp dụng đúng chính sách được phép giảm hay không; thể hiện rõ tác động trước khi quyết định |
| Quyết định giữ nguyên kết quả | Đóng hồ sơ với kết luận có căn cứ; không tạo lần thi, tín chỉ hoặc phiên bản điểm mới không cần thiết |
| Đã thi hành nhưng gửi thông báo lỗi | Giữ nguyên trạng thái điểm đã cập nhật; thử lại phần thông báo, không thi hành lại thay điểm |
| Đã phát hành bảng điểm hoặc quyết định tốt nghiệp | Chuyển việc rà soát/đính chính theo quy trình và thẩm quyền riêng; không âm thầm sửa văn bản đã phát hành |
| Muốn thu hồi trước khi thi hành | Người có thẩm quyền thu hồi; chặn thi hành và giữ nguyên lịch sử |
| Muốn thu hồi sau khi đã thi hành | Không tự khôi phục điểm cũ bằng thao tác xóa; cần quyết định xử lý tiếp theo, tính lại tác động và dẫn chiếu chuỗi quyết định |

Phê duyệt một phần cũng cần rõ nghĩa. Nếu đề nghị chứa hai thay đổi có thể tách độc lập, chính sách có thể cho phép tách thành hai phạm vi quyết định. Nếu hai thay đổi cùng quyết định kết quả tổng hợp, không được đánh dấu một phần là hoàn tất mà khiến kết quả chính thức tự mâu thuẫn.

## 11. Kiểm soát thi hành trùng và mất cập nhật

### 11.1. Gắn phê duyệt với bản sửa đổi

Tối thiểu phải đối chiếu được bộ giá trị:

```text
Cơ sở: MH
Đề nghị: DN-207 / bản sửa đổi 2
Quyết định: QD-207
Kết quả đích: KQ-8801 / phiên bản nguồn 12
Lần đăng ký: DK-24018-CSDL201-02
Lần thi: THI-01
Thay đổi: điểm thi 4,0 -> 5,0
Chính sách hồ sơ: MH-PK-2026 / phiên bản 3
Chương trình khóa: CT-CNTT-K24 / phiên bản 2
```

Đây là ví dụ dữ liệu đối chiếu nghiệp vụ, không phải định dạng tích hợp bắt buộc.

### 11.2. Gửi lại cùng quyết định

Sau khi QD-207 đã tạo phiên bản 13, một lần gửi lại cùng quyết định phải nhận được kết quả “đã thi hành” cùng tham chiếu phiên bản 13. Không tạo phiên bản 14 chỉ vì người dùng bấm lại hoặc hệ thống không nhận được phản hồi lần trước.

Nếu không rõ lần thực hiện trước có thành công hay không, phải tra trạng thái thi hành trước khi thử lại. Không giả định lỗi mạng có nghĩa là chưa có thay đổi dữ liệu.

### 11.3. Xung đột với quyết định khác

Nếu QD-208 đã thay cùng kết quả từ phiên bản 12 sang phiên bản 13 trước QD-207, việc nhận lại “phiên bản 13” không đủ để kết luận QD-207 đã thi hành. Phải kiểm tra quyết định nào tạo phiên bản đó.

Khi điểm nguồn thay đổi, không tự đổi điều kiện từ phiên bản 12 sang phiên bản 13 rồi tiếp tục áp dụng đề xuất cũ. Người phụ trách phải xem lại ý nghĩa của hai hồ sơ và xác định có cần thay thế đề nghị hoặc tái phê duyệt không.

## 12. Bằng chứng, thông báo và rà soát hạ nguồn

### 12.1. Dấu vết cần giữ

- Nội dung đã trình, các bản sửa đổi, lý do chuyển trạng thái.
- Ý kiến thẩm định, quyết định, căn cứ ủy quyền và bằng chứng ban hành.
- Kết quả trước/sau, phiên bản nguồn/đích và thời điểm thi hành thực tế.
- Tham chiếu chính sách, chương trình khóa và công thức đã áp dụng.
- Các việc rà soát tác động, người nhận xử lý và kết quả xác nhận.
- Các lần công bố, thông báo hoặc phát hành lại tài liệu liên quan.

Phải phân biệt ngày ký, ngày có hiệu lực, ngày cập nhật hệ thống và ngày thông báo. Nếu chính sách cho phép hiệu lực từ một thời điểm trước ngày cập nhật, vẫn lưu đúng thời điểm thao tác thực tế; không sửa nhật ký để tạo cảm giác đã cập nhật từ trước.

### 12.2. Thông báo vừa đủ

Sinh viên cần biết kết luận, kết quả được áp dụng, căn cứ ở mức được phép công khai và cách thực hiện bước tiếp theo theo chính sách. Người thi hành cần biết phạm vi cập nhật. Đơn vị xét tốt nghiệp cần nhận thông tin tác động có liên quan.

Không gửi bài thi, thông tin người chấm hoặc dữ liệu sinh viên khác cho mọi người trong danh sách nhận. Quyền xem quyết định không tự động bao gồm quyền xem toàn bộ bằng chứng. Thời hạn lưu và quyền truy cập phải theo chính sách của cơ sở đào tạo và yêu cầu pháp lý được đơn vị có trách nhiệm xác nhận.

### 12.3. Theo dõi công việc sau quyết định

Một hồ sơ có thể hiển thị:

- Quyết định: đã phê duyệt.
- Thi hành điểm: đã hoàn tất.
- Rà soát tích lũy: đã xác nhận.
- Rà soát hồ sơ tốt nghiệp: đang chờ đơn vị phụ trách.
- Thông báo sinh viên: gửi thành công.

Cách thể hiện này trung thực hơn một nhãn “hoàn tất” khi còn quyết định liên quan chưa được xử lý.

Các chỉ số hữu ích gồm thời gian chờ thẩm định, thời gian từ duyệt đến thi hành, số hồ sơ bị chặn do lệch phiên bản, số lần trả bổ sung theo nguyên nhân và số tác động hạ nguồn quá hạn theo thời hạn của trường. Không dùng tỷ lệ tăng điểm làm mục tiêu đánh giá chất lượng phê duyệt.

## 13. Tiêu chí nghiệm thu nghiệp vụ

### AC-01: Đúng lần thi và lần đăng ký

**Cho trước** sinh viên có hai lần đăng ký CSDL201 và nhiều lần thi,  
**khi** thi hành QD-207,  
**thì** chỉ THI-01 của DK-24018-CSDL201-02 bị thay đổi; những lần khác giữ nguyên và kết quả tổng hợp được tính theo quy tắc chọn kết quả áp dụng.

### AC-02: Không tự duyệt

**Cho trước** chính sách MH cấm người lập tự quyết định,  
**khi** chính người lập dùng một vai trò khác để phê duyệt DN-207,  
**thì** hành động bị chặn theo danh tính người thực hiện, không chỉ theo tên vai trò đang chọn.

### AC-03: Chặn đề nghị lỗi thời

**Cho trước** đề nghị dẫn chiếu phiên bản 12 nhưng kết quả hiện hành đã đổi bởi quyết định khác,  
**khi** yêu cầu thi hành được gửi,  
**thì** không ghi đè điểm, hồ sơ được đánh dấu xung đột và có việc đối soát.

### AC-04: Giữ nguyên kết quả

**Cho trước** kết luận phúc khảo xác nhận điểm cũ đúng,  
**khi** quyết định giữ nguyên được phê duyệt hợp lệ,  
**thì** hồ sơ được kết thúc với căn cứ và thông báo phù hợp, không phát sinh tín chỉ hoặc phiên bản điểm mới do thao tác này.

### AC-05: Không thi hành hai lần

**Cho trước** QD-207 đã tạo phiên bản 13,  
**khi** cùng yêu cầu thi hành được gửi lại,  
**thì** trả trạng thái đã thực hiện và tham chiếu phiên bản 13, không tạo thêm biến động.

### AC-06: Thay đổi nội dung sau thẩm định

**Cho trước** bản sửa đổi 2 đã được thẩm định với điểm đề xuất 5,0,  
**khi** người lập muốn đổi thành 5,5,  
**thì** phải lập bản sửa đổi mới và thực hiện lại các bước phê duyệt bị ảnh hưởng; không dùng ý kiến cho bản cũ như thể đã duyệt 5,5.

### AC-07: Đạt tiên quyết không đồng nghĩa có chỗ học

**Cho trước** điểm mới giúp sinh viên đạt điều kiện tiên quyết CSDL301 nhưng lớp đích hết chỗ,  
**khi** kết quả được tính lại,  
**thì** không tự đăng ký thành công; việc xếp chỗ, danh sách chờ và kiểm tra trùng lịch vẫn tuân thủ quy trình đăng ký.

### AC-08: Giữ đúng trạng thái khi thông báo thất bại

**Cho trước** điểm đã được thi hành thành công nhưng gửi thông báo lỗi,  
**khi** cán bộ mở lại hồ sơ,  
**thì** thấy điểm mới và trạng thái thông báo lỗi riêng; thử lại thông báo không chạy lại thay điểm.

### AC-09: Không cộng trùng tín chỉ đã công nhận

**Cho trước** CSDL201 đã được thỏa mãn bởi một bản ghi công nhận tín chỉ còn hiệu lực,  
**khi** kết quả nội bộ mới được chuyển sang đạt,  
**thì** đối chiếu quy tắc chọn nguồn hoàn thành của CT-CNTT-K24 phiên bản 2 trước khi cập nhật tích lũy; không cộng tự động thêm 3 tín chỉ cho cùng yêu cầu chương trình.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| “Sửa điểm CSDL201 cho SV-24018” mà không ghi lần đăng ký/lần thi | Dùng học phần làm định danh kết quả; có thể sửa nhầm điểm của lần học lại hoặc lần thi khác | Sai: chỉ mã học phần → Đúng: chốt DK-24018-CSDL201-02, THI-01, KQ-8801 phiên bản 12 và thành phần cần sửa |
| Chấp thuận kết luận chấm lại rồi hiển thị ngay điểm chính thức | Gộp kết luận chuyên môn với quyết định và thi hành; người học thấy kết quả chưa đủ hiệu lực | Giữ điểm hiện hành, ghi riêng kết quả đề xuất và trạng thái phê duyệt; chỉ chuyển điểm chính thức sau xác nhận thi hành theo MH |
| Người lập đổi vai trò tài khoản để tự duyệt | Chỉ kiểm tra tên vai trò, bỏ qua danh tính và xung đột lợi ích; vi phạm phân tách trách nhiệm | Kiểm tra cá nhân lập/thẩm định/quyết định và phạm vi quyền theo MH-PK-2026 phiên bản 3; thay bằng người được giao hợp lệ |
| Đổi đề xuất 5,0 thành 5,5 nhưng giữ ý kiến thẩm định cũ | Cho sửa nội dung đã chốt; người duyệt bị gán trách nhiệm cho kết quả chưa xem | Tạo bản sửa đổi mới, lưu bản cũ và xác định lại các bước thẩm định/phê duyệt bị ảnh hưởng |
| Bỏ kiểm tra phiên bản vì điểm thi hiện tại vẫn giống số cũ | Chỉ so một ô điểm, bỏ qua điểm quá trình hoặc công thức liên quan; quyết định và tổng hợp bị lệch căn cứ | Đối chiếu cả phiên bản nguồn và phạm vi thay đổi; chặn, đối soát và trình lại tác động nếu nguồn đã đổi |
| Gửi lại QD-207 khi thông báo lỗi rồi tạo phiên bản 14 | Coi lỗi gửi thông báo là lỗi thay điểm; phát sinh thi hành trùng | Tra quyết định tạo phiên bản 13; trả “đã thi hành” nếu đúng QD-207, chỉ thử lại công việc còn lỗi |
| Tự cộng 3 tín chỉ và tự cấp suất CSDL301 sau khi điểm đạt | Trộn kết quả điểm với hoàn thành chương trình và phân bổ chỗ; có thể cộng trùng tín chỉ công nhận, vượt danh sách chờ hoặc trùng lịch | Đối chiếu nguồn hoàn thành theo CT-CNTT-K24 phiên bản 2; chỉ đánh giá lại tiên quyết, rồi áp dụng chính sách đăng ký và quy tắc chỗ học riêng |

## Bài thực hành

Dùng dữ kiện MH, CT-CNTT-K24 phiên bản 2 và DN-207 ở trên, trừ dữ kiện thay thế nêu tại từng bài. Bốn ca độc lập, không cộng dồn. Với mỗi bài, lập một dòng kết luận gồm trạng thái đề nghị/quyết định, trạng thái thi hành, kết quả chính thức hoặc dự kiến và việc tiếp theo.

1. **Tính toán và lập nội dung trình duyệt:** Kết luận chấm lại là 3,5 thay vì 5,0; điểm quá trình vẫn 6,0, điểm thi hiện hành 4,0 và kết quả nguồn vẫn phiên bản 12. MH-PK-2026 phiên bản 3 cho phép giảm điểm; đề nghị đang chờ quyết định. Tính điểm tổng hợp dự kiến, xác định đạt/không đạt và liệt kê ba thông tin thay đổi/căn cứ người duyệt phải nhìn thấy. Chỉ rõ điểm nào còn chính thức khi chưa thi hành.
2. **Xử lý gửi lại:** QD-207 đã được phê duyệt và thi hành thành công từ phiên bản 12 sang 13 với điểm tổng hợp 5,4, nhưng hệ thống thông báo bị lỗi. Cán bộ gửi lại cùng yêu cầu thi hành. Nêu thông tin phải đối chiếu để kết luận đã thi hành, trạng thái trả về và đúng phần được thử lại; chỉ rõ có tạo phiên bản mới không.
3. **Xung đột trước thi hành:** QD-207 đang dựa trên phiên bản 12, nhưng một quyết định khác đã sửa điểm quá trình từ 6,0 thành 7,0 và tạo phiên bản 13; điểm thi hiện hành vẫn là 4,0. Có được áp dụng trực tiếp đề xuất điểm thi 5,0 của DN-207 không? Tính kết quả hiện hành và kết quả dự kiến nếu đề xuất được trình lại, rồi liệt kê dữ liệu cần trình lại và điều kiện để kết quả dự kiến thành chính thức.
4. **Thiết kế kiểm soát tác động:** QD-207 đã có hiệu lực với điểm 5,4, giúp SV-24018 đạt tiên quyết CSDL301 theo CT-CNTT-K24 phiên bản 2. Sinh viên đòi được cấp ngay suất cuối. Riêng bài này, bổ sung chính sách giả định MH-DK-2026 phiên bản 2: xét danh sách chờ theo thứ tự người đủ điều kiện, không cho đăng ký trùng lịch và không có ưu tiên do phúc khảo. Lớp CSDL301-A trùng lịch OOP201 sinh viên đang học; lớp CSDL301-B không trùng lịch, còn một suất nhưng SV-24018 đứng thứ hai sau một người còn đủ điều kiện. Lập bảng kết luận cho hai lớp và viết ba tiêu chí Cho trước–Khi–Thì kiểm soát tiên quyết, trùng lịch và tranh suất cuối. Nêu vì sao QD-207 không đủ để tự cấp chỗ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Điểm dự kiến = 0,4 × 6,0 + 0,6 × 3,5 = **4,5**. Ngưỡng thi 3,0 được đáp ứng nhưng tổng hợp dưới 5,0 nên vẫn không đạt. Phải cho thấy điểm thi 4,0 → 3,5; tổng hợp 4,8 → 4,5 và căn cứ MH cho phép giảm, thay vì chỉ ghi “không đổi trạng thái đạt”. Đề nghị chờ quyết định, chưa đủ điều kiện thi hành; điểm chính thức còn 4,8 với THI-01 = 4,0 vì kết quả tính toán chưa phải quyết định đã thực hiện.
2. **Bài 2:** Đối chiếu QD-207, phạm vi đã duyệt và phiên bản 13 **do chính QD-207 tạo**. Trả “đã thi hành”, dẫn chiếu phiên bản 13, tổng hợp 5,4; quyết định vẫn đã phê duyệt. Chỉ thử lại thông báo hoặc công việc chưa hoàn tất tương ứng, không tạo phiên bản 14. Lý do là lỗi thông báo không phủ định biến động điểm đã được xác nhận.
3. **Bài 3:** Chặn thi hành QD-207 dựa trên phiên bản 12 dù điểm thi vẫn 4,0. Kết quả hiện hành theo dữ kiện mới là 0,4 × 7,0 + 0,6 × 4,0 = **5,2**; đề xuất mới cho THI-01 = 5,0 cho tổng hợp **5,8**. Cần đối soát quyết định tạo phiên bản 13, dẫn chiếu điểm quá trình 7,0, phiên bản nguồn mới, công thức, kết quả trước/sau và tác động cập nhật. Quyết định cũ không bị âm thầm sửa; bản đề nghị mới phải được thẩm định/phê duyệt lại theo phạm vi ảnh hưởng rồi thi hành hợp lệ. 5,8 còn là dự kiến, không chính thức chỉ vì tính được.
4. **Bài 4:** Quyết định điểm đã thi hành, tổng hợp chính thức 5,4; việc cấp chỗ chưa được quyết định bằng QD-207. Bảng kết luận và tiêu chí có thể viết như sau:

   | Lớp | Tiên quyết | Điều kiện còn lại | Kết luận |
   |---|---|---|---|
   | CSDL301-A | Đạt theo CT-CNTT-K24 phiên bản 2 | Trùng OOP201 | Không tự đăng ký; phải xử lý lịch theo MH-DK-2026 phiên bản 2 |
   | CSDL301-B | Đạt theo CT-CNTT-K24 phiên bản 2 | Không trùng lịch, nhưng đứng sau một người đủ điều kiện với một suất | Tiếp tục danh sách chờ, không nhảy lên đầu nhờ quyết định sửa điểm |

   - Cho trước QD-207 đã thi hành và CSDL201 là tiên quyết “đã đạt” của CSDL301 theo chương trình khóa, khi đánh giá lại điều kiện, thì ghi nhận đạt tiên quyết nhưng không tạo lần đăng ký CSDL301.
   - Cho trước CSDL301-A trùng OOP201 và chính sách không cho trùng lịch, khi yêu cầu đăng ký, thì chặn vì xung đột lịch dù tiên quyết đã đạt.
   - Cho trước CSDL301-B còn một suất, SV-24018 đứng thứ hai và người đầu còn đủ điều kiện, khi phân bổ theo MH-DK-2026 phiên bản 2, thì không cấp suất cho SV-24018 bằng quyền ưu tiên phúc khảo; không xác nhận cùng suất cho cả hai người.

   QD-207 chỉ thay đổi kết quả trong phạm vi của nó. Chương trình khóa và chính sách đăng ký có chức năng khác nhau, nên đủ tiên quyết không đồng nghĩa đủ mọi điều kiện hoặc có quyền chiếm suất cuối.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao kết luận chấm lại 5,0 chưa đủ để coi điểm chính thức đã thay đổi?
2. Một người có quyền quản trị dữ liệu có mặc nhiên được phê duyệt sửa điểm không? Phải kiểm tra thêm gì?
3. Vì sao phải lưu riêng ngày ký, ngày hiệu lực, ngày cập nhật hệ thống và ngày thông báo?
4. Quyết định giữ nguyên điểm khác với trả lại bổ sung và từ chối đề nghị như thế nào?
5. Nếu CSDL201 đã được thỏa mãn bằng công nhận tín chỉ, vì sao kết quả nội bộ vừa đạt không được tự cộng thêm 3 tín chỉ?
6. Muốn thu hồi quyết định sau khi đã thi hành thì vì sao không chỉ xóa phiên bản điểm mới để quay về số cũ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Kết luận chấm lại là căn cứ chuyên môn, còn quyết định cần đúng thẩm quyền và nội dung. Trong MH, chỉ sau thi hành thành công kết quả mới thay điểm chính thức; gộp ba sự kiện sẽ làm công bố một kết quả chưa được áp dụng hợp lệ.
2. Không. Phải kiểm tra quyền nghiệp vụ có hiệu lực tại thời điểm hành động, phạm vi cơ sở, loại quyết định, ủy quyền và phân tách người lập/thẩm định/quyết định. Khả năng sửa dữ liệu về kỹ thuật không phải căn cứ thẩm quyền học vụ.
3. Bốn mốc trả lời bốn sự kiện khác nhau và có thể không trùng nhau. Tách chúng giúp xác định quyết định áp dụng khi nào, dữ liệu thực tế đổi khi nào và người học biết khi nào mà không sửa nhật ký theo ngày hiệu lực.
4. Giữ nguyên là một kết luận có căn cứ rằng kết quả cũ được giữ; trả bổ sung chưa chấp thuận hay từ chối, còn từ chối là không chấp thuận đề nghị có lý do. Phân biệt giúp đóng hồ sơ đúng nghĩa và không tạo phiên bản điểm giả cho việc giữ nguyên.
5. Tín chỉ tích lũy phản ánh hoàn thành yêu cầu chương trình, không phải tổng số bản ghi đạt. Phải đối chiếu nguồn hoàn thành và quy tắc chọn kết quả của CT-CNTT-K24 phiên bản 2 để tránh tính hai lần cùng yêu cầu.
6. Xóa sẽ làm mất căn cứ đã tác động đến tích lũy, hồ sơ đăng ký hoặc văn bản phát hành. Cần quyết định xử lý tiếp theo đủ thẩm quyền, dẫn chiếu chuỗi cũ, tính lại tác động và giữ giá trị trước/sau để truy vết.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ xác định được cơ sở, học phần, lớp học phần, kỳ học, lần đăng ký và lần thi; kiểm thử có hai lần học cùng học phần không sửa nhầm.
- [ ] Bản đề nghị và bằng chứng có phiên bản cố định, giá trị trước/sau và phần giữ nguyên khớp nội dung được duyệt.
- [ ] Chính sách phúc khảo, chính sách tính điểm và chương trình khóa được dẫn chiếu riêng với phiên bản và căn cứ áp dụng.
- [ ] Người lập, thẩm định và quyết định đáp ứng quy tắc phân tách của MH; đổi vai trò trên cùng danh tính không vượt được kiểm soát.
- [ ] Phép tính 4,8 → 5,4 và nhánh giảm còn 4,5 đúng công thức, quy tắc làm tròn và cả hai ngưỡng đạt.
- [ ] Quyết định, thi hành và thông báo có trạng thái riêng; lỗi gửi thông báo sau thành công không biến thành lỗi cập nhật điểm.
- [ ] Thi hành trên phiên bản nguồn đã đổi bị chặn; hồ sơ phải đối soát thay vì tự chuyển tham chiếu sang bản mới.
- [ ] Gửi lại cùng quyết định xác định đúng phiên bản đích do quyết định đó tạo, không thêm biến động hoặc tích lũy trùng.
- [ ] Kết quả mới chỉ đánh giá lại tiên quyết theo CT-CNTT-K24 phiên bản 2, không bỏ kiểm tra trùng lịch, thứ tự danh sách chờ hay phân bổ suất cuối.
- [ ] Đã đối chiếu học lại và nguồn công nhận tín chỉ; không tự hủy đăng ký, hoàn học phí hoặc tính hai lần cùng yêu cầu chương trình.
- [ ] Thu hồi sau thi hành và tác động tới tốt nghiệp/bảng điểm đã phát hành có người xử lý và quyết định tiếp theo, không xóa lịch sử.
- [ ] Người nhận chỉ xem phần quyết định/bằng chứng được phép; mỗi việc hạ nguồn còn mở có trạng thái và người chịu trách nhiệm.

## Điểm chốt

Phê duyệt thay đổi kết quả là quyết định có phạm vi và căn cứ cụ thể, không phải quyền sửa ô điểm. Mô hình tốt phải trả lời được **ai duyệt nội dung nào, trên phiên bản nào, theo chính sách nào, có hiệu lực khi nào, đã thi hành chưa và còn tác động nào chưa được giải quyết**.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu và đối chiếu thiết kế; các quy tắc MH trong bài vẫn là giả định. Khi triển khai, phải xác nhận văn bản đang áp dụng, quy chế của cơ sở đào tạo và phiên bản dành cho khóa/hồ sơ; không lấy thủ tục của cơ sở nước ngoài làm quy định bắt buộc tại Việt Nam.

1. [Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, ban hành Quy chế đào tạo trình độ đại học](https://vanban.chinhphu.vn/?docid=203159&pageid=27160). Tra cứu văn bản gốc về khung đào tạo đại học để xác định các nội dung đánh giá kết quả cần đối chiếu với quy chế cụ thể của cơ sở, không suy ra MH là quy định pháp luật.
2. [UCL Academic Manual — Chapter 6, Section 7: Academic Appeals Procedure](https://www.ucl.ac.uk/study/current-students/academic-manual/chapters/chapter-6-student-casework-framework/section-7-academic-appeals-procedure). Tham khảo một thủ tục khiếu nại học thuật của cơ sở đào tạo để đối chiếu vai trò xử lý, luồng xem xét và kết quả quyết định; phân biệt với phúc khảo chấm lại trong tình huống MH.
3. [Office of the Independent Adjudicator for Higher Education — Good Practice Framework: Handling complaints and academic appeals](https://www.oiahe.org.uk/resources-and-publications/good-practice-framework/handling-complaints-and-academic-appeals/). Tra cứu thực hành xử lý khiếu nại và kháng nghị học thuật, nhất là xem xét công bằng, căn cứ và thông báo kết quả; đây là hướng dẫn trong bối cảnh Anh và Wales.
