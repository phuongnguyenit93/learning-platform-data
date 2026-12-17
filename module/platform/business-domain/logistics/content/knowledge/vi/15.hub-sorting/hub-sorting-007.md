# Chia chọn lại khi đổi tuyến, đổi địa chỉ hoặc đổi điểm nhận

> **Trọng tâm bài học:** Phân tích cách đưa từng kiện sang phương án mới khi đổi tuyến, địa chỉ hoặc điểm nhận, đồng thời giữ đúng vị trí, nhãn và bảng kê bàn giao. **Nguyên tắc cốt lõi:** Quyết định đã duyệt không thay thế bằng chứng thực hiện; chỉ xác nhận chia lại khi hiện vật, phiên bản và trách nhiệm khớp nhau, không làm mất POD hoặc nhân đôi nghĩa vụ COD.

## Mục tiêu học tập

- Phân biệt phạm vi thay đổi của đơn hàng, vận đơn, kiện hàng và lần giao trong một đơn đã giao một phần.
- Thiết kế luồng duyệt, giữ kiện, rút khỏi luồng cũ, chia lại và bàn giao theo vị trí thực tế của kiện.
- Xác định quy tắc chấp nhận hoặc giữ kiểm tra đối với quét trùng, quét sai thứ tự, yêu cầu đồng thời và thao tác ngoại tuyến.
- Đối chiếu số kiện, nghĩa vụ COD, tiền thực thu và POD trước/sau thay đổi điểm nhận.
- Viết tiêu chí nghiệm thu kiểm chứng được bằng nhật ký quét, nhãn, bảng kê và bằng chứng chuyển trách nhiệm.

Tại hub, một kiện đã được chia vào đúng ô vẫn có thể cần xử lý lại: điều độ đổi phương án trung chuyển, người nhận đổi địa chỉ, hoặc đơn vị vận hành chấp nhận chuyển sang nhận tại điểm. Việc thay vài trường trên màn hình chưa làm cho kiện đi đúng nơi mới. Hệ thống phải kết nối được **yêu cầu thay đổi, phương án được duyệt, vị trí thực tế, nhãn kiện và bảng kê bàn giao**.

Bài học tập trung vào phân tích nghiệp vụ chia chọn lại đối với hàng hóa thông thường. Các mã hàng, tuyến, thời gian và số tiền dưới đây là dữ liệu giả định để minh họa, không phải cam kết dịch vụ hay chính sách chung cho mọi doanh nghiệp.

## 1. Hiểu đúng đối tượng được thay đổi

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao không thay thế cho nhau

| Đối tượng | Ý nghĩa trong bài toán chia chọn lại | Điều cần tránh |
|---|---|---|
| Đơn hàng | Nhu cầu gửi/giao có thể gồm nhiều kiện; là nơi tham chiếu thông tin thương mại và tổng nghĩa vụ thu hộ | Đổi địa chỉ của đơn rồi coi mọi kiện, kể cả kiện đã giao, đều đang chờ chia lại |
| Kiện hàng | Đơn vị vật lý được quét, phân ô, đóng bao và bàn giao | Thay tuyến trên vận đơn nhưng bỏ sót một kiện đang nằm trong bao cũ |
| Vận đơn | Hồ sơ vận chuyển liên kết một hoặc nhiều kiện theo mô hình của doanh nghiệp | Mặc định một vận đơn luôn bằng một kiện, hoặc tạo vận đơn mới rồi mất liên kết lịch sử |
| Lần giao | Một lần thực hiện giao nhận tại chặng cuối với kết quả và bằng chứng tương ứng | Ghi nhận một lần giao thất bại chỉ vì kiện bị đổi ô chia tại hub |
| Yêu cầu thay đổi | Đề nghị sửa phương án vận chuyển hoặc nơi nhận, có người yêu cầu, phạm vi, lý do và thẩm quyền duyệt | Coi một yêu cầu vừa tiếp nhận là địa chỉ mới đã có hiệu lực |
| Bao/lồng/chuyến/bảng kê | Đối tượng gom và bàn giao nhiều kiện, thể hiện trách nhiệm tại từng chặng | Đổi tuyến cả bao chỉ để sửa tuyến của một kiện bên trong |

Với một đơn nhiều kiện, phạm vi yêu cầu phải được chốt thành danh sách mã kiện. Có thể dùng điều kiện “các kiện chưa giao” để đề nghị, nhưng lúc duyệt phải xác định chính xác những kiện nào thuộc phạm vi. Nếu một kiện vừa được giao trong thời gian chờ duyệt, cần đối chiếu lại phạm vi trước khi thực thi, không dùng danh sách cũ một cách máy móc.

Một đơn có một kiện đã giao và hai kiện tại hub không có nghĩa là “đơn đã giao xong” hoặc “toàn bộ đơn cần chia chọn lại”. BA phải thể hiện trạng thái theo từng kiện và cách tổng hợp lên đơn.

### 1.2. Tách bốn lớp trạng thái

Nên phân biệt ít nhất bốn lớp thông tin:

1. **Trạng thái yêu cầu:** đã tiếp nhận, chờ xác minh, đã duyệt, từ chối, hủy hoặc hoàn tất.
2. **Phương án vận chuyển có hiệu lực:** đích nhận, tuyến, điểm đến chặng kế tiếp và phiên bản áp dụng cho từng kiện.
3. **Trạng thái thực hiện tại hub:** chờ tìm kiện, đang giữ, chờ mở bao, chờ chia lại, đã chia lại, chờ bàn giao.
4. **Trạng thái vận chuyển thực tế:** ở hub, đã bàn giao chuyến, đang trung chuyển, đã tới điểm nhận, đã giao, đang hoàn.

Ví dụ, yêu cầu đổi điểm nhận đã được duyệt nhưng kiện còn trên xe đang chạy. Khi đó không được hiển thị “đã tới điểm nhận mới”. Có thể ghi “đã duyệt, chờ hub kế tiếp thực hiện” nếu quy trình cho phép và đã chỉ định rõ hub tiếp nhận trách nhiệm.

## 2. Ba loại thay đổi và câu hỏi nghiệp vụ khác nhau

| Loại thay đổi | Điều thay đổi | Điều phải xác minh | Hệ quả chia chọn thường gặp |
|---|---|---|---|
| Đổi tuyến nội bộ | Đường đi hoặc hub trung gian; nơi nhận cuối có thể giữ nguyên | Tuyến thay thế có nhận loại hàng này không, sức chứa và chuyến nào phù hợp, ai được quyền điều độ | Đổi ô, đổi bao/chuyến hoặc chỉ đổi chặng sau; không tự sửa địa chỉ người nhận |
| Đổi địa chỉ giao | Nơi thực hiện giao chặng cuối | Người có quyền yêu cầu, địa chỉ đủ rõ, vùng phục vụ, phương thức giao, chi phí và thời hạn được chấp thuận theo chính sách | Có thể đổi hub đích; cũng có thể vẫn cùng tuyến nhưng phải cập nhật hướng dẫn giao và nhãn |
| Đổi điểm nhận | Điểm nhận cụ thể và có thể cả phương thức từ giao tận nơi sang tự nhận | Mã điểm, năng lực tiếp nhận, giờ hoạt động theo dữ liệu vận hành, điều kiện nhận/thu COD, người được nhận | Chuyển sang tuyến cấp hàng cho điểm nhận; bổ sung bước bàn giao vào điểm và xác nhận người nhận cuối |

Không phải mọi thay đổi đều yêu cầu di chuyển kiện sang ô khác. Nếu địa chỉ mới vẫn được phục vụ bởi cùng tuyến và cùng chuyến, hệ thống có thể chỉ cần xác nhận lại phương án, cập nhật nhãn/hướng dẫn và giữ nguyên vị trí. Tuy nhiên, “không đổi ô” không có nghĩa là bỏ qua xác minh và ghi vết.

Ngược lại, hai địa chỉ ở gần nhau chưa đủ để kết luận cùng vùng phục vụ. Quyết định phải dựa trên danh mục vùng, tuyến và điều kiện hàng hóa đang có hiệu lực, không dựa vào cảm nhận của nhân viên quét mã.

### 2.1. Cổng kiểm tra trước khi duyệt

Một yêu cầu nên đi qua các câu hỏi sau:

- **Có đúng thẩm quyền không?** Người gửi, chủ tài khoản, người nhận hay điều độ được phép sửa những trường nào? Yêu cầu đổi nơi nhận cần cách xác thực theo chính sách doanh nghiệp.
- **Có đúng phạm vi không?** Mã đơn nào, vận đơn nào, những kiện nào; kiện đã giao, đã hoàn hay đang tranh chấp có được đưa vào không?
- **Có thể phục vụ đích mới không?** Địa chỉ có đủ dữ liệu, điểm nhận còn hoạt động, phương thức thu hộ phù hợp và tuyến có tiếp nhận hàng không?
- **Kiện đang ở đâu và ai giữ?** Đang ở ô mở, bao niêm phong, chuyến đã bàn giao, hay chưa tìm thấy?
- **Có thay đổi điều kiện thương mại không?** Phụ phí, người chịu phí, thời hạn dự kiến hoặc COD có cần một quyết định riêng không?
- **Điểm thực thi nào chịu trách nhiệm?** Hub hiện tại có thể xử lý hay phải chuyển việc tới điểm dừng tiếp theo?

Nếu chưa đủ thông tin, yêu cầu ở trạng thái chờ làm rõ. Không tự chuyển kiện tới một địa chỉ gần đúng. Trong thời gian chờ, việc giữ kiện hay tiếp tục phương án cũ phải theo một chính sách rõ ràng và được ghi nhận; không để hai ca vận hành hiểu khác nhau.

## 3. Từ yêu cầu đến chia lại: một luồng nghiệp vụ kiểm soát được

### 3.1. Bộ dữ liệu tối thiểu

| Nhóm dữ liệu | Nội dung cần có | Vì sao cần |
|---|---|---|
| Nhận diện | Mã yêu cầu; mã đơn/vận đơn; danh sách mã kiện | Theo dõi một yêu cầu có nhiều kiện và tránh áp dụng nhầm |
| Nguồn yêu cầu | Người/đơn vị yêu cầu, kênh, thời điểm, căn cứ xác thực | Chứng minh ai đã đề nghị thay đổi và có đủ quyền không |
| Giá trị cũ và mới | Địa chỉ/điểm nhận, phương thức nhận, tuyến và chặng tiếp theo | So sánh rõ thay đổi; không ghi đè mất phương án trước |
| Phê duyệt | Người duyệt, lý do, thời điểm, điều kiện về phí và dịch vụ | Phân biệt đề nghị với quyết định có hiệu lực |
| Trạng thái vật lý | Hub/vị trí gần nhất, bao/lồng/chuyến, người giữ, trạng thái niêm phong | Xác định có thể lấy kiện ra ngay hay phải chờ bàn giao |
| Phiên bản | Phiên bản phương án mà yêu cầu dựa vào và phiên bản mới | Ngăn một lệnh cũ ghi đè quyết định mới hơn |
| Thực hiện | Người quét, vị trí nguồn/đích, nhãn, sự kiện rút/thêm bảng kê | Đối chiếu ý định trên hệ thống với kiện thực tế |
| Ngoại lệ | Lý do chưa xử lý, người phụ trách, hạn kiểm tra lại | Không để yêu cầu đã duyệt biến thành công việc vô chủ |

Mã điểm nhận phải là định danh của điểm trong danh mục, không chỉ là tên tự do như “bưu cục gần nhà”. Địa chỉ hiển thị và vị trí định tuyến cần nhất quán; không để phần nhãn ghi nơi mới nhưng tuyến vẫn trỏ nơi cũ mà không có cảnh báo.

### 3.2. Luồng xử lý tham chiếu

```mermaid
flowchart TD
    A[Tiếp nhận yêu cầu và chốt phạm vi kiện] --> B[Xác minh quyền yêu cầu và khả năng phục vụ]
    B --> C{Đủ điều kiện duyệt?}
    C -- Không --> D[Từ chối hoặc chờ làm rõ có lý do]
    C -- Có --> E[Chốt phương án và phiên bản mới]
    E --> F{Kiện ở đâu?}
    F -- Trong hub, tiếp cận được --> G[Giữ kiện và lấy ra khỏi luồng cũ]
    F -- Trong bao niêm phong --> H[Chờ mở bao được phép, kiểm đếm]
    F -- Đã bàn giao hoặc đang trên đường --> I[Giao việc cho điểm xử lý tiếp theo]
    F -- Chưa xác định --> J[Tìm kiện, ghi ngoại lệ và người phụ trách]
    G --> K[Quét xác nhận, nhãn đúng, chia vào đích mới]
    H --> K
    I --> L[Điểm tiếp theo xác nhận nhận việc và nhận kiện]
    L --> K
    J --> M{Đã tìm thấy?}
    M -- Có --> F
    K --> N[Đối chiếu vị trí, phiên bản và bảng kê]
    N --> O[Đủ điều kiện bàn giao theo phương án mới]
```

“Chốt phương án mới” không đồng nghĩa kiện đã được chia lại. Hệ thống có thể đặt kiện vào hàng chờ thực hiện, đồng thời chặn việc xuất theo phương án cũ tại điểm còn kiểm soát được. Nếu kiện đã rời quyền kiểm soát của hub, cần chỉ định điểm thực thi tiếp theo thay vì giả lập thao tác rút kiện tại hub cũ.

### 3.3. Các bước thao tác tại hub khi kiện còn kiểm soát được

**Bước 1: Đặt kiểm soát xuất theo phương án cũ.** Khi quyết định mới có hiệu lực, kiện không được tiếp tục qua cổng xuất của tuyến cũ. Việc duyệt thay đổi và việc bàn giao xuất phải được kiểm tra trên cùng phiên bản hiện hành. Nếu hai thao tác cạnh tranh, hệ thống phải xác định thao tác nào được chấp nhận trước và trả kết quả rõ ràng cho thao tác còn lại.

**Bước 2: Xác nhận vị trí và trách nhiệm giữ kiện.** Đọc nhật ký quét gần nhất, nhưng vẫn quét xác nhận khi lấy kiện. Nếu không tìm thấy ở vị trí dự kiến, mở ngoại lệ tìm kiện. Không ghi “đã rút khỏi bao” chỉ vì bảng kê đang liệt kê kiện đó.

**Bước 3: Rút khỏi tập hợp cũ theo đúng quy trình.** Với ô mở, quét rút kiện khỏi ô. Với bao đã niêm phong, cần quyền mở bao, ghi nhận niêm phong cũ/mới và kiểm đếm lại các kiện liên quan. Với bảng kê đã chốt, thực hiện điều chỉnh có dấu vết hoặc phiên bản thay thế theo chính sách; không xóa âm thầm lịch sử đã ký nhận.

**Bước 4: Đồng bộ thông tin nhận diện.** Nhãn định tuyến mới phải liên kết đúng mã kiện và phiên bản. Nếu nhãn cũ có thể làm nhân viên chia nhầm, vô hiệu hóa hoặc che phần định tuyến cũ theo quy trình nhãn. Không che mất mã nhận diện cần cho truy vết, và không để hai hướng dẫn đích cùng có vẻ còn hiệu lực.

**Bước 5: Quét vào vị trí mới.** Kiểm tra mã kiện, phiên bản, mã ô/bao đích và chặng tiếp theo. Không chỉ kiểm tra kiện có thuộc “tỉnh mới” mà bỏ qua hub đích, tuyến hoặc phương thức nhận.

**Bước 6: Đối chiếu trước xuất.** Kiện chỉ đủ điều kiện xuất khi không còn khóa nghiệp vụ chưa giải quyết, thuộc đúng tập hợp xuất hiện hành và có đủ căn cứ bàn giao. Việc hoàn tất chia lại tại hub là một mốc nội bộ, chưa phải giao thành công cho người nhận.

## 4. Quy tắc theo điểm đang giữ kiện

| Tình trạng tại lúc duyệt | Hành động hợp lệ trong quy trình tham chiếu | Không được làm | Bằng chứng cần giữ |
|---|---|---|---|
| Chưa vào ô chia | Gán phương án mới và chia theo phiên bản hiện hành | Tạo lượt rút ô không hề xảy ra | Quét nhận kiện, quyết định tuyến và quét vào ô |
| Đã vào ô, chưa đóng bao | Giữ, rút ô cũ, xác nhận nhãn và chia lại | Đổi ô trên dữ liệu mà không có xác nhận hiện vật | Vị trí nguồn/đích và người quét |
| Đã đóng bao, bao còn trong hub | Chờ mở được phép; lấy kiện, kiểm đếm và chốt lại tập hợp | Chỉ loại trên màn hình nhưng để kiện trong bao cũ | Sự kiện mở/đóng, số niêm phong, danh sách điều chỉnh |
| Đã đưa lên xe nhưng chưa bàn giao | Nếu còn quyền kiểm soát, phối hợp dỡ và quét xác nhận; nếu không thực hiện kịp, chuyển ngoại lệ theo chính sách | Coi việc đang ở sân hub là bằng chứng kiện đã được lấy xuống xe | Xác nhận lấy kiện và bảng kê sau điều chỉnh |
| Đã bàn giao chuyến, chưa có xác nhận thu hồi | Chỉ định bên đang giữ và điểm xử lý tiếp theo; chặn lời hứa hoàn tất tại hub cũ | Xóa kiện khỏi bảng kê đã nhận hoặc tự đảo trách nhiệm giữ kiện | Biên bản/bảng kê bàn giao, việc điều phối và xác nhận tiếp nhận xử lý |
| Đang ở hub tiếp theo | Hub mới xác nhận nhận kiện và thực hiện thay đổi theo phiên bản hiện hành | Tạo thêm một kiện để bù cho kiện chưa về hub cũ | Quét nhận thực tế, nhiệm vụ chuyển tiếp, kết quả chia lại |
| Đã giao cho người nhận | Đưa ra khỏi phạm vi chia chọn lại; nếu cần lấy lại hàng thì xử lý nghiệp vụ riêng có phê duyệt | Đổi địa chỉ hồi tố để sửa bằng chứng giao hàng | Kết quả lần giao và bằng chứng giao hàng gốc |
| Không xác định được vị trí | Tìm kiếm, đối chiếu quét và bàn giao; có người chịu trách nhiệm và mốc kiểm tra | Đánh dấu chia lại thành công để đóng yêu cầu | Nhật ký tìm kiếm và điểm bàn giao cuối xác minh được |

Điểm ranh giới quan trọng là **bàn giao trách nhiệm**, không chỉ là vị trí địa lý. Một xe còn đứng trong khuôn viên nhưng đã ký nhận có thể đã thuộc trách nhiệm bên vận chuyển. BA phải xác định rõ sự kiện nào làm trách nhiệm chuyển từ kho sang vận tải, và cách thu hồi có xác nhận nếu cần xử lý tại chỗ.

### 4.1. Quy tắc trạng thái cần diễn đạt như điều kiện nghiệp vụ

- “Đã duyệt” chỉ được ghi khi xác minh xong phạm vi, thẩm quyền và điều kiện phục vụ; không phát sinh bằng một lần quét vào ô mới.
- “Đã chia lại” của một kiện chỉ được ghi sau khi vị trí mới phù hợp, liên kết tập hợp cũ đã xử lý và thông tin định tuyến được xác nhận đúng.
- “Hoàn tất yêu cầu” chỉ đúng khi mọi kiện trong phạm vi có kết quả thực hiện hợp lệ. Một kiện chờ tìm hoặc chờ hub sau xử lý khiến yêu cầu vẫn còn phần chưa hoàn tất.
- Một kiện có thể được loại khỏi phạm vi sau duyệt nếu phát sinh giao hàng hợp lệ, nhưng việc đổi phạm vi phải có lý do và người xác nhận; không tự tính là kiện đã chia lại.
- “Đã bàn giao điểm nhận” không phải “đã giao người nhận”. Cần xác định riêng sự kiện điểm nhận ký nhận giữ hàng và sự kiện người nhận cuối nhận hàng.

Nếu doanh nghiệp cần đóng một yêu cầu khi đã chuyển việc thành công tới hub sau, tên trạng thái phải thể hiện “đã chuyển xử lý”, không dùng “đã chia lại” cho công việc chưa xảy ra.

## 5. Nhật ký quét mã: trùng, muộn, sai thứ tự và mất kết nối

### 5.1. Một bản ghi quét cần trả lời được điều gì?

Nhật ký nên đủ dữ liệu để trả lời: **kiện nào, ai quét, thao tác gì, ở đâu, theo phương án nào, sự kiện xảy ra lúc nào, hệ thống nhận lúc nào và kết quả xử lý ra sao**.

Ví dụ cấu trúc nghiệp vụ, không phải một chuẩn tích hợp bắt buộc:

```text
ma_su_kien: EVT-8421
ma_kien: K-202
loai_thao_tac: QUET_VAO_O
vi_tri_nguon: VUNG_GIU_THAY_DOI
vi_tri_dich: O-TUYEN-DIEM-NHAN-B
phien_ban_phuong_an: 2
ma_yeu_cau_thay_doi: YC-017
nguoi_thuc_hien: NV-08
thiet_bi: HH-04
thoi_diem_thiet_bi_ghi: 10:20:00
thoi_diem_he_thong_nhan: 10:20:03
ket_qua: CHAP_NHAN
ly_do: DUNG_PHIEN_BAN_VA_DUNG_O
```

Không chỉ lưu các lần quét được chấp nhận. Quét bị từ chối do nhầm ô, quét dựa trên phương án cũ hoặc quét trùng vẫn có ích cho việc giải thích sai lệch. Tuy nhiên, lưu một quan sát không có nghĩa quan sát đó được phép chuyển trạng thái.

### 5.2. Quét trùng không được nhân đôi nghiệp vụ

Cần phân biệt:

- **Cùng một sự kiện gửi lại:** thiết bị không nhận được phản hồi nên gửi lại đúng mã sự kiện. Hệ thống trả lại kết quả đã xử lý, không thêm kiện lần nữa vào bao.
- **Hai lần quét khác nhau nhưng cùng ý nghĩa:** nhân viên quét lại kiện vào đúng ô hiện hành. Có thể lưu lần quan sát thứ hai, nhưng không tăng số lượng kiện đang ở ô từ một thành hai.
- **Quét lặp nhưng khác ngữ cảnh:** kiện được rút ra rồi chia lại sau một yêu cầu mới. Đây có thể là thao tác hợp lệ mới, không được loại chỉ vì mã kiện từng được quét trong ngày.

Khóa chống trùng theo mã kiện đơn thuần là không đủ. Quy tắc phải xét mã sự kiện, loại thao tác, tập hợp và phiên bản phương án. Báo cáo năng suất cũng không được đếm các lần gửi lại thành nhiều kiện đã chia lại.

### 5.3. Sự kiện đến muộn không tự thắng vì đến sau

Giả sử phương án 2 đã có hiệu lực và kiện đã được quét vào ô mới. Một thiết bị gửi lên bản quét theo phương án 1 sau đó. Hệ thống cần:

1. Lưu nguyên sự kiện và cả hai mốc thời gian.
2. Kiểm tra phiên bản, tính hợp lệ và chuỗi bàn giao liên quan.
3. Không tự chuyển kiện về tuyến cũ hoặc phục hồi thành viên trong bảng kê cũ.
4. Nếu sự kiện chỉ phản ánh việc đã xảy ra trước khi chia lại, đánh dấu là quan sát đến muộn, không làm lùi trạng thái hiện hành.
5. Nếu sự kiện gợi ý kiện vừa bị đưa nhầm vào luồng cũ, mở ngoại lệ cần kiểm tra hiện vật và ngăn xuất sai tại điểm còn kiểm soát được.

Không dùng duy nhất giờ trên thiết bị để quyết định thứ tự. Đồng hồ có thể lệch; thời điểm hệ thống nhận cũng không chứng minh thứ tự vật lý. Cần đối chiếu phiên bản, sự kiện trước/sau có liên quan và xác nhận trách nhiệm giữ kiện.

### 5.4. Chính sách khi thiết bị mất kết nối

Trong quy trình tham chiếu của bài, **không hoàn tất xuất một kiện thuộc diện thay đổi nếu chưa xác nhận được phương án hiện hành**. Nhân viên chuyển kiện sang vùng giữ có nhận diện hoặc dùng quy trình dự phòng đã được phê duyệt. Thiết bị có thể ghi nhận thao tác tạm thời, nhưng không được hiển thị như hệ thống trung tâm đã chấp nhận.

BA cần chốt thêm:

- Thiết bị hiển thị dữ liệu tuyến được cập nhật lần cuối khi nào?
- Ai có quyền cho tiếp tục trong chế độ dự phòng; chứng từ nào được lập?
- Khi kết nối lại, thao tác nào được tự đối chiếu, thao tác nào phải chờ người kiểm tra?
- Nếu hàng đã di chuyển trong lúc mất kết nối, ai xác nhận vị trí thực tế trước khi bỏ giữ?

Nếu doanh nghiệp cho phép một số thao tác ngoại tuyến, phạm vi và giới hạn phải được quy định riêng. Không suy luận rằng mọi bản quét ngoại tuyến đều sai, cũng không coi việc tải lên thành công là mọi thao tác đã hợp lệ.

### 5.5. Hai yêu cầu thay đổi đồng thời

Ví dụ, yêu cầu thứ nhất đổi địa chỉ sang khu B, yêu cầu thứ hai đổi sang điểm nhận C. Hai yêu cầu đều dựa trên phương án 1. Sau khi yêu cầu thứ nhất tạo phương án 2, yêu cầu thứ hai phải được đối chiếu lại trước khi tạo phương án tiếp theo. Không áp dụng theo nguyên tắc “gửi sau thì thắng” nếu chưa xét quyền yêu cầu và phạm vi.

Một lần hủy cũng phải dựa trên tiến độ thực tế. Hủy trước khi thực hiện có thể bỏ giữ theo quyết định được phép. Hủy sau khi đã chia vào tuyến mới cần phương án bù trừ: xác minh vị trí, rút khỏi luồng mới và chia lại theo quyết định hợp lệ. Không xóa các lần quét để làm như chưa từng thay đổi.

## 6. Bảng kê, COD và bằng chứng giao hàng phải đi cùng kiện

### 6.1. Hai bất biến kiểm soát luồng hàng

Trong cùng một chặng, một kiện không được đồng thời nằm trong hai tập hợp xuất còn hiệu lực. Lịch sử có thể chứa nhiều bảng kê qua các chặng khác nhau, nhưng tại thời điểm kiểm tra phải phân biệt rõ bảng kê nào đang có hiệu lực và bảng kê nào đã kết thúc hoặc đã được điều chỉnh.

Đối với một nhóm kiện được chia lại tại cùng hub, có thể đối chiếu bảo toàn số lượng:

```text
Số kiện thực tế lấy ra khỏi luồng cũ
= Số kiện thực tế vào luồng mới
+ Số kiện còn nằm trong vùng giữ/ngoại lệ
```

Công thức này chỉ áp dụng cho cùng tập kiện và cùng khoảng xử lý, không cộng kiện chỉ mới được yêu cầu nhưng chưa tìm thấy vào số “đã lấy ra”. Số liệu trên bảng kê phải được đối chiếu với quét và hiện vật; một phép cộng đúng chưa chứng minh đã bàn giao đúng.

Nếu thay đổi sau khi đã bàn giao trách nhiệm, cần có bên nhận việc xác nhận nhận kiện trước khi xem là đã thực hiện tại điểm mới. Việc gửi nhiệm vụ tới một hub không thay thế bằng chứng hub đó đã nhận hàng.

### 6.2. Đổi tuyến không tự đổi nghĩa vụ COD

COD là khoản thu hộ theo nghĩa vụ đã được xác định, không phải hệ quả tự động của việc đổi tuyến. Đổi địa chỉ hoặc điểm nhận cũng không tự tạo quyền tăng/giảm khoản thu. Phí phát sinh và thay đổi COD, nếu có, cần quy trình và phê duyệt phù hợp, tách khỏi thao tác chia chọn.

Khi chuyển từ giao tận nơi sang nhận tại điểm:

- Kiểm tra điểm nhận có thể thu khoản COD theo phương thức đang áp dụng không.
- Xác định bên nào sẽ thu và bàn giao tiền; chuyển nhiệm vụ thu không đồng nghĩa đã thu tiền.
- Không để cả nhân viên giao hàng cũ và điểm nhận mới cùng giữ một nghĩa vụ thu đang hoạt động cho cùng kiện.
- Khoản đã thu, chứng từ đã phát hành và đối soát đã hoàn thành phải được giữ nguyên lịch sử.
- Nếu COD theo đơn, phải có quy tắc phân bổ hoặc chặn giao một phần khi chưa có quy tắc; không tự chia đều cho các kiện.

Để phân tích, có thể tách các cột: **COD được phân giao phải thu, tiền thực thu, tiền đã nộp, chênh lệch**. Một kiện chuyển sang điểm nhận mới không được làm tiền thực thu tăng lên, cũng không làm chênh lệch bằng không chỉ vì đã đổi người chịu trách nhiệm thu.

### 6.3. Giao một phần và POD

Bằng chứng giao hàng (POD) của một kiện đã giao phải liên kết đúng kiện, lần giao, người nhận và khoản thu liên quan. Không sửa POD cũ thành địa chỉ mới để đồng nhất với phần còn lại của đơn.

Tại điểm nhận, cần phân biệt:

1. Điểm nhận ký nhận từ chuyến cấp hàng: chuyển trách nhiệm giữ kiện.
2. Người nhận cuối đến lấy: phát sinh kết quả giao cho người nhận và POD tương ứng.
3. Thu và nộp COD: phát sinh theo thực tế, có chứng từ và đối soát riêng.

Ba việc có thể xảy ra ở những thời điểm khác nhau. Nếu gom thành một trạng thái “đã nhận”, báo cáo dễ thể hiện đã giao xong trong khi hàng vẫn chờ người nhận đến lấy.

## 7. Sản phẩm mẫu: đổi điểm nhận cho phần đơn chưa giao

### 7.1. Dữ kiện ban đầu

Đơn `DH-200` có vận đơn `VD-200` với ba kiện. Doanh nghiệp trong ví dụ đã có quy tắc phân bổ COD theo từng kiện như sau:

| Kiện | COD phải thu | Hiện trạng lúc 10:00 |
|---|---:|---|
| K-201 | 150.000 đồng | Đã giao thành công; có POD, đã thu đủ và khoản tiền đã được đối soát |
| K-202 | 250.000 đồng | Ở ô tuyến A tại hub H; chưa đóng bao |
| K-203 | 100.000 đồng | Trong bao A-09 đã niêm phong, còn do hub H giữ, chưa bàn giao chuyến |
| **Tổng** | **500.000 đồng** | **Còn phải thu 350.000 đồng cho hai kiện chưa giao** |

Phương án hiện tại của K-202 và K-203 là phiên bản 1, giao tận nơi theo tuyến A. Lúc 10:10, chủ thể có quyền yêu cầu đổi **hai kiện chưa giao** sang điểm nhận B. Điểm B đã được xác minh có khả năng tiếp nhận và thu COD. Không thay đổi COD, không phát sinh phí trong tình huống này. Hub H có tuyến cấp hàng cho B.

Lúc 10:15, người có thẩm quyền duyệt yêu cầu `YC-017`, phạm vi đã chốt là K-202 và K-203. Phương án 2 trỏ tới điểm B. Nhân viên hub được phép mở lại bao A-09 theo quy trình có ghi nhận kiểm đếm và niêm phong.

### 7.2. Diễn tiến hợp lệ

| Mốc minh họa | Sự kiện | Kết quả nghiệp vụ |
|---|---|---|
| 10:15 | Duyệt YC-017 | Hai kiện được đưa vào chờ thực hiện; không được xuất theo phương án 1 |
| 10:17 | Quét K-202 rút khỏi ô A | Xác nhận hiện vật đã ra khỏi luồng cũ |
| 10:18 | Mở bao A-09 được phép, lấy K-203, kiểm đếm và chốt lại phần còn lại | Lịch sử bao được giữ; K-203 không còn thuộc tập hợp xuất cũ có hiệu lực |
| 10:20 | Xác nhận thông tin định tuyến mới, quét K-202 vào ô cấp hàng B theo phiên bản 2 | K-202 đã chia lại; nghĩa vụ thu 250.000 đồng được chuyển đúng bên nhận nhiệm vụ thu |
| 10:22 | Quét K-203 vào ô cấp hàng B theo phiên bản 2 | K-203 đã chia lại; nghĩa vụ thu 100.000 đồng không bị nhân đôi |
| 10:25 | Đối chiếu nhãn, ô và tập hợp xuất | Hai kiện đủ điều kiện vào bảng kê tuyến B; chưa được coi là đã giao người nhận |

Đối chiếu số lượng của lần xử lý tại hub: lấy ra khỏi luồng cũ 2 kiện = vào luồng mới 2 kiện + còn giữ 0 kiện. COD còn phải thu vẫn là 350.000 đồng; khoản 150.000 đồng của K-201 không bị tạo lại hoặc chuyển sang điểm B.

Yêu cầu YC-017 có thể hoàn tất theo phạm vi **chia chọn lại tại hub** sau khi hai kiện đạt đủ tiêu chí. Đơn DH-200 vẫn chưa hoàn tất giao hàng vì K-202 và K-203 chưa được người nhận cuối nhận. Nếu sản phẩm dùng yêu cầu thay đổi bao gồm cả việc bàn giao cho điểm B, phải quy định rõ mốc hoàn tất muộn hơn và không dùng cùng tên cho hai phạm vi.

### 7.3. Ba biến cố độc lập để kiểm thử

Các biến cố sau là những nhánh kiểm thử riêng, không cộng dồn thành một tình huống mới.

**Nhánh A: Thiết bị gửi lại lần quét K-202 lúc 10:20.** Với cùng mã sự kiện, hệ thống trả kết quả cũ. Bảng kê tuyến B vẫn có một dòng K-202; tổng COD của hai kiện vẫn là 350.000 đồng, không phải 600.000 đồng.

**Nhánh B: Lúc 10:25 mới nhận bản quét K-203 vào bao A-09, ghi nhận ngoại tuyến lúc 10:05 theo phương án 1.** Sau khi đối chiếu chuỗi mở bao và lấy kiện, bản quét này là bằng chứng của giai đoạn trước thay đổi. Hệ thống giữ lịch sử nhưng không đưa K-203 trở lại bảng kê A-09 hiện hành. Nếu có mâu thuẫn về vị trí thực tế, mở ngoại lệ kiểm tra thay vì chỉ tin giờ thiết bị.

**Nhánh C: Không tìm thấy K-203 khi mở bao.** Không được ghi đã lấy K-203 ra, không được đánh dấu K-203 đã chia lại và không hoàn tất toàn bộ YC-017. K-202 có thể hoàn tất phần việc riêng nếu chính sách cho phép xử lý từng kiện; K-203 chuyển sang tìm kiếm có người chịu trách nhiệm. Khoản COD 100.000 đồng vẫn là chưa thu, không biến thành tiền đã thu hay khoản nợ của người nhận chỉ vì chưa tìm thấy hàng.

### 7.4. Đầu ra hoàn chỉnh của lần chia lại và căn cứ thiết kế

Hồ sơ nghiệm thu `YC-017` tại 10:25 của **luồng chính** gồm quyết định duyệt, nhật ký rút/chia, điều chỉnh bao A-09 và bảng đối chiếu sau. Đây là kết quả chia lại tại hub, chưa phải bằng chứng chuyến hay điểm B đã nhận hàng.

| Kiện | Phạm vi YC-017 | Liên kết luồng cũ | Kết quả hiện hành | COD và bằng chứng giữ lại |
|---|---|---|---|---|
| K-201 | Không thuộc | Không thay đổi | Đã giao; không phát sinh lần giao mới | Đã thu/đối soát 150.000 đồng; giữ POD gốc |
| K-202 | Có | Đã kết thúc liên kết ô A | Ô cấp hàng B, phương án 2; đã chia lại, đủ điều kiện vào bảng kê B | Còn phải thu 250.000 đồng; chưa có thu tiền mới |
| K-203 | Có | Đã rút khỏi A-09 bằng sự kiện mở bao và điều chỉnh có lưu lịch sử | Ô cấp hàng B, phương án 2; đã chia lại, đủ điều kiện vào bảng kê B | Còn phải thu 100.000 đồng; chưa có thu tiền mới |

Bộ tiêu chí bàn giao cho đội triển khai và kiểm thử:

| Mã | Given — Điều kiện có trước | When — Hành động | Then — Kết quả nghiệm thu |
|---|---|---|---|
| AC-01 | YC-017 duyệt đúng K-202/K-203; cả hai đã được rút hợp lệ, nhãn đúng phương án 2 | Đối chiếu hai kiện tại ô cấp hàng B | Ghi 2/2 kiện đã chia lại; hoàn tất YC-017 theo phạm vi tại hub; không đổi kết quả K-201 |
| AC-02 | Cùng mã sự kiện quét K-202 vào B đã được chấp nhận | Thiết bị gửi lại sự kiện | Trả kết quả cũ; vẫn một K-202 trong tập hợp hiện hành, COD còn phải thu vẫn 350.000 đồng |
| AC-03 | K-203 đã chia theo phương án 2; quét phương án 1 đến muộn đã được đối chiếu đúng lịch sử | Nhận bản quét cũ | Lưu quan sát đến muộn; không phục hồi thành viên A-09 hoặc thay phương án 2 |
| AC-04 | Nhánh độc lập: khi mở A-09 không tìm thấy K-203 | Đề nghị hoàn tất YC-017 | Từ chối hoàn tất toàn bộ; giữ K-203 ở ngoại lệ tìm kiếm có người phụ trách; không ghi đã rút hoặc đã thu 100.000 đồng |
| AC-05 | Điểm B mới ký nhận giữ K-202/K-203, chưa có người nhận cuối lấy hàng | Cập nhật bàn giao vào điểm | Chỉ đổi trách nhiệm giữ hàng theo chứng từ; chưa ghi giao thành công, POD người nhận hoặc tiền thực thu |

Ba điểm phân tích quyết định thiết kế:

1. **Chốt phạm vi bằng mã kiện thay vì sửa cả đơn:** K-201 đã kết thúc giao và đối soát nên phải giữ POD, tiền và lần giao; chỉ K-202/K-203 được đổi nơi nhận.
2. **Tách quyết định khỏi bằng chứng thực hiện:** Phương án 2 khóa đường xuất cũ, nhưng quét rút, mở bao và quét vào B mới chứng minh chia lại. Nhờ đó nhánh mất kiện không bị báo hoàn tất giả.
3. **Tách tập hợp hiện hành khỏi lịch sử và nghĩa vụ khỏi tiền:** Bản quét cũ vẫn phục vụ truy vết nhưng không đưa hàng trở lại A-09; chuyển bên được giao nhiệm vụ thu không tạo khoản thu mới. Trước khi phát sinh bàn giao/thu, tổng COD 500.000 đồng vẫn gồm 150.000 đồng đã thu và 350.000 đồng chưa thu.

## 8. Tiêu chí nghiệm thu đặc thù cho chia chọn lại

Các tiêu chí dưới đây minh họa cách kiểm tra kết quả vận hành. Khi dùng cho hệ thống cụ thể, cần thay mã trạng thái và quyền thao tác bằng từ điển nghiệp vụ của doanh nghiệp.

| Ca kiểm tra | Điều kiện và hành động | Kết quả phải quan sát được |
|---|---|---|
| Đổi địa chỉ nhưng không đổi tuyến | Địa chỉ mới được duyệt, cùng tuyến/chuyến; quét xác nhận lại | Không buộc tạo thao tác di chuyển giả; nhãn và hướng dẫn hiện hành đúng; có dấu vết yêu cầu |
| Chia lại từ ô mở | Kiện thuộc phiên bản 1 ở ô A, phiên bản 2 đã duyệt; nhân viên rút rồi quét vào ô B | Vị trí hiện hành là B, liên kết ô A kết thúc, phiên bản 2 được ghi nhận |
| Quét vào ô sai | Phiên bản 2 yêu cầu tuyến B nhưng nhân viên quét ô A | Thao tác không được làm kiện đủ điều kiện xuất A; có lý do và hướng xử lý rõ ràng |
| Bao niêm phong | Đã duyệt đổi tuyến nhưng chưa có quyền mở bao | Trạng thái chờ xử lý, giữ được lịch sử niêm phong; không ghi đã rút kiện |
| Cạnh tranh duyệt và bàn giao | Cổng xuất đang xác nhận tuyến A khi quyết định phiên bản mới được duyệt | Chỉ một kết quả phù hợp thứ tự kiểm soát được chấp nhận; nếu đã bàn giao thì phát sinh xử lý ở điểm tiếp theo, không xóa bàn giao |
| Quét trùng | Gửi lại cùng mã sự kiện quét vào B | Không tăng số kiện, số lần hoàn tất hay COD; trả kết quả nhất quán |
| Sự kiện đến muộn | Quét phiên bản 1 đến sau khi đã chia phiên bản 2 | Giữ bản ghi nguồn, không tự làm lùi trạng thái; có ngoại lệ nếu mâu thuẫn hiện vật |
| Mất kết nối | Thiết bị dùng tuyến lưu cũ khi kiện đã thuộc diện thay đổi | Không xác nhận xuất theo dữ liệu chưa kiểm tra; trạng thái tạm chờ/giữ được hiển thị, có đối chiếu khi kết nối lại |
| Hai yêu cầu đồng thời | Hai người duyệt yêu cầu khác nhau cùng dựa trên phiên bản 1 | Yêu cầu sau phải đối chiếu lại phương án đã thay đổi, không ghi đè im lặng |
| Chỉ xử lý được một phần | Hai kiện trong phạm vi, chỉ một kiện được chia lại thành công | Hiển thị tiến độ theo kiện và phần tồn; không hoàn tất toàn bộ |
| Chuyển điểm nhận có COD | Điểm mới không đáp ứng phương thức thu hộ cần thiết | Không phê duyệt vô điều kiện; phải chọn phương án phù hợp hoặc xử lý điều kiện thu theo quy trình được phép |
| Đơn đã giao một phần | Một kiện có POD và tiền thu đã đối soát; đổi nơi nhận các kiện còn lại | POD và tiền cũ giữ nguyên; không mở lại lần giao đã hoàn tất, không sao chép tổng COD sang từng kiện |
| Hủy sau khi đã chia lại | Kiện đã ở ô B, yêu cầu quay về phương án khác được duyệt | Thực hiện luồng bù trừ có quét và phiên bản tiếp theo; không xóa lịch sử A → B |
| Bàn giao vào điểm nhận | Điểm nhận ký nhận giữ hàng, người nhận cuối chưa lấy | Ghi đúng trách nhiệm tại điểm; chưa ghi giao thành công hoặc đã thu COD nếu chưa có sự kiện tương ứng |

### 8.1. Bằng chứng cần đối chiếu khi có khiếu nại

Một hồ sơ chia chọn lại có thể truy ngược theo chuỗi:

```text
Yêu cầu và căn cứ thẩm quyền
→ Quyết định và phạm vi kiện
→ Phiên bản cũ/mới
→ Quét rút, mở bao, điều chỉnh bảng kê
→ Nhãn và quét vào đích mới
→ Bàn giao trách nhiệm tiếp theo
→ Lần giao/POD và đối soát COD phát sinh sau đó
```

Nếu chỉ có địa chỉ hiện tại trong hồ sơ đơn mà không có chuỗi này, rất khó xác định lỗi thuộc quyết định định tuyến, thao tác chia hàng hay khâu giao cuối.

### 8.2. Chỉ số theo dõi không khuyến khích “đóng cho đẹp”

Có thể theo dõi:

- Thời gian từ duyệt đến xác nhận chia lại theo từng kiện, tách thời gian chờ tìm, chờ mở bao và chờ điểm tiếp theo.
- Số kiện đã đổi phương án nhưng vẫn cố đi qua cổng xuất cũ; phân biệt bị chặn thành công với đã xuất sai thực tế.
- Số kiện còn chờ thực hiện theo tuổi tồn và người phụ trách.
- Số lệch giữa vị trí hiện hành, tập hợp xuất hiện hành và chứng từ bàn giao.
- Số nghĩa vụ COD bị giao trùng hoặc chênh lệch chưa xử lý sau thay đổi, nếu có.

Mẫu số của tỷ lệ hoàn tất phải là số kiện thuộc phạm vi đã duyệt và đủ điều kiện đánh giá trong kỳ, không phải số bản quét. Không xóa các kiện khó tìm khỏi mẫu số để làm tỷ lệ đẹp hơn. Nếu loại khỏi phạm vi theo quyết định hợp lệ, báo cáo riêng số lượng và lý do.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Sửa địa chỉ trên đơn rồi báo mọi kiện đã chia lại | Gộp dữ liệu thương mại với hiện vật; một kiện còn nằm trong bao tuyến cũ, kiện đã giao bị mở lại | Chốt danh sách mã kiện khi duyệt; theo dõi kết quả riêng từng kiện. Sai: đổi cả DH-200 → Đúng: chỉ thực thi K-202/K-203 và giữ K-201 ngoài phạm vi |
| 2 | Loại K-203 khỏi bảng kê nhưng không mở bao, không lấy kiện | Nhầm sửa danh sách với di chuyển hàng; bảng kê mới đẹp nhưng xe vẫn chở kiện tới nơi cũ | Yêu cầu quyền mở, quét lấy kiện, kiểm đếm và chốt lại niêm phong; chưa có bằng chứng thì ở trạng thái chờ, không ghi đã rút |
| 3 | Nhận bản quét sau cùng thì cho nó ghi đè phương án | Coi thứ tự nhận tin là thứ tự vận hành; quét ngoại tuyến cũ phục hồi tuyến đã hết hiệu lực | Đối chiếu phiên bản, chuỗi quét và trách nhiệm; lưu quét cũ như quan sát, mở ngoại lệ nếu mâu thuẫn hiện vật thay vì tự làm lùi trạng thái |
| 4 | Mỗi lần gửi lại quét vào ô làm tăng số kiện và COD | Đếm bản tin thay cho đơn vị vật lý; năng suất và số tiền phải thu bị phóng đại | Cùng mã sự kiện trả kết quả cũ; quét khác mã nhưng cùng ngữ cảnh không thêm thành viên mới. Đối chiếu theo kiện/tập hợp/phiên bản |
| 5 | Chấp nhận xuất theo tuyến lưu trên thiết bị khi mất mạng | Không biết đã có phương án mới; kiện rời hub trước khi được kiểm tra quyền xuất | Trong chính sách bài này, giữ tại vùng có nhận diện hoặc dùng dự phòng được duyệt; sau nối mạng đối chiếu phiên bản, hiện vật và bảng kê rồi mới cho xuất |
| 6 | Điểm nhận ký nhận là lập POD người nhận và ghi đã thu COD | Gộp giữ hàng, giao hàng và thu tiền thành một mốc; báo giao khống và mất dấu tiền chưa thu | Lưu ba sự kiện riêng: điểm nhận giữ hàng, người nhận cuối lấy hàng, thu/nộp tiền; chỉ ghi POD và số thực thu từ bằng chứng tương ứng |
| 7 | Thu thiếu thì tăng COD cho kiện còn lại hoặc xóa lệch khi đổi điểm | Cố làm khớp tổng tiền bằng đổi nghĩa vụ; che mất sai lệch và bắt sai người chịu trách nhiệm | Giữ nghĩa vụ đã duyệt; đối chiếu phải thu/thực thu/đã nộp theo chứng từ, mở chênh lệch gắn bên đang giữ tiền; thay COD chỉ bằng quyết định riêng hợp lệ |

## Bài thực hành

Các bài là tình huống giả định **độc lập**, không cộng dồn dữ kiện. Trả lời theo số bài và số yêu cầu để có thể đối chiếu từng đầu ra.

### Bài 1. Đổi địa chỉ nhưng giữ nguyên tuyến

Đây là tình huống độc lập với DH-200. Đơn `DH-310` có hai kiện với COD đã được phân bổ hợp lệ:

- `K-311`: 300.000 đồng, đã giao và thu đủ, có POD; tiền đã đối soát.
- `K-312`: 200.000 đồng, ở ô tuyến C của hub H, chưa đóng bao, chưa có lần giao.

Người có quyền đề nghị đổi địa chỉ cho K-312. Địa chỉ mới đã được xác minh đủ thông tin, vẫn thuộc tuyến C và chuyến đang chuẩn bị. Yêu cầu được duyệt thành phương án 4 thay cho phương án 3, không đổi COD và không phát sinh phí. Chính sách hub cho phép giữ nguyên ô nếu tuyến/chuyến vẫn phù hợp, nhưng phải xác nhận thông tin định tuyến và nhãn hiện hành trước khi xuất.

Một thiết bị đang ngoại tuyến quét K-312 với phương án 3. Sau đó, thiết bị trực tuyến xác nhận nhãn và phương án 4. Bản quét ngoại tuyến được gửi lên sau cùng. Chưa có bàn giao xuất.

Hãy trả lời:

1. Có bắt buộc tạo thao tác rút ô C rồi vào lại ô C không? Cần bằng chứng gì để cho phép xuất?
2. Bản quét phương án 3 đến sau có được thay phương án hiện hành về 3 không?
3. Đơn đã giao xong chưa? Có cần tạo một lần giao thất bại cho K-312 không?
4. Sau thay đổi, tổng COD của đơn, COD đã thu và COD còn phải thu lần lượt là bao nhiêu?
5. Viết một tiêu chí nghiệm thu ngăn việc cập nhật địa chỉ làm mất POD của K-311.

### Bài 2. Bao niêm phong và phần việc chưa hoàn tất

Đơn DH-420 gồm K-421 và K-422, đều chưa giao và COD bằng 0. Hai kiện ở bao D-12 đã niêm phong, hub H đang giữ và chưa bàn giao. YC-420 được duyệt đổi từ tuyến D/phương án 6 sang tuyến E/phương án 7. Nhân viên có quyền mở bao, thực tế lấy được K-421 nhưng không tìm thấy K-422. Nhật ký trước đó ghi cả hai kiện vào bao. Chính sách cho phép chia lại từng kiện; K-421 đã được kiểm tra nhãn và quét vào ô E.

1. Lập bảng cho từng kiện gồm: bằng chứng đã có, trạng thái hợp lệ, hành động tiếp theo và vai trò chịu trách nhiệm.
2. Tính số kiện đã lấy ra, đã vào luồng mới và còn giữ sau khi lấy ra. Giải thích vì sao phép cân bằng này không chứng minh đã đủ hai kiện.
3. Viết một tiêu chí Given–When–Then kiểm tra việc đóng YC-420, nêu bằng chứng cần có để xử lý tiếp K-422.

### Bài 3. Yêu cầu cạnh tranh và quét đến muộn

Kiện K-530 có COD 120.000 đồng, chưa thu, đang ở ô F và chưa bàn giao. Hai yêu cầu hợp lệ về thẩm quyền cùng dựa trên phương án 8: YC-A đổi sang tuyến G và YC-B đổi sang điểm nhận P. YC-A được duyệt trước thành phương án 9. Nhân viên đã rút kiện khỏi F và quét vào G bằng sự kiện E-530 theo phương án 9, được trung tâm chấp nhận. Sau đó lần lượt xảy ra: YC-B đề nghị duyệt vẫn dựa trên phương án 8; E-530 được gửi lại cùng mã; bản quét ngoại tuyến E-529 vào ô F theo phương án 8 đến muộn. Nhật ký và xác nhận hiện vật chứng minh E-529 xảy ra trước lúc rút khỏi F. Không có quyết định mới nào khác.

1. Lập bảng ba dòng cho ba sự kiện đến sau, ghi kết quả chấp nhận/từ chối/đòi đối chiếu, phương án và vị trí còn hiệu lực, bằng chứng giữ lại.
2. Nêu số lượng thành viên K-530 trong tập hợp xuất hiện hành và COD còn phải thu sau cả ba sự kiện.
3. Viết điều kiện cần trước khi YC-B được xét lại; không tự coi gửi sau là được duyệt.

### Bài 4. Thiết kế luồng đổi điểm nhận có mất kết nối và lệch COD

Đơn DH-640 có ba kiện, COD được phân bổ hợp lệ: K-641 là 180.000 đồng đã giao, đã thu và đã nộp đủ, có POD; K-642 là 220.000 đồng; K-643 là 100.000 đồng. K-642/K-643 còn ở hub, chưa giao và chưa thu COD. YC-640 đã được duyệt đổi riêng K-642/K-643 từ tuyến J/phương án 2 sang điểm nhận Q/phương án 3. Q đã được xác minh nhận hàng và thu COD, không có phí hay thay đổi COD. Khi hub chuẩn bị xuất hai kiện, thiết bị mất mạng và chỉ có phương án 2 lưu cục bộ. Hub áp dụng quy tắc giữ kiện chờ xác nhận trực tuyến, không có phê duyệt dự phòng ngoại tuyến.

Sau khi kết nối lại, hub xác minh và chia đúng phương án 3, lập bảng kê cấp hàng Q. Q ký nhận cả hai kiện; sau đó người nhận cuối nhận cả hai, có POD và phiếu thu thể hiện thực thu lần lượt 220.000 và 100.000 đồng. Tới hạn nộp tiền, bảng kê nộp COD của Q chỉ có 300.000 đồng, chứng từ xác nhận đã nhận đúng số này; không có miễn giảm hoặc điều chỉnh được duyệt.

1. Viết tối thiểu bốn tiêu chí Given–When–Then bao phủ lúc mất mạng, lúc nối lại, lúc Q ký nhận giữ hàng và lúc đối soát lệch tiền.
2. Lập bảng tổng COD của đơn, đã thu, đã nộp, còn phải thu người nhận và chênh lệch phải xác minh tại ba mốc: trước xuất hub, Q vừa ký nhận giữ hàng, sau giao/thu/nộp tại Q. Tách rõ chưa đến hạn nộp khỏi thiếu tiền đã nộp.
3. Nêu hồ sơ truy vết, vai trò xử lý chênh lệch và điều không được sửa để làm khớp tiền.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1. Đổi địa chỉ nhưng giữ nguyên tuyến**

1. Không bắt buộc tạo chuyển động vật lý giả. Cần yêu cầu đã duyệt, xác nhận K-312 đang ở ô C, tuyến/chuyến vẫn hợp lệ, thông tin/nhãn theo phương án 4 và điều kiện bàn giao đã đáp ứng; bằng chứng này xác nhận dữ liệu mới mà không bịa thao tác rút/vào.
2. Không. Lưu bản quét và đánh giá tính hợp lệ, nhưng không tự ghi đè phương án mới. Nếu phát hiện mâu thuẫn vật lý thì chuyển kiểm tra, không giải quyết chỉ bằng thứ tự nhận tin.
3. Chưa. K-312 chưa giao; thao tác xác nhận tại hub không phải một lần giao. Không có căn cứ tạo kết quả giao thất bại.
4. Tổng nghĩa vụ COD là 500.000 đồng; đã thu 300.000 đồng; còn phải thu 200.000 đồng. Thay đổi địa chỉ không phát sinh tiền thu thực tế mới.
5. Ví dụ: “Với K-311 đã có POD và đối soát thu 300.000 đồng, khi áp dụng địa chỉ phương án 4 cho K-312, hệ thống giữ nguyên liên kết POD, kết quả lần giao và chứng từ thu của K-311; không đưa K-311 vào danh sách cần chia chọn lại.” Điều này bảo vệ phần đã giao thay vì áp dụng địa chỉ hồi tố cho toàn đơn.

**Bài 2. Bao niêm phong và phần việc chưa hoàn tất**

1. Bảng kết quả theo kiện:

   | Kiện | Bằng chứng | Trạng thái / tiếp theo | Vai trò chịu trách nhiệm |
   |---|---|---|---|
   | K-421 | Mở D-12 được phép, quét lấy kiện, nhãn và quét ô E/phương án 7 | Đã chia lại; đối chiếu bảng kê E trước xuất | Nhân viên chia và kiểm soát xuất tại hub |
   | K-422 | Chỉ có quét vào bao trước đó; kiểm đếm mở bao không thấy kiện | Chưa tìm thấy, chưa ghi đã rút hoặc đã chia lại; đối chiếu niêm phong, vị trí, người giữ | Ca trưởng hub nhận xử lý ngoại lệ, phân công kiểm đếm/tìm kiếm và hạn kiểm tra lại |

2. Đã lấy ra thực tế 1 = vào luồng mới 1 + còn giữ sau khi lấy ra 0. K-422 chưa được lấy ra nên không thuộc vế trái; phép cân bằng đúng cho tập đã lấy ra không thay thế đối chiếu phạm vi yêu cầu hai kiện. Tiến độ YC-420 mới là 1/2.
3. Given YC-420 gồm K-421/K-422 và K-422 chưa xác định vị trí, When đề nghị hoàn tất yêu cầu, Then từ chối hoàn tất toàn bộ, giữ ngoại lệ và người phụ trách. Muốn tiếp tục K-422 cần xác minh hiện vật/điểm giữ, quét nhận hoặc lấy hợp lệ, xử lý bảng kê/niêm phong, kiểm tra nhãn phương án 7 rồi quét đúng đích; nhật ký vào bao cũ một mình không chứng minh đã lấy ra.

**Bài 3. Yêu cầu cạnh tranh và quét đến muộn**

1. Kết quả ba sự kiện:

   | Sự kiện | Quyết định xử lý | Phương án / vị trí hiệu lực | Bằng chứng giữ |
   |---|---|---|---|
   | YC-B dựa trên phương án 8 | Không duyệt trực tiếp; yêu cầu đối chiếu lại trên phương án 9 | 9 / ô G | Phạm vi, căn cứ quyền, phiên bản nền 8, lý do cần xét lại |
   | E-530 gửi lại | Trả kết quả đã chấp nhận, không thực hiện nghiệp vụ thêm lần nữa | 9 / ô G | Mã sự kiện gốc và dấu vết gửi lại |
   | E-529 vào F đến muộn | Lưu quan sát quá khứ sau đối chiếu; không phục hồi luồng F | 9 / ô G | Giờ ghi/giờ nhận, phương án 8, chuỗi rút F và xác nhận hiện vật |

2. Chỉ một thành viên K-530 trong tập hợp hiện hành của luồng G; COD chưa thu vẫn là 120.000 đồng. Không sự kiện nào ở trên là thu tiền hoặc thêm một kiện vật lý.
3. YC-B phải xác nhận lại ý chí/phạm vi, khả năng phục vụ và thu COD tại P, phiên bản 9, vị trí cùng trách nhiệm hiện tại rồi mới được người có quyền quyết định. Nếu được duyệt sẽ tạo phiên bản tiếp theo, thực hiện rút/chia có dấu vết; không tự đổi sang P vì đề nghị tới sau.

**Bài 4. Thiết kế luồng đổi điểm nhận có mất kết nối và lệch COD**

1. Bốn tiêu chí gợi ý:
   - Given thiết bị chỉ có phương án 2 và mất mạng, When yêu cầu xuất K-642/K-643, Then không xác nhận xuất; đưa vào vùng giữ có nhận diện và lưu quan sát tạm. Không có phê duyệt dự phòng nên dữ liệu cục bộ chưa đủ làm căn cứ xuất.
   - Given kết nối đã phục hồi và phương án 3 được xác nhận, When đối chiếu hiện vật, nhãn, quét và bảng kê Q, Then chỉ bỏ giữ/cho xuất khi tất cả khớp, sự kiện cũ không làm lùi phương án. Việc nối mạng tự nó chưa chứng minh đã chia đúng.
   - Given Q ký nhận hai kiện nhưng người nhận cuối chưa lấy, When ghi nhận bảng kê cấp hàng, Then chỉ chuyển trách nhiệm giữ cho Q; chưa lập POD người nhận hoặc ghi thực thu 320.000 đồng vì chưa có sự kiện giao/thu.
   - Given phiếu thu tại Q là 320.000 đồng và tới hạn chỉ nộp 300.000 đồng, When đối soát, Then mở chênh lệch thiếu nộp 20.000 đồng gắn Q/chứng từ, không giảm COD hay ghi người nhận còn nợ. Phiếu thu đã chứng minh người nhận trả đủ.
2. Bảng tổng hợp, đơn vị đồng; chênh lệch thiếu nộp xét trên tiền đã thực thu tới hạn phải nộp:

   | Mốc | Tổng COD | Đã thu | Đã nộp | Còn phải thu người nhận | Chênh lệch phải xác minh |
   |---|---:|---:|---:|---:|---|
   | Trước xuất hub | 500.000 | 180.000 | 180.000 | 320.000 | 0; 320.000 là nghĩa vụ chưa thu, không phải thiếu nộp |
   | Q vừa ký nhận giữ hàng | 500.000 | 180.000 | 180.000 | 320.000 | 0; ký nhận hàng không phát sinh tiền thu/nộp |
   | Sau giao/thu/nộp tại Q, tới hạn nộp | 500.000 | 500.000 | 480.000 | 0 | Thiếu nộp 20.000 tại Q = 320.000 thực thu tới hạn − 300.000 đã nộp |

   Khoảng giữa lúc Q thu và chưa tới hạn nộp là tiền đang giữ/chờ nộp theo chính sách, không tự coi mất tiền. Dữ kiện cuối bài đã tới hạn nên phải mở sai lệch thiếu nộp, chưa được kết luận nguyên nhân khi chưa xác minh.
3. Đối chiếu YC-640/phạm vi, nhật ký giữ và nối mạng, quét phương án 3, bảng kê giao Q, POD và phiếu thu từng kiện, bảng kê nộp 300.000 đồng và chứng từ nhận tiền. Bộ phận đối soát COD phối hợp Q/người được giao giữ tiền xác minh 20.000 đồng; không sửa POD K-641, nghĩa vụ COD hay phiếu thu 320.000 đồng để xóa chênh lệch vì chúng phản ánh những sự kiện độc lập đã có bằng chứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao yêu cầu đổi địa chỉ đã duyệt chưa đủ để ghi kiện “đã chia lại”?
2. Khi điều độ đổi hub trung gian nhưng đích nhận cuối không đổi, những thông tin nào cần kiểm tra thay vì tự sửa địa chỉ người nhận?
3. Hai bản quét cùng mã kiện có luôn là quét trùng cần loại bỏ không? Nêu căn cứ phân biệt.
4. Xe còn trong sân hub nhưng đã có bảng kê ký bàn giao thì bên nào đang giữ trách nhiệm? Hub cần gì trước khi ghi đã lấy kiện về xử lý?
5. Điểm nhận mới không hỗ trợ phương thức thu COD của kiện thì có thể duyệt rồi tự bỏ COD để kiện đi tiếp không? Vì sao?
6. Một yêu cầu đổi tuyến đã thực hiện xong bị hủy thì vì sao phải có phương án bù trừ thay vì xóa lịch sử quét?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Duyệt xác lập quyền và phương án, chưa chứng minh kiện được lấy khỏi luồng cũ hoặc vào đúng đích mới. Phải kiểm tra hiện vật, nhãn, phiên bản, liên kết tập hợp và quét thực hiện trước khi đổi trạng thái.
2. Kiểm tra tuyến/chặng thay thế, hub kế tiếp, điều kiện tiếp nhận hàng, sức chứa/chuyến và vị trí hiện hành để quyết định có rút/chia lại không. Đổi đường đi nội bộ không tự làm thay đổi nơi giao cuối hoặc quyền nhận hàng.
3. Không. Cùng mã sự kiện gửi lại là lặp; hai lần quét khác ngữ cảnh sau khi rút hoặc sau phiên bản mới có thể đều hợp lệ. Cần xét loại thao tác, mã sự kiện, tập hợp và phiên bản để không nhân đôi nhưng cũng không xóa việc thật.
4. Theo giả định bảng kê đó là sự kiện chuyển trách nhiệm hợp lệ, bên đã ký nhận đang giữ trách nhiệm, dù xe còn ở sân. Hub cần quy trình thu hồi có xác nhận hai bên và quét nhận/lấy thực tế trước khi ghi đã xử lý tại hub; không xóa bàn giao cũ.
5. Không. Đích mới chưa đáp ứng điều kiện phục vụ/thu đã đặt ra, còn nghĩa vụ COD không phải trường phụ được tùy ý bỏ. Cần chờ phương án thu/đích phù hợp hoặc quyết định thay đổi riêng đúng quyền, không cho luồng chia tự sửa khoản phải thu.
6. Hàng đã thực sự di chuyển và có thể đã bàn giao; xóa lịch sử khiến mất căn cứ vị trí, trách nhiệm và khiếu nại. Phải xác minh hiện tại, duyệt phiên bản tiếp theo và rút/chia theo luồng bù trừ có dấu vết, không làm như thay đổi trước chưa từng xảy ra.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi yêu cầu là danh sách mã kiện tại thời điểm duyệt; kiện đã giao có POD được bảo vệ khỏi cập nhật hồi tố.
- [ ] Người yêu cầu/người duyệt được kiểm tra đúng quyền, có giá trị cũ/mới và căn cứ xác thực trong hồ sơ.
- [ ] Địa chỉ hoặc mã điểm nhận mới, tuyến/chuyến và khả năng tiếp nhận/thu COD đã được xác minh trước khi cho thực thi.
- [ ] Phân biệt được trạng thái yêu cầu, phương án hiện hành, tiến độ chia lại và trạng thái vận chuyển; không coi duyệt là hoàn tất.
- [ ] Kiện ở bao niêm phong có quyền mở, kiểm đếm, dấu vết lấy kiện và chốt lại niêm phong; chưa lấy được không ghi đã rút.
- [ ] Trước xuất, nhãn/ô/bao/bảng kê khớp phiên bản; cùng chặng không có hai tập hợp xuất còn hiệu lực chứa cùng kiện.
- [ ] Kiểm thử quét trùng không tăng số kiện, năng suất hay COD; quét hợp lệ sau một lần rút/chia mới không bị loại nhầm.
- [ ] Kiểm thử quét cũ đến muộn và hai yêu cầu đồng thời không ghi đè phương án; mâu thuẫn hiện vật tạo ngoại lệ có người phụ trách.
- [ ] Kiểm thử mất mạng không xác nhận xuất khi chưa biết phương án hiện hành theo chính sách bài; có xác minh lại khi kết nối phục hồi.
- [ ] Yêu cầu chỉ hoàn tất khi từng kiện đạt điều kiện; ca thiếu kiện giữ phần chưa xử lý, tuổi tồn và trách nhiệm tìm kiếm.
- [ ] Tách bàn giao vào điểm nhận khỏi POD người nhận cuối; nghĩa vụ thu, tiền thực thu và tiền đã nộp có chứng từ riêng, chênh lệch không tự mất khi đổi tuyến.
- [ ] Hồ sơ truy ngược được từ yêu cầu đến phiên bản, quét, điều chỉnh bảng kê, nhãn, bàn giao và POD/COD liên quan; không xóa sự kiện cũ để xử lý hủy.

## Kết luận

Một nghiệp vụ chia chọn lại đáng tin cậy phải chứng minh được ba việc: **quyết định thay đổi hợp lệ, kiện thực tế được kiểm soát đúng luồng, và trách nhiệm hàng/tiền không bị mất hoặc nhân đôi**. Phiên bản phương án giúp ngăn lệnh cũ ghi đè; nhật ký quét xác nhận thao tác; bảng kê chứng minh bàn giao; POD và đối soát COD chứng minh kết quả cuối. Không bằng chứng nào trong số đó có thể được thay thế chỉ bằng việc sửa địa chỉ trên hồ sơ đơn.

## Tài liệu tham khảo

Các chuẩn dưới đây hỗ trợ phân tích nhận diện, nhãn và sự kiện bàn giao khi chia lại. Quyền đổi nơi nhận, thời điểm khóa xuất, quy trình mở bao và chính sách COD vẫn phải được doanh nghiệp quy định; không coi các chuẩn này là chính sách thu hộ hoặc cam kết dịch vụ.

1. [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis): Tra cứu cách mô tả sự kiện truy vết, thời gian, địa điểm và liên kết kiện/tập hợp để đối chiếu việc rút khỏi bao, chia lại và bàn giao; EPCIS không tự quyết định trạng thái nghiệp vụ được phép chuyển.
2. [GS1 — Core Business Vocabulary (CBV)](https://www.gs1.org/standards/cbv): Tra cứu từ vựng cho bước nghiệp vụ và tình trạng đối tượng; dùng làm cơ sở thống nhất ý nghĩa quét, không để cùng nhãn “đã nhận” lẫn giữ hàng với giao người nhận.
3. [GS1 — Standards, GS1 Logistic Label Guideline](https://www.gs1.org/standards): Từ danh mục chính thức tìm hướng dẫn nhãn logistics để tra cứu nhận diện đơn vị logistics và thông tin nhãn; phục vụ thiết kế nhãn khi đổi đích nhưng vẫn giữ khả năng truy vết kiện và tập hợp. Mã nội bộ trong bài không được mặc định là mã GS1.
