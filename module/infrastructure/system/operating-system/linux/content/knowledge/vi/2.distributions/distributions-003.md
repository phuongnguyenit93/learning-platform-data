# Phân biệt mô hình phát hành cố định và rolling release

Khi chọn một bản phân phối Linux, người quản trị cần biết hệ thống sẽ thay đổi như thế nào sau khi cài. Một máy có thể giữ nền tảng theo một phiên bản phát hành trong thời gian dài; máy khác liên tục tiếp nhận các phiên bản mới của phần mềm trong một dòng cập nhật. Hai mô hình đó dẫn đến lịch bảo trì, cách kiểm thử và trách nhiệm vận hành khác nhau.

Bài học thuộc chương Bản phân phối của module OPERATING_SYSTEM_LINUX, lấy Ubuntu làm môi trường thực hành. Mục tiêu là hiểu cơ chế phát hành để đọc đúng thông tin phiên bản, phân biệt cập nhật gói với nâng cấp bản phân phối và chọn mô hình phù hợp với nhu cầu thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích mô hình phát hành cố định và rolling release.
- Phân biệt bản vá, phiên bản phần mềm upstream và phiên bản bản phân phối.
- Nhận diện vai trò của LTS, point release và ảnh cài đặt theo thời điểm.
- So sánh tác động của hai mô hình đối với bảo trì và tương thích.
- Quan sát phiên bản hệ điều hành, phiên bản gói và nguồn gói trên Ubuntu.

## 1. Phải tách ba lớp phiên bản

Trước khi so sánh mô hình phát hành, hãy phân biệt:

| Lớp | Ví dụ về ý nghĩa | Câu hỏi cần trả lời |
| --- | --- | --- |
| Phiên bản bản phân phối | Một bản Ubuntu hoặc Debian cụ thể | Máy đang thuộc nền tảng phát hành nào? |
| Phiên bản gói do bản phân phối cung cấp | Phiên bản Bash hoặc OpenSSH trong kho gói | Bản gói nào đang được cài và đã có những bản sửa nào? |
| Phiên bản upstream | Phiên bản do dự án phần mềm gốc phát hành | Dự án gốc đã phát hành tính năng hoặc sửa lỗi gì? |

Ba lớp này không tăng số cùng một lúc. Dự án gốc có thể phát hành phiên bản lớn mới trong khi bản phân phối vẫn duy trì dòng gói hiện có và đưa các bản vá phù hợp vào đó.

Cũng không dùng riêng `uname -r` để xác định mô hình phát hành: lệnh này cho biết nhân đang chạy. Phiên bản nhân có thể thay đổi trong khi phiên bản Ubuntu vẫn giữ nguyên.

## 2. Mô hình phát hành cố định

**Phát hành cố định** — fixed release hoặc versioned release — tổ chức bản phân phối thành các phiên bản riêng. Trước mỗi lần phát hành, dự án lựa chọn và tích hợp một tập phần mềm, kiểm thử rồi công bố một nền tảng với chính sách bảo trì nhất định.

Trong thời gian duy trì một phiên bản, các gói vẫn được cập nhật. Tuy nhiên, nhà phát hành thường ưu tiên sửa lỗi và bảo mật, giảm thay đổi gây xáo trộn so với việc liên tục đưa mọi phiên bản lớn upstream mới nhất vào nền tảng đó.

Sơ đồ khái niệm:

```text
Nhánh phát hành A ── bản vá A.1 ── bản vá A.2 ── tiếp tục bảo trì
                         │
                         └─ các gói vẫn thay đổi trong nền tảng A

Nhánh phát hành B ── một nền tảng mới, cần kế hoạch chuyển từ A sang B
```

Các ký hiệu A, B và A.1 chỉ minh họa nguyên lý, không phải sơ đồ đánh số chung cho mọi dự án.

Ubuntu và nhánh Debian stable là những ví dụ quen thuộc về các nền tảng phát hành có phiên bản. Riêng Debian còn có testing và unstable với mục đích, nhịp thay đổi khác; không nên gán một hành vi duy nhất cho mọi nhánh của Debian. [Thông tin các nhánh phát hành Debian](https://www.debian.org/releases/).

### “Cố định” không có nghĩa là bất biến

Một máy Ubuntu thuộc mô hình này vẫn cần cập nhật bảo mật, sửa lỗi và có thể nhận thay đổi phần cứng hoặc thành phần theo chính sách riêng. Điểm cốt lõi là **duy trì một nền tảng có phiên bản**, không phải giữ nguyên từng byte kể từ ngày cài.

Vì thế, hai máy cùng phiên bản Ubuntu có thể khác mức bản vá, khác kernel hoặc khác ứng dụng đã cài. Ghi riêng tên phiên bản hệ điều hành chưa đủ để tái hiện toàn bộ môi trường.

### LTS là chính sách hỗ trợ

LTS — Long Term Support — chỉ chính sách hỗ trợ dài hạn của một dòng phát hành. Nó không đồng nghĩa với “mọi gói đều được hỗ trợ giống nhau” và không cho biết máy đã cài đầy đủ bản vá hay chưa.

Ubuntu có các bản LTS và các bản phát hành trung gian. Cả hai vẫn là phát hành có phiên bản; một bản trung gian không trở thành rolling chỉ vì thời hạn hỗ trợ ngắn hơn. Khi triển khai, cần tra đúng bản, phạm vi gói và hình thức hỗ trợ trên [trang vòng đời Ubuntu](https://ubuntu.com/about/release-cycle).

## 3. Rolling release: dòng cập nhật liên tục

**Rolling release** duy trì một dòng cập nhật đang tiến triển. Hệ thống được nâng dần qua các giao dịch cập nhật gói thay vì thường xuyên chuyển từ một phiên bản bản phân phối riêng sang phiên bản tiếp theo theo cách của mô hình cố định.

Các thành phần có thể nhận phiên bản lớn mới khi chúng được tích hợp vào kho của dự án. Nhịp cập nhật và mức kiểm thử cụ thể tùy bản phân phối; rolling không có nghĩa tất cả mã nguồn mới nhất được đưa ngay lập tức lên máy người dùng.

```text
Trạng thái T1 ── cập nhật ── T2 ── cập nhật ── T3 ── cập nhật ── T4
                  │                   │
                  └─ cùng một dòng hệ thống tiếp tục tiến triển ─┘
```

Arch Linux và openSUSE Tumbleweed là các ví dụ về mô hình này. Tumbleweed công bố đặc điểm cập nhật liên tục trên [trang giới thiệu chính thức](https://get.opensuse.org/tumbleweed/). Arch cũng mô tả yêu cầu bảo trì riêng cho hệ rolling trong [hướng dẫn System maintenance](https://wiki.archlinux.org/title/System_maintenance).

### Không phải cài lại định kỳ, nhưng vẫn phải bảo trì

Rolling có thể tránh một số đợt chuyển phiên bản lớn theo lịch của bản phân phối cố định. Tuy nhiên, thay đổi lớn của thư viện, cấu hình, driver hoặc dịch vụ vẫn xảy ra trong dòng cập nhật. Chúng có thể cần can thiệp, kiểm thử và khởi động lại.

Máy bị bỏ cập nhật quá lâu cũng có thể tích lũy nhiều thay đổi cần xử lý cùng lúc. Không có tên phiên bản đích riêng không có nghĩa chi phí nâng cấp bằng không.

### Không đồng nghĩa với nhánh phát triển chưa kiểm thử

Một dự án rolling vẫn có thể tích hợp, kiểm thử tự động và công bố các tập gói nhất quán. Ngược lại, một kho mang tên testing hoặc unstable không nên được coi là lựa chọn tương đương chỉ vì nó cũng thay đổi thường xuyên.

Khi đánh giá chất lượng, hãy xem quy trình thực tế, phạm vi kiểm thử và khả năng phản hồi của đội duy trì, thay vì suy từ nhãn fixed hoặc rolling.

## 4. So sánh theo công việc vận hành

| Tiêu chí | Phát hành cố định | Rolling release |
| --- | --- | --- |
| Cách tổ chức nền tảng | Có các phiên bản riêng với vòng đời xác định | Một dòng hệ thống được cập nhật liên tục |
| Phiên bản lớn của phần mềm | Thường tập trung nhiều thay đổi khi sang nền tảng mới; có ngoại lệ theo chính sách gói | Có thể xuất hiện trong các đợt cập nhật thường xuyên |
| Lập kế hoạch | Cần lịch vá trong phiên bản và kế hoạch chuyển phiên bản trước khi hết hỗ trợ | Cần nhịp cập nhật đều và theo dõi thay đổi trong dòng rolling |
| Tương thích ứng dụng | Nền tảng tương đối ổn định giúp giới hạn biến động cần theo dõi | Cần kiểm tra ứng dụng theo nhịp thay đổi thư viện, runtime và công cụ |
| Khả năng nhận tính năng mới | Có thể phải chờ bản sau hoặc dùng kênh bổ sung có kiểm soát | Thường tiếp cận phiên bản mới sớm hơn, tùy dự án và gói |
| Hỗ trợ phần cứng | Phụ thuộc kernel, driver và chính sách cập nhật phần cứng của bản cụ thể | Có thể nhận thành phần mới sớm; vẫn phải kiểm chứng thiết bị thực tế |
| Tái hiện môi trường | Phải ghi bản phát hành, mức vá và nguồn gói | Phải ghi thời điểm/trạng thái kho và tập phiên bản gói |
| Trách nhiệm an toàn thay đổi | Sao lưu, kiểm thử, quan sát sau cập nhật | Cũng cần các việc đó, với nhịp phù hợp dòng cập nhật |

Đây là các xu hướng, không phải bảo đảm cho mọi sản phẩm. Một hệ fixed có nhiều kho bên thứ ba thay đổi mạnh có thể khó dự đoán hơn một hệ rolling được quản lý chặt chẽ.

## 5. Các khái niệm thường bị nhầm

### Cập nhật gói khác với nâng cấp bản phân phối

Trên một Ubuntu có nguồn gói được cấu hình đúng cho bản đang sử dụng:

- Làm mới chỉ mục APT giúp máy biết kho hiện có những gói nào; thao tác này chưa cài phiên bản mới vào hệ thống.
- Nâng cấp các gói trong nguồn đã cấu hình thường giữ máy ở cùng nền tảng Ubuntu.
- Chuyển sang bản Ubuntu kế tiếp là một quy trình nâng cấp bản phân phối, có kiểm tra và thay đổi cấu hình liên quan.

Trên Ubuntu Server, công cụ `do-release-upgrade` được tài liệu chính thức dùng cho việc chuyển bản phát hành. Không coi `apt upgrade` là thao tác tự động chuyển sang Ubuntu mới. [Hướng dẫn nâng cấp bản Ubuntu](https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/).

Tên lệnh `apt full-upgrade` hoặc `apt-get dist-upgrade` cũng không tự chứng minh máy đang chuyển bản phân phối. Chúng giải quyết nâng cấp và phụ thuộc dựa trên nguồn đã cấu hình; nếu trộn nguồn sai, phạm vi thay đổi có thể vượt ý định của người quản trị. [Hướng dẫn apt-get(8)](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

### Backport bản vá khác với nâng toàn bộ phiên bản upstream

Nhà duy trì có thể đưa một bản sửa bảo mật từ mã mới về dòng phần mềm đang được hỗ trợ. Vì vậy, nhìn một số phiên bản upstream có vẻ cũ chưa đủ để kết luận gói Ubuntu thiếu bản sửa. Cần đối chiếu phiên bản gói đầy đủ với thông tin bảo mật của nhà phát hành. [Ubuntu Security FAQ về phiên bản và bản vá](https://wiki.ubuntu.com/SecurityTeam/FAQ).

Cũng cần phân biệt cách nói “backport một bản vá” với kho Ubuntu Backports. Kho Backports có thể cung cấp phiên bản phần mềm mới hơn cho một bản Ubuntu cũ hơn và có chính sách duy trì riêng. Việc bật thêm kho không tự biến Ubuntu thành rolling. [Giới thiệu Ubuntu Backports](https://help.ubuntu.com/community/UbuntuBackports).

### Point release không phải mô hình rolling

Một bản cập nhật điểm của bản phát hành cố định có thể cung cấp ảnh cài đặt mới, tích hợp các cập nhật đã phát hành và thay đổi theo chính sách của nền tảng. Nó vẫn thuộc dòng phát hành đó.

Ở chiều ngược lại, ảnh cài đặt rolling mang ngày tháng chỉ ghi nhận một thời điểm để cài ban đầu. Không thể kết luận đó là fixed release chỉ vì tên ISO chứa một số phiên bản hoặc ngày phát hành.

### Một ứng dụng mới không đổi mô hình của toàn hệ thống

Ubuntu có thể chạy ứng dụng qua Snap, container hoặc các nguồn khác với kho gói nền tảng. Một ứng dụng cập nhật nhanh không khiến toàn hệ điều hành trở thành rolling.

Snap có các channel, gồm track và mức risk; track có thể được nhà phát hành sử dụng để duy trì những dòng phiên bản khác nhau. Cần quản lý lựa chọn này riêng với vòng đời Ubuntu. [Tài liệu channel của Snapcraft](https://ubuntu.com/docs/snapcraft/9/reference/channels/).

Ngược lại, dùng một kernel LTS trên một hệ rolling cũng không tự chuyển toàn bộ hệ thống thành bản phân phối LTS. Nhãn của một thành phần không đại diện cho chính sách của toàn bộ tập phần mềm.

## 6. Những rủi ro không thể giải quyết chỉ bằng nhãn phát hành

### Dừng cập nhật vô thời hạn

Giữ nguyên hệ thống có thể giảm thay đổi trước mắt, nhưng cũng làm trì hoãn bản vá và có thể đưa máy ra ngoài trạng thái được dự án hỗ trợ. Với fixed release, phải quản lý cả thời điểm hết hỗ trợ. Với rolling, cần duy trì hệ ở trạng thái cập nhật phù hợp thay vì coi một ảnh cài cũ là nền tảng được bảo trì mãi.

### Chỉ cập nhật một phần của tập gói phải đồng bộ

Một số thư viện và ứng dụng phải được nâng cấp nhất quán. Arch quy định không hỗ trợ partial upgrade, vì nâng một phần tập gói có thể làm chương trình không tương thích với các thư viện đang có. Không áp dụng thói quen ghim tùy tiện vài gói vào Arch rồi cho rằng phần còn lại sẽ luôn hoạt động. [ArchWiki về partial upgrades](https://wiki.archlinux.org/title/System_maintenance#Partial_upgrades_are_unsupported).

Quy tắc cụ thể này cần được hiểu theo bản phân phối; không suy rằng mọi trình quản lý gói có cùng chính sách nâng cấp.

### Tin rằng quay lại gói cũ luôn khôi phục được dịch vụ

Một lần cập nhật có thể thay cấu trúc dữ liệu hoặc định dạng cấu hình. Hạ phiên bản tệp thực thi chưa chắc đưa dữ liệu về trạng thái cũ. Snapshot hệ thống cũng không thay cho bản sao lưu dữ liệu phù hợp với ứng dụng, nhất là khi dữ liệu nằm ngoài snapshot.

Kế hoạch phục hồi cần xác định phải khôi phục những thành phần nào và đã thử phục hồi ra sao. Nguyên tắc này áp dụng cho cả hai mô hình.

## 7. Thực hành nhận diện trên Ubuntu

### Phạm vi

Bài thực hành chỉ đọc và mô phỏng dựa trên trạng thái hiện có. Không đổi nguồn APT, không cài gói, không chạy nâng cấp bản phân phối và không cần `sudo`.

### Bước 1: đọc phiên bản hệ điều hành

```bash
cat /etc/os-release
uname -r
```

Trong `/etc/os-release`, tìm `ID`, `VERSION_ID`, `VERSION_CODENAME` và tên mô tả nếu có. Tệp này dùng để nhận diện hệ điều hành; `uname -r` cho biết nhân đang chạy. [Đặc tả os-release](https://www.freedesktop.org/software/systemd/man/latest/os-release.html).

Ghi hai giá trị riêng, tránh ghi phiên bản kernel vào cột phiên bản Ubuntu.

### Bước 2: đọc phiên bản gói đã cài và ứng viên từ APT

```bash
dpkg-query -W -f='${Package}\t${Version}\n' bash
apt-cache policy bash
```

Quan sát:

| Trường | Cách hiểu |
| --- | --- |
| `Installed` | Phiên bản gói đang cài |
| `Candidate` | Phiên bản APT chọn làm ứng viên theo cấu hình và mức ưu tiên hiện tại |
| Bảng phiên bản và nguồn | Những phiên bản có trong dữ liệu kho cục bộ cùng nơi cung cấp |

`Candidate` không có nghĩa là phiên bản upstream mới nhất trên Internet. Cũng không thể kết luận mọi kho đều mới chỉ vì `Installed` và `Candidate` bằng nhau: bộ nhớ chỉ mục có thể cũ hoặc nguồn gói chưa đúng. [Hướng dẫn apt-cache(8)](https://manpages.debian.org/bookworm/apt/apt-cache.8.en.html).

Một tên gói cũng chưa đủ để kết luận nguồn tin cậy. Nếu thấy nhiều nguồn hoặc khác bản phát hành ngoài dự kiến, ghi lại để kiểm tra trước một lần nâng cấp thật.

### Bước 3: xem kế hoạch mô phỏng

```bash
apt-get --simulate upgrade
```

Chế độ mô phỏng cho biết một kế hoạch dựa trên trạng thái và chỉ mục đang có mà không thực hiện giao dịch cài đặt. Khi chạy không có đặc quyền, một số cấu hình có thể không đọc được; đọc cảnh báo thay vì coi kết quả là cam kết chính xác cho một lần chạy thật sau này.

Hãy ghi số gói dự kiến nâng cấp và có thông tin nào cần giải thích thêm. Không yêu cầu máy phải có một số lượng cập nhật cụ thể. Một kết quả “không có gì để nâng cấp” chỉ mô tả kế hoạch từ dữ liệu hiện tại, không xác nhận toàn bộ hệ thống đã được đánh giá bảo mật.

### Bước 4: lập hồ sơ quan sát

| Nội dung | Giá trị lấy từ máy hoặc nguồn đã xác minh |
| --- | --- |
| Bản phân phối và phiên bản | Từ `/etc/os-release` |
| Nhân đang chạy | Từ `uname -r` |
| Gói minh họa | Tên `bash` và phiên bản đầy đủ |
| Ứng viên APT và nguồn | Từ `apt-cache policy` |
| Mô hình phát hành | Đối chiếu tài liệu của Ubuntu |
| Vòng đời hỗ trợ | Tra đúng bản và phạm vi trên trang chính thức |
| Điểm chưa chắc | Chẳng hạn thời điểm làm mới chỉ mục hoặc nguồn ngoài dự kiến |

Không thay cấu hình kho để ép máy phải hiện một ứng viên mới hơn. Mục tiêu là giải thích mô hình từ bằng chứng, chưa phải thực hiện nâng cấp.

## 8. Chọn mô hình từ yêu cầu cụ thể

Một máy chủ có ứng dụng được nhà cung cấp chứng nhận cho một nền tảng và đội vận hành chỉ có cửa sổ thay đổi hạn chế thường có lý do ưu tiên một bản fixed được hỗ trợ đủ lâu. Quyết định vẫn phải kiểm tra phiên bản ứng dụng, thiết bị và phạm vi bảo mật thực tế.

Một máy phát triển cần thử công cụ mới thường xuyên, có người chịu trách nhiệm cập nhật, kiểm thử và xử lý thay đổi có thể phù hợp với rolling. Khả năng cài được phiên bản mới chỉ là một phần; năng lực bảo trì mới quyết định việc dùng lâu dài có thuận lợi hay không.

Các câu hỏi nên trả lời trước khi chọn:

1. Ứng dụng bắt buộc hỗ trợ bản phân phối và phiên bản nào?
2. Cần tính năng mới ở toàn bộ nền tảng hay chỉ một vài công cụ?
3. Ai theo dõi cập nhật và có thời gian xử lý thay đổi?
4. Có môi trường kiểm thử, sao lưu và cách phục hồi đã được thử không?
5. Thiết bị thực tế cần kernel hoặc driver nào?
6. Vòng đời dự kiến của máy và thời điểm chuyển nền tảng là khi nào?

Nếu chỉ thiếu một công cụ mới, trước tiên đánh giá các kênh cài được hỗ trợ cho công cụ đó và tác động phụ thuộc. Không nhất thiết phải đổi mô hình phát hành của cả hệ điều hành để giải quyết một yêu cầu đơn lẻ.

## 9. Tự luyện và tự đối chiếu

### Đề bài

Xét ba tình huống độc lập:

1. Máy Ubuntu đã cài nhiều bản vá và một kernel mới, nhưng `VERSION_ID` vẫn giữ nguyên. Một người kết luận máy đã chuyển thành rolling.
2. Một nhóm dùng bản rolling, tắt cập nhật trong nhiều tháng để có “LTS tự tạo”.
3. Một ứng dụng trên Ubuntu được cập nhật qua Snap nhanh hơn gói tương tự trong kho APT. Nhóm muốn biết phải ghi nhận phiên bản nào trong hồ sơ bàn giao.

Với mỗi tình huống, nêu điểm hiểu sai hoặc công việc cần bổ sung. Sau đó đề xuất mô hình phát hành cho một máy do bạn quản lý, dùng ít nhất ba yêu cầu cụ thể để giải thích.

### Gợi ý tự đối chiếu

1. Cập nhật gói và kernel có thể diễn ra trong một bản phát hành cố định. Cần xem chính sách dòng phát hành và nguồn gói, không kết luận rolling từ số lần cập nhật.
2. Bỏ cập nhật không tạo ra cam kết bảo trì dài hạn. Nhóm chỉ đang giữ một trạng thái cũ, có thể thiếu bản vá và tích lũy khó khăn khi cập nhật lại.
3. Cần ghi bản Ubuntu, kênh cài của ứng dụng, phiên bản/revision thực tế và lựa chọn channel liên quan. Mô hình nền tảng và dòng cập nhật ứng dụng phải được quản lý đồng thời.

Một đề xuất đạt yêu cầu khi gắn mô hình với nhu cầu phần mềm, khả năng bảo trì và vòng đời hỗ trợ. Chỉ nói “fixed ổn định hơn” hoặc “rolling mới hơn” chưa đủ để quyết định cho một máy cụ thể.

## 10. Áp dụng vào quản trị Ubuntu

Với Ubuntu, duy trì hai kế hoạch liên quan: cập nhật trong bản đang dùng và chuyển sang bản phát hành được hỗ trợ tiếp theo. Theo dõi thêm các ứng dụng có dòng cập nhật riêng để hồ sơ hệ thống phản ánh đúng thực tế.

Khi so sánh với rolling release, tập trung vào cách dự án đưa thay đổi đến người dùng và đội vận hành sẽ kiểm soát chúng như thế nào. Cả hai mô hình đều cần bản vá, kiểm thử và phương án phục hồi; khác biệt chủ yếu nằm ở nhịp thay đổi và cách tổ chức vòng đời nền tảng.