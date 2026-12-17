# Chuẩn bị lịch hẹn, cửa nhận và khu vực chờ dỡ hàng

> Một xe đã có lịch hẹn chưa có nghĩa kho đã dành đủ người, cửa dỡ và chỗ đặt hàng cho xe đó. Lịch tiếp nhận chỉ thực hiện được khi các nguồn lực cùng khả dụng trong đúng khoảng thời gian, còn việc xe đến cổng không tự xác nhận kho đã nhận giữ từng kiện hoặc đã nhập hàng vào tồn sử dụng được.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt lịch hẹn của xe/lô, các mốc phục vụ và kết quả kho chấp nhận từng kiện, không gộp với kết quả giao người nhận hoặc COD.
- Lập bảng khoảng chiếm cửa, đội dỡ, bãi xe và khu đệm; kiểm được phương án có xung đột hay vượt sức chứa trong từng khoảng.
- Tính lại lịch khi thời lượng, số pallet, cửa hoặc tình trạng khu đệm thay đổi, đồng thời giữ được cam kết gốc và căn cứ chấp thuận bản mới.
- Xác định bằng chứng cần có để gọi xe vào, giải phóng từng nguồn lực và duy trì phần hàng chưa được chấp nhận sau khi xe đã rời.
- Thiết kế tiêu chí nghiệm thu cho check-in gửi lại, mốc tải muộn và chỉ dẫn ngoại tuyến mà không đếm thêm xe, kiện hoặc khoản thu.


Bài học phân tích công việc chuẩn bị trước khi xe đến kho: nhận thông tin lô/chuyến, thống nhất mốc hẹn, phân cửa, dành khu chờ và điều chỉnh khi thực tế khác dự kiến. Trọng tâm là quy tắc vận hành, dữ liệu và bằng chứng để người điều phối, bảo vệ, đội dỡ và bộ phận kiểm nhận cùng thực hiện một phương án. Không xây thuật toán tối ưu, cấu hình phần mềm hay hướng dẫn thao tác thiết bị nâng.

Các mã, thời lượng, giới hạn sức chứa và chính sách trong bài đều là giả định cho một kho hàng thông thường. Doanh nghiệp phải xác nhận khả năng khai thác và quy trình an toàn của cơ sở thật; không lấy các con số minh họa làm định mức cho một kho khác.

## 1. Tách đúng đối tượng và kết quả trước khi xếp lịch

“Lịch nhập kho” thường được dùng cho nhiều việc khác nhau. Nếu không tách phạm vi, một cuộc hẹn của xe dễ bị biến thành kết quả nhận đủ mọi đơn hoặc mọi kiện nằm trên xe.

| Đối tượng | Mục đích quản lý | Quan hệ cần giữ | Điều không được suy ra |
|---|---|---|---|
| Đơn hàng | Nhu cầu thương mại hoặc yêu cầu dịch vụ | Có thể được thực hiện từ nhiều nguồn, qua nhiều chuyến | Một xe đến không làm toàn bộ đơn hoàn tất |
| Kiện hàng | Đơn vị vật lý được kiểm và bàn giao | Thuộc phạm vi vận đơn, có thể nằm trên pallet/bao | Một pallet có mặt không chứng minh mọi kiện con đã được kiểm |
| Vận đơn | Phạm vi dịch vụ vận chuyển đã xác định | Có thể có nhiều kiện, nhiều chặng hoặc lần giao | Có mã vận đơn không chứng minh kho đã nhận giữ hàng |
| Chuyến/lô đến kho | Nhóm hàng dự kiến trên một phương tiện hoặc một đợt đến | Tham chiếu danh sách kiện, đơn vị gom và vận đơn | Tập dự kiến không phải tập thực nhận |
| Lịch hẹn tiếp nhận | Thỏa thuận về lần ghé, phạm vi và thời gian phục vụ tại cơ sở | Gắn chuyến/lô, cơ sở, bên vận chuyển và phiên bản | Lịch đã chốt không phải bằng chứng hàng đã được bàn giao |
| Lần bàn giao tại kho | Ghi việc bên giao và kho xác nhận phần hàng nào | Tham chiếu lịch hẹn nếu có, nhưng có kết quả riêng | Có chữ ký trên đầu phiếu không làm các dòng thiếu thành đã nhận |
| Lần giao người nhận | Lượt thực hiện giao cuối theo phạm vi được phân công | Có kết quả từng kiện và POD phù hợp | Không dùng một lần ghé kho thay cho lần giao người nhận |

Ví dụ, chuyến `CX-82` chở hai vận đơn `VD-A`, `VD-B`. Kho lập một lịch hẹn `LH-82` cho lần xe đến. Nếu chỉ nhận các kiện của `VD-A`, lịch hẹn có thể đã được phục vụ xong về mặt xe rời cửa, nhưng `VD-B` vẫn còn phần hàng chưa được kho chấp nhận. Báo cáo phải thể hiện cả hai chiều thay vì chỉ hiện một dấu “hoàn tất”.

Cũng cần phân biệt **nhập hàng để lưu kho** với **tiếp nhận kiện để chuyển tiếp**. Hai luồng có thể dùng chung một cửa nhưng khác yêu cầu kiểm, khu đệm, thời gian lưu và điều kiện đi tiếp. Kiện chuyển phát đến kho trung chuyển không tự trở thành tồn SKU có thể bán; hàng lưu kho cũng chưa mặc nhiên sử dụng được ngay sau khi dỡ khỏi xe.

## 2. Một cuộc hẹn phải nói rõ đang hẹn mốc nào

Ba câu “đến lúc 08:00”, “được vào cửa lúc 08:00” và “dỡ xong trước 08:00” không tương đương. Trước khi xây quy tắc đúng/trễ, cần chốt nghĩa của từng mốc.

| Mốc | Câu hỏi nghiệp vụ | Bằng chứng hoặc căn cứ |
|---|---|---|
| Giờ dự kiến tới cơ sở | Nếu hành trình hiện tại tiếp diễn thì xe có thể đến khi nào? | Dự báo có nguồn, lúc cập nhật và phạm vi áp dụng |
| Cửa sổ check-in | Kho chấp nhận làm thủ tục đến trong khoảng nào? | Phiên bản lịch đã được xác nhận |
| Cửa sổ bắt đầu phục vụ | Khi nào được bắt đầu chiếm cửa/đội dỡ theo thỏa thuận? | Quy tắc cơ sở, phương án đã duyệt |
| Khoảng giữ cửa | Cửa bị dành hoặc bị chiếm từ lúc nào đến lúc nào? | Bao gồm các công việc thực sự làm cửa chưa thể phục vụ xe sau |
| Khoảng dùng đội/thiết bị | Nguồn lực dùng chung bận trong khoảng nào? | Phạm vi công việc và mức song song được phép |
| Giờ kết thúc phục vụ | Đã xong công việc nào: dỡ, kiểm, lập phiếu hay giải phóng cửa? | Các mốc thực tế tách biệt |
| Giờ xe rời cơ sở | Khi nào phương tiện hoàn thành thủ tục ra? | Bản ghi check-out; không thay bằng chứng nhận từng kiện |

Phân tích một mốc hẹn cần trả lời: áp dụng múi giờ nào, biên đầu/cuối có được tính không, xe đến sớm được chờ ở đâu, thời gian tối đa chờ là gì và ai được đổi lịch. Nếu cửa sổ là “bắt đầu dỡ trong 08:00–08:15”, không thể dùng nó để kết luận mọi hàng phải kiểm nhận xong lúc 08:15. Ngược lại, nếu cam kết là “giải phóng cửa trước 08:40”, chỉ báo bắt đầu dỡ đúng giờ chưa chứng minh đạt cam kết.

Trong mô hình học tập này, các **khoảng chiếm tài nguyên** dùng quy ước đầu có, cuối không: `[08:00,08:40)`. Hai lịch `[08:00,08:40)` và `[08:40,09:20)` không trùng về mặt kế hoạch. Quy ước đó không miễn kiểm chứng thực tế: nếu xe trước chưa rời cửa lúc 08:40, không được cho xe sau cùng chiếm cửa chỉ vì trên lịch khoảng cũ đã hết.

Cửa sổ bắt đầu phục vụ trong ví dụ có tính cả hai biên: bắt đầu đúng 08:15 vẫn nằm trong cửa sổ 08:00–08:15. Đây là hai quy ước khác nhau cho hai mục đích; hồ sơ phải ghi rõ, không dùng một hàm so sánh ngầm cho mọi mốc.

## 3. Chuẩn bị đầu vào: đủ để ước lượng và kiểm điều kiện

### 3.1. Bộ dữ liệu tiếp nhận lịch hẹn

Một yêu cầu đặt lịch nên có tối thiểu dữ liệu phục vụ quyết định, không chỉ tên tài xế và giờ muốn đến.

| Nhóm | Dữ liệu cần làm rõ | Tác dụng khi xếp lịch |
|---|---|---|
| Danh tính lần đến | Mã yêu cầu, bên gửi, hãng vận chuyển, mã chuyến/lô, ngày phục vụ | Chống đặt trùng và nối lịch với đúng lần ghé |
| Cơ sở và mục đích | Đúng kho, luồng lưu kho/chuyển tiếp/hoàn, nơi bàn giao | Tránh đưa hàng về cơ sở không có chức năng phù hợp |
| Phương tiện | Loại xe, thông số ảnh hưởng tới khả năng vào cửa theo hồ sơ cơ sở | Chọn cửa và điểm chờ tương thích; không suy từ biển số |
| Phạm vi hàng | Phiên bản bảng kê, vận đơn, danh sách kiện nếu có, số pallet/bao, số kiện và đơn vị tính | Ước lượng tải việc, kiểm nhận và nhu cầu khu đệm |
| Điều kiện hàng | Hàng thông thường, dễ vỡ hoặc yêu cầu riêng đã được chấp thuận | Kiểm năng lực công đoạn; không tự nhận yêu cầu vượt khả năng |
| Cách bàn giao | Kiểm từng kiện hay nhận đơn vị gom theo điều kiện nào; có bảo lưu hay kiểm bổ sung không | Dự kiến thời lượng và không gian thực tế |
| Thời gian | Mốc muốn đến, thời điểm hàng sẵn sàng, cửa sổ hẹn, thời hạn đi tiếp nếu có | Kiểm phương án xuyên các công đoạn |
| Hồ sơ | Danh sách, chứng từ, quyền người giao, bản chưa đủ hoặc đang mâu thuẫn | Biết điều gì phải hoàn tất trước khi gọi xe vào cửa |
| Người liên hệ | Bên xác nhận lịch, điều phối của hãng, bên xử lý lệch tại kho | Đổi lịch có đúng người nhận và có dấu vết |

Số “4 pallet” và “40 kiện” phải giữ riêng. Một xe bốn pallet có thể chỉ cần bốn vị trí nền trong khu đệm nhưng cần kiểm 40 mã kiện; xe bốn pallet khác có 400 kiện hoặc phải mở kiểm nhiều dòng thì tải công việc khác hẳn. Không đổi số kiện thành pallet bằng một hệ số mặc định nếu chưa biết cách xếp thực tế và quy tắc của kho.

Giá trị COD không phải thước đo thời lượng dỡ. Tuy nhiên, hồ sơ thu hộ cần nối được với đúng phần hàng nếu chứng từ vận chuyển có dữ liệu tiền hoặc người bàn giao mang theo bảng kê tiền riêng. Không cộng “tiền ghi trên vận đơn” vào tiền kho thực nhận, cũng không coi kho nhận kiện là đã thu COD của người nhận.

### 3.2. Những dữ kiện chưa biết phải có cách xử lý

Có thể lập lịch dự kiến khi chưa có toàn bộ mã kiện, nếu chính sách cơ sở cho phép. Khi đó cần lưu:

- Giả định dùng để tính thời lượng và không gian, ví dụ “4 pallet tiêu chuẩn, không quá 40 kiện”.
- Hạn phải bổ sung bảng kê và người chịu trách nhiệm cung cấp.
- Mức giữ năng lực là tạm hay đã chốt, cùng thời điểm hết hiệu lực của việc giữ tạm.
- Điều kiện phải tính lại, chẳng hạn tăng pallet, đổi loại xe hoặc chuyển từ nhận theo bao sang kiểm từng kiện.
- Kết quả khi quá hạn: giải phóng giữ tạm, chuyển chờ xác minh hoặc đề nghị lịch khác theo chính sách; không tự ghi “đã nhận hàng”.

Không nên dùng một trường “đủ hồ sơ: Có/Không” cho mọi thứ. Thiếu thông tin liên hệ để xác nhận lịch khác với thiếu căn cứ cho phép hàng đi tiếp. Cần chỉ rõ cổng nghiệp vụ nào bị chặn, còn những việc nào vẫn được phép chuẩn bị.

## 4. Cửa nhận, đội dỡ và khu đệm là các ràng buộc đồng thời

### 4.1. Cửa có trống nhưng chưa chắc dùng được

Mỗi cửa cần hồ sơ năng lực và tình trạng có hiệu lực: luồng được phép, loại phương tiện tương thích, thời gian làm việc, khoảng ngừng phục vụ, lối tiếp cận và các nguồn lực phụ thuộc. Quy định kỹ thuật và an toàn cụ thể do bộ phận có thẩm quyền của cơ sở xác nhận; người phân tích không tự suy cửa đủ an toàn từ chiều rộng nhìn trên bản đồ.

Hai cửa có thể dùng chung một đội kiểm nhận, một bộ thiết bị hoặc một lối di chuyển. Nếu đội đó chỉ được phục vụ một lô tại một thời điểm, việc đặt hai xe cùng giờ ở hai cửa vẫn gây xung đột. Cần kiểm **tài nguyên thực sự**, không chỉ số dòng lịch mang tên cửa.

Thời gian giữ cửa có thể biểu diễn theo công việc:

```text
Giữ cửa = chuẩn bị vào vị trí + dỡ thực tế + công việc kiểm/lập phiếu làm cửa còn bận + giải phóng vị trí
```

Nếu việc kiểm chuyển sang khu đệm, một phần thời gian kiểm có thể không còn chiếm cửa nhưng vẫn chiếm đội và diện tích đệm. Đây là thay đổi quy trình cần xác nhận, không phải thao tác xóa thời gian khỏi lịch để tăng số lịch hẹn.

### 4.2. Phân biệt chỗ xe chờ với chỗ hàng chờ

| Loại khu chờ | Đối tượng chiếm chỗ | Điều kiện giải phóng | Rủi ro nếu gộp chung |
|---|---|---|---|
| Bãi chờ xe | Phương tiện đã được phép vào hoặc chờ gọi cửa | Xe thực sự rời vị trí sang cửa/ra khỏi bãi | Cho thêm xe vì tưởng hàng đã dỡ là xe đã rời bãi |
| Khu đệm sau dỡ | Pallet, bao, kiện đang chờ kiểm/đưa đi | Đơn vị hàng thực tế được chuyển khỏi vị trí theo quy tắc | Cửa trống nhưng hàng ùn vì không còn chỗ đặt |
| Khu hàng ngoại lệ | Phần hàng cần xác minh, kiểm bổ sung hoặc có bất thường | Có quyết định và bằng chứng chuyển tiếp/giải phóng | Hàng chờ xác minh bị đưa vào luồng thường để lấy chỗ |
| Khu chuẩn bị chuyển tiếp | Phần hàng đã đủ điều kiện cho công đoạn sau | Bàn giao cho chặng/công đoạn sau | Nhầm kế hoạch xuất với xác nhận đã nhận hàng |

Một xe có thể rời cửa trong khi hàng vẫn chiếm khu đệm. Bởi vậy sức chứa khu đệm phải được dự báo đến lúc hàng **ra khỏi khu**, không chỉ đến lúc dỡ xong. Ngược lại, việc dành chỗ cho một pallet chưa chứng minh pallet đã hiện diện hoặc kho đã chấp nhận nội dung bên trong.

Với mỗi khu, cần chốt đơn vị quản lý và mức tương thích: số vị trí pallet, diện tích cho hàng không xếp chuẩn hoặc một quy tắc được cơ sở xác nhận. Không cộng “3 vị trí pallet” với “20 kiện” thành “23 chỗ”. Phần hàng ngoại lệ phải có vị trí và owner rõ, không biến thành dung lượng vô hạn ngoài báo cáo.

### 4.3. Kiểm năng lực theo từng khoảng

Một cách diễn đạt yêu cầu dễ nghiệm thu là:

```text
Trong mọi khoảng bị ảnh hưởng:
  Số lịch đang chiếm cùng cửa <= mức song song cho phép của cửa
  Số công việc dùng cùng đội <= mức song song đã được duyệt của đội
  Số vị trí hàng đang chiếm + vị trí phải dành cho đợt mới <= sức chứa khả dụng của khu
  Số xe được nhận vào bãi chờ <= số vị trí xe thực tế được phép sử dụng
```

Để thử xung đột hai khoảng kế hoạch, điều kiện là `bắt_đầu_A < kết_thúc_B` và `bắt_đầu_B < kết_thúc_A`. Nhưng muốn kết luận khả thi còn phải kiểm đúng đơn vị, loại nguồn lực và cấu hình thời gian. Một lần hủy lịch chỉ giải phóng giữ chỗ chưa sử dụng; không xóa nguồn lực đang bị hàng hoặc xe thực tế chiếm.

## 5. Quy trình chốt lịch và kiểm soát thay đổi

```mermaid
flowchart TD
    A["Nhận yêu cầu và phạm vi lô đến"] --> B["Kiểm dữ liệu, loại xe và luồng hàng"]
    B --> C["Ước lượng thời lượng và nhu cầu khu đệm"]
    C --> D["Kiểm đồng thời cửa, đội và khu chờ"]
    D --> E{"Có phương án khả thi?"}
    E -->|Không| F["Đề xuất lịch khác hoặc chờ xác minh có owner"]
    F --> B
    E -->|Có| G["Giữ năng lực theo hạn và phiên bản"]
    G --> H["Xác nhận với bên vận chuyển và kho"]
    H --> I["Kiểm lại dữ kiện trước khi gọi vào cửa"]
    I --> J["Ghi mốc xe đến, vào cửa và dỡ thực tế"]
    J --> K["Xác nhận phần hàng nhận và ngoại lệ riêng"]
    K --> L["Giải phóng nguồn lực theo bằng chứng"]
    J --> M["Phát sinh lệch: tính lại và thông báo lịch bị ảnh hưởng"]
    M --> D
```

### 5.1. Giữ chỗ không đồng nghĩa xác nhận

Hồ sơ có thể đi qua các kết quả: yêu cầu mới, đang xác minh, đề xuất phương án, giữ tạm năng lực, đã xác nhận, đã đổi lịch, đã hủy hoặc đã phục vụ. Tên trạng thái có thể khác theo doanh nghiệp, nhưng nghĩa phải rõ.

- **Giữ tạm:** tránh hai bên cùng bán một năng lực trong lúc chờ phản hồi; có hạn và phạm vi cụ thể.
- **Đã xác nhận:** những bên cần đồng ý đã chấp thuận phiên bản được chỉ ra, bao gồm điều kiện hẹn và đầu mối liên hệ.
- **Đã đổi lịch:** có bản mới được chấp thuận; bản cũ lưu lịch sử và hết hiệu lực trong đúng phạm vi.
- **Đã phục vụ:** nói rõ đã xong công việc của lịch; phần thiếu hoặc hồ sơ hàng còn mở được quản lý riêng.

Một yêu cầu gửi lại do không nhận phản hồi phải tra cùng định danh, không tạo thêm một lượt giữ cửa. Hai yêu cầu khác nhau cùng muốn khung giờ cuối cũng phải tranh chấp trên cùng năng lực; không để mỗi người điều phối nhìn thấy một bản “còn trống” rồi xác nhận cả hai.

### 5.2. Cập nhật sau xác nhận phải chỉ ra tác động

Các thay đổi sau có thể buộc tính lại: tăng số pallet/kiện, đổi phương tiện, thiếu hồ sơ tại cổng, đội nhận nghỉ hoặc cửa tạm ngừng, khu đệm chưa được giải phóng như dự kiến, xe trước dỡ lâu hơn và giờ đến mới vượt cửa sổ hẹn.

Không phải mọi cập nhật ETA đều tạo phiên bản cam kết mới. Cần lưu riêng:

1. Dự báo tới mới và nguồn báo.
2. Đề nghị đổi lịch/phạm vi nếu có.
3. Quyết định của người có quyền và các bên phải xác nhận.
4. Chỉ dẫn hiện trường đang có hiệu lực.
5. Kết quả thực tế phát sinh trước/sau thay đổi.

Nếu chỉ đổi cửa nhưng giữ mốc hẹn, phải kiểm cửa mới có phù hợp, đội có biết và khu đệm có đường nhận đúng không. Nếu đổi cả giờ, không sửa đè giờ hẹn cũ để che việc xe hoặc kho đã trễ so với bản trước.

### 5.3. Xử lý xe đến sớm, trễ và không có hẹn

Xe đến sớm không tự được ưu tiên hơn xe đúng hẹn. Có thể cho chờ khi chính sách cho phép và bãi có chỗ; có thể đề nghị giờ quay lại theo phương án được chấp thuận. Không hướng xe dừng ở nơi không được phép và không dùng “đang chờ ngoài cổng” như một khu bãi không giới hạn.

Xe trễ cần được đối chiếu theo loại cửa sổ đã thống nhất. Nếu không còn khả năng phục vụ trong khung cũ, mở phương án mới và ghi ai chấp thuận. Không tự hủy nghĩa vụ đối với hàng đang do bên vận chuyển giữ, cũng không xác nhận nhận đủ hàng để giải phóng phiếu hẹn.

Xe không có hẹn phải được xác minh mục đích và phạm vi. Năng lực còn trống có thể cho phép xử lý ngoại lệ theo quyền được giao, nhưng không bỏ qua điều kiện nhận hàng, nguồn lực hoặc các lịch đã cam kết. Bản ghi ngoại lệ phải giải thích được vì sao xe được phục vụ, ai duyệt và lịch nào bị ảnh hưởng.

## 6. Ví dụ hoàn chỉnh: hai cửa, một đội nhận và ba lô đến

### 6.1. Dữ kiện và chính sách của kho giả định

Kho `WH-82` tiếp nhận hàng thông thường để chuyển tiếp. Trong ca sáng:

- Có cửa `D1`, `D2`; từng cửa phục vụ tối đa một xe cùng lúc. Cả ba phương tiện trong ví dụ đã được cơ sở xác nhận tương thích với cửa được phân.
- Chỉ có một đội `R1`; đội phục vụ một lô tại một thời điểm, từ chuẩn bị đến kết thúc kiểm tại cửa. Năm phút dọn/giải phóng cửa sau đó do người được bố trí riêng thực hiện.
- Khu đệm `S1` có 8 vị trí pallet khả dụng; `S2` có 6. Mỗi pallet trong ví dụ chiếm đúng một vị trí theo quy cách kho đã xác nhận; không xếp chồng để tăng sức chứa.
- Mọi thời điểm cùng ngày D, múi giờ UTC+07. Cửa sổ hẹn dưới đây là **bắt đầu phục vụ**, tính cả hai biên. Mốc check-in và mốc bắt đầu dỡ được lưu riêng.
- Hàng lên khu đệm ngay trong đợt dỡ. Để tránh đánh giá lạc quan, kho dành đủ vị trí cho toàn bộ pallet của lô từ đầu khoảng dỡ đến lúc giải phóng dự kiến; khi vận hành phải thay bằng kết quả vị trí thực tế.
- Danh sách pallet và danh sách kiện được quản lý riêng. Bằng chứng nhận kiện là phiếu kiểm/chấp nhận của kho, không phải lịch hẹn hoặc quét xe vào cổng.

| Lô đến | Phạm vi dự kiến | Cửa sổ bắt đầu đã chấp thuận | Thời lượng cơ sở dùng để lập lịch | Khu đệm và lúc dự kiến giải phóng |
|---|---|---|---|---|
| `L-A` | 4 pallet, 40 kiện A01–A40, `VD-A` | 08:00–08:15 | Chuẩn bị 5 + dỡ 20 + kiểm 10 + giải phóng cửa 5 = 40 phút | S1: 4 vị trí, dự kiến ra khu lúc 08:50 |
| `L-B` | 3 pallet, 30 kiện B01–B30, `VD-B` | 08:40–08:55 | 5 + 20 + 10 + 5 = 40 phút | S1: 3 vị trí, dự kiến ra khu lúc 09:40 |
| `L-C` | 6 pallet, 60 kiện C01–C60, `VD-C` | 09:20–09:35 | 5 + 30 + 15 + 5 = 55 phút | S2: 6 vị trí, dự kiến ra khu lúc 10:45 |

Lịch hẹn gắn với lô đến kho, không phải cam kết giao cuối cho người nhận. Việc từng vận đơn có nhiều lần giao sau kho sẽ được theo dõi theo nhiệm vụ và bằng chứng riêng.

### 6.2. Hai phương án không hợp lệ trước khi chốt

**Phương án sai thứ nhất:** xếp A ở D1 lúc 08:00, B ở D2 lúc 08:15 vì hai cửa cùng trống. A cần R1 từ 08:00 đến 08:35, trong khi B cần R1 từ 08:15 đến 08:50. Kho chỉ có một đội được phép làm một lô, nên hai khoảng chồng nhau 20 phút. Không được coi phương án khả thi bằng cách giả định đội “sẽ xoay xở”.

**Phương án sai thứ hai:** cho C vào S1 từ đầu dỡ 09:25 vì cửa D2 sẽ trống. B vẫn chiếm 3 vị trí S1 đến 09:40, C cần 6; tổng phải dành là 9, vượt 8. Cửa và đội có thể đủ, nhưng khu đệm không đủ. Phương án chọn S2 chỉ hợp lệ khi S2 thực sự khả dụng và phù hợp luồng của C, không phải đổi tên khu trên giấy.

### 6.3. Phương án được chấp thuận

| Lô | Cửa và khoảng giữ cửa | Khoảng dùng R1 | Giữ vị trí khu đệm |
|---|---|---|---|
| A | D1 `[08:00,08:40)` | `[08:00,08:35)` | S1: 4 vị trí từ đầu dỡ 08:05 đến 08:50 |
| B | D2 `[08:40,09:20)` | `[08:40,09:15)` | S1: 3 vị trí từ 08:45 đến 09:40 |
| C | D2 `[09:20,10:15)` | `[09:20,10:10)` | S2: 6 vị trí từ 09:25 đến 10:45 |

Kiểm nhanh phương án:

- D2 phục vụ B rồi C với mốc chuyển 09:20, không trùng theo kế hoạch.
- R1 không bị giao hai việc cùng lúc; khoảng dọn cửa không bị dùng để che công việc kiểm còn đang làm.
- S1 cao nhất 7 vị trí trong 08:45–08:50, sau đó còn 3 đến 09:40; không vượt 8.
- S2 cao nhất 6, bằng giới hạn đã duyệt; nếu có hàng khác ở S2 thì phải tính lại, không được giữ nguyên kết luận này.
- Tổng dự kiến là 13 pallet và 130 kiện; đây là hai tổng khác đơn vị, không phải 143 đơn vị nhận.

### 6.4. Nhật ký thực tế và điều chỉnh khi A kiểm lâu hơn

| Mốc | Sự việc và căn cứ | Quyết định được phép |
|---|---|---|
| 07:55 | Xe A check-in đúng cơ sở, đúng lịch; chưa bắt đầu kiểm hàng | Ghi xe đã đến, không ghi nhận đủ 40 kiện |
| 08:00 | A bắt đầu sử dụng D1 theo chỉ dẫn | Ghi mốc bắt đầu phục vụ A |
| 08:10 | B check-in sớm, được xếp vị trí bãi Y1 còn trống theo chính sách | B chờ gọi cửa; không chiếm D2 hoặc được ưu tiên chỉ vì đến sớm |
| 08:25 | Dỡ đủ 4 pallet A nhưng khi kiểm chỉ đối chiếu được 39 kiện; A40 chưa có căn cứ thực nhận | Mở sai lệch A40; nhận theo phạm vi đã kiểm, không suy từ 4 pallet thành 40 kiện |
| 08:28 | Đội báo cần thêm 10 phút để chốt kiểm/bảo lưu; người điều phối xác nhận R1 bận đến 08:45 và D1 giải phóng 08:50 | Tính lại lịch B/C trước khi gọi xe, giữ lịch gốc trong lịch sử |
| 08:32 | Kho và bên vận chuyển chấp thuận B bắt đầu 08:50, C bắt đầu 09:30; cả hai vẫn trong cửa sổ bắt đầu của từng lịch | Phát hành chỉ dẫn cập nhật, xác nhận người hiện trường nhận đúng bản |
| 08:45 | Kho ký phiếu A: 39 kiện chấp nhận, A40 chưa nhận, 4 pallet vật chứa đã kiểm theo phạm vi ghi rõ | Giữ riêng ngoại lệ A40; không gọi đây là mất hàng đã xác định hoặc tự kết luận bên gây thiếu |
| 08:50 | B thực vào D2; R1 bắt đầu B | B dùng đội 08:50–09:25, giữ cửa đến 09:30 |
| 09:05 | C check-in và được chờ tại bãi được chỉ định | Ghi xe đến; chưa nhận 60 kiện C |
| 09:25 | B kiểm xong đủ 30 kiện; S1 thực còn 3 pallet của B chờ chuyển đi | Đóng kết quả kiểm B, chưa giải phóng 3 vị trí S1 |
| 09:30 | C bắt đầu D2 sau khi B giải phóng cửa; S2 xác nhận đủ 6 vị trí trống | C dùng R1 đến 10:20, giữ D2 đến 10:25 |
| 09:50 | Đội chuyển hàng xác nhận 3 pallet B đã rời S1, muộn hơn dự kiến cũ 10 phút | Lúc này mới giải phóng vị trí S1; không backdate về 09:40 |
| 10:20 | C kiểm/chấp nhận đủ 60 kiện, lập phiếu đúng lô và vận đơn | Kết quả nhận C có hiệu lực theo bằng chứng này |
| 10:25 | C giải phóng D2; xe tiếp tục thủ tục ra | D2 có thể dùng cho lô khác khi được kiểm xác nhận; S2 vẫn đang giữ hàng |

Sau điều chỉnh, B chiếm 3 vị trí S1 từ 08:55 đến 09:50. A đã rời S1 lúc 08:50 theo xác nhận thực tế riêng, nên trong phương án này S1 không chồng A/B; không được suy điều đó chỉ từ lúc A giải phóng cửa. C dùng S2 từ 09:35 và thực chuyển hết khỏi khu lúc 10:50; mốc mới phải được cập nhật vì sau 10:45 khu chưa trống như kế hoạch cũ.

B và C vẫn đạt cửa sổ **bắt đầu phục vụ**, nhưng không giữ được giờ kết thúc kế hoạch ban đầu. Báo cáo nên thể hiện “bắt đầu trong cửa sổ, kết thúc muộn hơn phương án gốc” thay vì đổi bản gốc rồi công bố toàn bộ lịch không bị ảnh hưởng. Chưa đủ dữ kiện để kết luận áp dụng phí chờ hay bồi thường; đó là thỏa thuận và phê duyệt riêng.

### 6.5. Sản phẩm đầu ra và phần việc còn mở

Phiếu tổng hợp cuối ca cần chỉ ra được:

| Phạm vi | Kết quả xác nhận | Phần không được gộp vào kết quả |
|---|---|---|
| Lịch A | Đã phục vụ; bắt đầu 08:00, giải phóng D1 08:50 | Không thể ghi nhận đủ hàng chỉ vì xe đã ra |
| Hàng A | 39 kiện kho chấp nhận, 1 kiện A40 đang tra soát nguồn bàn giao | Không coi A40 là đã nhận giữ; không kết luận nguyên nhân thiếu khi chưa đủ căn cứ |
| Hàng B | 30 kiện được chấp nhận; S1 giải phóng lúc 09:50 | Không lấy 09:25 kiểm xong làm giờ trống khu |
| Hàng C | 60 kiện chấp nhận; S2 giải phóng lúc 10:50 | Không lấy 10:25 cửa trống làm giờ trống khu |
| Toàn bộ phạm vi dự kiến | 130 kiện = 129 kiện chấp nhận + 1 kiện chưa có căn cứ nhận | Tổng pallet và tổng kiện báo riêng, không cộng lẫn |
| Tài nguyên | Lịch gốc và lịch điều chỉnh được giữ; mốc chiếm/giải phóng có bằng chứng | Một bản quét đến muộn không tự lấy lại slot đã dùng bởi lô khác |

Bộ sản phẩm phân tích gồm lịch hai phiên bản, ma trận nguồn lực theo thời gian, bảng vị trí đệm, phiếu nhận theo kiện và hồ sơ A40 có chủ xử lý. Nhóm nguồn giao, hãng vận chuyển và kho cần đối chiếu bảng kê niêm phong, mức kiểm và bằng chứng các lần bàn giao; không mặc định người đứng tên lịch hẹn là người phải chịu mọi sai lệch hàng.

Có bốn lựa chọn thiết kế quan trọng:

1. **Đặt lịch theo lô/xe nhưng nghiệm thu hàng theo phạm vi kiện:** giảm thao tác điều phối mà không mất sai lệch A40.
2. **Dành cửa, đội và khu đệm cùng lúc:** phát hiện cả xung đột R1 lẫn trường hợp S1 chỉ còn 5 chỗ nhưng C cần 6.
3. **Giải phóng từng nguồn lực theo mốc riêng:** cửa C trống 10:25 không tạo 6 vị trí trống S2 trước 10:50.
4. **Giữ bản gốc cùng quyết định đổi:** tách đúng hẹn bắt đầu khỏi kết thúc theo kế hoạch và truy được nguyên nhân thay đổi.

### 6.6. Liên hệ POD/COD mà không gộp sai công đoạn

Để thấy giới hạn của kết quả nhận kho, xét riêng hai kiện đã được nhận hợp lệ là `B01`, `B02`. Mỗi kiện được phân bổ COD 200.000 đồng, được phép giao tách; đây là dữ liệu theo dõi về sau, không phải toàn bộ COD của 130 kiện dự kiến.

- `B01` giao thành công ở lần `LG-B01-01`, POD hợp lệ và thực thu 200.000 đồng.
- `B02` chưa giao thành công ở lần `LG-B02-01`; chưa thu COD, vẫn có phần việc giao lại theo chính sách.
- Bản gửi lại cùng kết quả `LG-B01-01` không tạo khoản thu thứ hai. Tổng thực thu của **hai kiện này** vẫn là 200.000, không phải 400.000.
- Nếu quỹ chỉ xác nhận nhận nộp 190.000 đồng, mở chênh lệch nộp 10.000 đồng theo người/bảng kê phải đối chiếu. Khoản 200.000 chưa từng thu của B02 không được cộng thành thiếu nộp.

Như vậy, lịch B đã phục vụ xong và kho nhận đủ 30 kiện không chứng minh người nhận đã nhận mọi kiện hoặc tiền đã được nộp đủ. Mỗi công đoạn cần điều kiện kết thúc đúng đối tượng.

## 7. Ngoại lệ dữ liệu, mất kết nối và tranh chấp lịch

### 7.1. Bản ghi đúng nhưng đến sai thứ tự

Giả sử thiết bị cổng gửi sự kiện A check-in 07:55 lúc 09:00, sau khi máy chủ đã nhận mốc A vào cửa 08:00 và phiếu kiểm 08:45. Cần bổ sung lịch sử đến cổng với thời điểm phát sinh và nguồn, không chuyển xe từ “đã phục vụ” trở lại “đang chờ vào”. Một sự kiện được tải lên sau không tự có hiệu lực mạnh hơn bằng chứng đã chấp nhận.

Ngược lại, nếu báo A bắt đầu phục vụ 08:00 mâu thuẫn với hình ảnh hoặc bản ghi cửa cho thấy xe khác còn chiếm D1, phải mở xác minh. Không áp dụng quy tắc “thời điểm sớm hơn là đúng” để giấu xung đột. Kết luận hiện tại, lời khai nguồn và việc đang xác minh cần được phân biệt.

Với mỗi sự kiện quan trọng, hồ sơ tối thiểu nên giữ: định danh sự kiện, loại mốc, lịch hẹn/phiên bản liên quan, lô, cửa/khu, thời điểm xảy ra, thời điểm nhận dữ liệu, người/thiết bị nguồn, phạm vi hàng nếu có và căn cứ chấp nhận. Đây là yêu cầu nghiệp vụ để truy vết, không phải đề xuất một schema bắt buộc của phần mềm cụ thể.

### 7.2. Gửi lại không tạo thêm xe hoặc chỗ chờ

Cùng một check-in được gửi ba lần chỉ là ba bản tiếp nhận dữ liệu cho một sự kiện nếu đã xác minh cùng danh tính. Không cộng ba xe vào bãi, không tăng ba lần số lịch đúng giờ và không tạo ba lần nhận 40 kiện.

Nếu cùng mã sự kiện nhưng nội dung khác, giữ bản gốc và mở xung đột, không coi mọi bản cùng mã là hợp lệ. Nếu hai người cùng check-in một lịch cho hai phương tiện khác nhau, cần kiểm có đổi xe hợp lệ, tách chuyến được duyệt hay nhầm lịch; không tự gom chúng thành một xe hoặc âm thầm tạo thêm slot.

### 7.3. Đổi lịch trong khi hiện trường đang ngoại tuyến

Khi điều phối đã chấp thuận B vào D2 lúc 08:50, thiết bị bảo vệ vẫn đang giữ bản cũ 08:40 thì việc gửi chỉ dẫn mới chưa chứng minh hiện trường đã nhận. Cần có phương án liên hệ được phép, ghi người nhận, phiên bản và xác nhận. Trong lúc chưa chắc cửa/đội sẵn sàng, không tự cho xe vào chỉ vì máy chủ hiện lịch mới.

Nếu xe đã được đưa vào trước lúc biết thay đổi, ghi đúng sự việc và biện pháp kiểm soát theo thẩm quyền. Không sửa mốc thực tế thành 08:50 để làm lịch đẹp. Việc thu hồi lịch cũng không làm xe hay hàng thực tế biến mất khỏi cửa/khu; phải xác nhận vị trí và công việc đang diễn ra trước khi giải phóng năng lực cho lịch khác.

### 7.4. Bãi chờ đầy dù cửa có vẻ sắp trống

Một tình huống độc lập: hai vị trí bãi Y1/Y2 đều đã có xe được xác nhận đang chờ, trong khi một xe mới tới trước giờ hẹn. Không được nhận xe thứ ba vào bãi chỉ dựa trên ETA “xe ở D1 sắp ra”. Có thể chờ xác nhận giải phóng vị trí, đề nghị giờ quay lại hoặc dùng khu chờ khác đã được phép và đủ điều kiện, với quyết định của người có quyền. Không coi đường ngoài cơ sở là vị trí bãi dự phòng mặc định.

Thứ tự gọi xe phải phù hợp lịch đã chốt, tính sẵn sàng và quy tắc ưu tiên được duyệt. Nếu cần đổi vì hàng chuyển tiếp sắp lỡ chuyến, phải chỉ ra điều kiện và các lịch bị ảnh hưởng; không dùng một ghi chú “khẩn” của bất kỳ bên nào để tự vượt tất cả cam kết.

## 8. Quy tắc nghiệm thu nghiệp vụ có thể kiểm bằng dữ liệu

| Mã | Điều kiện thử | Kết quả đạt |
|---|---|---|
| AC-01 | Hai yêu cầu đặt hai cửa khác nhau nhưng cùng cần R1 trong khoảng chồng nhau | Không xác nhận cả hai khi năng lực R1 chỉ là một; trả đúng nguồn lực xung đột |
| AC-02 | C có cửa và đội nhưng cần 6 vị trí S1 khi B còn chiếm 3/8 | Không chốt vào S1; cần phương án khu khác hợp lệ hoặc đổi giờ được chấp thuận |
| AC-03 | Chỉ một phần hàng rời khu, phần ngoại lệ vẫn nằm lại | Giải phóng đúng số vị trí theo bằng chứng; không đóng trọn khu theo trạng thái lịch |
| AC-04 | Cùng check-in được gửi lại | Chỉ một lần đến/một xe trong tập đang chờ, lịch sử bản gửi lại vẫn truy được |
| AC-05 | Xe vào cổng nhưng chưa có kiểm/chấp nhận kiện | Trạng thái xe đến thay đổi; không tăng số kiện thực nhận hoặc tồn khả dụng |
| AC-06 | Dỡ đủ 4 pallet nhưng chỉ xác nhận 39/40 kiện | Lưu 4 pallet và 39 kiện đúng đơn vị; A40 có ngoại lệ, không tự nhận đủ |
| AC-07 | Người điều phối đổi giờ/cửa nhưng hiện trường chưa xác nhận | Giữ rõ trạng thái chỉ dẫn chưa áp dụng; không tự ghi việc đã xảy ra |
| AC-08 | Mốc đến cổng hợp lệ tải muộn sau kết quả phục vụ | Bổ sung lịch sử theo thời điểm thật, không lùi trạng thái hiện tại hoặc giữ slot lần nữa |
| AC-09 | Cửa được giải phóng nhưng hàng chưa rời khu đệm | Cửa có thể nhận lịch mới nếu đủ điều kiện; khu đệm vẫn bị chiếm tương ứng |
| AC-10 | Hủy lịch khi xe/hàng đã hiện diện | Có hồ sơ xử lý phần thực tế đang chiếm và người chịu trách nhiệm; không chỉ xóa giữ chỗ |
| AC-11 | Một kiện giao có POD, kiện khác của cùng vận đơn còn mở | Không coi vận đơn/đơn đã giao toàn bộ; các lần giao và COD có phạm vi riêng |
| AC-12 | Thực thu 200.000, quỹ nhận 190.000, một kiện khác chưa thu 200.000 | Thiếu nộp 10.000 cho phạm vi thực thu; không ghi thiếu 210.000 hoặc sửa POD cho cân tiền |

Các tiêu chí trên kiểm được bằng lịch phiên bản, nhật ký tài nguyên, tập kiện, phiếu bàn giao và bảng kê tiền liên kết. Không chỉ thử màn hình có đổi màu hoặc nút xác nhận có hoạt động.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chỉ kiểm cửa trống, không kiểm đội và khu đệm | Xe được gọi vào nhưng không có người hoặc chỗ đặt hàng | Duyệt phương án trên bộ nguồn lực đồng thời và khoảng chiếm riêng |
| Dùng một giờ cho ETA, check-in, bắt đầu và nhận hàng | Báo đúng/trễ sai, hàng được coi đã nhận từ lúc xe ngoài cổng | Định nghĩa từng mốc, loại cửa sổ và bằng chứng tạo mốc |
| Lấy số pallet nhân mặc định thành số kiện | Che sai lệch thành phần hoặc tính sai tải kiểm | Giữ đơn vị riêng, tham chiếu danh sách kiện và mức kiểm trên đơn vị gom |
| Hết thời lượng kế hoạch là tự giải phóng cửa/khu | Cho hai xe hoặc hai lô chiếm cùng tài nguyên thực tế | Giải phóng theo mốc được xác minh; báo vượt kế hoạch và tính lại lịch sau |
| Tải bản đổi lịch lên là coi bảo vệ và đội dỡ đã nhận | Hiện trường thực hiện hai phiên bản, gọi nhầm xe vào cửa | Theo dõi xác nhận nhận chỉ dẫn, đầu mối và phương án khi ngoại tuyến |
| Coi mọi bản check-in gửi lại là một lần đến mới | Bãi bị báo đầy giả, tăng số lượt và có thể nhận hàng trùng | Dùng danh tính sự kiện/lần đến; nội dung mâu thuẫn phải xác minh riêng |
| Xe đã ra là đóng luôn mọi phiếu thiếu hàng | Không còn người xử lý phần hàng chưa được chấp nhận | Tách hoàn tất phục vụ xe khỏi hồ sơ nhận từng kiện và ngoại lệ còn mở |
| Nhận kho xong là ghi giao thành công hoặc đủ COD | Tạo kết quả giao/tiền không có căn cứ | Nối nhưng không gộp các công đoạn nhận giữ, lần giao, POD và thu/nộp tiền |

## Bài thực hành

### Bài 1 — Hai cửa không đồng nghĩa hai đội

Kho có D1/D2, một đội T chỉ phục vụ một lô cùng lúc. Xe X giữ D1 từ 09:00–09:45; T cần từ 09:00–09:35. Xe Y muốn bắt đầu ở D2 trong cửa sổ 09:20–09:40, dùng T trong 25 phút và dọn cửa thêm 5 phút. Không có việc khác; phương tiện phù hợp và khu đệm đủ.

Hãy lập một phương án khả thi cho Y, chỉ rõ khoảng dùng T, giữ D2 và lý do không thể lấy 09:20 làm giờ bắt đầu. Nêu thêm hai dữ kiện cần có để kết luận xe Y “đúng hẹn” thay vì chỉ “đã tới”.


### Bài 2 — Khu đệm không trống theo giờ cửa

Khu S có 8 vị trí. Lô P chiếm 5 vị trí đến lúc thực tế chuyển đi 10:30; kế hoạch cũ ghi 10:15. Lô Q cần 4 vị trí từ lúc bắt đầu dỡ 10:20. Cửa và đội đã sẵn sàng lúc 10:20. Một khu S2 còn 4 vị trí, nhưng chưa xác nhận phù hợp luồng Q. Hai lô không được xếp chồng.

Hãy lập bảng khả năng S trong 10:15–10:30, nêu quyết định được phép tại 10:20 và hai phương án cần xác nhận trước khi cho Q dỡ. Chỉ ra bằng chứng cần để giải phóng 5 vị trí P.


### Bài 3 — Check-in gửi lại, nhận thiếu và tiền không khớp

Lịch `LH-Z` dự kiến 2 pallet/20 kiện Z01–Z20. Cổng ghi một lần check-in `EV-Z1` lúc 13:00 nhưng gửi lại ba lần khi có mạng 13:40. Kho xác nhận nhận 19 kiện lúc 13:35, chưa có căn cứ nhận Z20; hai pallet vật chứa hiện diện. Xe ra 13:45. Về sau Z01 có POD hợp lệ và khoản thu 250.000 đồng, gửi lại cùng kết quả hai lần; Z02 chưa giao và chưa thu COD 150.000. Quỹ xác nhận nộp 240.000 cho khoản thu Z01.

Hãy tạo bảng kết quả cho lịch, xe, pallet, tập kiện, Z20, Z01/Z02 và tiền. Đề xuất ba tiêu chí nghiệm thu để không đếm trùng và không đóng sai công việc.


### Bài 4 — Phạm vi lô tăng, giữ chỗ hết hạn và hiện trường ngoại tuyến

Kho W có hai cửa D1/D2 nhưng chỉ một đội T phục vụ một lô cùng lúc. Mỗi cửa dành riêng một xe. Khu S có 8 vị trí pallet; lô P chiếm 5 vị trí và dự kiến rời lúc 11:00. Khu S2 có 4 vị trí; việc giữ tạm cho H hết hạn lúc 10:45 và tính phù hợp với luồng H chưa được duyệt. Chưa có khu khác được phép dùng. Các khoảng dùng tài nguyên tính đầu có/cuối không; cửa sổ bắt đầu phục vụ tính cả hai biên.

Lô H đã chốt bắt đầu 10:40–10:55, ban đầu có 4 pallet/24 kiện. Lúc 10:38, bên vận chuyển báo sửa thành **5 pallet nhưng vẫn 24 kiện** do đóng lại; đã có bảng kê mới và không đổi mã kiện. Kho xác nhận thời lượng mới: đội T dùng 30 phút từ bắt đầu, dọn cửa thêm 5 phút do người khác làm; chỗ đệm dành cho cả 5 pallet từ đầu dỡ, tức 5 phút sau bắt đầu. T rảnh từ 10:35; cửa, xe đều phù hợp.

Nhật ký tiếp theo, cùng ngày và múi giờ:

| Mốc | Dữ kiện đã xác minh |
|---|---|
| 10:42–10:44 | Kho đề xuất và bên vận chuyển chấp thuận bản H-v2 với cửa sổ bắt đầu 11:00–11:15 tại D2; bản gốc được giữ. Thiết bị bảo vệ vẫn còn H-v1, chưa có căn cứ đã nhận chỉ dẫn mới. |
| 10:50 | Xe H check-in một lần; thiết bị gửi lại cùng sự kiện ba lần lúc 11:20. |
| 10:57–10:58 | Bảo vệ và đội T xác nhận nhận đúng H-v2 lúc 10:57. Lúc 10:58, có xác nhận toàn bộ 5 pallet P đã rời S. |
| 11:00–11:35 | H bắt đầu D2 lúc 11:00, bắt đầu dỡ 11:05; T kết thúc 11:30, cửa giải phóng 11:35. Năm pallet đã hiện diện, nhưng kho chỉ chấp nhận 23 kiện H01–H23; H24 chưa có căn cứ nhận và có hồ sơ xác minh. |
| 12:00–12:15 | Hai pallet H rời S có xác nhận lúc 12:00; ba pallet còn lại rời S lúc 12:15. Không có hàng khác vào S. |

Hãy nộp: (a) bảng quyết định cho phương án dùng S lúc 10:40 và phương án dùng S2; (b) các khoảng T, D2, S theo kết quả thực tế; (c) bảng đánh giá hẹn gốc/hẹn mới, số xe và kết quả nhận kiện; (d) ba tiêu chí nghiệm thu đối với đổi lịch, giải phóng khu và phần thiếu. Không tự bổ sung việc người gửi đã bàn giao H24 hay gọi H24 là hàng mất.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Xung đột đội:** Bắt đầu 09:35 nằm trong cửa sổ, T dùng 09:35–10:00, D2 giữ 09:35–10:05. Không được chồng T trong 09:20–09:35. Muốn đánh giá đúng hẹn cần biết mốc được cam kết là đến cổng hay bắt đầu phục vụ, quy tắc biên và bằng chứng thực tế tương ứng; không suy từ giờ check-in sang giờ bắt đầu.

2. **Bài 2 — Khu đệm còn bị chiếm:** Trong thực tế S vẫn chiếm 5 đến 10:30; đưa Q vào sẽ cần 9, vượt 8. Không được dùng giờ kế hoạch cũ để cho dỡ. Có thể xác nhận S2 thật sự phù hợp/khả dụng rồi phân Q sang đó, hoặc đổi thời điểm dỡ sau khi P được xác nhận ra khu; cả hai cần kiểm lại lịch, nguồn lực và thông báo theo thẩm quyền. Bằng chứng giải phóng phải xác định phần hàng rời S, số vị trí, đích/người nhận và mốc thực tế, không chỉ trạng thái xe P đã ra cửa.

| Khoảng | P chiếm tại S | S còn trống | Nếu thêm Q cần 4 | Quyết định |
|---|---:|---:|---:|---|
| 10:15–10:20 | 5 | 3 | Chưa dỡ Q | Giữ số thực tế, không giải phóng theo kế hoạch cũ |
| 10:20–10:30 | 5 | 3 | 9/8 | Không đưa Q vào S; cần phương án khác được duyệt |
| Từ 10:30, khi đã có căn cứ P rời | 0 | 8 | 4/8 | Có thể dùng S nếu cửa, đội, hẹn và điều kiện khác vẫn phù hợp |

3. **Bài 3 — Kết quả theo phạm vi:** Có một xe/lần check-in, không phải ba; hai pallet không chứng minh 20 kiện. Kết quả nhận là 19 chấp nhận + 1 chưa có căn cứ, xe ra không đóng hồ sơ Z20. Z01 đã giao có POD, thực thu 250.000 một lần; Z02 chưa giao/chưa thu 150.000. Chênh nộp là 10.000 của khoản đã thu, không phải 160.000. Tiêu chí có thể thử: gửi lại EV-Z1 không tăng xe chờ; nhập lại POD/khoản thu không tăng tiền; đóng lịch sau xe ra vẫn giữ owner và bước tra soát Z20, không tự tạo bằng chứng nhận kiện đó.

| Phạm vi | Kết quả đúng |
|---|---|
| Check-in/xe | Một sự kiện, một lần đến; ba lần gửi không tạo ba xe |
| Vật chứa | Hai pallet hiện diện theo mức kiểm đã ghi; không đồng nhất với 20 kiện đã chấp nhận |
| Kiện | 19 kiện chấp nhận; Z20 đang chờ đối chiếu có người xử lý |
| Lịch và xe | Có mốc xe ra 13:45; hoàn tất phục vụ xe không đóng thiếu kiện |
| Z01 | Đã giao đúng phạm vi có POD; một khoản thực thu 250.000 đồng |
| Z02 | Chưa giao, chưa thu 150.000 đồng; công việc giao còn mở |
| Tiền | Quỹ nhận 240.000; chênh thiếu nộp 10.000 đồng; chưa suy đã chuyển chủ hàng |

4. **Bài 4 — Năng lực và bản có hiệu lực:** Việc đổi cách đóng từ 4 sang 5 pallet không tạo kiện thứ 25, nhưng thay nhu cầu khu đệm và thời lượng. S chỉ còn 3 vị trí khi P chưa rời, còn S2 vừa chưa duyệt phù hợp vừa chỉ có 4 vị trí; không phương án nào cho dỡ cả 5 pallet lúc 10:40. Kho không được xóa giữ tạm rồi coi hàng hay năng lực thực tế tự được giải phóng.

| Phương án | Kết quả và căn cứ |
|---|---|
| S, bắt đầu 10:40, dỡ 10:45 | Cần 5 vị trí trong khi S còn 3, tổng P+H là 10/8; không khả thi |
| S2, giữ tạm cho H | Chưa có quyết định phù hợp, sức chứa 4 < 5 và giữ tạm hết hạn 10:45; không được dùng làm phương án đã chốt |
| H-v2 ở D2, bắt đầu 11:00 | Đủ điều kiện gọi vào khi T/cửa khả dụng, hiện trường nhận v2 10:57 và S thực trống 10:58; không chỉ dựa trên dự kiến P rời 11:00 |

| Tài nguyên | Khoảng thực tế của H | Giải thích |
|---|---|---|
| T | [11:00,11:30) | Dùng đội đến kết thúc kiểm; dọn cửa không thuộc T trong dữ kiện |
| D2 | [11:00,11:35) | Thêm 5 phút dọn/giải phóng cửa |
| S | 5 vị trí trong [11:05,12:00), 3 vị trí trong [12:00,12:15), sau đó 0 | Chỉ giảm khi phần pallet thực sự rời; không giải phóng hết lúc cửa trống |

| Chỉ tiêu | Kết quả và giới hạn kết luận |
|---|---|
| Hẹn gốc | Bắt đầu 11:00 muộn 5 phút so với biên cuối 10:55; giữ bản gốc và lý do đổi, không kết luận miễn phí/phạt khi chưa có thỏa thuận |
| Hẹn H-v2 | Bắt đầu 11:00 nằm trong cửa sổ 11:00–11:15, với bằng chứng sự việc và chỉ dẫn được nhận |
| Check-in | Một lần đến lúc 10:50; gửi lại ba lần lúc 11:20 không tăng số xe hay chiếm lại slot |
| Kết quả hàng | 5 pallet hiện diện; 24 kiện dự kiến = 23 chấp nhận + 1 chưa có căn cứ nhận (H24) |
| Phần thiếu | Hồ sơ H24 có chủ xử lý, yêu cầu đối chiếu nguồn/bảng kê/bàn giao và bước tiếp; không suy rằng mọi nội dung pallet đã được kiểm đủ |

Ba tiêu chí nghiệm thu: khi chỉ mới chấp thuận v2 nhưng chưa có xác nhận hiện trường, không tự ghi đã áp dụng chỉ dẫn hoặc cho xe vào; khi cửa giải phóng 11:35, S vẫn báo 5 vị trí đến 12:00 rồi 3 đến 12:15; khi lịch phục vụ đã xong và check-in bị gửi lại, tập kiện chấp nhận vẫn là 23 và hồ sơ H24 vẫn mở, không được tạo nhận đủ 24 hoặc thêm lần đến. Các lựa chọn này giữ riêng năng lực thực tế, phạm vi nhận hàng và đánh giá cam kết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai cửa nhận đang trống vẫn chưa đủ để xác nhận hai lô có thể dỡ cùng giờ?
2. Quy ước khoảng tài nguyên đầu có/cuối không khác gì với cửa sổ bắt đầu phục vụ tính cả hai biên?
3. Khi xe đã rời cửa nhưng hàng còn ở khu đệm, nguồn lực nào được giải phóng và nguồn lực nào còn bị chiếm?
4. ETA mới của một xe có tự thay cam kết lịch hẹn không? Cần giữ những căn cứ nào khi đổi lịch?
5. Khi thiết bị bảo vệ mất kết nối, vì sao máy chủ ghi lịch đã đổi chưa chứng minh hiện trường đã áp dụng bản mới?
6. Nếu kho nhận 129/130 kiện, sau đó một kiện có POD và thu 200.000 đồng nhưng quỹ chỉ nhận 190.000 đồng, có thể đóng mọi sai lệch hàng và tiền theo lịch hẹn không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Không đủ nguồn lực đồng thời:** hai cửa có thể cùng phụ thuộc một đội, thiết bị hay lối đi; khu đệm hoặc bãi xe cũng có thể đầy. Phải kiểm các khoảng chiếm và tương thích cùng lúc, không chỉ đếm cửa trống.
2. **Hai phép so cho hai đối tượng:** [08:00,08:40) không chồng [08:40,09:20) theo kế hoạch; cửa sổ bắt đầu 08:00–08:15 có hai biên thì mốc 08:15 vẫn đạt. Dù kế hoạch hết, thực tế cửa chưa được giải phóng thì vẫn không được dùng đồng thời.
3. **Giải phóng đúng loại:** cửa và vị trí xe chỉ được giải phóng theo xác nhận tương ứng; khu đệm vẫn báo lượng chỗ hàng đang chiếm đến khi có chuyển đi thực tế. Việc xe ra không tạo thêm chỗ đệm.
4. **ETA không tự đổi cam kết:** lưu dự báo/nguồn, đề nghị sửa, quyền duyệt, chấp thuận đúng phiên bản và chỉ dẫn hiện trường, đồng thời giữ lịch gốc cùng mốc thực tế. Nếu không, không thể biết xe/kho đã lệch cam kết nào.
5. **Gửi không đồng nghĩa nhận:** bảo vệ có thể vẫn gọi xe theo bản cũ. Cần biết ai đã nhận và xác nhận bản nào qua phương án được phép; khi chưa rõ phải quản lý việc chưa áp dụng, không bịa mốc thực hiện hoặc giải phóng năng lực thực tế.
6. **Không đóng gộp:** một kiện chưa có căn cứ nhận vẫn cần hồ sơ riêng dù lịch xe đã phục vụ xong. POD chỉ xác nhận đúng phần giao; tiền thiếu nộp của khoản thực thu là 10.000 đồng, còn tiền chưa từng thu của kiện khác không tự thành thiếu nộp. Mỗi hồ sơ có điều kiện kết thúc và chủ xử lý riêng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lịch gắn đúng cơ sở, lô/lần đến, phiên bản bảng kê và bên có quyền xác nhận.
- [ ] Các mốc ETA, check-in, bắt đầu phục vụ, nhận kiện, giải phóng cửa và check-out có nghĩa và căn cứ riêng.
- [ ] Khoảng dùng cửa, đội, bãi và khu đệm đều được kiểm chồng lấn theo đơn vị và khả năng khai thác đã duyệt.
- [ ] Giữ tạm có phạm vi, hạn hiệu lực và cách xử lý hết hạn; không được xem là chấp thuận nhận hàng.
- [ ] Mọi thay đổi số pallet, luồng hoặc thời lượng được tính lại, giữ bản gốc và xác nhận các bên bị ảnh hưởng.
- [ ] Chỉ dẫn đổi lịch/cửa có xác nhận hiện trường; mất kết nối không bị mặc định là đã áp dụng hay đã dừng việc cũ.
- [ ] Giải phóng từng nguồn lực theo bằng chứng thực tế; hàng ngoại lệ còn chiếm chỗ không bị loại khỏi tải khu.
- [ ] Nhận đủ pallet không tự sinh kết quả đủ kiện; mọi thiếu/thừa/mâu thuẫn có phạm vi, người xử lý và bước tiếp.
- [ ] Check-in, quét và kết quả gửi lại không tăng số xe, số kiện hoặc khoản thu; dữ liệu muộn không làm lùi kết quả đã xác minh.
- [ ] Báo cáo tách hẹn gốc/hẹn điều chỉnh, kết quả hàng, POD và COD; chỉ đóng hồ sơ khi đạt điều kiện đúng phạm vi.

## 9. Ghi nhớ khi chốt phương án tiếp nhận

Lịch hẹn là một thỏa thuận có phạm vi và phiên bản, không phải bằng chứng hàng đã vào quyền nhận giữ của kho. Hãy kiểm cửa, đội, bãi và khu đệm theo khoảng thực sự bị chiếm; phân biệt xe đến, bắt đầu phục vụ, dỡ xong, chấp nhận hàng và giải phóng từng nguồn lực.

Khi có thay đổi, giữ được cả cam kết gốc, dự báo mới, quyết định điều chỉnh và sự việc thực tế. Một phương án dùng được phải trả lời được xe nào được gọi vào đâu, ai đang phục vụ, phần hàng nào đã nhận, khu nào còn bị chiếm và việc còn mở đang chờ ai xử lý. Không để một lịch hẹn hoàn tất che phần kiện thiếu, bằng chứng chưa khớp hoặc COD chưa đối chiếu.

## Tài liệu tham khảo

- [Microsoft Learn — Set up an appointment for a load](https://learn.microsoft.com/en-us/dynamics365/supply-chain/transportation/tasks/set-up-appointment-load): tham khảo cách một hệ thống quản lý lịch theo lô, cửa, khoảng thời gian và múi giờ cơ sở. Không coi cấu hình của sản phẩm là định nghĩa bắt buộc cho mọi kho; các thời lượng trong bài là giả định riêng.
- [Microsoft Learn — Register driver check-in and check-out for an appointment](https://learn.microsoft.com/en-us/dynamics365/supply-chain/transportation/tasks/register-driver-check-check-out-appointment): đối chiếu việc ghi mốc đến/rời cơ sở và quan hệ với lịch hẹn; không dùng mốc xe để thay kết quả kiểm/chấp nhận từng kiện.
- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tra cứu khung sự kiện theo đối tượng, thời điểm, địa điểm và bối cảnh nghiệp vụ, gồm cách phân biệt thời điểm sự việc và thời điểm dữ liệu được ghi nhận. Bài học không áp đặt schema EPCIS cho hệ thống của doanh nghiệp và không dùng chuẩn này để suy quy tắc COD.
