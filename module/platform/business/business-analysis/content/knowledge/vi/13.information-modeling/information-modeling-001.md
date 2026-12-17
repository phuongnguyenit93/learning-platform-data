# Xác định khái niệm nghiệp vụ và mô hình miền

Trong một cuộc khảo sát, “phiếu”, “lần gửi”, “hồ sơ”, “người duyệt” và “kết quả” có thể được dùng thay nhau dù chỉ các sự vật khác nhau. Nếu chưa thống nhất nghĩa, BA có thể viết yêu cầu đúng về câu chữ nhưng nhóm phát triển và nghiệp vụ lại hiểu thành những hành vi khác nhau.

Bài mở đầu chương **Mô hình thông tin** của module Business Analysis hướng dẫn cách tìm khái niệm, đặt phạm vi nghĩa, xác định quan hệ và kiểm chứng mô hình bằng tình huống. Kết quả hỗ trợ đặc tả, mô hình quy trình, quy tắc quyết định, nghiệm thu và đối soát dữ liệu; chưa cần quyết định cấu trúc cơ sở dữ liệu.

## 1. Mô hình miền trả lời những câu hỏi nào?

Trong bài, **mô hình miền ở mức khái niệm** là cách mô tả có chọn lọc những khái niệm nghiệp vụ quan trọng, đặc điểm, quan hệ và ràng buộc của chúng trong một phạm vi đã xác định. Mục đích là cùng hiểu bài toán trước khi chốt cách triển khai.

IBM mô tả mô hình dữ liệu khái niệm là góc nhìn ở mức cao gồm các loại thực thể, đặc điểm, ràng buộc và quan hệ; mô hình vật lý đi sâu vào cách lưu trữ. Đây là một cách phân biệt hữu ích cho hoạt động phân tích ở bài này. Xem [IBM: Data Modeling](https://www.ibm.com/think/topics/data-modeling).

Mô hình cần giúp trả lời:

- Đang nói đến loại sự vật, sự kiện hoặc hồ sơ nào?
- Làm sao biết hai bản mô tả đang chỉ cùng một đối tượng?
- Một đối tượng liên quan đến những đối tượng nào, với số lượng tối thiểu và tối đa ra sao?
- Điều kiện nào phải luôn đúng trong phạm vi nghiệp vụ?
- Dữ liệu nào cần giữ theo lịch sử để giải thích một quyết định đã xảy ra?
- Những từ nào có nghĩa khác nhau giữa các bộ phận hoặc hệ thống?

Ví dụ, muốn đo thời gian chờ của phiếu, chỉ có “Phiếu” và “Người duyệt” có thể chưa đủ. Cần làm rõ lượt chờ, mốc vào hàng và mốc bắt đầu xử lý; nếu có nhiều lượt thì phải biết mốc nào thuộc lượt nào.

### 1.1. Phân biệt với các tài liệu gần nhau

| Tài liệu/mô hình | Trọng tâm | Ví dụ trong bài toán phiếu |
|---|---|---|
| Bảng thuật ngữ | Tên gọi và định nghĩa | “Cấp duyệt” khác “người bắt đầu xử lý” |
| Mô hình miền khái niệm | Khái niệm, quan hệ, ràng buộc | Một phiếu có thể có nhiều lần gửi |
| BPMN hoặc mô hình quy trình | Công việc, thứ tự, phối hợp | Kiểm tra tiền rồi kiểm tra chứng từ |
| Mô hình trạng thái | Thay đổi hợp lệ của một đối tượng | Từ cần bổ sung sang chờ giám đốc |
| Bảng quyết định | Kết quả theo tập điều kiện | Đủ điều kiện và từ 20 triệu thì chọn giám đốc |
| Từ điển dữ liệu chi tiết | Ý nghĩa, miền giá trị, đơn vị và quy tắc của dữ liệu | Số tiền tính bằng đồng; thời điểm thuộc múi giờ nào |
| Mô hình dữ liệu logic/vật lý | Chi tiết cấu trúc để thiết kế dữ liệu | Thuộc tính, khóa và cách lưu theo mức thiết kế tương ứng |

Các tài liệu cần nối với nhau. Mũi tên “có kết quả” trong mô hình miền không diễn tả thứ tự xử lý. Ngược lại, một lưu đồ đúng thứ tự chưa trả lời có cần giữ nhiều kết quả theo nhiều lần gửi hay không.

“Mô hình miền” cũng có thể được dùng trong thiết kế phần mềm với hành vi và quy tắc được hiện thực hóa trong mã. Bài tập này dùng nghĩa mô hình khái niệm cho BA, chưa yêu cầu tạo lớp chương trình hoặc áp dụng toàn bộ một phương pháp thiết kế.

### 1.2. Một mô hình có phạm vi, không phải bản sao toàn doanh nghiệp

Trước khi vẽ, viết một câu phạm vi. Ví dụ: “Mô hình phục vụ tiếp nhận, trả lại và định tuyến phiếu đến lúc người đúng cấp bắt đầu xử lý; chưa mô hình kết quả phê duyệt hoặc thanh toán.”

Đưa vào mô hình khái niệm cần thiết để giải thích phạm vi đó. Không thêm kho hàng, hợp đồng, ngân hàng và cơ cấu công ty chỉ vì chúng có thể liên quan ở giai đoạn khác.

Cùng một từ có thể có nghĩa khác nhau ở hai phạm vi. “Khách hàng” trong bán hàng có thể là bên mua; trong hỗ trợ, người liên hệ mở yêu cầu chưa chắc là bên thanh toán. Cần ghi nghĩa và ánh xạ khi trao đổi, không mặc nhiên gộp. Tư duy phân chia mô hình có ranh giới và nêu quan hệ giữa chúng được giải thích trong [Martin Fowler: Bounded Context](https://martinfowler.com/bliki/BoundedContext.html).

Ranh giới nghĩa không tự động quyết định ranh giới dịch vụ hoặc số lượng hệ thống cần xây. Trước hết, nó giúp biết ở đâu một định nghĩa được dùng nhất quán.

## 2. Tìm ứng viên khái niệm từ câu chuyện nghiệp vụ

### 2.1. Thu thập từ tình huống thật hoặc giả lập có nguồn

Nguồn khai thác có thể là phát biểu của người dùng, biểu mẫu, quy trình, báo cáo, ca lỗi, hợp đồng tích hợp và các quyết định nghiệp vụ đã xác nhận. BA ghi rõ nguồn của mỗi thông tin, thay vì coi mọi tên trường đang có là định nghĩa đúng.

Trong tình huống phiếu của bài, dữ kiện bắt buộc là:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ, đủ chứng từ: trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Từ đó, có thể ghi các ứng viên: phiếu, số tiền, chứng từ, lần gửi, kết quả tiếp nhận, cấp duyệt, lượt chờ và thời điểm bắt đầu xử lý. “Lần gửi” và “lượt chờ” là ứng viên được đề xuất để làm rõ lịch sử và phép đo, chưa phải cấu trúc bắt buộc đã được mô tả chi tiết trong đề.

### 2.2. Không biến mọi danh từ thành một hộp

Phân loại sơ bộ giúp tránh sơ đồ quá nhiều đối tượng:

| Ứng viên | Cách xem xét | Câu hỏi quyết định |
|---|---|---|
| Phiếu đề nghị | Khái niệm có định danh và vòng đời riêng | Cần theo dõi cùng phiếu qua các lần sửa không? |
| Số tiền | Thuộc tính/giá trị có đơn vị | Giá trị được khai báo ở phiên bản hoặc lần gửi nào? |
| Trưởng bộ phận | Cấp/vai trò trong quy tắc | Đang nói về cấp có thẩm quyền hay một người cụ thể? |
| Kiểm tra số tiền | Hoạt động | Có cần lưu kết quả, thời điểm và căn cứ của hoạt động không? |
| Chờ duyệt | Trạng thái của đối tượng trong phạm vi | Có nhiều lượt vào hàng cần phân biệt không? |
| Lượt chờ duyệt | Khái niệm lịch sử ứng viên | Có cần đo từng khoảng chờ với mốc riêng không? |
| Đủ chứng từ | Kết quả đánh giá/tình trạng | Ai xác định, dựa vào bộ chứng từ tại thời điểm nào? |
| Tỷ lệ sai cấp | Chỉ số suy ra | Cần dữ liệu gốc nào để tính lại? |

Một khái niệm không bắt buộc là vật thể hữu hình. Một lần định tuyến hoặc một lượt chờ cũng có thể đáng mô hình hóa nếu cần nhận diện, quan hệ và lịch sử riêng. Ngược lại, một danh từ như “màu nhãn” thường không phải khái niệm nghiệp vụ cốt lõi của ví dụ này.

### 2.3. Ba câu hỏi để tách hoặc gộp

**Có cùng nghĩa không?** “Phiếu chi” và “phiếu đề nghị” có thể là hai khái niệm khác nhau. Không gộp chỉ vì đều gọi tắt là phiếu.

**Có cùng vòng đời và định danh không?** Phiếu vẫn là cùng phiếu nhưng có thể được gửi lại. Nếu cần biết kết quả của từng lần gửi, tách lần gửi khỏi phiếu.

**Có cần theo dõi độc lập không?** Một địa chỉ chỉ dùng như thông tin giao nhận có thể được mô tả là giá trị. Nếu nghiệp vụ quản lý địa điểm có mã riêng, người phụ trách và lịch sử hoạt động, cần xem xét khái niệm địa điểm riêng. Không có một cách tách đúng cho mọi phạm vi.

Không gộp hai người chỉ vì trùng tên, số điện thoại hoặc địa chỉ. Muốn hợp nhất nhận diện phải có quy tắc và bằng chứng được xác nhận; dữ liệu giống nhau chưa đủ chứng minh cùng đối tượng.

## 3. Đặt tên và định nghĩa để dùng chung

### 3.1. Mẫu mục từ

```text
Tên khái niệm:
Định nghĩa trong phạm vi:
Ví dụ và phản ví dụ:
Cách nhận diện:
Quan hệ chính:
Quy tắc liên quan:
Từ đồng nghĩa hoặc từ cần tránh:
Nguồn xác nhận, giả định và câu hỏi còn mở:
```

Định nghĩa tốt diễn tả khái niệm là gì và điều gì phân biệt nó, không chỉ lặp tên. “Lượt chờ là một lượt đang chờ” chưa đủ. Có thể đề xuất: “Một khoảng phiếu được đặt vào một hàng chờ duyệt cụ thể, có mốc vào hàng và cách kết thúc theo quy tắc đo đã thống nhất.”

Đưa định nghĩa vào hội thoại, user story và ca nghiệm thu để thử xem có diễn tả được công việc hay không. Ngôn ngữ dùng chung cần tiến triển cùng hiểu biết về miền; đây là ý chính của [Martin Fowler: Ubiquitous Language](https://martinfowler.com/bliki/UbiquitousLanguage.html).

### 3.2. Ví dụ bảng thuật ngữ nhỏ

| Khái niệm | Định nghĩa đề xuất trong mô hình phiếu | Phân biệt cần giữ |
|---|---|---|
| Phiếu đề nghị | Hồ sơ nghiệp vụ được theo dõi liên tục trong phạm vi tiếp nhận và định tuyến | Không phải từng lần truyền dữ liệu |
| Lần gửi phiếu | Một lần gửi nội dung phiếu để được kiểm tra theo quy tắc | Không tự coi một bản truyền lại của cùng lần gửi là lần nghiệp vụ mới |
| Kết quả tiếp nhận | Kết luận kiểm tra của một lần gửi: cần sửa tiền, cần bổ sung hoặc đủ điều kiện định tuyến | Không phải kết quả phê duyệt cuối cùng |
| Cấp duyệt | Loại thẩm quyền được chọn theo quy tắc số tiền khi phiếu đủ điều kiện | Không đồng nghĩa tên cá nhân đang giữ vai trò |
| Lượt chờ duyệt | Khoảng chờ có nhận diện và mốc thời gian riêng sau khi định tuyến | Không phải toàn bộ tuổi của phiếu |

Các định nghĩa trên là cách mô hình hóa được đề xuất để học tập. Chính sách nhận diện lần gửi, gửi lại, tạo lượt chờ mới và sửa phiếu trong hàng chờ vẫn cần xác nhận nếu áp dụng vào dự án thật.

## 4. Làm rõ định danh, thuộc tính và thời gian

### 4.1. Định danh khác tên hiển thị

Định danh trả lời “đây có phải cùng đối tượng đã nói tới trước không?”. Mã phiếu có thể phục vụ nhận diện phiếu, còn tên người gửi chỉ là thông tin mô tả người gửi. Không dùng một trường dễ trùng hoặc thay đổi làm căn cứ gộp đối tượng nếu chưa có quy tắc.

Với mỗi mã, cần hỏi:

- Mã duy nhất trong phạm vi nào: toàn tổ chức, một đơn vị, một năm hay một nguồn?
- Mã có thay đổi, tái sử dụng hoặc bị nhập sai không?
- Một đối tượng có thể có mã khác nhau tại hai hệ thống không? Ánh xạ ở đâu?
- Làm sao nhận diện một bản gửi lại so với một yêu cầu nghiệp vụ mới?

Ở mức khái niệm, chưa cần chọn mã tự tăng, UUID hoặc loại chỉ mục. Tuy nhiên, phải biết quy tắc nhận diện nghiệp vụ cần bảo vệ để thiết kế sau này không vô tình gộp nhầm hoặc tạo trùng.

### 4.2. Thuộc tính phải thuộc đúng đối tượng và đúng thời điểm

“Số tiền của phiếu” có thể là số đang soạn hoặc số đã gửi ở một lần trước. Nếu chỉ có một giá trị bị ghi đè, BA không thể giải thích vì sao phiếu từng được chọn cấp khác.

Ví dụ bổ sung: cùng phiếu được gửi lần đầu với 19.999.999 đồng và thiếu chứng từ; người gửi sửa thành 20.000.000 đồng rồi gửi lại khi đủ chứng từ. Muốn kiểm tra từng kết quả, cần biết số tiền và bộ chứng từ dùng cho từng lần gửi. Không lấy nội dung hiện tại để kết luận lịch sử trước đó sai.

Một đề xuất trong bài là giữ **nội dung tại thời điểm gửi** với mỗi lần gửi, có tham chiếu đến chứng từ hoặc phiên bản bằng chứng tương ứng. Đây là yêu cầu giữ nghĩa lịch sử, chưa quyết định lưu bản sao toàn bộ hay tham chiếu phiên bản.

| Dữ liệu | Nơi có ý nghĩa trong mô hình đề xuất | Điểm phải làm rõ |
|---|---|---|
| Mã phiếu | Phiếu | Phạm vi duy nhất và cách dùng qua các lần sửa |
| Số tiền đã gửi | Nội dung của lần gửi | Đơn vị đồng, giá trị giữ theo lần gửi |
| Tình trạng chứng từ được đánh giá | Kết quả tiếp nhận của lần gửi | Căn cứ nào chứng minh đủ/thiếu tại thời điểm kiểm tra |
| Cấp được chọn | Lần định tuyến | Kết quả thực tế, không ghi đè khi sửa sai |
| Thời điểm vào hàng | Lượt chờ duyệt | Mốc gắn với đúng lượt |
| Thời điểm bắt đầu xử lý | Lượt chờ duyệt | Sự kiện nào được coi là bắt đầu; mốc có thể chưa có |
| Tỷ lệ sai cấp | Chỉ số suy ra từ tập định tuyến | Tập mẫu, kỳ đo và quy tắc đối chiếu |

### 4.3. Thiếu, chưa biết và không áp dụng khác nhau

Không dùng một ô trống cho mọi nghĩa mà không giải thích:

- Phiếu chưa đủ điều kiện: cấp duyệt **chưa được chọn**, không phải cấp “0”.
- Lượt chờ chưa ai bắt đầu xử lý: mốc bắt đầu **chưa phát sinh**, không phải thời điểm 00:00.
- Kết quả chứng từ chưa có: **chưa đánh giá**, không mặc nhiên là đủ.
- Không có dữ liệu lịch sử do nhập thiếu: **không biết**, khác với xác nhận chưa có lần gửi.

Mô hình khái niệm cần ghi điều kiện xuất hiện dữ liệu. Việc chọn cách biểu diễn kỹ thuật cụ thể sẽ được thực hiện ở bước thiết kế, sau khi các nghĩa trên được thống nhất.

### 4.4. Người, vai trò và đơn vị

“Giám đốc duyệt” trong quy tắc chỉ cấp thẩm quyền; chưa cho biết người nào, có ủy quyền hay thuộc đơn vị nào. Không suy ra mỗi cấp luôn có một người cố định hoặc một người chỉ có một vai trò.

Nếu bài toán yêu cầu phân công cụ thể, cần khai thác quan hệ người–vai trò–đơn vị và hiệu lực theo thời gian. Trong phạm vi hiện tại, giữ khái niệm cấp duyệt và câu hỏi phân công mở; không tự xây cơ cấu tổ chức ngoài dữ kiện.

## 5. Xác định quan hệ và bội số

### 5.1. Đọc quan hệ thành câu hai chiều

Quan hệ cần tên có nghĩa, ví dụ “Phiếu có lần gửi”, “Lần gửi nhận kết quả tiếp nhận”. Tránh chỉ nối hai hộp mà không biết đường nối biểu diễn sở hữu, tham chiếu hay một sự kiện.

Với mỗi quan hệ, hỏi từ cả hai phía. “Một phiếu có thể có nhiều lần gửi” chưa đủ; cần thêm “mỗi lần gửi thuộc đúng một phiếu” trong mô hình đang xét.

Bội số mô tả số lượng tối thiểu và tối đa ở mỗi đầu:

| Ký hiệu dùng trong bài | Nghĩa |
|---|---|
| `1` | Đúng một |
| `0..1` | Chưa có hoặc có một |
| `0..*` | Có thể không có, hoặc có nhiều |
| `1..*` | Ít nhất một, có thể nhiều |

Bội số phải gắn với thời điểm và điều kiện. Phiếu nháp có thể chưa có lần gửi; không vẽ tối thiểu một nếu mô hình bao gồm nháp. Lần gửi đang chờ kiểm tra có thể chưa có kết quả; khi đã kiểm tra hoàn tất theo mô hình đơn giản của bài thì phải có đúng một kết quả.

### 5.2. Giả định cần thiết cho mô hình thực hành

Các giả định dưới đây được **đề xuất để minh họa**, cần xác nhận trước khi trở thành yêu cầu thật:

| Mã | Giả định |
|---|---|
| A1 | Một phiếu có định danh ổn định qua các lần sửa; mỗi lần gửi nghiệp vụ mới có mã riêng và giữ nội dung tại thời điểm gửi |
| A2 | Mỗi lần gửi được kiểm tra lại từ điều kiện số tiền; trong phạm vi bài, một lần kiểm tra hoàn tất có một kết quả tiếp nhận |
| A3 | Kết quả chỉ tạo một lần định tuyến khi phiếu đủ điều kiện; mỗi lần định tuyến trong phạm vi này chọn đúng một cấp và tạo một lượt chờ |
| A4 | Miền kết quả kiểm tra chứng từ dùng trong ví dụ là đủ hoặc thiếu đã được xác định; chưa mô hình một quá trình xác minh kéo dài |
| A5 | Lượt chờ có mốc vào hàng; mốc bắt đầu xử lý phát sinh khi người đúng cấp thực sự bắt đầu theo định nghĩa đã thống nhất |

Bản truyền lại của cùng một lần gửi cần được nhận diện để không tạo thêm tác động ngoài ý muốn, nhưng đề bài phiếu chưa quy định đầy đủ hợp đồng này. Không tự kết luận rằng mỗi lần nhận HTTP là một lần gửi nghiệp vụ mới hoặc rằng mọi lần gửi lại đều giữ cùng mã. Cần phân biệt hai nghĩa “gửi lại”: người dùng sửa rồi gửi một phiên bản mới, và thiết bị truyền lại cùng nội dung do mất phản hồi.

### 5.3. Sơ đồ miền đề xuất

```mermaid
classDiagram
    class Phieu {
        maPhieu
        trangThaiHienTai
    }
    class LanGui {
        maLanGui
        thoiDiemGui
        noiDungTaiThoiDiemGui
    }
    class KetQuaTiepNhan {
        loaiKetQua
        thoiDiemKiemTra
        canCuChungTu
    }
    class DinhTuyen {
        maDinhTuyen
        thoiDiemChonCap
        phienBanQuyTac
    }
    class CapDuyet {
        tenCap
    }
    class LuotChoDuyet {
        maLuotCho
        thoiDiemVaoHang
        thoiDiemBatDauXuLy
    }

    Phieu "1" -- "0..*" LanGui : có
    LanGui "1" -- "0..1" KetQuaTiepNhan : nhận
    KetQuaTiepNhan "1" -- "0..1" DinhTuyen : dẫn đến
    DinhTuyen "0..*" -- "1" CapDuyet : chọn
    DinhTuyen "1" -- "0..1" LuotChoDuyet : tạo
```

Đây là sơ đồ khái niệm dùng ký pháp lớp, không phải lệnh tạo bảng hay danh sách lớp bắt buộc phải lập trình. Tên thuộc tính chỉ minh họa thông tin cần giữ. `noiDungTaiThoiDiemGui` đại diện cho nội dung liên quan, gồm số tiền và tham chiếu bộ chứng từ, chưa phải một kiểu dữ liệu kỹ thuật.

Cách đọc và giới hạn:

- Mỗi lần gửi thuộc một phiếu. Phiếu mới tạo có thể chưa gửi, còn phiếu đã sửa và gửi nhiều lần có nhiều lần gửi.
- Lần gửi trước khi xử lý có thể chưa có kết quả; sau khi hoàn tất kiểm tra phải có một kết quả theo A2.
- Kết quả cần sửa tiền hoặc bổ sung không có định tuyến. Kết quả đủ điều kiện dẫn đến một định tuyến khi bước đó đã hoàn tất.
- Một định tuyến chọn đúng một cấp; một cấp có thể được chọn bởi nhiều định tuyến của nhiều phiếu.
- Định tuyến trước khi tạo hàng có thể chưa có lượt chờ; sau khi hoàn tất tạo hàng phải có một lượt theo A3. Nếu hệ thống thực hiện hai việc trong cùng một thao tác nhất quán thì có thể biểu diễn điều kiện sau hoàn tất bằng bội số bắt buộc.

Nếu nghiệp vụ cho phép định tuyến lại hoặc mở lại phiếu, phải mở rộng lịch sử với quan hệ và lý do rõ. Không sửa kết quả cũ để làm như lần sai chưa từng xảy ra. Các thay đổi đó chưa được đề cung cấp nên chưa đưa vào sơ đồ như chính sách đã chốt.

Chứng từ được thể hiện qua nội dung và căn cứ trong mô hình nhỏ này. Nếu cần quản lý tệp, loại chứng từ, phiên bản hoặc khả năng dùng lại một chứng từ ở nhiều phiếu, cần tách khái niệm tương ứng và làm rõ quan hệ. Không suy từ từ “chứng từ” rằng mỗi phiếu luôn có đúng một tệp.

## 6. Bất biến và quy tắc không thể chỉ nhìn mũi tên

Bội số `0..1` không tự nói khi nào một định tuyến phải tồn tại. Cần ghi các điều kiện nghiệp vụ đi kèm:

| Mã | Ràng buộc của mô hình trong phạm vi bài | Dữ liệu cần để kiểm chứng |
|---|---|---|
| I1 | Số tiền không nguyên dương thì chưa chọn cấp và chưa tạo lượt chờ duyệt | Nội dung lần gửi, kết quả kiểm tra, định tuyến/lượt chờ nếu có |
| I2 | Số tiền hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung; chưa chọn cấp | Kết quả chứng từ, trạng thái trả lại và lịch sử |
| I3 | Phiếu hợp lệ, đủ chứng từ, số tiền dưới 20 triệu thì cấp đúng là trưởng bộ phận | Số tiền đã gửi, căn cứ đủ chứng từ, cấp thực tế được chọn |
| I4 | Phiếu hợp lệ, đủ chứng từ, số tiền từ 20 triệu thì cấp đúng là giám đốc | Cùng nhóm dữ liệu trên, đặc biệt ca đúng 20 triệu |
| I5 | Một lượt chờ phải gắn với đúng căn cứ định tuyến; mốc bắt đầu không trước mốc vào hàng | Liên kết định tuyến và hai mốc của cùng lượt |

I1–I4 phản ánh quy tắc bắt buộc; I5 là ràng buộc bổ sung của mô hình đo được đề xuất. Cần giữ riêng căn cứ bắt buộc và giả định thiết kế để người nghiệp vụ biết chính xác đang xác nhận điều gì.

Mô hình miền lưu được kết quả và căn cứ không đồng nghĩa đã thể hiện thứ tự kiểm tra. Trong quy trình hoặc đặc tả quyết định, vẫn phải ghi **số tiền → chứng từ → chọn cấp**. Không dùng điều kiện “dưới 20 triệu” trên toàn bộ đầu vào, vì số tiền âm cũng nhỏ hơn 20 triệu.

### 6.1. Dữ liệu cho thời gian chờ

Một định nghĩa đề xuất cần được nghiệp vụ xác nhận:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt
```

Định nghĩa này giải thích vì sao cần nhận diện lượt chờ. Một phiếu có nhiều khoảng chờ sẽ không được đo đúng nếu chỉ giữ một mốc bị ghi đè. Cần chốt thời gian liên tục hay giờ làm việc, cách xử lý lượt còn mở, lượt kết thúc vì lý do khác và mốc thiếu dữ liệu.

Mốc phê duyệt cuối cùng không tự là mốc bắt đầu xử lý. Nếu chưa bắt đầu thì không thay mốc còn thiếu bằng 0 để tính; có thể báo tuổi chờ tại thời điểm chốt theo quy ước đã xác nhận.

### 6.2. Dữ liệu cho tỷ lệ sai cấp

Đề xuất chỉ số lần đầu:

```text
Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Muốn tính lại, cần biết lần định tuyến nào là đầu tiên của phiếu trong phạm vi chỉ số, nội dung dùng ở lần đó, cấp thực tế được chọn và quy tắc áp dụng. Mã phiếu đơn lẻ cùng cấp hiện tại chưa đủ.

Phiếu chưa đủ điều kiện nhưng vẫn bị đẩy vào hàng được báo riêng là vi phạm điều kiện tiếp nhận, không âm thầm thêm vào mẫu số đủ điều kiện. Mẫu số bằng 0 nghĩa là chưa có tập phiếu để đánh giá tỷ lệ, không tự suy ra 0%.

Đừng dùng “cấp đúng theo quy tắc” để thay cho “cấp thực tế đã chọn”. Nếu chỉ lưu kết quả đúng dự kiến, mô hình sẽ không chứa bằng chứng phát hiện một lần chọn sai.

## 7. Kiểm chứng mô hình bằng ví dụ và phản ví dụ

### 7.1. Đi hết một chuỗi sự kiện

Đây là chuỗi giả lập bổ sung theo A1–A5, dùng cùng phiếu `PH-21`:

| Lần gửi | Nội dung tại thời điểm gửi | Kết quả | Đối tượng cần có sau xử lý |
|---|---|---|---|
| LG-01 | 0 đồng, thiếu chứng từ | Cần sửa số tiền | Một lần gửi và kết quả; chưa có định tuyến/lượt chờ |
| LG-02 | 19.999.999 đồng, thiếu chứng từ | Cần bổ sung | Lần gửi và kết quả mới; vẫn chưa có định tuyến/lượt chờ |
| LG-03 | 20.000.000 đồng, đủ chứng từ | Đủ điều kiện, chọn giám đốc | Lần gửi và kết quả mới; một định tuyến chọn giám đốc và một lượt chờ |

Sau ba dòng, mô hình có một phiếu, ba lần gửi, ba kết quả tiếp nhận và một định tuyến dẫn đến một lượt chờ, theo giả định đã nêu. Trạng thái hiện tại của phiếu có thể là chờ giám đốc nhưng lịch sử vẫn giải thích được hai lần trả lại trước đó.

Không nói LG-02 từng được chọn trưởng bộ phận chỉ vì số tiền dưới ngưỡng: nó thiếu chứng từ. LG-03 cần được xét bằng số tiền 20.000.000 đồng của chính lần gửi đó, không dùng lại 19.999.999 đồng từ trước.

Nếu người dùng tải thêm một tệp giữa LG-02 và LG-03, hãy hỏi: ai/cơ chế nào xác nhận đủ chứng từ, xác nhận gắn với bộ chứng từ nào? Nếu chưa trả lời, mô hình chưa có đầy đủ căn cứ cho kết quả đủ điều kiện; không lấp chỗ trống bằng suy đoán.

### 7.2. Dùng câu hỏi phản chứng

Mời nghiệp vụ thử đưa ra một trường hợp làm mô hình không còn diễn tả đúng:

- Có phiếu nào không phải gửi mới được kiểm tra không?
- Có thể bổ sung mà vẫn giữ cùng lần gửi không? Khi đó lịch sử phân biệt thế nào?
- Một phiếu có được định tuyến nhiều lần, có lần nào bị hủy không?
- Một chứng từ có thể liên quan nhiều phiếu hay không?
- Có trường hợp đủ tiền và chứng từ nhưng vẫn chưa được đưa vào hàng chờ không?
- Thay đổi người giữ chức danh có làm thay đổi cách đọc lịch sử cấp duyệt không?

Câu trả lời có thể làm thay đổi giả định hoặc bội số. Đó là kết quả khai thác yêu cầu, không phải lý do cố giữ sơ đồ ban đầu. Ghi lại nguồn xác nhận và cập nhật đồng bộ định nghĩa, quan hệ, quy tắc cũng như ca nghiệm thu bị ảnh hưởng.

### 7.3. Truy vết một khái niệm đến lý do tồn tại

| Khái niệm/quan hệ | Nhu cầu làm nó cần thiết | Ví dụ kiểm chứng |
|---|---|---|
| Phiếu có nhiều lần gửi | Giữ cùng hồ sơ nhưng phân biệt nội dung đã kiểm tra | PH-21 có LG-01, LG-02, LG-03 |
| Kết quả thuộc lần gửi | Biết đã kiểm tra gì và trả lại vì sao | LG-01 lỗi tiền, LG-02 thiếu chứng từ |
| Định tuyến chọn cấp | Chứng minh kết quả thực tế theo ngưỡng | LG-03 chọn giám đốc ở đúng 20 triệu |
| Định tuyến tạo lượt chờ | Gắn khoảng chờ với căn cứ và trách nhiệm | Mốc vào hàng thuộc lượt của LG-03 |
| Căn cứ chứng từ tại lần kiểm tra | Không đồng nhất tệp đã tải với kết luận đủ | Tệp thêm sau LG-02 cần kết quả đánh giá tương ứng |

Nếu một hộp không gắn với nhu cầu, câu hỏi hoặc quy tắc nào trong phạm vi, xem xét bỏ hoặc chuyển sang phần mở rộng. Ngược lại, nếu không thể trả lời một câu hỏi nghiệm thu quan trọng, tìm xem đang thiếu khái niệm, thuộc tính, quan hệ hay ràng buộc nào.

## 8. Hai ví dụ để tránh nhầm đối tượng với lần tiếp nhận

### 8.1. Đơn hàng, yêu cầu hoàn và giao dịch

Tình huống được cung cấp: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai được gửi trùng.

Các khái niệm cần phân biệt:

| Khái niệm | Câu hỏi nhận diện |
|---|---|
| Đơn hàng | Các yêu cầu hoàn thuộc khoản mua nào? |
| Yêu cầu hoàn | Đây là yêu cầu nghiệp vụ mới hay cùng yêu cầu đã biết? |
| Lần gửi yêu cầu | Hệ thống đã tiếp nhận thông điệp nào, vào lúc nào? |
| Giao dịch hoàn | Khoản tiền nào đã được xác nhận, gắn yêu cầu nào? |

Có ba lần tiếp nhận trong chuỗi đơn giản nhưng chỉ có hai yêu cầu hoàn khác nhau. Nếu hai khoản hợp lệ đã hoàn thành và bản gửi trùng không có tác động mới thì tổng đã hoàn là `300.000 + 200.000 = 500.000 đồng`; số tiền còn lại sau hoàn là `900.000 − 500.000 = 400.000 đồng`.

Hai điều kiện “đã hoàn thành” và “bản trùng không có tác động mới” cần bằng chứng, không được suy từ việc đã nhận yêu cầu. Số tiền còn lại sau hoàn không phải lợi nhuận. Mã yêu cầu và quy tắc so sánh nội dung cần được làm rõ để nhận diện bản gửi lại; hai yêu cầu có số tiền bằng nhau chưa chắc trùng.

Không thiết kế quan hệ “một đơn có đúng một lần hoàn” vì dữ kiện đã có hai lần. Cũng không thiết kế “mỗi lần nhận thông điệp tạo một giao dịch tiền” vì sẽ làm bản gửi trùng có nguy cơ tạo thêm tiền ra. Một mô hình miền đúng cần giữ được nhận diện nghiệp vụ tách với lịch sử truyền nhận.

### 8.2. Vận đơn, sự kiện và lần nhận sự kiện

Tình huống API giao hàng yêu cầu đối soát sự kiện sai thứ tự, gửi trùng hoặc thất lạc theo mã vận đơn và mã sự kiện. Có thể đề xuất các khái niệm:

- **Vận đơn:** đối tượng được theo dõi trạng thái giao hàng.
- **Sự kiện giao hàng:** một sự kiện nghiệp vụ có mã, thuộc vận đơn trong phạm vi hợp đồng tích hợp.
- **Lần tiếp nhận:** một lần hệ thống nhận thông điệp về sự kiện; có thời điểm nhận và nội dung tiếp nhận.
- **Kỳ vọng đối soát:** căn cứ xác định sự kiện nào đáng lẽ phải có từ nguồn nào và theo điều kiện chờ nào, nếu cần kết luận thiếu.

Cặp mã vận đơn và mã sự kiện phục vụ đối soát theo dữ kiện của bài. Nếu nhiều nguồn có thể tạo mã trùng nhau, cần xác nhận thêm phạm vi mã và nguồn trước khi dùng nhận diện đó trên toàn hệ thống.

Ví dụ giả lập bổ sung: nhận `(VD-01, E-02)`, rồi `(VD-01, E-01)`, rồi một bản trùng cùng nội dung của `(VD-01, E-02)`. Có ba lần tiếp nhận nhưng hai cặp nhận diện sự kiện khác nhau. Mã E-01, E-02 chỉ là nhãn ví dụ, không tự chứng minh thứ tự thời gian hoặc rằng phải có E-03.

Trạng thái hiện tại của vận đơn không thể được dựng đúng chỉ bằng cách chọn thông điệp nhận sau cùng. Cần biết thời điểm nghiệp vụ, thứ tự/phiên bản do nguồn cung cấp nếu có và quy tắc chuyển đã thống nhất. Nếu cùng cặp mã nhưng khác nội dung, đó là xung đột cần xem xét chứ không tự coi là bản trùng giống hệt.

Không thấy một sự kiện cũng chưa đủ kết luận đã thất lạc. Mô hình cần có hoặc tham chiếu căn cứ kỳ vọng và điều kiện đối soát. Nguồn có API lịch sử, tệp đối soát hay quy tắc sự kiện bắt buộc là câu hỏi khai thác; không tự bịa thời hạn hoặc sự kiện cần có.

Hai ví dụ trên thuộc các phạm vi độc lập với phiếu đề nghị. Mục đích là kiểm tra tư duy nhận diện và quan hệ; không nối tất cả thành một sơ đồ lớn hoặc mang ngưỡng duyệt phiếu vào hoàn tiền và giao hàng.

## 9. Những dấu hiệu mô hình còn mơ hồ

| Dấu hiệu | Hậu quả có thể có | Cách làm rõ |
|---|---|---|
| Một hộp “Thông tin” chứa mọi thứ | Không biết dữ liệu thuộc đối tượng hoặc thời điểm nào | Tìm khái niệm có nghĩa và quan hệ cụ thể |
| Tên khái niệm chỉ là tên bảng hiện có | Chấp nhận ngầm cấu trúc cũ dù nghĩa chưa đúng | Định nghĩa bằng ngôn ngữ nghiệp vụ và ví dụ |
| Mọi quan hệ đều một–nhiều | Bỏ qua bắt buộc/tùy chọn và điều kiện tồn tại | Hỏi tối thiểu/tối đa ở hai phía, tại thời điểm nào |
| Dùng người duyệt và cấp duyệt thay nhau | Gắn sai thẩm quyền hoặc mất nghĩa lịch sử | Tách vai trò khỏi người được phân công |
| Ghi đè giá trị hiện tại lên lịch sử | Không thể giải thích quyết định trước đây | Giữ căn cứ theo lần gửi hoặc phiên bản cần thiết |
| Tạo một đối tượng mới cho mọi lần truyền lại | Đếm trùng yêu cầu, sự kiện hoặc khoản tiền | Tách nhận diện nghiệp vụ và lần tiếp nhận |
| Dùng null mà không định nghĩa | Không phân biệt chưa có, chưa biết, không áp dụng | Ghi điều kiện xuất hiện và nghĩa thiếu dữ liệu |
| Bội số đúng nhưng không có bất biến | Cho phép cấp duyệt tồn tại khi thiếu chứng từ | Ghi điều kiện nghiệp vụ ngoài sơ đồ |

Không cần thêm thật nhiều hộp để sửa mọi vấn đề. Chọn mức chi tiết đủ trả lời nhu cầu của phạm vi; nếu một nội dung cần mô hình riêng, liên kết tài liệu thay vì dồn mọi thứ vào sơ đồ này.

## 10. Bài tập thực hành

Làm phần này trước khi xem tự đối chiếu. Các câu hỏi dùng quy tắc phiếu và mô hình đề xuất trong bài; chưa yêu cầu thiết kế SQL hoặc lược đồ cơ sở dữ liệu.

### Bài 1. Phân loại ứng viên

Với các cụm “phiếu”, “số tiền”, “kiểm tra chứng từ”, “cấp duyệt”, “lần gửi”, “thời gian chờ trung bình”, “người bắt đầu xử lý”, hãy phân loại thành khái niệm, thuộc tính/giá trị, hoạt động, vai trò/người hoặc chỉ số. Nêu một trường hợp khiến bạn cần đổi cách phân loại khi phạm vi thay đổi.

### Bài 2. Viết định nghĩa và câu hỏi nhận diện

Viết mục từ cho “Phiếu đề nghị”, “Lần gửi phiếu” và “Cấp duyệt”. Mỗi mục có ví dụ, phản ví dụ và câu hỏi còn cần xác nhận. Giải thích vì sao hai người cùng tên chưa được coi là một người, và vì sao cùng phiếu có thể có nhiều lần gửi.

### Bài 3. Đọc bội số có điều kiện

Một bản nháp có chưa gửi lần nào. Một lần gửi đang chờ kiểm tra. Một lần gửi đã kiểm tra xong có số tiền 0. Một lần gửi đã kiểm tra xong hợp lệ và đủ chứng từ đang hoàn tất định tuyến.

Với từng tình huống, nêu đối tượng nào có thể chưa có, đối tượng nào bắt buộc có sau khi bước liên quan hoàn tất. Giải thích vì sao bội số `0..1` từ kết quả tới định tuyến chưa thể hiện hết quy tắc.

### Bài 4. Kiểm chứng chuỗi PH-21

Dùng ba lần gửi LG-01, LG-02, LG-03 ở mục 7. Sau xử lý cả ba, đếm số phiếu, lần gửi, kết quả, định tuyến và lượt chờ theo A1–A5. Chỉ ra căn cứ để xác định cấp của LG-03 và dữ liệu không được ghi đè từ LG-02.

Bổ sung: lượt chờ của LG-03 vào hàng lúc 09:15, bắt đầu xử lý lúc 09:45 cùng ngày. Tính thời gian chờ liên tục và giải thích vì sao không dùng thời điểm gửi LG-01 làm mốc bắt đầu của lượt này.

### Bài 5. Tìm lỗi mô hình hoàn tiền

Một nhóm vẽ: “Đơn hàng có một hoặc nhiều lần nhận; mỗi lần nhận có đúng một giao dịch tiền”. Họ dùng ba lần nhận của tình huống 900.000 đồng làm ba khoản hoàn 300.000, 200.000 và 200.000 đồng.

Tìm lỗi nhận diện, sửa các khái niệm/quan hệ và tính lại số đã hoàn, số còn lại khi hai khoản hợp lệ đã hoàn thành. Nêu bằng chứng để phân biệt yêu cầu gửi trùng với yêu cầu mới cùng số tiền.

### Bài 6. Tìm câu hỏi còn thiếu trong API giao hàng

Với ba lần nhận `(VD-01, E-02)`, `(VD-01, E-01)`, `(VD-01, E-02)` cùng nội dung ở lần đầu và lần cuối, đếm số lần nhận và số sự kiện phân biệt được theo cặp mã. Có thể kết luận E-03 mất hoặc lấy E-01 làm trạng thái mới nhất không? Nêu những căn cứ còn thiếu.

### Bài 7. Dữ liệu cho chỉ số

Một kỳ có 4 phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu, trong đó 1 phiếu sai cấp rồi đã sửa. Ngoài ra, 1 phiếu thiếu chứng từ vẫn bị đẩy vào hàng. Theo định nghĩa ở mục 6, tính tỷ lệ sai cấp và nêu cách báo phiếu thiếu chứng từ. Cần giữ dữ liệu gì để sửa cấp không làm mất dấu lỗi lần đầu?

## 11. Tự đối chiếu

### Bài 1

Phiếu và lần gửi là khái niệm cần nhận diện trong mô hình đề xuất. Số tiền là giá trị có đơn vị gắn với nội dung đúng thời điểm. Kiểm tra chứng từ là hoạt động; kết quả của nó có thể cần được lưu. Cấp duyệt là khái niệm vai trò/thẩm quyền; người bắt đầu xử lý là một người tham gia ở một vai trò. Thời gian chờ trung bình là chỉ số suy ra từ các lượt được chọn.

Cách phân loại phụ thuộc nhu cầu: nếu cần quản lý từng lần kiểm tra chứng từ với người làm, thời điểm và lịch sử, có thể thêm khái niệm “Lần kiểm tra chứng từ”. Đó không có nghĩa hoạt động và hồ sơ ghi nhận hoạt động là cùng một thứ.

### Bài 2

Có thể dùng bảng thuật ngữ mục 3 làm điểm bắt đầu, nhưng cần nêu đủ phạm vi và câu hỏi còn mở. Phiếu có định danh liên tục; lần gửi phân biệt nội dung và kết quả theo thời điểm; cấp duyệt diễn tả thẩm quyền, không phải tên một người.

Tên trùng là thuộc tính trùng, chưa chứng minh cùng định danh. Phiếu giữ cùng định danh có thể được sửa và gửi một phiên bản mới theo A1; vì vậy quan hệ một phiếu–nhiều lần gửi có ý nghĩa. Việc giữ mã nào cho bản truyền lại cần hợp đồng riêng, chưa suy từ A1.

### Bài 3

Bản nháp được phép chưa có lần gửi. Lần gửi đang chờ kiểm tra có thể chưa có kết quả, nhưng khi hoàn tất kiểm tra theo A2 phải có một kết quả. Lần gửi số tiền 0 có kết quả cần sửa và không có định tuyến/lượt chờ. Lần gửi đủ điều kiện sẽ có định tuyến chọn đúng một cấp sau khi bước định tuyến hoàn tất; theo A3, khi tạo hàng hoàn tất phải có một lượt chờ.

`0..1` biểu diễn số lượng nhưng không nói “0 khi chưa đủ điều kiện, 1 sau khi định tuyến hoàn tất”. Điều kiện đó cần được ghi bằng ràng buộc, trạng thái hoặc đặc tả liên quan.

### Bài 4

Có một phiếu, ba lần gửi, ba kết quả tiếp nhận, một định tuyến và một lượt chờ. LG-03 chọn giám đốc vì chính lần đó có số tiền nguyên dương 20.000.000 đồng và đủ chứng từ. Cần giữ số tiền 19.999.999 đồng, tình trạng thiếu chứng từ và kết quả trả lại của LG-02 để giải thích lịch sử.

Thời gian chờ lượt LG-03 là 30 phút theo thời gian liên tục. LG-01 chưa tạo hàng chờ duyệt, nên lấy thời điểm LG-01 sẽ trộn thời gian sửa/bổ sung với thời gian chờ của lượt đã định nghĩa.

### Bài 5

Nhóm đã đồng nhất một lần tiếp nhận với yêu cầu mới và tác động tiền mới. Cần tách đơn, yêu cầu hoàn, lần nhận và giao dịch; bản gửi trùng liên kết lại yêu cầu/kết quả đã có, không tạo khoản hoàn thứ ba.

Với hai khoản hợp lệ đã hoàn thành và bản trùng không có tác động mới, tổng đã hoàn là 500.000 đồng, còn lại 400.000 đồng. Cần mã yêu cầu theo phạm vi đã chốt, nội dung đã ghi, liên kết giao dịch và kết quả xử lý để chứng minh nhận diện trùng; số tiền giống nhau tự nó chưa đủ.

### Bài 6

Có ba lần nhận và hai cặp mã sự kiện phân biệt. Không thể kết luận mất E-03 vì cách đánh mã không chứng minh sự kiện đó phải tồn tại. Không tự coi E-01 là trạng thái mới nhất chỉ vì được nhận sau E-02.

Cần nguồn kỳ vọng, quy tắc sự kiện bắt buộc nếu có, điều kiện chờ/đối soát và căn cứ thứ tự nghiệp vụ như thời điểm hoặc số thứ tự có ý nghĩa theo hợp đồng. Cần biết sự kiện điều chỉnh và vòng đời được phép để dựng trạng thái đúng.

### Bài 7

Tỷ lệ sai cấp lần định tuyến đầu là `1/4 × 100% = 25%`. Việc đã sửa cấp không xóa lỗi lần đầu. Phiếu thiếu chứng từ bị đẩy vào hàng được báo riêng là vi phạm điều kiện tiếp nhận, không thêm vào mẫu số 4.

Giữ nhận diện phiếu, lần gửi dùng cho lần định tuyến đầu, nội dung và căn cứ chứng từ khi đó, cấp thực tế đã chọn, thời điểm/nhận diện lần định tuyến, quy tắc áp dụng và lịch sử sửa. Chỉ giữ cấp hiện tại sẽ không đủ để tính lại.

## 12. Sản phẩm bàn giao của BA

Một bộ mô hình miền có thể bàn giao gồm câu phạm vi, bảng thuật ngữ, sơ đồ khái niệm, bảng quan hệ/bội số, các bất biến, ví dụ kiểm chứng và danh sách giả định/câu hỏi mở. Không cần chờ mô hình hoàn hảo mới dùng nó trong trao đổi; mỗi phiên bản cần rõ điều đã xác nhận và điều đang đề xuất.

Khi nhận thay đổi, kiểm tra ảnh hưởng theo chuỗi: định nghĩa có đổi không, định danh có còn đúng không, bội số có thay đổi không, dữ liệu lịch sử có đủ không và ca nghiệm thu nào phải sửa. Một thay đổi cho phép nhiều lần định tuyến có thể ảnh hưởng cả đo thời gian chờ và cách tính lần sai cấp đầu tiên.

Trong hồ sơ năng lực BA, có thể trình bày mô hình cùng một chuỗi PH-21 và một phản ví dụ hoàn tiền hoặc API. Nêu rõ phần giả lập và giả định. Giá trị của sản phẩm nằm ở việc giúp người khác kiểm tra lại nghĩa, quan hệ và quyết định, chứ không ở số lượng hộp hoặc độ chi tiết kỹ thuật của sơ đồ.