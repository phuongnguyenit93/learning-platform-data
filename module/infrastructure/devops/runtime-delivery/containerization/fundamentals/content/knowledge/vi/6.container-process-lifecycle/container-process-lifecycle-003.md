# Chạy foreground, detached và phiên tương tác với stdin hoặc TTY

## Bối cảnh và mục tiêu

Khi chạy một container, người dùng cần quyết định tiến trình sẽ gắn với terminal hiện tại hay chạy nền, đồng thời xác định container có cần nhận dữ liệu từ stdin và có cần một terminal giả lập hay không. Những lựa chọn này ảnh hưởng đến cách xem output, gửi tín hiệu, nhập lệnh, tương tác với shell và quản lý vòng đời tiến trình.

Container thường chạy một tiến trình chính do image khai báo qua ENTRYPOINT hoặc CMD. Container engine tạo môi trường thực thi rồi khởi chạy tiến trình đó. CLI có thể chờ tiến trình kết thúc và gắn terminal của người dùng vào luồng input/output, hoặc trả quyền điều khiển ngay sau khi container được khởi chạy ở chế độ detached.

Hai cặp khái niệm cần phân biệt:

- **Foreground và detached** mô tả cách lệnh chạy container gắn với phiên terminal của người dùng.
- **stdin và TTY** mô tả khả năng nhận input và việc cấp một pseudo-terminal cho tiến trình trong container.

Chúng là các lựa chọn độc lập. Một container có thể chạy foreground nhưng không có TTY; cũng có thể chạy detached nhưng vẫn giữ stdin mở hoặc được cấp TTY. Việc chọn đúng tùy chọn giúp tránh lỗi chương trình chờ input, terminal không hiển thị đúng, tín hiệu không đến tiến trình như mong đợi hoặc log bị hiểu nhầm.

Bài học thuộc chương **Chạy container và quản lý vòng đời tiến trình** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Phân biệt container chạy foreground và detached.
- Giải thích vai trò của stdin, stdout, stderr và pseudo-TTY.
- Phân biệt các tùy chọn -i và -t, hiểu vì sao thường kết hợp thành -it.
- Chọn cách chạy phù hợp cho dịch vụ nền, shell tương tác, lệnh batch và pipeline.
- Phân biệt attach với exec và biết cách tách terminal khỏi container đang chạy.
- Theo dõi output, gửi tín hiệu, dừng và dọn dẹp container an toàn.

## Tiến trình container và terminal của người dùng

Một container thường được tạo để chạy tiến trình chính. Tiến trình này có thể là web server, worker, shell hoặc một lệnh ngắn. Container được xem là đang chạy khi tiến trình chính còn hoạt động; khi tiến trình chính kết thúc, container chuyển sang trạng thái đã dừng.

Luồng khái quát:

    Terminal người dùng
          |
          v
       Docker CLI
          |
          | API request
          v
    Container engine / runtime
          |
          v
    Container process (PID 1)
          |
          +---- stdout
          +---- stderr
          +<--- stdin (nếu được cấu hình)

Khi chạy foreground và attach, CLI kết nối luồng output của container với terminal và có thể chuyển input từ terminal vào stdin của container. CLI thường chờ cho đến khi tiến trình container kết thúc hoặc người dùng ngắt kết nối theo cách phù hợp.

Khi chạy detached, CLI yêu cầu engine khởi chạy container rồi trả về quyền điều khiển terminal ngay sau khi container được tạo/chạy. Tiến trình container tiếp tục hoạt động do engine/runtime quản lý. Người dùng xem output sau đó bằng lệnh logs, kiểm tra trạng thái bằng ps hoặc kết nối vào container bằng attach/exec.

Terminal của người dùng không phải là tiến trình container. Việc đóng terminal hoặc ngắt kết nối CLI không đồng nghĩa trong mọi trường hợp với việc tiến trình container bị dừng; hành vi cụ thể phụ thuộc chế độ chạy, cách gửi tín hiệu và engine.

## Chạy foreground

### Cách hoạt động

Foreground là cách chạy mặc định phổ biến của lệnh docker run hoặc podman run khi không chỉ định tùy chọn detached. CLI giữ phiên làm việc và gắn output của container vào terminal hiện tại. Người dùng nhìn thấy log trực tiếp và có thể gửi input nếu stdin được mở.

Ví dụ:

    docker run --name web-lab nginx:alpine

Container web-lab chạy foreground. Các log của Nginx xuất hiện trong terminal. Khi nhấn Ctrl+C, terminal gửi tín hiệu ngắt qua phiên gắn kết; Docker CLI chuyển tiếp tín hiệu phù hợp đến tiến trình container theo cơ chế của engine. Với tiến trình xử lý SIGINT, ứng dụng có thể dừng. Sau khi container kết thúc, lệnh trả lại prompt.

Podman có cách sử dụng tương tự:

    podman run --name web-lab docker.io/library/nginx:alpine

Foreground hữu ích khi:

- Thử một image hoặc lệnh ngắn.
- Theo dõi log ngay khi ứng dụng khởi động.
- Chạy tác vụ batch cần chờ kết quả và exit code.
- Debug một tiến trình trong môi trường lab.
- Chạy chương trình cần nhận input từ terminal.

### Foreground không tự động có stdin tương tác

Chạy foreground không có nghĩa stdin luôn mở và cũng không có nghĩa container có TTY. Một lệnh như sau vẫn chạy foreground và hiển thị output:

    docker run --name check alpine:3.20 sh -c 'echo started; sleep 2; echo finished'

Lệnh không cần shell tương tác. Nó thực thi một chuỗi lệnh cố định rồi thoát.

Nếu chương trình cần đọc dữ liệu từ stdin, hãy mở stdin bằng tùy chọn phù hợp. Nếu chương trình cần hành vi terminal như prompt, xử lý phím điều khiển hoặc giao diện dòng lệnh tương tác, thường cần cấp thêm TTY.

### Theo dõi exit code

Khi container chạy foreground và tiến trình chính kết thúc, CLI nhận trạng thái kết thúc. Exit code giúp pipeline hoặc script xác định tác vụ thành công hay thất bại.

Ví dụ:

    docker run --rm alpine:3.20 sh -c 'exit 7'
    echo $?

Trong shell Linux, lệnh echo $? hiển thị exit code của lệnh trước đó. Giá trị khác 0 thường biểu thị lỗi theo quy ước của chương trình. Không phải mọi exit code khác 0 đều có cùng ý nghĩa; cần đọc tài liệu hoặc log của ứng dụng.

Tùy chọn --rm yêu cầu engine tự xóa container sau khi container kết thúc. Nó phù hợp với tác vụ thử nghiệm hoặc batch không cần giữ lại container đã dừng để kiểm tra sau.

## Chạy detached

### Cách hoạt động

Detached mode khởi chạy container ở chế độ nền và trả quyền điều khiển terminal cho người dùng. Với Docker, dùng tùy chọn -d hoặc --detach:

    docker run -d --name web -p 8080:80 nginx:alpine

CLI trả về ID container. Nginx tiếp tục chạy trong nền do Docker Engine và runtime quản lý.

Với Podman:

    podman run -d --name web -p 8080:80 docker.io/library/nginx:alpine

Detached phù hợp với:

- Web server, API server và service cần chạy liên tục.
- Database hoặc message broker trong môi trường phát triển.
- Nhiều container chạy đồng thời.
- Lab cần terminal để thực hiện các thao tác khác.
- Workflow triển khai trong đó việc tạo container và quan sát log là các bước riêng.

### Quản lý container detached

Sau khi khởi chạy, có thể dùng các lệnh sau:

    # Liệt kê container đang chạy
    docker ps

    # Xem log hiện có
    docker logs web

    # Theo dõi log mới liên tục
    docker logs -f web

    # Xem trạng thái và cấu hình
    docker inspect web

    # Dừng container một cách có kiểm soát
    docker stop web

    # Xóa container đã dừng
    docker rm web

docker logs -f tiếp tục hiển thị log mới cho đến khi người dùng ngắt lệnh theo dõi. Việc dừng lệnh logs không dừng container. Đây là khác biệt quan trọng giữa kết nối quan sát output và vòng đời tiến trình chính.

Có thể thực hiện tương tự với Podman:

    podman ps
    podman logs -f web
    podman inspect web
    podman stop web
    podman rm web

### Detached không có nghĩa là mất output

Output của tiến trình container vẫn có thể được engine thu thập theo logging configuration. Người dùng có thể xem lại bằng docker logs hoặc podman logs nếu driver và cấu hình logging hỗ trợ. Detached chỉ tách phiên CLI ban đầu khỏi vòng đời tiến trình; nó không tự động tắt stdout/stderr của ứng dụng.

Ứng dụng container thường nên ghi log ra stdout và stderr để engine hoặc nền tảng log thu thập. Nếu ứng dụng chỉ ghi vào file bên trong writable layer, việc xem log cần truy cập file đó và dữ liệu có thể mất khi container bị xóa nếu không lưu ở volume.

## stdin, stdout và stderr

Các tiến trình Unix thường dùng ba luồng chuẩn:

| Luồng | File descriptor | Vai trò |
|---|---:|---|
| stdin | 0 | Nhận dữ liệu đầu vào |
| stdout | 1 | Xuất kết quả thông thường |
| stderr | 2 | Xuất thông báo lỗi và chẩn đoán |

Container engine có thể nối các luồng này với CLI, logging driver hoặc một nguồn/đích khác tùy cách tạo container.

### stdin

stdin là luồng dữ liệu đầu vào của tiến trình. Nếu chương trình cần đọc một dòng, một file hoặc dữ liệu được pipe từ lệnh khác, stdin phải được mở và kết nối đúng cách.

Tùy chọn -i hoặc --interactive của Docker giữ stdin mở ngay cả khi không attach. Khi chạy foreground, tùy chọn này cho phép dữ liệu từ phiên CLI được chuyển vào container. Khi chạy detached, -i có thể giữ stdin mở để một tiến trình tiếp tục chờ dữ liệu, nhưng người dùng cần một cách kết nối hoặc gửi dữ liệu phù hợp.

Ví dụ gửi nội dung qua pipe:

    printf 'hello container\n' | docker run --rm -i alpine:3.20 cat

Lệnh printf tạo dữ liệu ở host, docker run -i giữ stdin container mở và nối dữ liệu pipe vào tiến trình cat. cat đọc đến EOF rồi kết thúc.

Nếu bỏ -i, stdin của container không được giữ mở theo cách này và chương trình có thể nhận EOF ngay hoặc không nhận dữ liệu như mong đợi.

### stdout và stderr

stdout và stderr thường được engine thu thập để phục vụ logs. Với foreground attach, nội dung được hiển thị trong terminal. Với detached, output vẫn có thể được ghi bởi logging driver và xem lại sau.

Có thể chuyển hướng output trong shell của host:

    docker run --rm alpine:3.20 sh -c 'echo normal; echo problem >&2' > output.txt 2> errors.txt

Trong ví dụ, stdout của lệnh CLI được chuyển vào output.txt và stderr vào errors.txt. Cách chuyển hướng cụ thể phụ thuộc shell đang sử dụng.

Không nên giả định mọi ứng dụng đều ghi log vào stdout/stderr. Hãy cấu hình ứng dụng theo cách phù hợp với môi trường container và hệ thống thu thập log.

## TTY và pseudo-terminal

### TTY là gì?

TTY là thiết bị đầu cuối (terminal) mà chương trình có thể sử dụng để nhận input và hiển thị output theo các quy tắc terminal. Khi chạy container với tùy chọn -t hoặc --tty, engine cấp một pseudo-terminal (PTY) cho tiến trình trong container.

PTY thường có hai đầu:

- **Master:** đầu được engine/CLI quản lý để trao đổi dữ liệu với phiên terminal.
- **Slave:** thiết bị terminal mà tiến trình bên trong container nhìn thấy, thường dưới dạng /dev/pts/N.

Pseudo-TTY mô phỏng một terminal thực. Nó hỗ trợ các hành vi như line discipline, echo ký tự, xử lý phím điều khiển, kích thước terminal và một số đặc tính tương tác mà chương trình có thể kiểm tra qua isatty.

### Tùy chọn -t

Tùy chọn -t yêu cầu cấp TTY. Nó không tự giữ stdin mở. Một tiến trình có thể có TTY nhưng không có input được giữ mở theo cách người dùng mong muốn; để phiên shell tương tác thông thường, người ta thường kết hợp -i và -t.

TTY có thể ảnh hưởng đến cách ứng dụng xuất output. Một số chương trình chỉ bật màu sắc, progress bar hoặc chế độ hiển thị cập nhật tại chỗ khi stdout là terminal. Một số thư viện cũng chuyển sang chế độ buffering khác khi output là TTY.

TTY không cần thiết cho phần lớn service chạy nền. Nếu cấp TTY không cần thiết, có thể làm thay đổi định dạng output hoặc hành vi buffering, gây khó khăn cho hệ thống thu thập log.

### Tùy chọn -i và -t khác nhau thế nào?

| Tùy chọn | Tác dụng | Điều không tự bảo đảm |
|---|---|---|
| -i | Giữ stdin mở | Không tự cấp pseudo-TTY |
| -t | Cấp pseudo-TTY | Không tự giữ stdin mở |
| -it | Giữ stdin mở và cấp pseudo-TTY | Không tự biến một tiến trình batch thành shell tương tác |
| Không có cả hai | Không yêu cầu giữ stdin hoặc cấp TTY | Vẫn có thể chạy lệnh foreground và thu thập output |

Vì vậy, lệnh docker run -it alpine sh thường được dùng để mở shell tương tác. Lệnh docker run -i alpine cat có thể đọc dữ liệu pipe mà không cần TTY. Một service detached thông thường thường không cần -it.

## Chạy phiên shell tương tác

### Kết hợp -i và -t

Ví dụ:

    docker run --rm -it alpine:3.20 sh

- -i giữ stdin mở để shell nhận lệnh.
- -t cấp pseudo-TTY để shell nhận diện phiên terminal và hỗ trợ tương tác.
- sh là tiến trình chính của container.

Người dùng có thể gõ lệnh, xem prompt và dùng các phím điều khiển. Khi gõ exit hoặc nhấn Ctrl+D, shell kết thúc; vì shell là tiến trình chính, container cũng kết thúc. Do có --rm, container được xóa sau khi kết thúc.

Với Podman:

    podman run --rm -it docker.io/library/alpine:3.20 sh

### Không có TTY nhưng vẫn nhận stdin

Một chương trình có thể đọc input từ stdin mà không cần terminal:

    printf 'line one\nline two\n' | docker run --rm -i alpine:3.20 sh -c 'while read line; do echo "received: $line"; done'

Đây là kiểu tương tác qua stream, phù hợp với pipeline và tự động hóa. Chương trình không cần prompt hoặc xử lý phím điều khiển.

### Có TTY nhưng không cần shell

Một số công cụ CLI cần terminal để hiển thị giao diện hoặc xác định kích thước màn hình, dù không phải shell:

    docker run --rm -it alpine:3.20 sh -c 'test -t 0 && echo stdin-is-tty'

Lệnh kiểm tra file descriptor 0 có phải terminal hay không. Nếu không cấp -t, kết quả thường khác. Đây là ví dụ minh họa cách ứng dụng phát hiện TTY.

## Attach và exec: hai cách kết nối khác nhau

### docker attach

attach kết nối terminal hiện tại với luồng stdin/stdout/stderr của tiến trình chính đang chạy trong container. Nó không tạo tiến trình ứng dụng mới.

Ví dụ:

    docker run -d -it --name shell-lab alpine:3.20 sh
    docker attach shell-lab

Sau khi attach, người dùng tương tác với shell chính đã khởi chạy trong container. Nếu nhập exit, shell chính kết thúc và container dừng.

Để tách terminal khỏi container đang chạy mà không dừng tiến trình, Docker hỗ trợ detach sequence mặc định Ctrl+P rồi Ctrl+Q trong phiên attach. Sequence này chỉ tách phiên terminal; container tiếp tục chạy. Tùy chọn detach keys có thể cấu hình khác.

Không nên nhầm Ctrl+C với thao tác detach. Trong phiên attach có TTY, Ctrl+C thường gửi SIGINT tới foreground process group bên trong terminal; ứng dụng có thể kết thúc. Nếu mục tiêu chỉ là rời phiên, dùng detach sequence phù hợp.

### docker exec

exec tạo một tiến trình mới bên trong container đang chạy. Nó thường được dùng để mở shell phục vụ kiểm tra hoặc chạy lệnh chẩn đoán:

    docker exec -it web sh

Lệnh này tạo shell mới trong container web. Shell mới không phải tiến trình chính đã khởi chạy container. Khi gõ exit, shell được tạo bởi exec kết thúc nhưng container web vẫn tiếp tục chạy nếu tiến trình chính còn hoạt động.

Có thể chạy lệnh không tương tác:

    docker exec web nginx -t
    docker exec web cat /etc/os-release

exec hữu ích cho debugging, nhưng không nên phụ thuộc vào việc vào container thủ công để cấu hình ứng dụng trong môi trường triển khai. Cấu hình nên được đưa vào image, biến môi trường, volume hoặc hệ thống điều phối phù hợp.

| Thao tác | Kết nối đến đâu? | Có tạo process mới? | Kết thúc phiên có dừng container? |
|---|---|---:|---|
| attach | Luồng của tiến trình chính | Không | Có thể, nếu tiến trình chính kết thúc |
| exec | Tiến trình mới trong container | Có | Thường không, nếu tiến trình chính còn chạy |
| logs -f | Luồng log được engine thu thập | Không | Không; dừng theo dõi log không dừng container |

### Start với attach và interactive

Container đã dừng có thể được khởi động lại bằng docker start. Các tùy chọn -a và -i giúp gắn output và mở stdin cho phiên chạy:

    docker start -ai shell-lab

Tùy chọn -a attach stdout/stderr; -i giữ stdin mở. Nếu container được tạo với TTY, phiên khởi động lại có thể tiếp tục dùng TTY đã cấu hình. Lệnh start không thay đổi cấu hình TTY ban đầu của container.

## Chọn chế độ theo loại workload

| Loại công việc | Cách chạy thường dùng | Lý do |
|---|---|---|
| Web server hoặc API server | -d, không cần -it | Service chạy nền, log xem bằng logs |
| Shell để học Linux trong container | -it | Cần stdin và pseudo-TTY |
| Lệnh batch ngắn | Foreground, thường không cần -t | Chờ kết quả và lấy exit code |
| Nhận dữ liệu từ pipe | Foreground với -i, thường không cần -t | Chương trình đọc stdin dạng stream |
| Worker chạy liên tục | -d, không cần TTY trừ khi ứng dụng yêu cầu | Tách terminal khỏi vòng đời worker |
| Debug container đang chạy | exec -it | Mở process shell mới để kiểm tra |
| Theo dõi log service | logs -f | Quan sát output mà không attach vào tiến trình chính |
| Tác vụ tự xóa sau khi hoàn tất | --rm với foreground hoặc detached tùy nhu cầu | Dọn container sau khi process kết thúc |

Quy tắc chọn nhanh:

1. Cần terminal hiện tại chờ tiến trình và xem output trực tiếp: chạy foreground.
2. Cần service tiếp tục chạy trong khi dùng terminal cho việc khác: chạy detached.
3. Cần chương trình nhận dữ liệu từ stdin: bật -i.
4. Cần shell prompt, phím điều khiển hoặc giao diện terminal: cấp -t, thường kết hợp -i.
5. Chỉ cần xem log: dùng logs thay vì attach.
6. Cần chạy lệnh chẩn đoán mới: dùng exec.

## Tín hiệu và vòng đời khi dùng foreground hoặc detached

### Ctrl+C và SIGINT

Trong một phiên foreground có attach, Ctrl+C thường được terminal diễn giải thành tín hiệu SIGINT gửi đến foreground process group. Engine/CLI xử lý việc chuyển tiếp tín hiệu đến container theo chế độ chạy. Nếu ứng dụng xử lý SIGINT, nó có thể thực hiện cleanup rồi kết thúc.

Khi chạy detached, terminal ban đầu không còn gắn với tiến trình. Nhấn Ctrl+C ở terminal hiện tại chỉ tác động đến lệnh đang chạy tại terminal đó, chẳng hạn lệnh logs -f; nó không mặc định gửi SIGINT đến container detached.

### docker stop

Để dừng container một cách có kiểm soát, dùng:

    docker stop web

Engine gửi tín hiệu dừng (thường là SIGTERM hoặc tín hiệu được cấu hình bởi image) đến tiến trình chính, chờ khoảng grace period rồi mới gửi SIGKILL nếu tiến trình chưa kết thúc. Thời gian chờ có thể điều chỉnh bằng tùy chọn timeout.

Podman có lệnh tương tự:

    podman stop web

Ứng dụng nên xử lý tín hiệu dừng để đóng kết nối, flush dữ liệu và giải phóng tài nguyên. Nếu ứng dụng chạy dưới dạng PID 1, cần bảo đảm nó nhận và xử lý tín hiệu đúng cách; một init process nhỏ có thể được dùng khi cần quản lý child process và chuyển tiếp tín hiệu.

### Container kết thúc khi tiến trình chính thoát

Detached không làm tiến trình sống mãi. Nếu tiến trình chính kết thúc, container dừng dù CLI đã trả prompt từ trước. Có thể xem trạng thái cả container đã dừng bằng:

    docker ps -a

Nếu container thoát sớm, kiểm tra:

    docker logs web
    docker inspect web

Exit code, log và trạng thái giúp xác định tiến trình chính đã kết thúc vì lỗi cấu hình, lỗi ứng dụng hay điều kiện hoàn tất bình thường.

## Những lỗi thường gặp

### Shell thoát ngay sau khi chạy

Nguyên nhân có thể là stdin đã đóng, shell không có TTY trong khi đang chờ tương tác, hoặc command kết thúc ngay. Với shell tương tác, thử:

    docker run --rm -it alpine:3.20 sh

Nếu chỉ cần đọc dữ liệu pipe, dùng -i mà không nhất thiết cấp TTY.

### Container detached thoát ngay

Detached chỉ tách CLI khỏi tiến trình. Nếu command chính hoàn tất, container vẫn dừng. Một container cần chạy lâu dài phải có tiến trình chính thực sự hoạt động, chẳng hạn web server hoặc worker. Không dùng lệnh sleep vô hạn để che giấu việc ứng dụng không có lifecycle đúng trong môi trường sản xuất.

### Không nhập được ký tự hoặc không thấy prompt

Kiểm tra có dùng -i để giữ stdin mở và -t để cấp TTY không. Cũng kiểm tra command có thực sự là shell tương tác và shell có được cấu hình prompt phù hợp không.

### Màu sắc hoặc progress bar bị lỗi

Ứng dụng có thể phát hiện stdout không phải TTY và chuyển sang chế độ plain output hoặc buffering khác. Cấp TTY khi cần giao diện terminal; với service log, thường nên giữ output dạng dòng dễ thu thập và phân tích.

### Ctrl+C làm container dừng ngoài ý muốn

Ctrl+C không phải detach sequence. Nếu muốn rời phiên attach mà giữ container chạy, dùng detach keys của engine. Nếu muốn dừng container, dùng lệnh stop để tiến trình có thời gian xử lý tín hiệu.

### Không thấy log khi detached

Kiểm tra ứng dụng có ghi ra stdout/stderr không, logging driver có lưu output không và container có thực sự đang chạy không. Nếu ứng dụng ghi log vào file trong container, cần truy cập file hoặc cấu hình volume/log collector phù hợp.

## Bài thực hành tổng hợp

Thực hiện các bước sau với Docker hoặc Podman. Các ví dụ dùng Docker; có thể thay docker bằng podman và image bằng địa chỉ đầy đủ khi cần.

### Bước 1: Chạy foreground

    docker run --rm --name foreground-lab alpine:3.20 sh -c 'echo started; sleep 3; echo finished'

Quan sát terminal chờ khoảng ba giây, hiển thị started rồi finished và trả prompt.

### Bước 2: Chạy detached

    docker run -d --name detached-lab nginx:alpine
    docker ps
    docker logs detached-lab

Quan sát CLI trả ID container và terminal có thể dùng cho lệnh khác. Sau đó dừng và xóa:

    docker stop detached-lab
    docker rm detached-lab

### Bước 3: Dùng stdin không có TTY

    printf 'alpha\nbeta\n' | docker run --rm -i alpine:3.20 cat

Quan sát cat nhận dữ liệu từ pipe và kết thúc khi nhận EOF.

### Bước 4: Mở shell có TTY

    docker run --rm -it alpine:3.20 sh

Thử lệnh id, pwd, ls và exit. Quan sát prompt và cách terminal phản hồi.

### Bước 5: So sánh attach với exec

    docker run -d -it --name attach-lab alpine:3.20 sh
    docker attach attach-lab

Trong phiên attach, dùng Ctrl+P rồi Ctrl+Q để tách mà giữ container chạy. Sau đó:

    docker ps
    docker exec -it attach-lab sh
    docker logs attach-lab
    docker stop attach-lab
    docker rm attach-lab

Quan sát shell từ exec là process mới. Khi thoát shell exec, container vẫn chạy cho đến khi tiến trình chính kết thúc hoặc container được dừng.

### Bước 6: Tổng hợp kết quả

| Thử nghiệm | Câu hỏi cần trả lời |
|---|---|
| Foreground | CLI chờ đến khi nào mới trả prompt? |
| Detached | Lệnh nào cho biết container còn chạy? |
| stdin qua pipe | Điều gì khiến cat kết thúc? |
| -it shell | Vai trò riêng của -i và -t là gì? |
| attach | Làm sao tách terminal mà không dừng tiến trình chính? |
| exec | Vì sao exit khỏi shell exec không dừng container? |
| logs -f | Ngắt theo dõi log có làm container dừng không? |

## Ghi nhớ

Foreground giữ phiên CLI gắn với tiến trình container để xem output trực tiếp và chờ kết quả. Detached trả terminal về ngay trong khi engine/runtime tiếp tục quản lý tiến trình; log có thể xem sau bằng logs. Hai chế độ quyết định cách người dùng kết nối với tiến trình, không quyết định container có tồn tại lâu dài hay không.

stdin là luồng dữ liệu vào, stdout và stderr là hai luồng output. Tùy chọn -i giữ stdin mở; -t cấp pseudo-TTY. Kết hợp -it phù hợp với shell hoặc chương trình cần terminal tương tác. Dùng -i riêng cho pipeline dữ liệu, và thường không cấp TTY cho service chạy nền.

attach kết nối với luồng của tiến trình chính; exec tạo process mới bên trong container; logs chỉ theo dõi output được engine thu thập. Chọn đúng thao tác giúp quan sát, debug và quản lý container mà không vô tình kết thúc tiến trình chính.
